"""Certified CMSIS-DSP fixed-point (Q15/Q31) and floating-point (DF1 F32 / DF2T F32 & F64) C header generator.

End-to-end embedded firmware pipeline:
  1. Optional stage reordering to reduce modeled inter-stage peak gain.
  2. Optional certified preamp scaling so the cascade stays within `max_gain`.
  3. Automatic `postShift` selection for CMSIS-DSP Q15/Q31 biquads.
  4. Exact post-quantization verification via Dexted DSP's integer Bernstein engine.
  5. Proof-annotated C99/C++20 header generation with SHA-256 coefficient binding.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import re
import struct
from typing import Sequence

from dexted_dsp.certification.gate import check_partitioned_sos, check_sos
from dexted_dsp.filters.biquad import certify
from dexted_dsp.certification.headroom import compute_headroom, optimize_stage_order
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.io._eq import _apply_preamp_to_first
from dexted_dsp.io.formats import from_cmsis_float, from_cmsis_q

_C_IDENT_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*', re.ASCII)
_SUPPORTED_CMSIS_FORMATS = ('q15', 'q31', 'f32', 'df2t_f32', 'df2t_f64')
# Official Arm CMSIS-DSP DF1 64-bit accumulator integer guard bits above 1.frac_bits:
# - arm_biquad_cascade_df1_q15: 34.30 signed accumulator -> 33 guard bits
# - arm_biquad_cascade_df1_q31:  2.62 signed accumulator ->  1 guard bit (wraparound at |acc| >= 2.0)
_CMSIS_HARDWARE_ACC_GUARD_BITS = {'q15': 33, 'q31': 1}


@dataclass(frozen=True, slots=True)
class CmsisExportResult:
    """Result of quantizing, verifying, and formatting a CMSIS-DSP biquad cascade."""
    fmt: str
    symbol: str
    num_stages: int
    post_shift: int
    max_gain: float
    verified: bool
    stable: bool
    peak_upper_db: float | None
    max_internal_stage_db: float | None
    applied_preamp_db: float
    stage_order: tuple[int, ...]
    stage_improvement_db: float | None
    coefficients_sha256: str
    quantized_sections: tuple[Biquad, ...]
    raw_coefficients: tuple[tuple[int | float, ...], ...]
    header_text: str
    verification_status: str = 'not_run'
    wcpg_verified: bool | None = None
    wcpg_max_register_peak: float | None = None
    wcpg_output_error_lsb: float | None = None
    wcpg_status: str = 'not_run'

    def as_dict(self) -> dict:
        return {
            'format': self.fmt,
            'symbol': self.symbol,
            'num_stages': self.num_stages,
            'post_shift': self.post_shift,
            'max_gain': self.max_gain,
            'verified': self.verified,
            'verification_status': self.verification_status,
            'wcpg_verified': self.wcpg_verified,
            'wcpg_max_register_peak': self.wcpg_max_register_peak,
            'wcpg_output_error_lsb': self.wcpg_output_error_lsb,
            'wcpg_status': self.wcpg_status,
            'stable': self.stable,
            'peak_upper_db': self.peak_upper_db,
            'max_internal_stage_db': self.max_internal_stage_db,
            'applied_preamp_db': self.applied_preamp_db,
            'stage_order': list(self.stage_order),
            'stage_improvement_db': self.stage_improvement_db,
            'coefficients_sha256': self.coefficients_sha256,
            'raw_coefficients': [list(row) for row in self.raw_coefficients],
        }


def _quantize_fixed(sections: Sequence[Biquad], fmt: str, post_shift: int | None):
    frac_bits = 15 if fmt == 'q15' else 31
    max_shift = 15 if fmt == 'q15' else 30
    if post_shift is not None and (type(post_shift) is not int or not 0 <= post_shift <= max_shift):
        raise ValueError(f'{fmt} post_shift must be an integer in 0..{max_shift}')
    shifts = range(max_shift + 1) if post_shift is None else (post_shift,)
    values = [(s.b[0], s.b[1], s.b[2], -s.a[1], -s.a[2]) for s in sections]
    limit = 1 << frac_bits
    for shift in shifts:
        # Fraction keeps rounding exact even when the binary64 product would overflow.
        multiplier = 1 << (frac_bits - shift)
        rows = [tuple(round(Fraction(value) * multiplier) for value in row) for row in values]
        if all(-limit <= value < limit for row in rows for value in row):
            if fmt == 'q15':
                rows = [(b0, 0, b1, b2, a1, a2) for b0, b1, b2, a1, a2 in rows]
            return shift, rows
    raise ValueError(f'coefficients cannot be represented in {fmt} with the requested post_shift')


def _coefficients_digest(fmt: str, post_shift: int, raw_rows: Sequence[Sequence[int | float]]) -> str:
    h = hashlib.sha256()
    h.update(f'dexted-dsp/cmsis/{fmt}/shift={post_shift}\n'.encode('ascii'))
    for row in raw_rows:
        if fmt in ('f32', 'df2t_f32'):
            h.update(struct.pack('<5f', *(float(v) for v in row)))
        elif fmt == 'df2t_f64':
            h.update(struct.pack('<5d', *(float(v) for v in row)))
        elif fmt == 'q31':
            h.update(struct.pack('<5i', *(int(v) for v in row)))
        else:
            h.update(struct.pack('<6h', *(int(v) for v in row)))
    return h.hexdigest()


def _format_c_header(
    *,
    fmt: str,
    symbol: str,
    post_shift: int,
    max_gain: float,
    peak_upper_db: float | None,
    max_internal_stage_db: float | None,
    applied_preamp_db: float,
    stage_order: Sequence[int],
    digest: str,
    raw_rows: Sequence[Sequence[int | float]],
    wcpg_verified: bool | None = None,
    wcpg_max_register_peak: float | None = None,
    wcpg_output_error_lsb: float | None = None,
    wcpg_quantization: str | None = None,
    wcpg_accumulator_guard_bits: int | None = None,
) -> str:
    guard = f'DEXTED_DSP_{symbol.upper()}_H'
    sym_upper = symbol.upper()
    n_stages = len(raw_rows)

    cmsis_type = {
        'q31': 'q31_t',
        'q15': 'q15_t',
        'f32': 'float32_t',
        'df2t_f32': 'float32_t',
        'df2t_f64': 'float64_t',
    }[fmt]
    is_df2t = fmt in ('df2t_f32', 'df2t_f64')
    stride = 6 if fmt == 'q15' else 5
    state_per_stage = 2 if is_df2t else 4
    layout = 'b0, 0, b1, b2, -a1, -a2' if fmt == 'q15' else 'b0, b1, b2, -a1, -a2'
    init_fn = (
        f'arm_biquad_cascade_df2T_init_{fmt.removeprefix("df2t_")}'
        if is_df2t
        else f'arm_biquad_cascade_df1_init_{fmt}'
    )

    peak_str = 'UNSTABLE' if peak_upper_db is None else f'{peak_upper_db:.4f} dB'
    stage_str = 'N/A' if max_internal_stage_db is None else f'{max_internal_stage_db:.4f} dB'

    lines = [
        f'/* Auto-generated by Dexted DSP (exact whole-band H-infinity verifier)',
        f' * Format:             CMSIS-DSP {fmt.upper()} ({cmsis_type}, {init_fn})',
        f' * Verification:       CERTIFIED_PASS (cap: {max_gain:g} linear)',
    ]
    if wcpg_verified is True:
        peak_w = 'N/A' if wcpg_max_register_peak is None else f'{wcpg_max_register_peak:.6g}'
        err_w = 'N/A' if wcpg_output_error_lsb is None else f'{wcpg_output_error_lsb:.4g}'
        q_mode = wcpg_quantization or 'truncate'
        gb_str = 'unchecked' if wcpg_accumulator_guard_bits is None else f'{wcpg_accumulator_guard_bits}b'
        lines.append(
            f' * WCPG Non-Overflow:  CERTIFIED_PASS (DF1, {q_mode}, acc_guard={gb_str}, '
            f'max reg peak {peak_w}, output err {err_w} LSB)'
        )
    scope_line = (
        ' * Scope: exact-arithmetic transfer + inductive DF1 fixed-point WCPG non-overflow.'
        if wcpg_verified is True
        else ' * Scope: exact-arithmetic transfer; DSP roundoff and overflow are outside this proof.'
    )
    lines.extend([
        f' * Model Peak Upper:   {peak_str}',
        scope_line,
        f' * Max Internal Stage: {stage_str}',
        f' * Applied Preamp:     {applied_preamp_db:.2f} dB',
        f' * Stage Order:        {list(stage_order)}',
        f' * Post-Shift:         {post_shift}',
        f' * Coeffs SHA-256:     {digest}',
        f' */',
        f'#ifndef {guard}',
        f'#define {guard}',
        '',
        '#include <arm_math.h>',
        '',
        f'#define {sym_upper}_NUM_STAGES ({n_stages}U)',
        f'#define {sym_upper}_STATE_LEN ({n_stages * state_per_stage}U)',
        f'#define {sym_upper}_POST_SHIFT ({post_shift})',
        f'#define {sym_upper}_VERIFIED (1)',
    ])
    if wcpg_verified is True:
        lines.append(f'#define {sym_upper}_WCPG_VERIFIED (1)')
        if wcpg_accumulator_guard_bits is not None:
            lines.append(f'#define {sym_upper}_WCPG_ACC_GUARD_BITS ({wcpg_accumulator_guard_bits}U)')
    lines.extend([
        f'#define {sym_upper}_COEFFS_SHA256 "{digest}"',
        '',
        f'/* Layout per stage: {{ {layout} }} (CMSIS-DSP positive feedback sign) */',
        f'static const {cmsis_type} {symbol}_coeffs[{n_stages * stride}] = {{',
    ])

    for idx, row in enumerate(raw_rows):
        if fmt in ('f32', 'df2t_f32'):
            vals = ', '.join(f'{float(v).hex()}f' for v in row)
        elif fmt == 'df2t_f64':
            vals = ', '.join(f'{float(v).hex()}' for v in row)
        elif fmt == 'q31':
            vals = ', '.join(f'INT32_C({v})' if v >= 0 else ('INT32_MIN' if v == -(1 << 31) else f'-INT32_C({-v})') for v in row)
        else:
            vals = ', '.join(f'{int(v)}' for v in row)
        comma = ',' if idx + 1 < n_stages else ''
        lines.append(f'    /* Stage {idx + 1} */ {vals}{comma}')

    lines.extend([
        '};',
        '',
        f'#endif /* {guard} */',
        '',
    ])
    return '\n'.join(lines)


def export_cmsis_c_header(
    sections: Sequence[Biquad],
    *,
    fmt: str = 'q31',
    symbol: str = 'dexted_eq',
    post_shift: int | None = None,
    max_gain: float = 1.0,
    optimize_stages: bool = True,
    scale_stage_gains: bool = False,
    apply_safe_preamp: bool = False,
    peak_bits: int = 10,
    engine: str = 'auto',
    verify_wcpg: bool = False,
    wcpg_max_input: float = 1.0,
    wcpg_quantization: str = 'truncate',
    wcpg_accumulator_guard_bits: int | None = None,
) -> CmsisExportResult:
    """Quantize SOS sections for CMSIS-DSP, mathematically re-verify, and generate a C header."""
    if fmt not in _SUPPORTED_CMSIS_FORMATS:
        raise ValueError("fmt must be 'q15', 'q31', 'f32', 'df2t_f32', or 'df2t_f64'")
    if type(verify_wcpg) is not bool:
        raise TypeError('verify_wcpg must be a bool')
    if verify_wcpg and fmt not in ('q15', 'q31'):
        raise ValueError("verify_wcpg=True is only supported for fixed-point formats 'q15' and 'q31'")
    if engine not in ('auto', 'legacy', 'partitioned'):
        raise ValueError("engine must be 'auto', 'legacy', or 'partitioned'")
    if not isinstance(symbol, str) or not _C_IDENT_RE.fullmatch(symbol):
        raise ValueError(f'symbol must be a valid C identifier, got: {symbol!r}')
    gamma = positive_gamma(max_gain)
    rows = validate_sections(sections)

    stage_order = tuple(range(len(rows)))
    stage_improvement_db: float | None = 0.0
    working = rows
    if optimize_stages and len(rows) > 1:
        opt = optimize_stage_order(rows, peak_bits=peak_bits)
        working = opt.optimized_sections
        stage_order = opt.optimized_order
        stage_improvement_db = opt.improvement_db

    applied_preamp_db = 0.0
    if apply_safe_preamp:
        target_db = 20.0 * math.log10(gamma)
        pre_rep = compute_headroom(working, target_db=target_db, peak_bits=peak_bits)
        if pre_rep.required_preamp_db is not None and pre_rep.required_preamp_db < 0.0:
            applied_preamp_db = pre_rep.required_preamp_db
            working = _apply_preamp_to_first(working, applied_preamp_db, 'float64')

    if scale_stage_gains and len(working) > 1:
        from dexted_dsp.certification.scaling import balance_cascade_gains
        scaled = balance_cascade_gains(working, target_internal_db=0.0, preserve_overall_gain=True, precision='float64', peak_bits=peak_bits)
        working = scaled.scaled_sections

    if fmt in ('f32', 'df2t_f32', 'df2t_f64'):
        if post_shift is not None and (type(post_shift) is not int or post_shift != 0):
            raise ValueError(f'{fmt} does not use post_shift')
        chosen_shift = 0
        target_prec = 'float64' if fmt == 'df2t_f64' else 'float32'
        raw_rows: list[tuple[int | float, ...]] = []
        for s in working:
            q_sec = Biquad.from_coefficients(s.coefficients, precision=target_prec)
            raw_rows.append((q_sec.b[0], q_sec.b[1], q_sec.b[2], -q_sec.a[1], -q_sec.a[2]))
        q_tuple = from_cmsis_float(raw_rows, fmt=fmt)
    else:
        chosen_shift, raw_rows = _quantize_fixed(working, fmt, post_shift)
        q_tuple = from_cmsis_q(raw_rows, fmt=fmt, post_shift=chosen_shift)

    # The verifier reads the exact values encoded by the generated literals/layout.
    # Headroom diagnostics do not determine the deployment coefficient verdict.
    chosen_engine = ('legacy' if len(q_tuple) <= 32 else 'partitioned') if engine == 'auto' else engine
    stable = all(certify(section).denominator_stable for section in q_tuple)
    if not stable:
        gate = None
    elif chosen_engine == 'partitioned':
        prec_check = 'float32' if fmt in ('f32', 'df2t_f32') else 'float64'
        gate = check_partitioned_sos(q_tuple, max_gain=gamma, precision=prec_check)
    else:
        gate = check_sos(q_tuple, max_gain=gamma)
    verified = gate is not None and gate.verified
    if gate is None:
        verification_status = 'denominator_not_schur'
    elif gate.execution_status == 'resource_limited':
        verification_status = 'resource_limited'
    elif gate.math_status == 'certified' and not verified:
        verification_status = 'verification_failed'
    else:
        verification_status = gate.math_status

    wcpg_verified: bool | None = None
    wcpg_max_register_peak: float | None = None
    wcpg_output_error_lsb: float | None = None
    wcpg_status = 'not_run'
    resolved_acc_guard_bits: int | None = None
    if verify_wcpg and verified:
        from dexted_dsp.certification.wcpg import check_wcpg

        # Enforce actual Arm CMSIS-DSP 64-bit accumulator limits by default
        # (Q15: 34.30 -> 33 guard bits; Q31: 2.62 -> 1 guard bit to prevent silent wraparound).
        resolved_acc_guard_bits = (
            _CMSIS_HARDWARE_ACC_GUARD_BITS[fmt]
            if wcpg_accumulator_guard_bits is None
            else wcpg_accumulator_guard_bits
        )
        wcpg_res = check_wcpg(
            q_tuple,
            fmt=fmt,
            topology='df1',
            quantization=wcpg_quantization,
            post_shift=chosen_shift,
            max_input=wcpg_max_input,
            accumulator_guard_bits=resolved_acc_guard_bits,
        )
        wcpg_cert = wcpg_res.proof or {}
        wcpg_max_register_peak = wcpg_cert.get('max_register_peak_upper')
        wcpg_output_error_lsb = wcpg_cert.get('output_error_peak_lsb')
        partial_sum_ok = True
        if wcpg_res.verified and resolved_acc_guard_bits is not None:
            # Also prove zero intermediate MAC partial-sum wraparound inside Arm's
            # sequential 64-bit accumulator (critical for Q31 2.62, where wraparound
            # occurs at |partial_sum| >= 2.0 even if the final post-MAC output < 1.0).
            ps_scale = Fraction(1, 1 << chosen_shift)
            acc_hard_limit = Fraction(1 << resolved_acc_guard_bits, 1)
            stage_out_peaks: dict[int, Fraction] = {}
            for node_entry in wcpg_cert.get('nodes', ()):
                if node_entry.get('node') == 'output':
                    stage_out_peaks[int(node_entry['stage'])] = Fraction(node_entry['total_peak_rational'])
            prev_peak = Fraction(*wcpg_max_input.as_integer_ratio())
            for s_idx, sec in enumerate(q_tuple):
                out_peak = stage_out_peaks.get(s_idx + 1, Fraction(1, 1))
                b_l1 = sum(abs(Fraction(*c.as_integer_ratio())) for c in sec.b)
                a_l1 = abs(Fraction(*sec.a[1].as_integer_ratio())) + abs(Fraction(*sec.a[2].as_integer_ratio()))
                partial_bound = ps_scale * (b_l1 * prev_peak + a_l1 * out_peak)
                if partial_bound >= acc_hard_limit:
                    partial_sum_ok = False
                    break
                prev_peak = out_peak
        if wcpg_res.verified and partial_sum_ok:
            wcpg_verified = True
            wcpg_status = 'certified'
        else:
            verified = False
            wcpg_verified = False
            if not partial_sum_ok:
                verification_status = 'wcpg_accumulator_wraparound_risk'
                wcpg_status = 'condition_failed'
            elif wcpg_res.execution_status == 'resource_limited':
                verification_status = 'unknown'
                wcpg_status = 'resource_limited'
            else:
                verification_status = 'wcpg_overflow_risk'
                wcpg_status = (
                    'verification_failed'
                    if wcpg_res.proof_status == 'invalid'
                    else wcpg_res.math_status
                )

    peak_upper_db: float | None = None
    max_internal_db: float | None = None
    if stable:
        rep = compute_headroom(q_tuple, target_db=20.0 * math.log10(gamma), peak_bits=peak_bits, check_stages=True)
        peak_upper_db = rep.peak_upper_db
        stage_dbs = [st.peak_upper_db for st in rep.stages if st.peak_upper_db is not None]
        max_internal_db = max(stage_dbs) if stage_dbs else None

    digest = _coefficients_digest(fmt, chosen_shift, raw_rows)
    header = _format_c_header(
        fmt=fmt,
        symbol=symbol,
        post_shift=chosen_shift,
        max_gain=gamma,
        peak_upper_db=peak_upper_db,
        max_internal_stage_db=max_internal_db,
        applied_preamp_db=applied_preamp_db,
        stage_order=stage_order,
        digest=digest,
        raw_rows=raw_rows,
        wcpg_verified=wcpg_verified,
        wcpg_max_register_peak=wcpg_max_register_peak,
        wcpg_output_error_lsb=wcpg_output_error_lsb,
        wcpg_quantization=wcpg_quantization if wcpg_verified else None,
        wcpg_accumulator_guard_bits=resolved_acc_guard_bits if wcpg_verified else None,
    ) if verified else ''
    return CmsisExportResult(
        fmt=fmt,
        symbol=symbol,
        num_stages=len(q_tuple),
        post_shift=chosen_shift,
        max_gain=gamma,
        verified=verified,
        stable=stable,
        peak_upper_db=peak_upper_db,
        max_internal_stage_db=max_internal_db,
        applied_preamp_db=applied_preamp_db,
        stage_order=stage_order,
        stage_improvement_db=stage_improvement_db,
        coefficients_sha256=digest,
        quantized_sections=q_tuple,
        raw_coefficients=tuple(raw_rows),
        header_text=header,
        verification_status=verification_status,
        wcpg_verified=wcpg_verified,
        wcpg_max_register_peak=wcpg_max_register_peak,
        wcpg_output_error_lsb=wcpg_output_error_lsb,
        wcpg_status=wcpg_status,
    )
