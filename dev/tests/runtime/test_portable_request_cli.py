"""Run both ends of the CLI handoff against imported coefficients and pinned policy."""
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
import io
import json
from pathlib import Path
import tempfile
import unittest

from dexted_dsp.io.cli import main
from dexted_dsp.io.request import parse_filter_request


class PortableRequestCliTests(unittest.TestCase):
    def invoke(self, *args):
        with redirect_stdout(io.StringIO()) as stdout, redirect_stderr(io.StringIO()) as stderr:
            status = main([str(arg) for arg in args])
            return status, json.loads(stdout.getvalue() or stderr.getvalue())

    def test_raw_sos_check_verify_and_freeze_exact_model(self):
        with tempfile.TemporaryDirectory() as temp:
            source, proof, request = (Path(temp) / name for name in ('sos.json', 'proof.json', 'request.json'))
            source.write_text('[[0.3,-0.0,0,2,-0.5,0]]', encoding='utf-8')
            options = ('--precision', 'float32', '--sample-rate', '48000', '--max-gain', '0.75')
            self.assertEqual(self.invoke('check', source, *options, '--output', proof)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof, *options)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof)[0], 1)
            self.assertEqual(self.invoke('prepare', source, *options, '--output', request)[0], 0)
            parsed = parse_filter_request(request.read_bytes())
            self.assertEqual((parsed.precision, parsed.sample_rate_hz, parsed.max_gain), ('float32', 48000, 0.75))
            self.assertEqual(parsed.sections[0].hex_coefficients()[1], '-0x0.0p+0')
            self.assertEqual(self.invoke('verify', request, proof)[0], 0)
            self.assertEqual(self.invoke('verify', request, proof, '--precision', 'float64')[0], 2)
            source.write_text('[[0.4,-0.0,0,2,-0.5,0]]', encoding='utf-8')
            self.assertEqual(self.invoke('verify', source, proof, *options)[0], 1)
            self.assertEqual(self.invoke('verify', request, proof, '--max-gain', '0.8')[0], 1)

    def test_cmsis_distinguishes_proof_budget_from_rejection(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'sos.json'
            header = Path(temp) / 'previous.h'
            header.write_text('previous verified output')
            source.write_text(json.dumps([[0.5, 0, 0, 1, 0, 0]] * 33))
            # Explicit legacy v1 engine caps verified approvals at 32 sections (exit 3),
            # whereas default --engine auto seamlessly verifies 33..64 sections (exit 0).
            self.assertEqual(self.invoke('check', source, '--engine', 'legacy')[0], 3)
            self.assertEqual(self.invoke('check', source)[0], 0)
            status, report = self.invoke('export-cmsis', source, '--fmt', 'f32',
                                         '--engine', 'legacy', '--no-optimize-stages', '--output', header)
            self.assertEqual((status, report['verification_status']), (3, 'resource_limited'))
            source.write_text(json.dumps([[1, 0, 0, 1, 0, 0]]))
            status, report = self.invoke('export-cmsis', source, '--fmt', 'f32', '--output', header)
            self.assertEqual((status, report['verification_status']), (1, 'condition_failed'))
            self.assertEqual(header.read_text(), 'previous verified output')

    def test_autoeq_roundtrip_and_failed_prepare_preserve_output(self):
        with tempfile.TemporaryDirectory() as temp:
            source, prepared, proof = (Path(temp) / name for name in ('preset.txt', 'request.json', 'proof.json'))
            source.write_text('Preamp: -6 dB\nFilter 1: ON PK Fc 1000 Hz Gain 2 dB Q 1\n', encoding='utf-8')
            self.assertEqual(self.invoke('prepare', source, '--sample-rate', 44100, '--output', prepared)[0], 0)
            self.assertEqual(self.invoke('check', prepared, '--engine', 'hybrid', '--output', proof)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof, '--sample-rate', 44100)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof)[0], 1)
            frozen = prepared.read_bytes()
            source.write_text('Include: another.txt\n', encoding='utf-8')
            self.assertEqual(self.invoke('prepare', source, '--output', prepared)[0], 2)
            self.assertEqual(prepared.read_bytes(), frozen)

    @unittest.skipUnless(find_spec('yaml'), 'CamillaDSP YAML extra is not installed')
    def test_camilla_channel_reconstruction(self):
        source_text = """
devices:
  samplerate: 48000
  chunksize: 128
  capture: {type: Stdin, channels: 2}
  playback: {type: Stdout, channels: 2}
filters:
  left: {type: Gain, parameters: {gain: -6}}
  right: {type: Gain, parameters: {gain: -12}}
pipeline:
  - {type: Filter, channels: [0], names: [left]}
  - {type: Filter, channels: [1], names: [right]}
"""
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'camilla.yml'
            proof = Path(temp) / 'proof.json'
            source.write_text(source_text, encoding='utf-8')
            self.assertEqual(self.invoke('check', source, '--channel', 0, '--output', proof)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof, '--channel', 0)[0], 0)
            self.assertEqual(self.invoke('verify', source, proof, '--channel', 1)[0], 1)
            self.assertEqual(self.invoke('verify', source, proof)[0], 2)

    def test_biquad_request_and_historical_explicit_json_certificate(self):
        with tempfile.TemporaryDirectory() as temp:
            source, proof = Path(temp) / 'biquad.json', Path(temp) / 'proof.json'
            source.write_text('{"type":"biquad","coefficients":[0.5,0,0,0,0]}', encoding='utf-8')
            self.assertEqual(self.invoke('prepare', source)[1]['type'], 'biquad')
            for options, schema in (((), 'dexted-dsp/biquad/v1'), (('--format', 'json'), 'dexted-dsp/cascade/v1')):
                status, report = self.invoke('check', source, *options, '--output', proof)
                self.assertEqual((status, report['schema']), (0, schema))
                self.assertEqual(self.invoke('verify', source, proof, *options)[0], 0)

    def test_all_outcomes_and_strict_input_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'sos.json'
            for value, expected in ((0.75, 0), (1.0, 1)):
                source.write_text(json.dumps([[value, 0, 0, 1, 0, 0]]), encoding='utf-8')
                self.assertEqual(self.invoke('check', source)[0], expected)
            source.write_text('[[0.75,0,0,1,-1,0]]', encoding='utf-8')
            self.assertEqual(self.invoke('check', source)[0], 1)
            source.write_text(json.dumps([[0.5, 0, 0, 1, 0, 0]] * 65), encoding='utf-8')
            self.assertEqual(self.invoke('prepare', source)[0], 2)
            source.write_text('[[NaN,0,0,1,0,0]]', encoding='utf-8')
            self.assertEqual(self.invoke('prepare', source)[0], 2)
            fixture = Path(__file__).resolve().parents[2] / 'examples' / 'budget_limited.json'
            self.assertEqual(self.invoke('check', fixture, '--max-depth', 0)[0], 3)

    def test_valid_deep_cascade_returns_unknown_at_hybrid_degree_limit(self):
        row = [0.5, 0.25, 0.25, 1, 0, 0]
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / 'deep.json'
            source.write_text(json.dumps([row] * 64), encoding='utf-8')
            status, report = self.invoke('check', source, '--engine', 'hybrid')
            self.assertEqual(status, 3)
            self.assertEqual(report['status'], 'unknown')
            self.assertIn('degree budget', report['reason'])

            sections = [row] * 64
            sections[0] = [0.25, 0.125, 0.125, 1, 0, 0]
            source.write_text(json.dumps(sections), encoding='utf-8')
            status, report = self.invoke('check', source, '--engine', 'legacy')
            self.assertEqual(status, 3)
            self.assertIn('legacy proof checker', report['reason'])
            self.assertEqual(self.invoke('check', source)[0], 0)

    def test_public_dsp_quantization_failure_examples(self):
        example_dir = Path(__file__).resolve().parents[3] / 'examples' / 'dsp-quantization-failures'
        rc_off, rep_off = self.invoke(
            'check', example_dir / 'offgrid_resonance_sos.json', '--precision', 'float32', '--max-gain', '1.0'
        )
        self.assertEqual((rc_off, rep_off['status']), (1, 'condition_failed'))

        rc_q15, rep_q15 = self.invoke(
            'export-cmsis', example_dir / 'subbass_96k_rew.txt',
            '--sample-rate', '96000', '--fmt', 'q15', '--symbol', 'room_eq', '--max-gain', '1.0',
        )
        self.assertEqual((rc_q15, rep_q15['verification_status']), (1, 'denominator_not_schur'))

        rc_df2t, rep_df2t = self.invoke(
            'export-cmsis', example_dir / 'subbass_96k_rew.txt',
            '--sample-rate', '96000', '--fmt', 'df2t_f32', '--symbol', 'room_eq', '--max-gain', '1.0',
        )
        self.assertEqual((rc_df2t, rep_df2t['verified']), (0, True))
        self.assertIn('#define ROOM_EQ_STATE_LEN (6U)', rep_df2t['header_text'])

        rc_opt, rep_opt = self.invoke('optimize-stages', example_dir / 'interstage_clip_sos.json')
        self.assertEqual(rc_opt, 0)
        self.assertGreater(rep_opt['improvement_db'], 18.0)
