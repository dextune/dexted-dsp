#!/usr/bin/env python3
"""Compare upstream DSP/MVE kernels with a scalar oracle, without issuing deployment approvals."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, load_filter_file, verify_cmsis_deployment
from dexted_dsp.io.cmsis_profiles import UPSTREAM_CMSIS
from measure_cmsis_realtime import BLOCKS, FRAMES, RATE, _benchmark
from verify_cortex_m_cmsis import BOARDS, CORE_COMMIT, FIXTURES, STARTUP, _run
from verify_cortex_m_stereo import CAPTURE_LINKER, FVP_HEADLESS, _arguments, _reference

FLAGS = ['-mthumb', '-O3', '-fno-tree-loop-distribute-patterns', '-fno-strict-aliasing',
         '-fwrapv', '-nostdlib', '-ffunction-sections', '-fdata-sections']
SHORT_BLOCKS = 16


def _fixtures():
    for name, rows, cap, shift in FIXTURES:
        yield name, 'q15', rows, cap, 15 if shift == 'max' else shift, None
    yield 'boundary', 'q31', ((.25 + 2**-31, 0., 0., 0., 0.),), .25, 0, None
    for room in (False, True):
        source, policy, pin = _benchmark(room)
        yield (source.stem, 'q31', load_filter_file(source, sample_rate_hz=RATE).sections,
               policy.max_input, policy.post_shift, pin)


def _fixture(work, name, fmt, rows, cap, shift, pin):
    policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', RATE, max_input=cap, post_shift=shift)
    result = export_cmsis_c_header(rows, fmt=fmt, deployment_policy=policy, diagnostics=False,
                                   optimize_stages=bool(pin), expected_coefficients_sha256=pin)
    if not result.deployment_approved:
        raise RuntimeError(f'{name} scalar fixture rejected')
    checked = verify_cmsis_deployment(result.deployment_bundle, policy, expected_coefficients_sha256=pin)
    if not checked.deployment_approved:
        raise RuntimeError(f'{name} scalar replay failed')
    q15 = fmt == 'q15'
    stages = len(result.raw_coefficients)
    blocks = BLOCKS if pin else SHORT_BLOCKS
    expected = _reference(result, blocks=blocks, boundary=name == 'boundary')
    taps = ', '.join(str(x) for row in result.raw_coefficients for x in row)
    low, high = policy.input_limits
    # These are raw inputs for a differential test. Never include a scalar
    # deployment header in a translation unit using the upstream vector kernel.
    flags = '#define TEST_Q15' if q15 else '#define TEST_BOUNDARY' if name == 'boundary' else ''
    (work/'fixture.h').write_text(f'''{flags}
typedef {fmt}_t sample_t;
typedef arm_biquad_casd_df1_inst_{fmt} instance_t;
#define kernel arm_biquad_cascade_df1_{fmt}
enum {{ FRAMES = {FRAMES}, BLOCKS = {blocks}, STAGES = {stages}, POST_SHIFT = {result.post_shift},
       RNG_SHIFT = {18 if q15 else 2}, RNG_BIAS = {8192 if q15 else 1 << 29} }};
#define INPUT_LOW ({low})
#define INPUT_HIGH ({high})
static const sample_t taps[] = {{ {taps} }};
''', encoding='ascii')
    case = dict(name=name, fmt=fmt, stages=stages, blocks=blocks, post_shift=result.post_shift,
                scalar_coefficients_sha256=json.loads(result.deployment_bundle)['digests']['coefficients'],
                scalar_trace_sha256=sha256(expected).hexdigest(), targets=[])
    return case, expected


def _diff(expected, actual, fmt, stages):
    width, code = (2, 'h') if fmt == 'q15' else (4, 'i')
    stride = 2*FRAMES + 8*stages
    if len(actual) != len(expected) or not expected or len(expected) % (width*stride):
        raise RuntimeError('malformed SIMD trace')
    summary = dict(trace_sha256=sha256(actual).hexdigest(), sample_differences=0,
                   state_word_differences=0, peak_sample_delta_lsb=0, first_difference=None)
    if expected == actual:
        return summary
    for index, ((x,), (y,)) in enumerate(zip(struct.iter_unpack('<'+code, expected),
                                              struct.iter_unpack('<'+code, actual))):
        if x == y:
            continue
        block, pos = divmod(index, stride)
        sample = pos < 2*FRAMES
        if sample:
            summary['sample_differences'] += 1
            summary['peak_sample_delta_lsb'] = max(summary['peak_sample_delta_lsb'], abs(x-y))
        else:
            summary['state_word_differences'] += 1
        if summary['first_difference'] is None:
            ch, offset = divmod(pos, FRAMES) if sample else divmod(pos-2*FRAMES, 4*stages)
            summary['first_difference'] = dict(block=block, channel=ch, kind='output' if sample else 'state',
                                               offset=offset, scalar=x, candidate=y)
    return summary


def _capture(command, folder):
    folder.mkdir()
    run = subprocess.run(command, cwd=folder, capture_output=True, timeout=600)
    log = (run.stdout+run.stderr).decode(errors='replace')
    if run.returncode or 'SIMD capture complete' not in log:
        raise RuntimeError(f'{command[0]} failed: {log[-1200:]}')
    return (folder/'simd.bin').read_bytes()


def _target(args, work, case, expected, board, mve):
    cpu, stack = BOARDS[board]
    fmt = case['fmt']
    mode = 'mve' if mve else 'dsp'
    elf = work/f'{cpu}-{mode}.elf'
    flags = (['-mfloat-abi=softfp', '-DTEST_MVE', '-flax-vector-conversions'] if mve
             else ['-U__ARM_FEATURE_MVE'])
    if args.newlib_include:
        flags.extend(['-isystem', str(args.newlib_include.resolve())])
    if args.binutils_prefix_dir:
        flags.append('-B'+str(args.binutils_prefix_dir.resolve())+'/')
    src = args.cmsis_dir/'Source/FilteringFunctions'/f'arm_biquad_cascade_df1_{fmt}.c'
    _run(args.cc, f'-mcpu={cpu}', *FLAGS, *flags, '-I', str(args.cmsis_dir/'Include'),
         '-I', str(args.core_dir/'CMSIS/Core/Include'), '-T', str(work/'test.ld'),
         f'-Wl,--gc-sections,--defsym,stack_top={stack}', str(work/'test.c'), str(src), '-o', str(elf),
         timeout=180)
    tool = args.binutils_prefix_dir/'objdump' if args.binutils_prefix_dir else 'arm-none-eabi-objdump'
    marker = ('vmlalv.s16' if fmt == 'q15' else 'vrmlalvh.s32') if mve else 'smlald'
    if marker not in _run(str(tool), '-d', str(elf)):
        raise RuntimeError(f'expected {marker} in {elf.name}')
    actual = _capture([args.qemu, '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none',
                       '-semihosting-config', 'enable=on,target=native', '-kernel', str(elf)], work/elf.stem)
    row = dict(board=board, cpu=cpu, mode=mode, instruction=marker, elf_sha256=sha256(elf.read_bytes()).hexdigest(),
               **_diff(expected, actual, fmt, case['stages']))
    if args.fvp and cpu == 'cortex-m55':
        replay = _capture([str(args.fvp.resolve()), *FVP_HEADLESS, '-a', str(elf)], work/(elf.stem+'-fvp'))
        if actual != replay:
            raise RuntimeError(f'{elf.name} simulator disagreement')
        row['fvp_matches_qemu'] = True
    print(case['name'], cpu, mode, 'output differences', row['sample_differences'],
          'state differences', row['state_word_differences'], flush=True)
    return row


def _check_regression(case):
    """Fail when the pinned kernel changes behavior, including negative controls."""
    for row in case['targets']:
        first = row['first_difference']
        if case['name'] == 'boundary':
            if (first != dict(block=0, channel=0, kind='output', offset=0, scalar=-2, candidate=-1)
                    or row['sample_differences'] != 2 or row['state_word_differences']):
                raise RuntimeError('Q31 MVE rounding counterexample changed')
        elif case['fmt'] == 'q31' and case['stages'] == 48:
            if not row['sample_differences'] or not row['state_word_differences']:
                raise RuntimeError('expected Q31 MVE room filter divergence, review the kernel')
        elif first is not None:
            raise RuntimeError(f"unexpected {case['name']} mismatch: {first}")


def main():
    args = _arguments(argparse.ArgumentParser(description=__doc__))
    report = dict(schema='dexted-dsp/cortex-m-simd-audit/v1', cmsis_dsp=UPSTREAM_CMSIS, cmsis_core=CORE_COMMIT,
                  compiler=_run(args.cc, '--version').splitlines()[0], qemu=_run(args.qemu, '--version').splitlines()[0],
                  frames=FRAMES, sample_rate=RATE, channels=2, flags=FLAGS, physical_board=None,
                  scope='differential evidence only', deployment_approved=False, cases=[])
    if args.fvp:
        report['fvp'] = _run(str(args.fvp.resolve()), '--version').strip().splitlines()[0]
        report['fvp_options'] = FVP_HEADLESS
    payload = Path(__file__).with_name('cortex_m_simd.c').read_text(encoding='ascii')
    for fixture in _fixtures():
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp).resolve()
            (work/'test.c').write_text(STARTUP+payload, encoding='ascii')
            (work/'test.ld').write_text(CAPTURE_LINKER, encoding='ascii')
            case, expected = _fixture(work, *fixture)
            if case['fmt'] == 'q15':
                for board in BOARDS:
                    case['targets'].append(_target(args, work, case, expected, board, False))
            case['targets'].append(_target(args, work, case, expected, 'mps3-an547', True))
            _check_regression(case)
            report['cases'].append(case)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
