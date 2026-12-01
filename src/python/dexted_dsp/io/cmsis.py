"""Certified CMSIS-DSP fixed-point (Q15/Q31) and float32 quantizer & C header generator.

End-to-end embedded firmware pipeline:
  1. Optional stage reordering (`optimize_stage_order`) to minimize internal overflow.
  2. Optional certified preamp scaling so the cascade stays within `max_gain`.
  3. Automatic `postShift` selection for CMSIS-DSP Q15/Q31 biquads.
  4. Exact post-quantization verification via Dexted DSP's integer Bernstein engine.
  5. Proof-annotated C99/C++20 header generation with SHA-256 coefficient binding.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import math
import re
import struct
from typing import Sequence

from dexted_dsp.certification.gate import check_sos
from dexted_dsp.certification.headroom import compute_headroom, optimize_stage_order
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.io.formats import from_cmsis_q

_C_IDENT_RE = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*$')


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

    def as_dict(self) -> dict:
        return {
            'format': self.fmt,
            'symbol': self.symbol,
            'num_stages': self.num_stages,
            'post_shift': self.post_shift,
            'max_gain': self.max_gain,
            'verified': self.verified,
            'stable': self.stable,
            'peak_upper_db': self.peak_upper_db,
            'max_internal_stage_db': self.max_internal_stage_db,
            'applied_preamp_db': self.applied_preamp_db,
            'stage_order': list(self.stage_order),
            'stage_improvement_db': self.stage_improvement_db,
            'coefficients_sha256': self.coefficients_sha256,
            'raw_coefficients': [list(row) for row in self.raw_coefficients],
        }


def _auto_post_shift(sections: Sequence[Biquad]) -> int:
    """Choose the smallest non-negative postShift so all CMSIS coefficients fit in [-1, 1)."""
    max_abs = 0.0
    for s in sections:
        for v in (s.b[0], s.b[1], s.b[2], -s.a[1], -s.a[2]):
            av = abs(v)
            if av > max_abs:
                max_abs = av
    if max_abs < 1.0 - 1e-6:
        return 0
    # Need max_abs / 2^shift < 1.0 (leave slight headroom for rounding to max int)
    shift = int(math.floor(math.log2(max_abs))) + 1
    if shift > 16:
        raise ValueError(f'coefficient magnitude {max_abs} exceeds CMSIS-DSP postShift limit (16)')
    return max(0, shift)


def _scale_first_section(sections: Sequence[Biquad], gain_db: float) -> tuple[Biquad, ...]:
    scale = 10.0 ** (gain_db / 20.0)
    first = sections[0]
    scaled = Biquad.from_coefficients(
        [first.b[0] * scale, first.b[1] * scale, first.b[2] * scale, first.a[1], first.a[2]],
        precision='float64',
    )
    return (scaled, *sections[1:])


def _coefficients_digest(fmt: str, post_shift: int, raw_rows: Sequence[Sequence[int | float]]) -> str:
    h = hashlib.sha256()
    h.update(f'dexted-dsp/cmsis/{fmt}/shift={post_shift}\n'.encode('ascii'))
    for row in raw_rows:
        if fmt == 'f32':
            h.update(struct.pack('<5f', *(float(v) for v in row)))
        elif fmt == 'q31':
            h.update(struct.pack('<5i', *(int(v) for v in row)))
        else:
            h.update(struct.pack('<5h', *(int(v) for v in row)))
    return h.hexdigest()


def _format_c_header(
    *,
    fmt: str,
    symbol: str,
    post_shift: int,
    max_gain: float,
    verified: bool,
    stable: bool,
    peak_upper_db: float | None,
    max_internal_stage_db: float | None,
    applied_preamp_db: float,
    stage_order: Sequence[int],
    digest: str,
    raw_rows: Sequence[Sequence[int | float]],
) -> str:
    guard = f'DEXTED_DSP_{symbol.upper()}_H'
    sym_upper = symbol.upper()
    n_stages = len(raw_rows)

    if fmt == 'q31':
        c_type = 'int32_t'
        cmsis_type = 'q31_t'
        init_fn = 'arm_biquad_cascade_df1_init_q31'
    elif fmt == 'q15':
        c_type = 'int16_t'
        cmsis_type = 'q15_t'
        init_fn = 'arm_biquad_cascade_df1_init_q15'
    else:
        c_type = 'float'
        cmsis_type = 'float32_t'
        init_fn = 'arm_biquad_cascade_df1_init_f32'

    verdict = 'CERTIFIED_PASS' if verified else ('UNSTABLE_AFTER_QUANTIZATION' if not stable else 'GAIN_LIMIT_EXCEEDED')
    peak_str = 'UNSTABLE' if peak_upper_db is None else f'{peak_upper_db:.4f} dB'
    stage_str = 'N/A' if max_internal_stage_db is None else f'{max_internal_stage_db:.4f} dB'

    lines = [
        f'/* Auto-generated by Dexted DSP (exact whole-band H-infinity verifier)',
        f' * Format:             CMSIS-DSP {fmt.upper()} ({cmsis_type}, {init_fn})',
        f' * Verification:       {verdict} (cap: {max_gain:g} linear)',
        f' * Exact Peak Gain:    {peak_str}',
        f' * Max Internal Stage: {stage_str}',
        f' * Applied Preamp:     {applied_preamp_db:.2f} dB',
        f' * Stage Order:        {list(stage_order)}',
        f' * Post-Shift:         {post_shift}',
        f' * Coeffs SHA-256:     {digest}',
        f' */',
        f'#ifndef {guard}',
        f'#define {guard}',
        '',
        '#include <stdint.h>',
        '',
        f'#define {sym_upper}_NUM_STAGES ({n_stages}U)',
        f'#define {sym_upper}_POST_SHIFT ({post_shift})',
        f'#define {sym_upper}_VERIFIED ({1 if verified else 0})',
        f'#define {sym_upper}_COEFFS_SHA256 "{digest}"',
        '',
        f'/* Layout per stage: {{ b0, b1, b2, -a1, -a2 }} (CMSIS-DSP positive feedback sign) */',
        f'static const {c_type} {symbol}_coeffs[{n_stages * 5}] = {{',
    ]

    for idx, row in enumerate(raw_rows):
        if fmt == 'f32':
            vals = ', '.join(f'{float(v):.9g}f' for v in row)
        elif fmt == 'q31':
            vals = ', '.join(f'{int(v)}L' for v in row)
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
    apply_safe_preamp: bool = False,
    peak_bits: int = 10,
) -> CmsisExportResult:
    """Quantize SOS sections for CMSIS-DSP, mathematically re-verify, and generate a C header."""
    if fmt not in ('q15', 'q31', 'f32'):
        raise ValueError("fmt must be 'q15', 'q31', or 'f32'")
    if not _C_IDENT_RE.match(symbol):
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
            working = _scale_first_section(working, applied_preamp_db)

    if fmt == 'f32':
        chosen_shift = 0
        quantized: list[Biquad] = []
        raw_rows: list[tuple[int | float, ...]] = []
        for s in working:
            q_sec = Biquad.from_coefficients(s.coefficients, precision='float32')
            quantized.append(q_sec)
            raw_rows.append((q_sec.b[0], q_sec.b[1], q_sec.b[2], -q_sec.a[1], -q_sec.a[2]))
        q_tuple = tuple(quantized)
    else:
        chosen_shift = _auto_post_shift(working) if post_shift is None else post_shift
        if type(chosen_shift) is not int or not -16 <= chosen_shift <= 16:
            raise ValueError('post_shift must be an integer in -16..16')
        frac_bits = 15 if fmt == 'q15' else 31
        min_int = -(1 << frac_bits)
        max_int = (1 << frac_bits) - 1
        scale = math.ldexp(1.0, frac_bits - chosen_shift)
        raw_int_rows: list[tuple[int, ...]] = []
        for s in working:
            vals = (s.b[0], s.b[1], s.b[2], -s.a[1], -s.a[2])
            q_row = tuple(max(min_int, min(max_int, int(round(v * scale)))) for v in vals)
            raw_int_rows.append(q_row)
        raw_rows = list(raw_int_rows)
        q_tuple = from_cmsis_q(raw_int_rows, fmt=fmt, post_shift=chosen_shift, negate_feedback=True)

    # Exact post-quantization verification
    stable = True
    peak_upper_db: float | None = None
    max_internal_db: float | None = None
    verified = False
    try:
        rep = compute_headroom(q_tuple, target_db=20.0 * math.log10(gamma), peak_bits=peak_bits, check_stages=True)
        peak_upper_db = rep.peak_upper_db
        stage_dbs = [st.peak_upper_db for st in rep.stages if st.peak_upper_db is not None]
        max_internal_db = max(stage_dbs) if stage_dbs else None
        gate_res = check_sos(q_tuple, max_gain=gamma)
        verified = bool(gate_res.verified)
    except ValueError:
        stable = False
        verified = False

    digest = _coefficients_digest(fmt, chosen_shift, raw_rows)
    header = _format_c_header(
        fmt=fmt,
        symbol=symbol,
        post_shift=chosen_shift,
        max_gain=gamma,
        verified=verified,
        stable=stable,
        peak_upper_db=peak_upper_db,
        max_internal_stage_db=max_internal_db,
        applied_preamp_db=applied_preamp_db,
        stage_order=stage_order,
        digest=digest,
        raw_rows=raw_rows,
    )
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
    )
