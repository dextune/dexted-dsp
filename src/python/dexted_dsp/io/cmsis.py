"""Certified CMSIS-DSP fixed-point (Q15/Q31) and floating-point (DF1 F32 / DF2T F32 & F64) C header generator.

End-to-end embedded firmware pipeline:
  1. Optional stage reordering to reduce modeled inter-stage peak gain.
  2. Optional certified preamp scaling so the cascade stays within `max_gain`.
  3. Automatic `postShift` selection for CMSIS-DSP Q15/Q31 biquads.
  4. Exact post-quantization verification via Dexted DSP's integer Bernstein engine.
  5. Proof-annotated C99/C++20 header generation with SHA-256 coefficient binding.
"""
from __future__ import annotations

import cmath
from dataclasses import dataclass
from enum import Enum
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
from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy, PROFILE_FOR_FORMAT
from dexted_dsp.io.formats import from_cmsis_float, from_cmsis_q

_C_IDENT_RE = re.compile(r'[A-Za-z][A-Za-z0-9_]*', re.ASCII)
_SUPPORTED_CMSIS_FORMATS = ('q15', 'q31', 'f32', 'df2t_f32', 'df2t_f64')
class VerificationLevel(str, Enum):
    TRANSFER_ONLY = 'transfer_only'
    HARDWARE_SAFE = 'hardware_safe'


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
    transfer_verified: bool = False
    verification_level: VerificationLevel = VerificationLevel.TRANSFER_ONLY
    deployment_approved: bool = False
    deployment_bundle: bytes | None = None
    deployment_policy: CmsisDeploymentPolicy | None = None
    post_shift_attempts: tuple[int, ...] = ()
    hardware_witness: dict | None = None

    @property
    def decision(self) -> str:
        """Distinguish proof exhaustion and insufficient bounds from a witnessed violation."""
        if self.deployment_approved:
            return 'deployment_approved'
        if self.verified:
            return 'transfer_verified'
        if self.verification_status in ('unknown', 'resource_limited'):
            return 'resource_limited'
        if self.hardware_witness is not None:
            return 'constraint_violated'
        if self.verification_status in ('wcpg_overflow_risk', 'wcpg_accumulator_wraparound_risk'):
            return 'bound_inconclusive'
        if self.verification_status == 'denominator_not_schur':
            return 'constraint_violated'
        if self.verification_status == 'verification_failed':
            return 'verification_failed'
        return 'transfer_not_proved'

    def as_dict(self) -> dict:
        return {
            'format': self.fmt,
            'symbol': self.symbol,
            'num_stages': self.num_stages,
            'post_shift': self.post_shift,
            'max_gain': self.max_gain,
            'verified': self.verified,
            'transfer_verified': self.transfer_verified,
            'verification_level': self.verification_level.value,
            'deployment_approved': self.deployment_approved,
            'hardware_profile': self.deployment_policy.profile_id if self.deployment_policy else None,
            'post_shift_attempts': list(self.post_shift_attempts),
            'verification_status': self.verification_status,
            'decision': self.decision,
            'hardware_witness': self.hardware_witness,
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

    peak_str = 'N/A' if peak_upper_db is None else f'{peak_upper_db:.4f} dB'
    stage_str = 'N/A' if max_internal_stage_db is None else f'{max_internal_stage_db:.4f} dB'

    lines = [
        f'/* Auto-generated by Dexted DSP (exact whole-band H-infinity verifier)',
        f' * Format:             CMSIS-DSP {fmt.upper()} ({cmsis_type}, {init_fn})',
        f' * Verification:       CERTIFIED_PASS (cap: {max_gain:g} linear)',
    ]
    lines.extend([
        f' * Model Peak Upper:   {peak_str}',
        ' * Scope: TRANSFER_ONLY; no fixed-point deployment approval.',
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
        f'#define {sym_upper}_TRANSFER_VERIFIED (1)',
    ])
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


def _pole_radius(section):
    """Heuristic only. Each resulting integer cascade is certified afresh."""
    a1, a2 = section.a[1:]
    delta = cmath.sqrt(a1*a1 - 4*a2)
    return max(abs(a1 + delta), abs(a1 - delta)) / 2


def export_cmsis_c_header(
    sections: Sequence[Biquad],
    *,
    fmt: str = 'q31',
    symbol: str = 'dexted_eq',
    post_shift: int | None = None,
    max_gain: float = 1.0,
    optimize_stages: bool = True,
    stage_strategy: str = 'auto',
    expected_coefficients_sha256: str | None = None,
    scale_stage_gains: bool = False,
    apply_safe_preamp: bool = False,
    peak_bits: int = 10,
    engine: str = 'auto',
    verify_wcpg: bool | None = None,
    wcpg_max_input: float | Fraction = 1.0,
    wcpg_quantization: str = 'truncate',
    wcpg_accumulator_guard_bits: int | None = None,
    verification_level: VerificationLevel | str | None = None,
    hardware_profile: str | None = None,
    sample_rate_hz: float = 48000.0,
    deployment_policy: CmsisDeploymentPolicy | None = None,
    diagnostics: bool | None = None,
) -> CmsisExportResult:
    """Quantize and verify SOS. Multi-stage Q31 deployments skip descriptive scans by default."""
    if diagnostics is not None and type(diagnostics) is not bool:
        raise ValueError('diagnostics must be a boolean or None')
    if fmt not in _SUPPORTED_CMSIS_FORMATS:
        raise ValueError("fmt must be 'q15', 'q31', 'f32', 'df2t_f32', or 'df2t_f64'")
    level = _resolve_verification_level(fmt, verification_level, verify_wcpg)
    policy = None
    if level is VerificationLevel.HARDWARE_SAFE:
        profile = PROFILE_FOR_FORMAT[fmt]
        if deployment_policy is not None and type(deployment_policy) is not CmsisDeploymentPolicy:
            raise ValueError('expected a CmsisDeploymentPolicy')
        if wcpg_quantization != 'truncate':
            raise ValueError('the scalar CMSIS-DSP profile requires truncation')
        if hardware_profile is not None and hardware_profile != profile.profile_id:
            raise ValueError('profile does not match the scalar format')
        if deployment_policy is not None:
            if deployment_policy.profile != profile:
                raise ValueError('external policy profile does not match fmt')
            if (post_shift is not None or max_gain != 1.0 or symbol != 'dexted_eq'
                    or wcpg_max_input != 1.0 or wcpg_accumulator_guard_bits is not None
                    or sample_rate_hz != 48000.0):
                raise ValueError('external policy and individual policy arguments cannot be combined')
            policy = deployment_policy
        else:
            policy = CmsisDeploymentPolicy(profile.profile_id, sample_rate_hz, max_gain, wcpg_max_input,
                                           True, symbol, post_shift, wcpg_accumulator_guard_bits)
        symbol, max_gain, post_shift = policy.symbol, policy.max_gain, policy.post_shift
    elif (deployment_policy is not None or hardware_profile is not None or wcpg_quantization != 'truncate'
          or wcpg_accumulator_guard_bits is not None):
        raise ValueError('hardware options require hardware_safe verification')
    if engine not in ('auto', 'legacy', 'partitioned'):
        raise ValueError("engine must be 'auto', 'legacy', or 'partitioned'")
    if not isinstance(symbol, str) or not _C_IDENT_RE.fullmatch(symbol):
        raise ValueError(f'symbol must be a valid C identifier, got: {symbol!r}')
    gamma = positive_gamma(max_gain)
    rows = validate_sections(sections)

    if diagnostics is None:
        diagnostics = not (policy is not None and fmt == 'q31' and len(rows) > 1)
    if expected_coefficients_sha256 is not None and (
            type(expected_coefficients_sha256) is not str
            or not re.fullmatch(r'[0-9a-f]{64}', expected_coefficients_sha256)):
        raise ValueError('expected a lowercase SHA-256 digest')
    if stage_strategy not in ('auto', 'input', 'radius', 'peak'):
        raise ValueError('unknown stage strategy')
    if not optimize_stages or expected_coefficients_sha256 is not None:
        if stage_strategy not in ('input', 'auto'):
            raise ValueError('fixed order or a pinned digest forbids stage reordering')
        stage_strategy = 'input'
    if expected_coefficients_sha256 is not None and policy is None:
        raise ValueError('coefficient identity requires hardware_safe verification')
    if stage_strategy == 'auto' and len(rows) > 1:
        if policy and fmt == 'q31' and not (scale_stage_gains or apply_safe_preamp):
            # Prefer preserving the request. A different order can affect every
            # fixed-point sample. Only try alternatives for a hardware bound.
            def candidate(strategy):
                return export_cmsis_c_header(
                    rows, fmt=fmt, deployment_policy=policy, engine=engine,
                    diagnostics=diagnostics, peak_bits=peak_bits, stage_strategy=strategy,
                )

            original = candidate('input')
            if original.wcpg_status not in ('resource_limited', 'condition_failed') or (
                    original.verification_status == 'verification_failed'):
                return original
            if tuple(sorted(rows, key=_pole_radius)) != tuple(rows):
                radius = candidate('radius')
                if radius.deployment_approved or radius.verification_status == 'verification_failed':
                    return radius
            peak = candidate('peak')
            if peak.deployment_approved or peak.verification_status == 'verification_failed':
                return peak
            return original
        stage_strategy = 'peak'

    stage_order = tuple(range(len(rows)))
    stage_improvement_db: float | None = 0.0
    working = rows
    if stage_strategy == 'radius' and len(rows) > 1:
        stage_order = tuple(sorted(stage_order, key=lambda i: _pole_radius(rows[i])))
        working = tuple(rows[i] for i in stage_order)
        stage_improvement_db = None
    elif stage_strategy == 'peak' and len(rows) > 1:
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

    attempts = [chosen_shift]
    stable, gate, verification_status = _check_transfer(q_tuple, gamma, fmt, engine)
    transfer_verified = gate is not None and gate.verified
    verified = transfer_verified
    wcpg_verified = None
    wcpg_status = 'not_run'
    wcpg_max_register_peak = wcpg_output_error_lsb = None
    bundle = None
    approved_header = None
    hardware_witness = None
    if policy is not None and transfer_verified:
        from dexted_dsp.certification.cmsis_bounds import prove_cmsis_bounds
        from dexted_dsp.io.cmsis_manifest import assemble_cmsis_bundle, verify_cmsis_deployment

        ceiling = min(chosen_shift + 4, policy.profile.max_post_shift)
        while True:
            status, bounds_proof, bounds = prove_cmsis_bounds(raw_rows, chosen_shift, policy)
            if status != 'accumulator_bound_exceeded' or fmt != 'q31' or post_shift is not None or chosen_shift == ceiling:
                break
            chosen_shift, raw_rows = _quantize_fixed(working, fmt, chosen_shift + 1)
            attempts.append(chosen_shift)
            q_tuple = from_cmsis_q(raw_rows, fmt=fmt, post_shift=chosen_shift)
            stable, gate, verification_status = _check_transfer(q_tuple, gamma, fmt, engine)
            transfer_verified = gate is not None and gate.verified
            if not transfer_verified:
                status, bounds_proof, bounds = verification_status, None, ()
                break
        if bounds_proof is not None:
            candidate = assemble_cmsis_bundle(policy, raw_rows, chosen_shift, gate.proof, bounds_proof)
            reviewed = verify_cmsis_deployment(candidate, policy)
            status = reviewed.status
            if reviewed.deployment_approved:
                bundle = candidate
                approved_header = reviewed.header.decode('ascii')
        wcpg_verified = bundle is not None
        wcpg_status = status if status in ('certified', 'resource_limited') else 'condition_failed'
        if bounds:
            peak = max(stage[5] for stage in bounds)
            wcpg_max_register_peak = peak / policy.profile.full_scale if peak.bit_length() < 1024 else None
            error = bounds[-1][6]
            wcpg_output_error_lsb = float(error) if error.bit_length() < 1024 else None
        verification_status = {
            'accumulator_bound_exceeded': 'wcpg_accumulator_wraparound_risk',
            'register_bound_exceeded': 'wcpg_overflow_risk',
            'invalid_bundle': 'verification_failed',
            'invalid_transfer_proof': 'verification_failed',
        }.get(status, status)
        verified = bundle is not None
        if status in ('accumulator_bound_exceeded', 'register_bound_exceeded'):
            hardware_witness = _find_scalar_fault(raw_rows, chosen_shift, policy)

    peak_upper_db: float | None = None
    max_internal_db: float | None = None
    if stable and diagnostics:
        rep = compute_headroom(q_tuple, target_db=20.0 * math.log10(gamma), peak_bits=peak_bits, check_stages=True)
        peak_upper_db = rep.peak_upper_db
        stage_dbs = [st.peak_upper_db for st in rep.stages if st.peak_upper_db is not None]
        max_internal_db = max(stage_dbs) if stage_dbs else None

    if policy is None:
        digest = _coefficients_digest(fmt, chosen_shift, raw_rows)
    else:
        from dexted_dsp.io.cmsis_manifest import deployment_coefficients_sha256
        digest = deployment_coefficients_sha256(policy, raw_rows, chosen_shift)
        if expected_coefficients_sha256 is not None and expected_coefficients_sha256 != digest:
            raise ValueError('represented coefficients differ from the pinned digest')
    header = approved_header or (_format_c_header(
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
    ) if verified else '')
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
        transfer_verified=transfer_verified,
        verification_level=level,
        deployment_approved=bundle is not None,
        deployment_bundle=bundle,
        deployment_policy=policy,
        post_shift_attempts=tuple(attempts),
        hardware_witness=hardware_witness,
    )



def _find_scalar_fault(rows, shift, policy):
    """Probe simple zero-state streams; a certified bound remains the approval rule."""
    from dataclasses import asdict
    from dexted_dsp.runtime.fixed_point import replay_scalar_df1

    low, high = policy.input_limits
    candidates = ((high,) * 24 + (low,), (low,) * 24 + (high,), (high, low) * 16)
    for stream in candidates:
        replay = replay_scalar_df1(rows, shift, stream, policy)
        if replay.fault is not None:
            return {**asdict(replay.fault), 'input_prefix': stream[:replay.fault.sample + 1]}
    return None

def _resolve_verification_level(fmt, level, legacy):
    if legacy is not None and type(legacy) is not bool:
        raise TypeError('verify_wcpg must be a bool')
    if level is not None and legacy is not None:
        raise ValueError('use verification_level or verify_wcpg, not both')
    if level is None:
        level = (VerificationLevel.HARDWARE_SAFE if (legacy is True or
                 (legacy is None and fmt in PROFILE_FOR_FORMAT)) else VerificationLevel.TRANSFER_ONLY)
    level = VerificationLevel(level)
    if level is VerificationLevel.HARDWARE_SAFE and fmt not in PROFILE_FOR_FORMAT:
        raise ValueError('hardware_safe requires q15 or q31')
    return level


def _check_transfer(sections, gamma, fmt, engine):
    stable = all(certify(section).denominator_stable for section in sections)
    if not stable:
        return False, None, 'denominator_not_schur'
    if engine == 'partitioned' or (engine == 'auto' and len(sections) > 32):
        precision = 'float32' if fmt in ('f32', 'df2t_f32') else 'float64'
        gate = check_partitioned_sos(sections, max_gain=gamma, precision=precision,
                                     paired_ratios=fmt == 'q31' and len(sections) > 32)
    else:
        gate = check_sos(sections, max_gain=gamma)
    if gate.execution_status == 'resource_limited':
        return True, gate, 'resource_limited'
    if gate.math_status == 'certified' and not gate.verified:
        return True, gate, 'verification_failed'
    return True, gate, gate.math_status
