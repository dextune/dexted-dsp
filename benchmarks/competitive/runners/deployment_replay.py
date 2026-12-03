"""Exercise a verified public EQ through offline CamillaDSP and CMSIS-DSP deployments."""
from __future__ import annotations

import argparse
from dataclasses import replace
import json
from math import acos, pi
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from time import perf_counter_ns

import numpy as np
from scipy.signal import freqz_sos, sosfilt
import yaml

from deployment_replacement import AUTOEQ_REV, ROOT, git_at, preset_bytes, sha256
from dexted_dsp import (ArtifactPolicy, Biquad, approve_artifact, check_sos,
                        export_cmsis_c_header, parse_autoeq_txt, parse_camilladsp_yaml,
                        read_artifact_bundle, publish_artifact_bundle)
from dexted_dsp.io.envelope import read_bounded_file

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


def channel_replay(args, work):
    presets = [
        preset_bytes(args.autoeq, 'over-ear', name)
        for name in ('Sennheiser HD 560S', 'Sennheiser HD 599')
    ]
    rows = [parse_autoeq_txt(data.decode(), sample_rate_hz=FS).sections for _, data in presets]
    inputs, output = work / 'stereo.raw', work / 'stereo-out.raw'
    samples = stereo_samples()
    inputs.write_bytes(samples.tobytes())
    config = {'devices': {'samplerate': FS, 'chunksize': 128,
                          'capture': dict(type='RawFile', channels=2, filename=str(inputs), format='FLOAT64LE'),
                          'playback': dict(type='File', channels=2, filename=str(output), format='FLOAT64LE')},
              'filters': {}, 'pipeline': []}
    orders = []
    for ch, sections in enumerate(rows):
        names = [f'channel{ch}_eq{i}' for i in range(len(sections))]
        for name, section in zip(names, sections, strict=True):
            config['filters'][name] = {'type': 'Biquad', 'parameters': {
                'type': 'Free', **dict(zip(('b0', 'b1', 'b2', 'a1', 'a2'), section.coefficients, strict=True)),
            }}
        # Different gain placement and deliberate reverse order in the second channel.
        gain_name = f'gain{ch}'
        config['filters'][gain_name] = {'type': 'Gain', 'parameters': {'gain': 6.0 if ch == 0 else -6.0}}
        order = names[:1] + [gain_name] + names[1:] if ch == 0 else names[::-1] + [gain_name]
        orders.append(order)
        config['pipeline'].extend({'type': 'Filter', 'channels': [ch], 'names': [name]} for name in order)
    measured = []
    for tag, left_db, expected_exits in (('candidate', 6.0, [1, 0]), ('corrected', -6.0, [0, 0])):
        config['filters']['gain0']['parameters']['gain'] = left_db
        path = work / (tag + '-stereo.yml')
        serialized = yaml.safe_dump(config, sort_keys=False)
        path.write_text(serialized, encoding='utf-8')
        syntax = execute(str(args.camilla), '--check', str(path), text=True)
        assert syntax.returncode == 0, syntax.stderr
        no_channel = cli('check', path, '--max-gain', 1.0)
        assert no_channel.returncode == 2
        gates, proof_exits, reference = [], [], []
        for ch, gain_db in enumerate((left_db, -6.0)):
            gain = Biquad.from_coefficients([10 ** (gain_db / 20), 0, 0, 0, 0])
            expected = (rows[ch][:1] + (gain,) + rows[ch][1:] if ch == 0
                        else rows[ch][::-1] + (gain,))
            assert parse_camilladsp_yaml(serialized, channel=ch).sections == expected
            proof = work / f'{tag}-channel-{ch}.json'
            checked = cli('check', path, '--channel', ch, '--max-gain', 1.0, '--output', proof)
            gates.append(checked.returncode)
            if checked.returncode == 0:
                verified = cli('verify', path, proof, '--channel', ch, '--max-gain', 1.0)
                assert verified.returncode == 0, verified.stderr
                proof_exits.append(verified.returncode)
            reference.append(sosfilt(as_sos(expected), samples[:, ch]))
        assert gates == expected_exits, gates
        output.unlink(missing_ok=True)
        result = execute(str(args.camilla), str(path), text=True)
        assert result.returncode == 0, result.stderr
        actual = np.fromfile(output, dtype='<f8').reshape(-1, 2)
        assert actual.shape == samples.shape
        errors = np.max(np.abs(actual - np.column_stack(reference)), axis=0)
        assert max(errors) < 1e-9, errors
        measured.append({'variant': tag, 'gate_exits': gates, 'verify_exits': proof_exits,
                         'no_channel_exit': no_channel.returncode, 'left_gain_db': left_db,
                         'syntax_exit': syntax.returncode, 'runtime_exit': result.returncode,
                         'frames': len(actual), 'max_abs_error_by_channel': errors.tolist(),
                         'output_sha256': sha256(output.read_bytes()).hexdigest()})
    return {'workflow': 'camilladsp-distinct-channels', 'pipeline_order': orders,
            'presets': [{'path': path, 'sha256': sha256(data).hexdigest()} for path, data in presets],
            'measurements': measured}


def bound_header(work, export):
    """Stage only a header that matches the trusted model, policy and release pins."""
    rows = export.quantized_sections
    policy = ArtifactPolicy('firmware-eq', 1, 'float32', 'little',
                            tuple(f'biquad{i}' for i in range(len(rows))),
                            export.max_gain, proof_schema='dexted-dsp/cascade/v1')
    coefficients = b''.join(struct.pack('<5f', *row.coefficients) for row in rows)
    proof = check_sos(rows, policy.max_gain)
    assert proof.verified
    proof_bytes = json.dumps(proof.proof, sort_keys=True).encode()
    coefficient_pin = sha256(coefficients).hexdigest()
    bundle = approve_artifact(coefficients, proof_bytes, policy, expected_artifact_sha256=coefficient_pin)
    assert bundle.artifact_release_allowed, bundle.reason
    bundle_path = work / 'firmware-coefficients.bundle.json'
    published = publish_artifact_bundle(bundle_path, bundle.artifact.bundle_bytes, policy,
                                        expected_artifact_sha256=coefficient_pin)
    assert published.published, published.reason
    header = export.header_text.encode()
    header_pin = sha256(header).hexdigest()
    incoming = work / 'incoming.h'

    def stage(expected_policy, expected_header_pin):
        approved = read_artifact_bundle(bundle_path, expected_policy, expected_artifact_sha256=coefficient_pin)
        if not approved.artifact_release_allowed:
            return approved.status
        snapshot = read_bounded_file(incoming, max_bytes=65_536)
        if sha256(snapshot).hexdigest() != expected_header_pin or snapshot != header:
            return 'header_mismatch'
        (work / 'eq.h').write_bytes(snapshot)
        return 'ready'

    first_literal = f'{float(export.raw_coefficients[0][0]).hex()}f'.encode()
    changed_header = header.replace(first_literal, b'0x1.0p+0f', 1)
    earlier = export_cmsis_c_header(rows[:-1], fmt='f32', symbol=export.symbol,
                                   max_gain=policy.max_gain, optimize_stages=False, apply_safe_preamp=True)
    assert earlier.verified and earlier.header_text.encode() != header and changed_header != header
    changed_coefficients = coefficients[:-1] + bytes([coefficients[-1] ^ 1])
    changed = approve_artifact(changed_coefficients, proof_bytes, policy, expected_artifact_sha256=coefficient_pin)
    assert changed.status == 'binding_mismatch'
    (work / 'eq.h').unlink(missing_ok=True)
    outcomes = {'changed_coefficients': changed.status}
    for label, payload, caller_policy, pin in (
        ('changed_header', changed_header, policy, header_pin),
        ('changed_header_with_new_digest', changed_header, policy, sha256(changed_header).hexdigest()),
        ('wrong_policy', header, replace(policy, max_gain=0.9), header_pin),
        ('prior_verified_header', earlier.header_text.encode(), policy, header_pin),
        ('correct_header', header, policy, header_pin),
    ):
        incoming.write_bytes(payload)
        status = stage(caller_policy, pin)
        assert (status == 'ready') == (label == 'correct_header'), (label, status)
        assert (work / 'eq.h').exists() == (label == 'correct_header')
        outcomes[label] = status
    return {'header_sha256': header_pin, 'coefficient_artifact_sha256': coefficient_pin,
            'policy_sha256': policy.sha256, 'outcomes': outcomes}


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
        if args.handoff and variant == 'stock-f32':
            details['deployment_handoff'] = bound_header(work, export)
        else:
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
    parser.add_argument('--handoff', action='store_true', help='replay distinct stereo channels and a pinned F32 header handoff')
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
        replays = (camilla_replay, cmsis_replay, channel_replay) if args.handoff else (camilla_replay, cmsis_replay)
        for replay in replays:
            observation = replay(args, work)
            print(json.dumps(observation, allow_nan=False), flush=True)
            results.append(observation)
    with args.output.open('x', encoding='utf-8') as out:
        json.dump({'environment': manifest, 'results': results}, out, indent=2, allow_nan=False)
        out.write('\n')


if __name__ == '__main__':
    main()
