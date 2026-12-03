"""Exercise a verified public EQ through offline CamillaDSP and CMSIS-DSP deployments."""
from __future__ import annotations

import argparse
import json
from math import acos, pi
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
from scipy.signal import freqz_sos, sosfilt
import yaml

from deployment_replacement import AUTOEQ_REV, ROOT, git_at, preset_bytes, sha256
from dexted_dsp import check_sos, export_cmsis_c_header, parse_autoeq_txt, parse_camilladsp_yaml

sys.path.insert(0, str(ROOT / 'dev' / 'tools' / 'validation'))
from production_integrations import as_sos, reference_fixed

FS = 48000
CMSIS_REV = 'e366b0761557f07c759c9e238a44b3b10bb1914b'
FIRMWARE_SOURCE = r'''
#include <stdio.h>
#include "eq.h"

int main(void)
{
    STORAGE samples[64], result[64], state[4 * REPLAY_NUM_STAGES];
    INSTANCE filter;
    INIT(&filter, REPLAY_NUM_STAGES, replay_coeffs, state SHIFT_ARG);
    for (;;) {
        size_t count = fread(samples, sizeof(STORAGE), 64, stdin);
        if (count == 0)
            break;
        FILTER(&filter, samples, result, (uint32_t)count);
        if (fwrite(result, sizeof(STORAGE), count, stdout) != count)
            return 1;
    }
    return ferror(stdin) ? 2 : 0;
}
'''


def execute(*command, **options):
    result = subprocess.run(command, timeout=45, capture_output=True, **options)
    return result


def cli(*args):
    return execute(sys.executable, '-m', 'dexted_dsp', *map(str, args), text=True)


def stereo_samples(sample_rate=FS):
    t = np.arange(12000) / sample_rate
    left = .05*np.sin(2*np.pi*37*t) + .05*np.sin(2*np.pi*3600*t)
    right = .04*np.sin(2*np.pi*105*t) + .03*np.sin(2*np.pi*8800*t)
    left[0] += .025
    right[0] -= .015
    return np.column_stack([left, right]).astype('<f8')


def camilla_replay(args, work):
    path, preset = preset_bytes(args.autoeq, 'over-ear', 'Sennheiser HD 650')
    sections = parse_autoeq_txt(preset.decode(), sample_rate_hz=FS).sections
    input_path, output_path = work/'input.raw', work/'output.raw'
    original, corrected = work/'candidate.yml', work/'corrected.yml'
    candidate = {'devices': {
        'samplerate': FS, 'chunksize': 128,
        'capture': dict(type='RawFile', channels=2, filename=str(input_path), format='FLOAT64LE'),
        'playback': dict(type='File', channels=2, filename=str(output_path), format='FLOAT64LE'),
    }, 'filters': {'added_gain': {'type': 'Gain', 'parameters': {'gain': 1.5}}}}
    for i, section in enumerate(sections):
        candidate['filters'][f'eq{i}'] = {'type': 'Biquad', 'parameters': {
            'type': 'Free', **dict(zip(('b0','b1','b2','a1','a2'), section.coefficients, strict=True))
        }}
    candidate['pipeline'] = [{'type': 'Filter', 'names': list(candidate['filters'])}]
    original.write_text(yaml.safe_dump(candidate, sort_keys=False), encoding='utf-8')
    samples = stereo_samples()
    input_path.write_bytes(samples.tobytes())
    target_db = -0.5
    cap = 10 ** (target_db / 20)
    original_syntax = execute(str(args.camilla), '--check', str(original), text=True)
    original_gate = cli('check', original, '--max-gain', cap)
    correction = cli('headroom', original, '--target-db', target_db, '--apply-output', corrected)
    assert original_syntax.returncode == 0 and original_gate.returncode == 1, original_gate.stderr
    assert correction.returncode == 0 and json.loads(correction.stdout)['verified'], correction.stderr
    proof = work / 'corrected-proof.json'
    checked = cli('check', corrected, '--max-gain', cap, '--output', proof)
    assert checked.returncode == 0, checked.stderr
    verified = cli('verify', corrected, proof, '--max-gain', cap)
    assert verified.returncode == 0 and json.loads(verified.stdout) == {'verified': True}, verified.stderr
    wrong_policy = cli('verify', corrected, proof, '--max-gain', 1.0)
    assert wrong_policy.returncode == 1, wrong_policy.stderr

    measurements = []
    for config in (original, corrected):
        output_path.unlink(missing_ok=True)
        syntax = execute(str(args.camilla), '--check', str(config), text=True)
        assert syntax.returncode == 0, syntax.stderr
        start = perf_counter_ns()
        actual_run = execute(str(args.camilla), str(config), text=True)
        wall_ns = perf_counter_ns() - start
        assert actual_run.returncode == 0, actual_run.stderr
        response = np.fromfile(output_path, dtype='<f8').reshape(-1, 2)
        parsed = parse_camilladsp_yaml(config.read_text(encoding='utf-8'))
        assert response.shape[0] >= samples.shape[0]
        padding = response[samples.shape[0]:]
        # Camilla processes full chunks. Include final zero padding in the oracle.
        complete_input = np.pad(samples, ((0, len(padding)), (0, 0)))
        expected = sosfilt(as_sos(parsed.sections), complete_input, axis=0)
        max_error = float(np.max(np.abs(response-expected)))
        assert max_error < 1e-9, max_error
        measurements.append({'kind': config.stem, 'camilla_syntax_exit': syntax.returncode,
                             'camilla_runtime_exit': actual_run.returncode,
                             'model_verified': check_sos(parsed.sections, max_gain=cap).verified,
                             'max_abs_error_vs_scipy': max_error,
                             'peak_observed': float(np.abs(response).max()),
                             'capture_frames': len(samples), 'playback_frames': len(response),
                             'output_sha256': sha256(output_path.read_bytes()).hexdigest(),
                             'process_wall_ns': wall_ns, 'camilla_stderr': actual_run.stderr})
    assert not measurements[0]['model_verified'] and measurements[1]['model_verified']
    return {'workflow': 'camilladsp-eq-rollout', 'input': path, 'target_db': target_db,
            'input_sha256': sha256(preset).hexdigest(), 'correction_db': json.loads(correction.stdout)['applied_preamp_db'],
            'candidate_gate_exit': original_gate.returncode, 'corrected_gate_exit': checked.returncode,
            'independent_verify_exit': verified.returncode, 'changed_policy_verify_exit': wrong_policy.returncode,
            'proof_sha256': sha256(proof.read_bytes()).hexdigest(),
            'measurements': measurements}


def cmsis_replay(args, work):
    path, preset = preset_bytes(args.autoeq, 'over-ear', 'Audio-Technica ATH-M50x')
    sections = parse_autoeq_txt(preset.decode(), sample_rate_hz=FS).sections
    upstream = args.cmsis/'Source'/'FilteringFunctions'
    records = []
    source_preset, corrected_preset = work/'original.txt', work/'with-margin.txt'
    source_preset.write_bytes(preset)
    preamp = cli('headroom', source_preset, '--sample-rate', FS, '--target-db', -1.0,
                 '--apply-output', corrected_preset)
    assert preamp.returncode == 0, preamp.stderr
    corrected = parse_autoeq_txt(corrected_preset.read_text(encoding='utf-8'), sample_rate_hz=FS)
    variants = (
        ('stock-q15', 'q15', '<i2', 'q15_t', sections),
        ('stock-f32', 'f32', '<f4', 'float32_t', sections),
        ('headroom-q15', 'q15', '<i2', 'q15_t', corrected.sections),
    )
    if args.public_q31:
        variants += (('stock-q31', 'q31', '<i4', 'q31_t', sections),)
    positive_path, positive_preset = preset_bytes(args.autoeq, 'over-ear', 'AKG K371')
    positive_rate = 44100
    positive = parse_autoeq_txt(positive_preset.decode(), sample_rate_hz=positive_rate).sections
    variants = tuple((*row, path, FS) for row in variants) + (
        ('positive-control-q15', 'q15', '<i2', 'q15_t', positive, positive_path, positive_rate),
    )
    for variant, fmt, dtype, c_type, candidate, source_path, fs in variants:
        bits = {'q15': 15, 'q31': 31, 'f32': 0}[fmt]
        export = export_cmsis_c_header(candidate, fmt=fmt, symbol='replay', max_gain=1.0,
                                       optimize_stages=False, apply_safe_preamp=True)
        checked = check_sos(export.quantized_sections, max_gain=1.0)
        assert checked.verified == export.verified
        samples = stereo_samples(fs)[:4096, 0]
        details = {'variant': variant, 'format': fmt, 'approval': export.verified, 'stable': export.stable,
                   'preset': source_path, 'sample_rate_hz': fs,
                   'coefficients_sha256': export.coefficients_sha256, 'export_attenuation_db': export.applied_preamp_db,
                   'post_shift': export.post_shift, 'math_status': checked.math_status}
        if not export.verified:
            assert not export.header_text
            witness = (checked.proof or {}).get('witness_t')
            if checked.math_status == 'condition_failed' and witness is not None:
                index, depth = witness
                omega = acos(2 * index / (1 << depth) - 1)
                _, response = freqz_sos(as_sos(export.quantized_sections), worN=[omega])
                details.update(witness_t=witness, witness_hz=omega * fs / (2 * pi),
                               scipy_gain_estimate_at_witness=float(abs(response[0])))
            records.append({**details, 'runtime': 'blocked'})
            continue
        (work/'eq.h').write_text(export.header_text, encoding='utf-8')
        (work/'driver.c').write_text(FIRMWARE_SOURCE, encoding='utf-8')
        binary = work/'external-filter'
        build = execute(args.cc, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-D__GNUC_PYTHON__',
                        '-I', str(args.cmsis/'Include'), '-I', str(args.cmsis/'PrivateInclude'),
                        f'-DSTORAGE={c_type}', f'-DINSTANCE=arm_biquad_casd_df1_inst_{fmt}',
                        f'-DINIT=arm_biquad_cascade_df1_init_{fmt}', f'-DFILTER=arm_biquad_cascade_df1_{fmt}',
                        '-DSHIFT_ARG=' + (',REPLAY_POST_SHIFT' if bits else ''),
                        str(work/'driver.c'), str(upstream/f'arm_biquad_cascade_df1_init_{fmt}.c'),
                        str(upstream/f'arm_biquad_cascade_df1_{fmt}.c'), '-o', str(binary), text=True)
        assert build.returncode == 0, build.stderr
        if bits:
            source = np.rint(samples * (1 << bits)).astype(dtype)
            expected = np.asarray(reference_fixed(export.raw_coefficients, source.tolist(), bits, export.post_shift))
            tol = 0
        else:
            source = samples.astype(dtype)
            expected = sosfilt(as_sos(export.quantized_sections), source)
            tol = 2e-4
        trial = execute(str(binary), input=source.tobytes())
        output = np.frombuffer(trial.stdout, dtype=dtype)
        assert trial.returncode == 0 and output.size == source.size
        error = float(np.max(np.abs(expected-output)))
        assert error <= tol, (fmt, error)
        records.append({**details, 'runtime': 'compared', 'build_exit': build.returncode,
                        'runtime_exit': trial.returncode, 'samples': output.size, 'max_abs_error': error,
                        'reference': 'exact integer MAC' if bits else 'SciPy F64 SOS',
                        'response_sha256': sha256(trial.stdout).hexdigest()})
    required = {'stock-f32', 'positive-control-q15'}
    if args.public_q31:
        required.add('stock-q31')
    assert required <= {record['variant'] for record in records if record['runtime'] == 'compared'}
    return {'workflow': 'cmsis-public-eq', 'input': path,
            'input_sha256': sha256(preset).hexdigest(), 'headroom_target_db': -1.0,
            'revised_autoeq_preamp_db': corrected.preamp_db,
            'positive_control_sha256': sha256(positive_preset).hexdigest(), 'measurements': records}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq', required=True, type=Path)
    parser.add_argument('--camilla', required=True, type=lambda s: Path(s).resolve())
    parser.add_argument('--cmsis', required=True, type=lambda s: Path(s).resolve())
    parser.add_argument('--cc', default='cc')
    parser.add_argument('--public-q31', action='store_true', help='also compile and execute the public ATH-M50x Q31 variant')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output must be a new path')
    assert git_at(args.cmsis, 'rev-parse', 'HEAD').decode().strip() == CMSIS_REV
    manifest = {'autoeq_revision': AUTOEQ_REV, 'cmsis_revision': CMSIS_REV,
                'camilla_version': execute(str(args.camilla), '--version', text=True).stdout.strip(),
                'camilla_sha256': sha256(args.camilla.read_bytes()).hexdigest(),
                'cc': execute(args.cc, '--version', text=True).stdout.splitlines()[0]}
    print(json.dumps(manifest), flush=True)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        results = []
        for replay in (camilla_replay, cmsis_replay):
            observation = replay(args, work)
            print(json.dumps(observation, allow_nan=False), flush=True)
            results.append(observation)
    with args.output.open('x', encoding='utf-8') as out:
        json.dump({'environment': manifest, 'results': results}, out, indent=2, allow_nan=False)
        out.write('\n')


if __name__ == '__main__':
    main()
