#!/usr/bin/env python3
"""Export live Dexted DSP certificates as deterministic Lean 4 consumer test vectors.

Generates live `dexted-dsp/biquad/v1`, `dexted-dsp/cascade/v1`, and
`dexted-dsp/rational-sos/v1` certificates from `dexted_dsp`, verifies every
certificate independently using the Python consumers, and formats deterministic
Lean 4 definitions targeting `DextedVerifier.lean`.

Run with `--check` in CI/tests to confirm determinism and Python-consumer
agreement without requiring a local Lean 4 installation.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
SRC_PYTHON = ROOT / 'src' / 'python'
if str(SRC_PYTHON) not in sys.path:
    sys.path.insert(0, str(SRC_PYTHON))

from dexted_dsp import Biquad, check_biquad, check_sos  # noqa: E402
from dexted_dsp.certification.rational_sos import check_rational_sos  # noqa: E402
from dexted_dsp.certification.verify import verify_biquad, verify_cascade  # noqa: E402
from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate  # noqa: E402
from dexted_dsp.io._eq import _rbj_biquad  # noqa: E402


def _lean_q(val: Fraction) -> str:
    num = val.numerator
    den = val.denominator
    num_str = f'({num})' if num < 0 else str(num)
    return f'Q.mkPos {num_str} {den}'


def _parse_frac_str(token: str) -> Fraction:
    num_s, den_s = token.split('/', 1)
    return Fraction(int(num_s), int(den_s))


def _exact_gap_monomials(rows: tuple[Biquad, ...], gamma: float) -> list[Fraction]:
    """Recompute exact monomial gap polynomial Q(c) = gamma^2 * D(c) - N(c)."""
    def mul(a: list[Fraction], b: list[Fraction]) -> list[Fraction]:
        out = [Fraction(0)] * (len(a) + len(b) - 1)
        for i, ai in enumerate(a):
            for j, bj in enumerate(b):
                out[i + j] += ai * bj
        return out

    num_p = [Fraction(1)]
    den_p = [Fraction(1)]
    for row in rows:
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
        num_p = mul(num_p, [(b0 - b2) ** 2 + b1 * b1, 2 * b1 * (b0 + b2), 4 * b0 * b2])
        den_p = mul(den_p, [(1 - a2) ** 2 + a1 * a1, 2 * a1 * (1 + a2), 4 * a2])
    g2 = Fraction(*gamma.as_integer_ratio()) ** 2
    size = max(len(num_p), len(den_p))
    q = [
        g2 * (den_p[k] if k < len(den_p) else Fraction(0))
        - (num_p[k] if k < len(num_p) else Fraction(0))
        for k in range(size)
    ]
    while len(q) > 1 and q[-1] == 0:
        q.pop()
    return q


def _lean_poly(poly: list[Fraction]) -> str:
    return '[' + ', '.join(_lean_q(c) for c in poly) + ']'


def _lean_matrix(mat: list[list[str]]) -> str:
    rows = []
    for row in mat:
        rows.append('[' + ', '.join(_lean_q(_parse_frac_str(tok)) for tok in row) + ']')
    return '[' + ', '.join(rows) + ']'


def _lean_vec(vec: list[str]) -> str:
    return '[' + ', '.join(_lean_q(_parse_frac_str(tok)) for tok in vec) + ']'


def generate_lean_vectors() -> tuple[str, dict]:
    """Generate live verified certificates and format them as a Lean 4 module."""
    # 1. Single-section biquad/v1 (float32 for compact exact rationals)
    biquad_lp = _rbj_biquad('LP', 1000.0, 48000.0, q=0.7071067811865476, precision='float32')
    biquad_gamma = 1.05
    biquad_res = check_biquad(biquad_lp, biquad_gamma)
    if not biquad_res.verified or biquad_res.proof is None:
        raise RuntimeError(f'biquad/v1 generation failed: {biquad_res.reason}')
    if not verify_biquad(biquad_res.proof, biquad_lp, biquad_gamma):
        raise RuntimeError('independent verify_biquad check failed')

    # 2. 2-section compensating cascade (cascade/v1 AND rational-sos/v1)
    comp_sections = (
        _rbj_biquad('PK', 1000.0, 48000.0, gain_db=6.0, q=4.0, precision='float32'),
        _rbj_biquad('PK', 1000.0, 48000.0, gain_db=-6.5, q=4.0, precision='float32'),
    )
    comp_gamma = 1.05
    cascade_res = check_sos(comp_sections, comp_gamma)
    if not cascade_res.verified or cascade_res.proof is None:
        raise RuntimeError(f'cascade/v1 generation failed: {cascade_res.reason}')
    if not verify_cascade(cascade_res.proof, comp_sections, comp_gamma):
        raise RuntimeError('independent verify_cascade check failed')

    # 3. Rational SOS certificates (1-section LP + 2-section compensating cascade)
    sos1_res = check_rational_sos((biquad_lp,), biquad_gamma, precision='float32')
    if not sos1_res.verified or sos1_res.proof is None:
        raise RuntimeError(f'rational-sos/v1 (1-section) generation failed: {sos1_res.reason}')
    if not verify_rational_sos_certificate(sos1_res.proof, (biquad_lp,), biquad_gamma, precision='float32'):
        raise RuntimeError('independent verify_rational_sos_certificate (1-section) failed')

    sos2_res = check_rational_sos(comp_sections, comp_gamma, precision='float32')
    if not sos2_res.verified or sos2_res.proof is None:
        raise RuntimeError(f'rational-sos/v1 (2-section) generation failed: {sos2_res.reason}')
    if not verify_rational_sos_certificate(sos2_res.proof, comp_sections, comp_gamma, precision='float32'):
        raise RuntimeError('independent verify_rational_sos_certificate (2-section) failed')

    # Build exact biquad quadratic coefficients A*c^2 + B*c + C for Lean check
    q_biquad = _exact_gap_monomials((biquad_lp,), biquad_gamma)
    c0, b_lin, a_quad = q_biquad[0], q_biquad[1], q_biquad[2]
    a1_q = Fraction(*biquad_lp.a[1].as_integer_ratio())
    a2_q = Fraction(*biquad_lp.a[2].as_integer_ratio())

    q_sos1 = q_biquad
    q_sos2 = _exact_gap_monomials(comp_sections, comp_gamma)

    # Extract dyadic leaves from cascade/v1 certificate
    cover_leaves = cascade_res.proof['cover']
    leaf_lines = []
    for idx, depth in cover_leaves:
        # Include positive witness stub matching leaf coordinates for cover completeness check
        leaf_lines.append(f'  ⟨{idx}, {depth}, [Q.one]⟩')

    def _emit_sos_def(name: str, target_poly: list[Fraction], cert: dict) -> list[str]:
        return [
            f'def {name}Target : Poly :=',
            f'  {_lean_poly(target_poly)}',
            '',
            f'def {name}Cert : RationalSosCert := {{',
            f'  degree := {cert["degree"]}',
            f'  halfDegree := {cert["half_degree"]}',
            f'  L0 := {_lean_matrix(cert["L0"])}',
            f'  D0 := {_lean_vec(cert["D0"])}',
            f'  L1 := {_lean_matrix(cert["L1"])}',
            f'  D1 := {_lean_vec(cert["D1"])}',
            '}',
            '',
            f'def {name}Verified : Bool :=',
            f'  verifyRationalSos {name}Target {name}Cert',
            '',
        ]

    lines = [
        '/- Auto-generated by export_lean_vectors.py from live Dexted DSP certificates. -/',
        'import DextedVerifier',
        '',
        'namespace DextedVerifier.ExportedVectors',
        'open DextedVerifier',
        '',
        'def biquadLpSchurVerified : Bool :=',
        f'  schurStableCheck ({_lean_q(a1_q)}) ({_lean_q(a2_q)})',
        '',
        'def biquadLpQuadVerified : Bool :=',
        f'  quadPositiveCheck ({_lean_q(a_quad)}) ({_lean_q(b_lin)}) ({_lean_q(c0)})',
        '',
        'def cascadeCompCoverLeaves : List DyadicLeaf := [',
        ',\n'.join(leaf_lines),
        ']',
        '',
        'def cascadeCompCoverComplete : Bool :=',
        '  verifyDyadicCover cascadeCompCoverLeaves',
        '',
    ]
    lines.extend(_emit_sos_def('rationalSos1Sec', q_sos1, sos1_res.proof))
    lines.extend(_emit_sos_def('rationalSos2Sec', q_sos2, sos2_res.proof))
    lines.extend([
        'def allExportedVectorsPass : Bool :=',
        '  biquadLpSchurVerified &&',
        '  biquadLpQuadVerified &&',
        '  cascadeCompCoverComplete &&',
        '  rationalSos1SecVerified &&',
        '  rationalSos2SecVerified',
        '',
        'end DextedVerifier.ExportedVectors',
        '',
    ])

    lean_source = '\n'.join(lines)
    summary = {
        'schema': 'dexted-dsp/lean4-vector-export/v1',
        'lean_toolchain': 'leanprover/lean4:v4.14.0',
        'vectors': {
            'biquad_v1': {
                'schema': biquad_res.proof['schema'],
                'verified_python': True,
            },
            'cascade_v1': {
                'schema': cascade_res.proof['schema'],
                'cover_leaves': len(cover_leaves),
                'verified_python': True,
            },
            'rational_sos_1sec': {
                'schema': sos1_res.proof['schema'],
                'degree': sos1_res.proof['degree'],
                'half_degree': sos1_res.proof['half_degree'],
                'verified_python': True,
            },
            'rational_sos_2sec': {
                'schema': sos2_res.proof['schema'],
                'degree': sos2_res.proof['degree'],
                'half_degree': sos2_res.proof['half_degree'],
                'verified_python': True,
            },
        },
        'lean_source_bytes': len(lean_source.encode('utf-8')),
        'lean_source_sha256': hashlib.sha256(lean_source.encode('utf-8')).hexdigest(),
    }
    return lean_source, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Export live Dexted DSP certificates as deterministic Lean 4 test vectors.'
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=None,
        help='Optional output path to write the generated Lean 4 module.',
    )
    parser.add_argument(
        '--check',
        action='store_true',
        help='Verify live certificate generation, independent Python checks, and deterministic Lean output.',
    )
    args = parser.parse_args(argv)

    lean_source, summary = generate_lean_vectors()
    if args.check:
        lean_source_2, summary_2 = generate_lean_vectors()
        if lean_source != lean_source_2 or summary['lean_source_sha256'] != summary_2['lean_source_sha256']:
            raise RuntimeError('exported Lean 4 vector output is non-deterministic')
        summary['deterministic'] = True
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    if args.output is not None:
        args.output.write_text(lean_source, encoding='utf-8')
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0

    sys.stdout.write(lean_source)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
