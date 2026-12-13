"""Independent impulse and MAC checks of the simple-pole DF1 proof."""
from fractions import Fraction
import json
from pathlib import Path
from random import Random
import unittest

from dexted_dsp import (
    CmsisDeploymentPolicy, check_partitioned_sos, export_cmsis_c_header, load_filter_file,
    verify_cmsis_deployment, verify_partitioned_cascade,
)
from dexted_dsp.certification.modal_bounds import SCHEMA, _UNIT, _residues, modal_bounds
from dexted_dsp.certification.verify_cmsis_bounds import check_cmsis_bounds
from dexted_dsp.io.cmsis_manifest import assemble_cmsis_bundle

ROOT = Path(__file__).resolve().parents[3]
POLICY = CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar', max_input=.5)
D = 1 << 30


class ModalBounds(unittest.TestCase):
    def test_distinct_real_and_complex_poles_against_rational_paths(self):
        # Include poles with opposite signs and a lightly damped conjugate pair.
        rows = [(D//4, -D//8, 0, D//4, D//4), (D//2, 0, D//8, -D//2, -D*15//16),
                (D//8, D//16, 0, D*3//4, -D//8)]
        bounds = _residues(rows, D, 256)
        for end in range(1, len(rows)+1):
            noise = 0
            for start in range(-1, end):
                samples = [Fraction(1)] + [Fraction(0)]*399
                for stage in range(max(start, 0), end):
                    a, b, c, f, g = rows[stage]
                    if stage == start:
                        a, b, c = D, 0, 0
                    x1 = x2 = y1 = y2 = Fraction(0)
                    for i, x in enumerate(samples):
                        y = (a*x+b*x1+c*x2+f*y1+g*y2)/D
                        samples[i] = y
                        x2, x1, y2, y1 = x1, x, y1, y
                if start < 0:
                    self.assertLessEqual(sum(map(abs, samples[256:]))*_UNIT, bounds[end-1][0])
                else:
                    noise += sum(map(abs, samples))
            self.assertLessEqual(noise*_UNIT, bounds[end-1][1])

    def test_all_partial_sums_and_floor_outputs(self):
        rng = Random(911)
        for _ in range(12):
            taps = [tuple(rng.randrange(-D//2, D//2) for _ in range(5)) for _ in range(4)]
            bounds = modal_bounds(taps, 1, POLICY, 256)
            stream = [rng.choice(POLICY.input_limits) for _ in range(384)] + [0]*320
            for row, limit in zip(taps, bounds, strict=True):
                x1 = x2 = y1 = y2 = 0
                for n, x in enumerate(stream):
                    acc = 0
                    for i, (a, value) in enumerate(zip(row, (x, x1, x2, y1, y2))):
                        acc += a*value
                        self.assertLessEqual(abs(acc), limit[i])
                    stream[n] = y = acc//D
                    self.assertLessEqual(abs(y), limit[5])
                    x2, x1, y2, y1 = x1, x, y1, y

    def test_fail_closed_dimensions_stability_repeated_poles_and_tamper(self):
        row = (D//4, 0, 0, D//2, -D//4)
        proof = dict(schema=SCHEMA, prefix_samples=256)
        for bad in (True, 0, 255, 256.0, 4097, 10**9):
            with self.assertRaises(ValueError):
                check_cmsis_bounds(dict(proof, prefix_samples=bad), [row], 1, POLICY)
        for rows in ([row, row], [row]*65, [(0, 0, 0, D, 0)], [(0, 0, 0, D, -D//4)]):
            with self.assertRaises(ValueError):
                check_cmsis_bounds(proof, rows, 1, POLICY)
        with self.assertRaises(ValueError):
            check_cmsis_bounds(dict(proof, peak=0), [row], 1, POLICY)
        repeated = export_cmsis_c_header([(.125, 0, 0, -.5, .25)]*2,
                                          deployment_policy=POLICY, diagnostics=False)
        self.assertTrue(repeated.deployment_approved)
        legacy = json.loads(repeated.deployment_bundle)
        self.assertNotEqual(legacy['bounds_proof']['schema'], SCHEMA)
        forged = assemble_cmsis_bundle(POLICY, legacy['coefficients'], legacy['post_shift'],
                                       legacy['transfer_proof'], proof)
        self.assertFalse(verify_cmsis_deployment(forged, POLICY).deployment_approved)

    def test_ratio_strictness_and_denominator_stability(self):
        flat = [(0.5, -.375, .125, -.75, .25)]*2
        self.assertTrue(check_partitioned_sos(flat, .251, paired_ratios=True).verified)
        self.assertFalse(check_partitioned_sos(flat, .25, paired_ratios=True).verified)
        self.assertFalse(check_partitioned_sos([(0., 0., 0., -1., 0.)], paired_ratios=True).verified)
        with self.assertRaises(ValueError):
            check_partitioned_sos(flat, paired_ratios=1)

    def test_real_room_filter_and_independently_resealed_shortcut(self):
        rows = load_filter_file(ROOT/'examples/high-order-room-eq/room_crossover_48_rew.txt').sections
        result = export_cmsis_c_header(rows, deployment_policy=POLICY, diagnostics=False)
        self.assertTrue(result.deployment_approved)
        self.assertEqual(result.stage_order, tuple(range(48)))
        self.assertEqual(result.coefficients_sha256, '6eb1d21497f1affc21075b11a94c2d215ad434e563df8a6a29f4692405d335b1')
        doc = json.loads(result.deployment_bundle)
        self.assertEqual(doc['bounds_proof']['schema'], SCHEMA)
        transfer = doc['transfer_proof']
        self.assertTrue(verify_partitioned_cascade(transfer, result.quantized_sections))
        bad = dict(transfer, cover=[[0, 0]], nodes=1, max_depth=0)
        self.assertFalse(verify_partitioned_cascade(bad, result.quantized_sections))
        short = dict(doc['bounds_proof'], prefix_samples=256)
        resealed = assemble_cmsis_bundle(POLICY, doc['coefficients'], doc['post_shift'], transfer, short)
        self.assertFalse(verify_cmsis_deployment(resealed, POLICY).deployment_approved)
