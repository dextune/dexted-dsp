"""Replay the production DSP integration checks with pinned upstream inputs."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import struct
import subprocess
import tempfile

import numpy as np
import scipy
from scipy.signal import sosfilt, sosfreqz

from dexted_dsp import Biquad, bibo_l1_bound, check_sos, export_cmsis_c_header, parse_autoeq_txt, parse_camilladsp_yaml
from dexted_dsp.io.cli import main as cli_main


PRESETS = (
    'results/oratory1990/over-ear/Sennheiser HD 650/Sennheiser HD 650 ParametricEQ.txt',
    'results/oratory1990/over-ear/AKG K702/AKG K702 ParametricEQ.txt',
)


def run(*command, **kwargs):
    return subprocess.run(command, check=True, timeout=60, **kwargs)


def record(**result):
    print(json.dumps(result, allow_nan=False), flush=True)


def as_sos(sections):
    return [(*section.b, *section.a) for section in sections]


def c_vector(values):
    return ', '.join(str(value) for value in values)


def reference_fixed(raw_rows, samples, bits, shift):
    """Reference the scalar MAC directly on integer samples and independent state."""
    for raw in raw_rows:
        b0, b1, b2, a1, a2 = (raw[0], *raw[2:]) if bits == 15 else raw
        x1 = x2 = y1 = y2 = 0
        output = []
        for x in samples:
            acc = b0*x + b1*x1 + b2*x2 + a1*y1 + a2*y2
            assert -(1 << 63) <= acc < 1 << 63
            y = acc >> (bits - shift)
            assert -(1 << bits) <= y < 1 << bits
            output.append(y)
            x1, x2, y1, y2 = x, x1, y, y1
        samples = output
    return samples


def check_cmsis(cmsis, work, cc, cxx):
    sections = tuple(Biquad.from_coefficients(row) for row in (
        (0.25, -0.0625, 0.03125, -1.25, 0.5),
        (-0.5, 0.125, -0.0625, 0.0, 0.0),
    ))
    rng = random.Random(20061203)
    stimulus = [1024] + [0] * 31 + [rng.randrange(-1024, 1024) for _ in range(96)]
    upstream = cmsis / 'Source' / 'FilteringFunctions'
    for fmt, c_type in (('q15', 'q15_t'), ('q31', 'q31_t'), ('f32', 'float32_t')):
        exp = export_cmsis_c_header(sections, fmt=fmt, symbol='check_eq', max_gain=1.5, optimize_stages=False)
        assert exp.verified
        (work / 'eq.h').write_text(exp.header_text, encoding='utf-8')
        bits = {'q15': 15, 'q31': 31, 'f32': 0}[fmt]
        if bits:
            samples = [x << (bits - 15) for x in stimulus]
            expected = reference_fixed(exp.raw_coefficients, samples, bits, exp.post_shift)
            printing = 'printf("%lld\\n", (long long) value)'
        else:
            samples = [math.ldexp(x, -15) for x in stimulus]
            expected = sosfilt(as_sos(exp.quantized_sections), samples)
            printing = 'printf("%.17g\\n", (double) value)'
        s = '' if not bits else ', CHECK_EQ_POST_SHIFT'
        main = work / 'test.c'
        main.write_text(f'''
#include "eq.h"
#include <stdio.h>
int main(void)
{{
    const {c_type} input[] = {{ {c_vector(samples)} }};
    {c_type} state[4 * CHECK_EQ_NUM_STAGES];
    {c_type} output[{len(samples)}];
    arm_biquad_casd_df1_inst_{fmt} filter;
    arm_biquad_cascade_df1_init_{fmt}(&filter, CHECK_EQ_NUM_STAGES, check_eq_coeffs, state{s});
    arm_biquad_cascade_df1_{fmt}(&filter, input, output, 31);
    arm_biquad_cascade_df1_{fmt}(&filter, input + 31, output + 31, {len(samples)-31});
    for (unsigned int i = 0; i < {len(samples)}; ++i) {{
        const {c_type} value = output[i];
        {printing};
    }}
    return 0;
}}
''', encoding='utf-8')
        driver = work / 'cmsis-test'
        include = ('-D__GNUC_PYTHON__', '-I', str(cmsis / 'Include'), '-I', str(cmsis / 'PrivateInclude'))
        run(cc, '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', *include,
            str(main), str(upstream / f'arm_biquad_cascade_df1_init_{fmt}.c'),
            str(upstream / f'arm_biquad_cascade_df1_{fmt}.c'), '-o', str(driver))
        run(cxx, '-std=c++20', '-Wall', '-Wextra', '-Werror', *include, '-x', 'c++', '-fsyntax-only', str(main))
        output = run(str(driver), capture_output=True, text=True).stdout.splitlines()
        actual = [int(value) if bits else float(value) for value in output]
        error = max(abs(a-b) for a, b in zip(actual, expected, strict=True))
        assert error <= (0 if bits else 1e-8), (fmt, error)
        record(test='cmsis', format=fmt, post_shift=exp.post_shift, samples=len(actual),
               max_error=float(error), coefficients_sha256=exp.coefficients_sha256,
               observed=actual)


def check_camilla(executable, work):
    input_path, output_path = work / 'stimulus.f64', work / 'response.f64'
    impulse = np.zeros((1024, 2))
    impulse[0] = 0.125, -0.0625
    input_path.write_bytes(impulse.astype('<f8').tobytes())
    text = f"""
devices:
  samplerate: 44100
  chunksize: 128
  capture: {{type: RawFile, channels: 2, format: FLOAT64LE, filename: '{input_path}'}}
  playback: {{type: File, channels: 2, format: FLOAT64LE, filename: '{output_path}'}}
filters:
  unused: {{type: Biquad, parameters: {{type: HighpassFO, freq: 5}}}}
  tail: {{type: Biquad, parameters: {{type: Free, b0: 0.5, b1: 0.25, b2: 0.125, a1: -0.25, a2: 0.0625}}}}
  gain: {{type: Gain, parameters: {{gain: 0.625, scale: linear, inverted: true}}}}
  peak: {{type: Biquad, parameters: {{type: Peaking, freq: 1600, gain: 3, q: 0.8}}}}
pipeline:
  - {{type: Filter, names: [unused], bypassed: true}}
  - {{type: Filter, names: [peak], channels: [0]}}
  - {{type: Filter, names: [tail, gain, tail]}}
"""
    for edited in (False, True):
        config = work / 'camilla.yml'
        adjusted = work / 'camilla-adjusted.yml'
        uniform = text.replace(', channels: [0]', '') if edited else text
        config.write_text(uniform, encoding='utf-8')
        if edited:
            assert cli_main(['headroom', str(config), '--target-db', '-16', '--apply-output', str(adjusted)]) == 0
            config = adjusted
        run(str(executable), '--check', str(config))
        output_path.unlink(missing_ok=True)
        run(str(executable), str(config))
        actual = np.fromfile(output_path, dtype='<f8').reshape(-1, 2)
        assert actual.shape == impulse.shape
        errors = []
        for channel in range(2):
            parsed = parse_camilladsp_yaml(config.read_text(), channel=channel)
            expected = sosfilt(as_sos(parsed.sections), impulse[:, channel])
            errors.append(float(np.max(np.abs(expected - actual[:, channel]))))
            assert errors[-1] <= 1e-12
            if edited:
                assert check_sos(parsed.sections, max_gain=10 ** (-16 / 20)).verified
        record(test='camilladsp', corrected=edited, samples_per_channel=len(actual),
               max_error_by_channel=errors, outputs_sha256=hashlib.sha256(output_path.read_bytes()).hexdigest())


def check_presets(autoeq):
    for path in PRESETS:
        data = run('git', '-C', str(autoeq), 'show', 'HEAD:' + path, capture_output=True).stdout
        parsed = parse_autoeq_txt(data.decode(), sample_rate_hz=48000)
        result = export_cmsis_c_header(parsed.sections, fmt='q31', optimize_stages=False,
                                       max_gain=1.01, apply_safe_preamp=True)
        assert result.verified, path
        sos = as_sos(result.quantized_sections)
        grid_peak = float(np.abs(sosfreqz(sos, worN=65536)[1]).max())
        impulse = np.zeros(32768)
        impulse[0] = 1
        sum_abs = float(np.abs(sosfilt(sos, impulse)).sum())
        bound = bibo_l1_bound(result.quantized_sections)
        assert grid_peak < 1.01
        assert bound.l1_lower - 1e-8 <= sum_abs <= bound.l1_upper + 1e-8
        record(test='autoeq', path=path, input_sha256=hashlib.sha256(data).hexdigest(),
               sections=len(sos), scipy_grid_peak=grid_peak, scipy_impulse_partial_l1=sum_abs,
               bibo_lower=bound.l1_lower, bibo_upper=bound.l1_upper,
               exact_prefix_samples=bound.samples_evaluated, q31_digest=result.coefficients_sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmsis', type=Path, required=True)
    parser.add_argument('--camilla', type=Path, required=True)
    parser.add_argument('--autoeq', type=Path, required=True)
    parser.add_argument('--cc', default='cc')
    parser.add_argument('--cxx', default='c++')
    args = parser.parse_args()
    record(test='environment', numpy=np.__version__, scipy=scipy.__version__,
           cmsis=run('git', '-C', str(args.cmsis), 'rev-parse', 'HEAD', capture_output=True, text=True).stdout.strip(),
           autoeq=run('git', '-C', str(args.autoeq), 'rev-parse', 'HEAD', capture_output=True, text=True).stdout.strip(),
           camilla=run(str(args.camilla.resolve()), '--version', capture_output=True, text=True).stdout.strip())
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        check_cmsis(args.cmsis.resolve(), work, args.cc, args.cxx)
        check_camilla(args.camilla.resolve(), work)
    check_presets(args.autoeq)


if __name__ == '__main__':
    main()
