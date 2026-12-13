"""Typed, decision-only producer/consumer interface (not a deployment gate).

Proof generation and independent verification are required for 'verified'.
The caller must separately attest deployment bytes, policy, worker time/RSS,
and runtime DSP behavior; a mathematically valid proof alone cannot deploy.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

from dexted_dsp.filters.model import Biquad, coerce_sos, positive_gamma
from dexted_dsp.filters.biquad import integer_coefficients, squared_coefficients
from dexted_dsp.filters.cascade import certify_cascade, validate_sections
from dexted_dsp.certification.verify import _MAX_LEGACY_VERIFIED_SECTIONS, verify_biquad, verify_cascade
from dexted_dsp.io.envelope import parse_certificate_json
from dexted_dsp.io._wire import canonical_json_bytes


def _validate_optional_fs(sample_rate_hz: float | None) -> float | None:
    if sample_rate_hz is None:
        return None
    if isinstance(sample_rate_hz, bool) or not isinstance(sample_rate_hz, (int, float)):
        raise TypeError('sample_rate_hz must be a finite positive float or None')
    fs = float(sample_rate_hz)
    if not math.isfinite(fs) or fs <= 0.0:
        raise ValueError('sample_rate_hz must be finite and > 0')
    return fs


@dataclass(frozen=True, slots=True)
class DiagnosticWitness:
    """Actionable frequency and magnitude witness for gain-limit rejections."""
    witness_cos_rational: str
    witness_cos: float
    witness_radians: float
    witness_hz: float | None
    witness_gain_linear: float
    witness_gain_db: float | None
    max_gain_linear: float
    max_gain_db: float
    witness_t: tuple[int, int] | None = None
    bound_kind: str = 'max_gain'

    def as_dict(self) -> dict:
        out = {
            'bound_kind': self.bound_kind,
            'witness_cos_rational': self.witness_cos_rational,
            'witness_cos': self.witness_cos,
            'witness_radians': self.witness_radians,
            'witness_hz': self.witness_hz,
            'witness_gain_linear': self.witness_gain_linear,
            'witness_gain_db': self.witness_gain_db,
            'max_gain_linear': self.max_gain_linear,
            'max_gain_db': self.max_gain_db,
        }
        if self.witness_t is not None:
            out['witness_t'] = list(self.witness_t)
        return out

    @classmethod
    def from_dict(cls, data: dict) -> DiagnosticWitness:
        wt = data.get('witness_t')
        return cls(
            witness_cos_rational=str(data['witness_cos_rational']),
            witness_cos=float(data['witness_cos']),
            witness_radians=float(data['witness_radians']),
            witness_hz=None if data.get('witness_hz') is None else float(data['witness_hz']),
            witness_gain_linear=float(data['witness_gain_linear']),
            witness_gain_db=None if data.get('witness_gain_db') is None else float(data['witness_gain_db']),
            max_gain_linear=float(data['max_gain_linear']),
            max_gain_db=float(data['max_gain_db']),
            witness_t=None if wt is None else (int(wt[0]), int(wt[1])),
            bound_kind=str(data.get('bound_kind', 'max_gain')),
        )


def _exact_cascade_gain_sq(rows: tuple[Biquad, ...], c: Fraction) -> Fraction | None:
    num = Fraction(1, 1)
    den = Fraction(1, 1)
    c2 = c * c
    for row in rows:
        (b0, b1, b2, a1, a2), s = integer_coefficients(row.coefficients)
        n0, n1, n2 = squared_coefficients(b0, b1, b2)
        d0, d1, d2 = squared_coefficients(s, a1, a2)
        dv = d0 + d1 * c + d2 * c2
        if dv <= 0:
            return None
        nv = n0 + n1 * c + n2 * c2
        num *= nv
        den *= dv
    return num / den


def _find_dyadic_violation(rows: tuple[Biquad, ...], gamma: float) -> tuple[Fraction, tuple[int, int] | None] | None:
    from dexted_dsp.certification.partitioned import _section_quadratics, _violates_at_point
    quads = []
    for row in rows:
        stable, q = _section_quadratics(row)
        if not stable:
            return None
        quads.append(q)
    pg, qg = gamma.as_integer_ratio()
    p_g2, q_g2 = pg * pg, qg * qg
    for u_end, idx_end in ((-1, 0), (1, 1)):
        if _violates_at_point(quads, u_end, 1, p_g2, q_g2):
            return Fraction(u_end, 1), (idx_end, 0)
    stack: list[tuple[int, int]] = [(0, 0)]
    nodes = 0
    best_mid = Fraction(0, 1)
    best_ratio = Fraction(-1, 1)
    while stack and nodes < 4096:
        index, depth = stack.pop()
        nodes += 1
        w = 1 << depth
        u0 = 2 * index - w
        m = u0 + 1
        u1 = u0 + 2
        w2, u0_w, m_w, u1_w = w * w, u0 * w, m * w, u1 * w
        u0_2, u1_2, u0_u1 = u0 * u0, u1 * u1, u0 * u1
        prod_u, prod_l = q_g2, p_g2
        leaf_valid = True
        for n0, n1, n2, d0, d1, d2 in quads:
            dl0 = d0 * w2 + d1 * u0_w + d2 * u0_2
            dl1 = d0 * w2 + d1 * m_w + d2 * u0_u1
            dl2 = d0 * w2 + d1 * u1_w + d2 * u1_2
            low_d = min(dl0, dl1, dl2)
            if low_d <= 0:
                leaf_valid = False
                break
            nu0 = n0 * w2 + n1 * u0_w + n2 * u0_2
            nu1 = n0 * w2 + n1 * m_w + n2 * u0_u1
            nu2 = n0 * w2 + n1 * u1_w + n2 * u1_2
            prod_u *= max(0, nu0, nu1, nu2)
            prod_l *= low_d
        if leaf_valid and prod_u < prod_l:
            continue
        if _violates_at_point(quads, m, w, p_g2, q_g2):
            return Fraction(m, w), (2 * index + 1, depth + 1)
        mid_frac = Fraction(m, w)
        mid_g2 = _exact_cascade_gain_sq(rows, mid_frac)
        if mid_g2 is not None and mid_g2 > best_ratio:
            best_ratio = mid_g2
            best_mid = mid_frac
        if depth < 40:
            stack.append((2 * index + 1, depth + 1))
            stack.append((2 * index, depth + 1))
    return best_mid, None


def _build_diagnostic_witness(
    rows: tuple[Biquad, ...],
    gamma: float,
    status: str,
    proof: dict | None,
    sample_rate_hz: float | None,
) -> DiagnosticWitness | None:
    if status not in ('gain_limit_not_met', 'condition_failed'):
        return None
    fs = _validate_optional_fs(sample_rate_hz)
    c_frac: Fraction | None = None
    witness_t: tuple[int, int] | None = None

    if isinstance(proof, dict):
        wt = proof.get('witness_t')
        if isinstance(wt, (list, tuple)) and len(wt) == 2:
            k, depth = int(wt[0]), int(wt[1])
            c_frac = Fraction(2 * k - (1 << depth), 1 << depth)
            witness_t = (k, depth)
        elif isinstance(proof.get('proof'), dict) and proof['proof'].get('kind') == 'dyadic_point':
            pt = proof['proof'].get('point_t')
            if isinstance(pt, (list, tuple)) and len(pt) == 2:
                k, depth = int(pt[0]), int(pt[1])
                c_frac = Fraction(2 * k - (1 << depth), 1 << depth)
                witness_t = (k, depth)

    if len(rows) == 1:
        (b0, b1, b2, a1, a2), s = integer_coefficients(rows[0].coefficients)
        num = squared_coefficients(b0, b1, b2)
        den = squared_coefficients(s, a1, a2)
        gn, gd = gamma.as_integer_ratio()
        c0, b, a = (gn * gn * d - gd * gd * n for n, d in zip(num, den))
        candidates: list[tuple[Fraction, tuple[int, int] | None]] = []
        if c_frac is not None:
            candidates.append((c_frac, witness_t))
        if a - b + c0 <= 0:
            candidates.append((Fraction(-1, 1), (0, 0)))
        if a + b + c0 <= 0:
            candidates.append((Fraction(1, 1), (1, 0)))
        if a > 0 and -2 * a < b < 2 * a and 4 * a * c0 - b * b <= 0:
            candidates.append((Fraction(-b, 2 * a), None))
        try:
            from dexted_dsp.filters.peak_region import localize_peak
            reg = localize_peak(rows[0], region_bits=32)
            if reg.intervals:
                lo, hi = reg.intervals[0]
                mid = (Fraction(lo) + Fraction(hi)) / 2
                candidates.append((mid, None))
        except Exception:
            pass
        best_g2 = Fraction(-1, 1)
        gamma_f2 = Fraction(*gamma.as_integer_ratio()) ** 2
        for cand_c, cand_t in candidates:
            g2 = _exact_cascade_gain_sq(rows, cand_c)
            if g2 is not None and g2 >= gamma_f2 and g2 > best_g2:
                best_g2 = g2
                c_frac = cand_c
                witness_t = cand_t

    if c_frac is None:
        found = _find_dyadic_violation(rows, gamma)
        if found is not None:
            c_frac, witness_t = found

    if c_frac is None:
        return None

    g2 = _exact_cascade_gain_sq(rows, c_frac)
    if g2 is None:
        return None
    gamma_frac = Fraction(*gamma.as_integer_ratio())
    gamma_f2 = gamma_frac * gamma_frac
    gain_float = math.sqrt(max(0.0, float(g2)))
    if g2 >= gamma_f2 and gain_float < gamma:
        gain_float = gamma
    gain_db = 20.0 * math.log10(gain_float) if gain_float > 0.0 else None
    max_gain_db = 20.0 * math.log10(gamma)
    cos_float = max(-1.0, min(1.0, float(c_frac)))
    rad = math.acos(cos_float)
    hz = (rad * fs / (2.0 * math.pi)) if fs is not None else None
    return DiagnosticWitness(
        witness_cos_rational=f'{c_frac.numerator}/{c_frac.denominator}',
        witness_cos=cos_float,
        witness_radians=rad,
        witness_hz=hz,
        witness_gain_linear=gain_float,
        witness_gain_db=gain_db,
        max_gain_linear=gamma,
        max_gain_db=max_gain_db,
        witness_t=witness_t,
    )


@dataclass(frozen=True, slots=True)
class CheckResult:
    math_status: str
    execution_status: str
    proof_status: str
    input_digest: str
    proof: dict | None
    reason: str
    diagnostic: DiagnosticWitness | None = None

    @property
    def verified(self) -> bool:
        return (self.math_status == 'certified' and
                self.execution_status == 'completed' and
                self.proof_status == 'valid')

    @property
    def deployment_allowed(self) -> bool:
        # No unverified caller-policy, runtime model or artifact byte binding.
        return False

    def __bool__(self):
        raise TypeError('CheckResult cannot be used as a truth value; check .verified explicitly')

    def summary(self) -> str:
        schema = self.proof.get('schema', 'none') if isinstance(self.proof, dict) else 'none'
        if self.verified:
            return f'CheckResult[VERIFIED PASS, schema={schema}, reason={self.reason!r}]'
        verdict = f'BLOCKED ({self.math_status}/{self.execution_status})'
        if self.diagnostic is not None:
            d = self.diagnostic
            loc = f'{d.witness_hz:.2f} Hz' if d.witness_hz is not None else f'w={d.witness_radians:.4f} rad/sample'
            db_str = f'{d.witness_gain_db:+.2f} dB' if d.witness_gain_db is not None else '-inf dB'
            rel = '<= floor' if d.bound_kind == 'min_gain' else '>= ceiling'
            return (
                f'CheckResult[{verdict} at {loc}: gain {d.witness_gain_linear:.6g} ({db_str}) '
                f'{rel} {d.max_gain_linear:.6g} ({d.max_gain_db:+.2f} dB), schema={schema}]'
            )
        return f'CheckResult[{verdict}, schema={schema}, reason={self.reason!r}]'


def check_sos(sections, max_gain=1.0, *, max_depth=48, max_nodes=20000,
              max_proof_bytes=4_194_304, sample_rate_hz: float | None = None) -> CheckResult:
    """Return exact proof status, keeping rejection and unknown separate.

    This synchronous in-process entrypoint has node/bit/serialization bounds,
    but NOT a hard wall-clock or RSS guarantee. Untrusted jobs must execute in
    a supervised process with an independently enforced timeout.
    """
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    fs = _validate_optional_fs(sample_rate_hz)
    rows = validate_sections(sections)
    gamma = positive_gamma(max_gain)
    raw = json.dumps({'sections_hex':[s.hex_coefficients() for s in rows],
                      'gamma_hex':gamma.hex()},sort_keys=True,separators=(',',':')).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify_cascade(rows, gamma, max_depth=max_depth, max_nodes=max_nodes)
    status = result['status']
    if status != 'certified':
        diag = _build_diagnostic_witness(rows, gamma, status, result, fs)
        return CheckResult(status, 'completed', 'not_run', digest,
                           result, result.get('reason',status), diag)
    if len(rows) > _MAX_LEGACY_VERIFIED_SECTIONS:
        return CheckResult('certified', 'resource_limited', 'not_run', digest, None,
                           f'legacy proof checker supports at most {_MAX_LEGACY_VERIFIED_SECTIONS} sections')
    return _verify_result(result, rows, gamma, digest, max_proof_bytes, verify_cascade)


def _verify_result(result, expected, gamma, digest, max_proof_bytes, verifier):
    """Check the serialized representation, rather than a parallel in-memory copy."""
    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult('certified', 'resource_limited', 'not_run', digest,
                               None, 'proof exceeds byte budget')
        parsed = parse_certificate_json(proof_bytes, max_bytes=max_proof_bytes)
        valid = verifier(parsed, expected, gamma)
    except MemoryError:
        return CheckResult('certified', 'resource_limited', 'not_run', digest,
                           None, 'proof serialization/verification allocation failed')
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        return CheckResult('certified', 'completed', 'invalid', digest,
                           None, 'proof serialization or verification failed')
    return CheckResult('certified', 'completed', 'valid' if valid else 'invalid',
                       digest, parsed, 'certified' if valid else 'proof verification failed')


def check_biquad(section: Biquad, max_gain=1.0, *,
                  max_proof_bytes=4_194_304, sample_rate_hz: float | None = None) -> CheckResult:
    """Decision-only biquad producer plus independent serialized-proof check."""
    from dexted_dsp.filters.biquad import certify
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    if not isinstance(section, Biquad):
        raise TypeError('check_biquad expects a Biquad')
    fs = _validate_optional_fs(sample_rate_hz)
    gamma = positive_gamma(max_gain)
    raw = json.dumps({'sections_hex': [section.hex_coefficients()],
                      'gamma_hex': gamma.hex()}, sort_keys=True,
                     separators=(',', ':')).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify(section, gamma).as_dict()
    if result['status'] != 'certified':
        diag = _build_diagnostic_witness((section,), gamma, result['status'], result, fs)
        return CheckResult(result['status'], 'completed', 'not_run', digest,
                           result, result.get('reason', result['status']), diag)
    return _verify_result(result, section, gamma, digest, max_proof_bytes, verify_biquad)


def check_hybrid_sos(sections, max_gain=1.0, *, precision=None,
                      max_depth=12, max_nodes=255, max_sturm_steps=100_000,
                      max_integer_bits=262_144, max_proof_bytes=4_194_304,
                      sample_rate_hz: float | None = None) -> CheckResult:
    """Prepared/factorized/Sturm producer and an independent v2 PASS checker.

    This opt-in interface preserves the legacy v1 facade. Checker work is
    independently capped at its default 100,000 Sturm steps and 100,000 tree
    nodes; a producer result that cannot be checked is never verified.
    """
    from dexted_dsp.certification.prepared import PreparedCascade
    from dexted_dsp.certification.hybrid import certify_hybrid_cascade
    from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    fs = _validate_optional_fs(sample_rate_hz)
    if isinstance(sections, PreparedCascade):
        rows = sections.sections
        precision = sections.precision if precision is None else precision
        source = sections
    else:
        rows = validate_sections(sections)
        precision = 'float64' if precision is None else precision
        source = rows
    gamma = positive_gamma(max_gain)
    raw = json.dumps({'sections_hex': [s.hex_coefficients() for s in rows],
                      'gamma_hex': gamma.hex(), 'precision': precision},
                     sort_keys=True, separators=(',', ':')).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify_hybrid_cascade(source, gamma, precision=precision,
                                   max_depth=max_depth, max_nodes=max_nodes,
                                   max_sturm_steps=max_sturm_steps,
                                   max_integer_bits=max_integer_bits)
    if result['status'] != 'certified':
        diag = _build_diagnostic_witness(rows, gamma, result['status'], result, fs)
        return CheckResult(result['status'], 'completed', 'not_run', digest,
                           result, result.get('reason', result['status']), diag)
    def checker(proof, expected, threshold):
        return verify_hybrid_cascade(proof, expected, threshold, precision=precision,
                                      max_integer_bits=max_integer_bits)
    return _verify_result(result, rows, gamma, digest, max_proof_bytes, checker)


def check_partitioned_sos(
    sections,
    max_gain=1.0,
    *,
    precision=None,
    max_depth=48,
    max_nodes=20_000,
    paired_ratios=False,
    max_proof_bytes=4_194_304,
    sample_rate_hz: float | None = None,
) -> CheckResult:
    """Exact dyadic quadratic-Bernstein product gate plus independent checker for 1..64 sections."""
    from dexted_dsp.certification.partitioned import certify_partitioned_cascade
    from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    fs = _validate_optional_fs(sample_rate_hz)
    rows = validate_sections(sections)
    precision = 'float64' if precision is None else precision
    gamma = positive_gamma(max_gain)
    raw = json.dumps(
        {'sections_hex': [s.hex_coefficients() for s in rows], 'gamma_hex': gamma.hex(), 'precision': precision},
        sort_keys=True,
        separators=(',', ':'),
    ).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify_partitioned_cascade(
        rows, gamma, precision=precision, max_depth=max_depth, max_nodes=max_nodes, paired_ratios=paired_ratios
    )
    if result['status'] != 'certified':
        diag = _build_diagnostic_witness(rows, gamma, result['status'], result, fs)
        return CheckResult(result['status'], 'completed', 'not_run', digest, result, result.get('reason', result['status']), diag)

    def checker(proof, expected, threshold):
        return verify_partitioned_cascade(proof, expected, threshold, precision=precision)

    return _verify_result(result, rows, gamma, digest, max_proof_bytes, checker)


def check_filter(
    source,
    max_gain: float = 1.0,
    *,
    precision: str = 'float64',
    sample_rate_hz: float | None = None,
    channel: int | None = None,
    engine: str = 'auto',
    normalize_a0: bool = False,
    max_depth: int = 48,
    max_nodes: int = 20_000,
) -> CheckResult:
    """High-level verifier accepting SOS arrays, Biquads, or filter files (.json/.txt/.yml).

    With `engine='auto'` (default), 1..32 sections use the fast `cascade/v1` gate
    and 33..64 sections automatically use `cascade-partitioned/v1`.
    """
    if engine not in ('auto', 'legacy', 'hybrid', 'partitioned'):
        raise ValueError("engine must be 'auto', 'legacy', 'hybrid', or 'partitioned'")
    if isinstance(source, (str, Path)):
        from dexted_dsp.io.formats import load_filter_file
        parsed = load_filter_file(
            Path(source), precision=precision, sample_rate_hz=sample_rate_hz, channel=channel
        )
        rows = parsed.sections
        effective_precision = parsed.precision
        effective_fs = parsed.sample_rate_hz if sample_rate_hz is None else _validate_optional_fs(sample_rate_hz)
    else:
        rows = coerce_sos(source, precision=precision, normalize_a0=normalize_a0)
        effective_precision = precision
        effective_fs = _validate_optional_fs(sample_rate_hz)

    chosen = engine
    if chosen == 'auto':
        chosen = 'legacy' if len(rows) <= _MAX_LEGACY_VERIFIED_SECTIONS else 'partitioned'

    if chosen == 'legacy':
        if len(rows) == 1 and isinstance(source, Biquad):
            return check_biquad(rows[0], max_gain, sample_rate_hz=effective_fs)
        return check_sos(rows, max_gain, max_depth=max_depth, max_nodes=max_nodes, sample_rate_hz=effective_fs)
    if chosen == 'partitioned':
        return check_partitioned_sos(
            rows, max_gain, precision=effective_precision, max_depth=max_depth,
            max_nodes=max_nodes, sample_rate_hz=effective_fs
        )
    return check_hybrid_sos(
        rows, max_gain, precision=effective_precision, max_depth=min(max_depth, 128),
        max_nodes=max_nodes, sample_rate_hz=effective_fs
    )
