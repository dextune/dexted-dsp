#!/usr/bin/env python3
"""Check scalar Q31 stereo firmware on QEMU, optionally replay M55 on a local Arm FVP."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import statistics
import struct
import subprocess
import tempfile

from dexted_dsp import export_cmsis_c_header, load_filter_file, verify_cmsis_deployment
from dexted_dsp.io.cmsis_profiles import UPSTREAM_CMSIS
from dexted_dsp.runtime.fixed_point import replay_scalar_df1
from measure_cmsis_realtime import BLOCKS, EXAMPLE, FRAMES, RATE, _benchmark
from verify_cortex_m_cmsis import BOARDS, CORE_COMMIT, LINKER, STARTUP, _run, _verify_source

CAPTURE_LINKER = (LINKER.replace('  .bss :', '''  . = stack_top - 0x10000;
  .bss (NOLOAD) :''') + 'ASSERT(SIZEOF(.bss) < 0x8000, "Data and stack overlap")\n')
FVP_CLOCKS = (100_000_000, 160_000_000)
FVP_HEADLESS = ['-C', 'cpu0.semihosting-enable=1', '-C', 'mps3_board.visualisation.disable-visualisation=1',
                '-C', 'mps3_board.visualisation.rate_limit-enable=0']
for port in (0, 1, 2, 5):
    FVP_HEADLESS.extend(['-C', f'mps3_board.telnetterminal{port}.start_telnet=0'])
FVP_OPTIONS = ['-Q', '10', '-M', '1', '-C', 'cpu0.min_sync_level=2', *FVP_HEADLESS]


def _reference(result, *, blocks=BLOCKS, boundary=False):
    seeds, states, expected = [17, 29], [None, None], bytearray()
    q15 = result.deployment_policy.profile.fmt == 'q15'
    shift, bias, code = (18, 8192, 'h') if q15 else (2, 1 << 29, 'i')
    for b in range(blocks):
        values = []
        for ch in range(2):
            samples = []
            for _ in range(FRAMES):
                seeds[ch] = (1664525*seeds[ch] + 1013904223) & 0xffffffff
                samples.append((seeds[ch] >> shift) - bias)
            if b == 0 and q15:
                samples[:2] = result.deployment_policy.input_limits
            if b == 0 and boundary:
                samples[0] = -4
            out = replay_scalar_df1(result.raw_coefficients, result.post_shift, samples,
                                    result.deployment_policy, state=states[ch])
            if out.fault:
                raise RuntimeError(f'unexpected reference fault: {out.fault}')
            states[ch] = out.states
            values.extend(out.samples)
        values.extend(x for channel in states for stage in channel for x in stage)
        expected.extend(struct.pack(f'<{len(values)}{code}', *values))
    return bytes(expected)


def _replay(command, folder, expected, hz=None):
    folder.mkdir()
    run = subprocess.run(command, cwd=folder, capture_output=True, timeout=300)
    log = (run.stdout + run.stderr).decode(errors='replace')
    if run.returncode or 'PASS stereo capture' not in log:
        raise RuntimeError(f'{command[0]} failed: {log[-1500:]}')
    raw = (folder/'capture.bin').read_bytes()
    if len(raw) != len(expected) + BLOCKS*4 or raw[:len(expected)] != expected:
        raise RuntimeError(f'frame or state mismatch under {command[0]}')
    if hz is None:
        return {'parity': 'passed'}
    ticks = struct.unpack_from(f'<{BLOCKS}I', raw, len(expected))
    if min(ticks) < 1 or max(ticks) > 0xffffff:
        raise RuntimeError('invalid SysTick sample')
    return dict(parity='passed', core_hz=hz, histogram_ticks=dict(sorted(Counter(ticks).items())),
                p50_us=statistics.median(ticks)*1e6/hz,
                p95_us=sorted(ticks)[math.ceil(.95*BLOCKS)-1]*1e6/hz,
                max_us=max(ticks)*1e6/hz, missed_blocks=sum(t*RATE > hz*FRAMES for t in ticks))


def _variants(cpu, compare):
    scalar = ['-U__ARM_FEATURE_DSP', '-U__ARM_FEATURE_MVE']
    yield 'baseline', ['-O2', *scalar]
    if compare:
        tuned = ['-O3', '-flto', '-funroll-loops']
        yield 'compiler', [*tuned, *scalar]
        yield 'fixed', [*tuned, *scalar, '-DDEXTED_EQ_FIXED_Q31']
        if cpu == 'cortex-m55':
            yield 'mve-check', [*tuned, '-mfloat-abi=softfp', '-DARM_MATH_AUTOVECTORIZE',
                                '-DDEXTED_EQ_FIXED_Q31', '-DDEXTED_EQ_MVE_CHECK']


def _build(args, work, cpu, stack, variant, options):
    elf = work/f'{cpu}-{variant}.elf'
    flags = [f'-mcpu={cpu}', '-mthumb', *options, '-ffreestanding', '-nostdlib',
             '-ffunction-sections', '-fdata-sections', '-I', str(work), '-I', str(EXAMPLE)]
    if args.newlib_include:
        flags.extend(['-isystem', str(args.newlib_include.resolve())])
    if args.binutils_prefix_dir:
        flags.append('-B'+str(args.binutils_prefix_dir.resolve())+'/')
    _run(args.cc, *flags, '-I', str(args.cmsis_dir/'Include'), '-I', str(args.core_dir/'CMSIS/Core/Include'),
         '-T', str(work/'stereo.ld'), f'-Wl,--gc-sections,--defsym,stack_top={stack}', str(work/'test.c'),
         str(args.cmsis_dir/'Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c'), '-o', str(elf),
         timeout=180)
    if variant == 'mve-check':
        tool = args.binutils_prefix_dir/'objdump' if args.binutils_prefix_dir else 'arm-none-eabi-objdump'
        assembly = _run(str(tool), '-d', str(elf))
        if ('vminv.s32' not in assembly or 'vmaxv.s32' not in assembly or 'vrmlalvh' in assembly):
            raise RuntimeError('expected Helium range checks with the scalar Q31 recurrence')
    return elf


def _target(args, work, board, cpu, stack, variant, options, expected):
    elf = _build(args, work, cpu, stack, variant, options)
    # Deterministic QEMU virtual time drives SysTick, only FVP contributes timings.
    qemu = [args.qemu, '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none',
            '-icount', 'shift=4,sleep=off', '-semihosting-config', 'enable=on,target=native',
            '-kernel', str(elf)]
    target = dict(cpu=cpu, board=board, elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                  qemu=_replay(qemu, work/elf.stem, expected))
    if args.compare:
        target.update(variant=variant, options=options)
    print(cpu, variant, 'QEMU parity passed', flush=True)
    if cpu == 'cortex-m55' and args.fvp:
        target['fvp'] = []
        for hz in FVP_CLOCKS:
            command = [str(args.fvp.resolve()), *FVP_OPTIONS, '-C', f'core_clk.mul={hz}', '-a', str(elf)]
            row = _replay(command, work/f'{variant}-{hz}', expected, hz)
            if variant == 'mve-check':
                # The MVE timing in Fast Models 11.15.24 did not scale
                # consistently with core_clk. Keep raw ticks for diagnosis.
                row = dict(parity=row['parity'], core_hz=hz, histogram_ticks=row['histogram_ticks'],
                           timing_status='excluded: MVE model timing is clock-dependent')
                print(cpu, variant, 'FVP', hz, 'Hz, parity passed, timing excluded', flush=True)
            else:
                print(cpu, variant, 'FVP', hz, 'Hz, p95 us', row['p95_us'],
                      'model deadline misses', row['missed_blocks'], flush=True)
            target['fvp'].append(row)
    return target


def _case(args, source, policy, pin):
    sections = load_filter_file(source, sample_rate_hz=RATE).sections
    result = export_cmsis_c_header(sections, deployment_policy=policy,
                                   expected_coefficients_sha256=pin, diagnostics=False)
    if not result.deployment_approved:
        raise RuntimeError(result.decision)
    checked = verify_cmsis_deployment(result.deployment_bundle, policy, expected_coefficients_sha256=pin)
    if not checked.deployment_approved:
        raise RuntimeError(checked.status)
    expected = _reference(result)
    case = dict(stages=len(sections), coefficients_sha256=pin, input_cap=str(policy.max_input),
                header_sha256=hashlib.sha256(checked.header).hexdigest(),
                output_and_state_sha256=hashlib.sha256(expected).hexdigest(), targets=[])
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp).resolve()
        (work/'selected.h').write_bytes(checked.header)
        payload = Path(__file__).with_name('cortex_m_stereo.c').read_text(encoding='ascii')
        (work/'test.c').write_text(STARTUP+payload, encoding='ascii')
        (work/'stereo.ld').write_text(CAPTURE_LINKER, encoding='ascii')
        print(source.name, flush=True)
        for board, (cpu, stack) in BOARDS.items():
            for variant, options in _variants(cpu, args.compare):
                case['targets'].append(_target(args, work, board, cpu, stack, variant, options, expected))
    return case


def _arguments(parser):
    parser.add_argument('--cmsis-dir', required=True, type=Path)
    parser.add_argument('--core-dir', required=True, type=Path)
    parser.add_argument('--newlib-include', type=Path)
    parser.add_argument('--binutils-prefix-dir', type=Path)
    parser.add_argument('--cc', default='arm-none-eabi-gcc')
    parser.add_argument('--qemu', default='qemu-system-arm')
    parser.add_argument('--fvp', type=Path, help='optional installed Corstone SSE-300 FVP executable')
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    _verify_source(args.cmsis_dir, UPSTREAM_CMSIS)
    _verify_source(args.core_dir, CORE_COMMIT)
    return args


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', action='store_true',
                        help='also compare GCC optimization, fixed Q31 and M55 Helium input validation')
    args = _arguments(parser)
    report = dict(schema='dexted-dsp/cortex-m-stereo/v1', cmsis_dsp=UPSTREAM_CMSIS, cmsis_core=CORE_COMMIT,
                  compiler=_run(args.cc, '--version').splitlines()[0], qemu=_run(args.qemu, '--version').splitlines()[0],
                  blocks=BLOCKS, sample_rate=RATE, frames=FRAMES, channels=2, deadline_us=FRAMES*1e6/RATE,
                  scope='functional parity and optional model ticks only', physical_board=None)
    if args.compare:
        report.update(schema='dexted-dsp/cortex-m-stereo/v2', kernel='cmsis-v1.16.2-df1-q31-scalar',
                      adapter_sha256=hashlib.sha256((EXAMPLE/'fixed_q31.h').read_bytes()).hexdigest())
    if args.fvp:
        report.update(fvp=_run(str(args.fvp.resolve()), '--version').strip().splitlines()[0],
                      fvp_options=FVP_OPTIONS)
    report['cases'] = [_case(args, *_benchmark(room)) for room in (False, True)]
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
