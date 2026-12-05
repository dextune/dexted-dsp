"""Typed, decision-only producer/consumer interface (not a deployment gate).

Proof generation and independent verification are required for 'verified'.
The caller must separately attest deployment bytes, policy, worker time/RSS,
and runtime DSP behavior; a mathematically valid proof alone cannot deploy.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from dexted_dsp.filters.model import Biquad, coerce_sos, positive_gamma
from dexted_dsp.filters.cascade import certify_cascade, validate_sections
from dexted_dsp.certification.verify import _MAX_LEGACY_VERIFIED_SECTIONS, verify_biquad, verify_cascade
from dexted_dsp.io.envelope import parse_certificate_json
from dexted_dsp.io._wire import canonical_json_bytes


@dataclass(frozen=True, slots=True)
class CheckResult:
    math_status: str
    execution_status: str
    proof_status: str
    input_digest: str
    proof: dict | None
    reason: str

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
        verdict = 'VERIFIED PASS' if self.verified else f'BLOCKED ({self.math_status}/{self.execution_status})'
        schema = self.proof.get('schema', 'none') if isinstance(self.proof, dict) else 'none'
        return f'CheckResult[{verdict}, schema={schema}, reason={self.reason!r}]'


def check_sos(sections, max_gain=1.0, *, max_depth=48, max_nodes=20000,
              max_proof_bytes=4_194_304) -> CheckResult:
    """Return exact proof status, keeping rejection and unknown separate.

    This synchronous in-process entrypoint has node/bit/serialization bounds,
    but NOT a hard wall-clock or RSS guarantee. Untrusted jobs must execute in
    a supervised process with an independently enforced timeout.
    """
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    rows = validate_sections(sections)
    gamma = positive_gamma(max_gain)
    raw = json.dumps({'sections_hex':[s.hex_coefficients() for s in rows],
                      'gamma_hex':gamma.hex()},sort_keys=True,separators=(',',':')).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify_cascade(rows, gamma, max_depth=max_depth, max_nodes=max_nodes)
    status = result['status']
    if status != 'certified':
        return CheckResult(status, 'completed', 'not_run', digest,
                           result, result.get('reason',status))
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
                  max_proof_bytes=4_194_304) -> CheckResult:
    """Decision-only biquad producer plus independent serialized-proof check."""
    from dexted_dsp.filters.biquad import certify
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    if not isinstance(section, Biquad):
        raise TypeError('check_biquad expects a Biquad')
    gamma = positive_gamma(max_gain)
    raw = json.dumps({'sections_hex': [section.hex_coefficients()],
                      'gamma_hex': gamma.hex()}, sort_keys=True,
                     separators=(',', ':')).encode()
    digest = hashlib.sha256(raw).hexdigest()
    result = certify(section, gamma).as_dict()
    if result['status'] != 'certified':
        return CheckResult(result['status'], 'completed', 'not_run', digest,
                           result, result.get('reason', result['status']))
    return _verify_result(result, section, gamma, digest, max_proof_bytes, verify_biquad)


def check_hybrid_sos(sections, max_gain=1.0, *, precision=None,
                      max_depth=12, max_nodes=255, max_sturm_steps=100_000,
                      max_integer_bits=262_144, max_proof_bytes=4_194_304) -> CheckResult:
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
        return CheckResult(result['status'], 'completed', 'not_run', digest,
                           result, result.get('reason', result['status']))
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
    max_proof_bytes=4_194_304,
) -> CheckResult:
    """Exact dyadic quadratic-Bernstein product gate plus independent checker for 1..64 sections."""
    from dexted_dsp.certification.partitioned import certify_partitioned_cascade
    from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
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
        rows, gamma, precision=precision, max_depth=max_depth, max_nodes=max_nodes
    )
    if result['status'] != 'certified':
        return CheckResult(result['status'], 'completed', 'not_run', digest, result, result.get('reason', result['status']))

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
    else:
        rows = coerce_sos(source, precision=precision, normalize_a0=normalize_a0)
        effective_precision = precision

    chosen = engine
    if chosen == 'auto':
        chosen = 'legacy' if len(rows) <= _MAX_LEGACY_VERIFIED_SECTIONS else 'partitioned'

    if chosen == 'legacy':
        if len(rows) == 1 and isinstance(source, Biquad):
            return check_biquad(rows[0], max_gain)
        return check_sos(rows, max_gain, max_depth=max_depth, max_nodes=max_nodes)
    if chosen == 'partitioned':
        return check_partitioned_sos(
            rows, max_gain, precision=effective_precision, max_depth=max_depth, max_nodes=max_nodes
        )
    return check_hybrid_sos(
        rows, max_gain, precision=effective_precision, max_depth=min(max_depth, 128), max_nodes=max_nodes
    )
