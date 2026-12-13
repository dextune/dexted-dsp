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

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, load_filter_file, verify_cmsis_deployment
from dexted_dsp.io.cmsis_profiles import UPSTREAM_CMSIS
from dexted_dsp.runtime.fixed_point import replay_scalar_df1
from measure_cmsis_realtime import BLOCKS, EXAMPLE, FRAMES, PIN, RATE
from verify_cortex_m_cmsis import BOARDS, CORE_COMMIT, LINKER, STARTUP, _run, _verify_source

ROOM = EXAMPLE.parent/'high-order-room-eq'/'room_crossover_48_rew.txt'
ROOM_PIN = '6eb1d21497f1affc21075b11a94c2d215ad434e563df8a6a29f4692405d335b1'
FVP_CLOCKS = (100_000_000, 160_000_000)
FVP_OPTIONS = ['-Q', '10', '-M', '1', '-C', 'cpu0.min_sync_level=2',
               '-C', 'cpu0.semihosting-enable=1', '-C', 'mps3_board.visualisation.disable-visualisation=1',
               '-C', 'mps3_board.visualisation.rate_limit-enable=0']
for port in (0, 1, 2, 5):
    FVP_OPTIONS.extend(['-C', f'mps3_board.telnetterminal{port}.start_telnet=0'])


def _reference(result):
    seeds, states, expected = [17, 29], [None, None], bytearray()
    for _ in range(BLOCKS):
        values = []
        for ch in range(2):
            samples = []
            for _ in range(FRAMES):
                seeds[ch] = (1664525*seeds[ch] + 1013904223) & 0xffffffff
                samples.append((seeds[ch] >> 2) - (1 << 29))
            out = replay_scalar_df1(result.raw_coefficients, result.post_shift, samples,
                                    result.deployment_policy, state=states[ch])
            if out.fault:
                raise RuntimeError(f'unexpected reference fault: {out.fault}')
            states[ch] = out.states
            values.extend(out.samples)
        values.extend(x for channel in states for stage in channel for x in stage)
        expected.extend(struct.pack(f'<{len(values)}i', *values))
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


def _build(args, work, cpu, stack):
    elf = work/f'{cpu}.elf'
    flags = [f'-mcpu={cpu}', '-mthumb', '-O2', '-ffreestanding', '-nostdlib', '-U__ARM_FEATURE_DSP',
             '-U__ARM_FEATURE_MVE', '-ffunction-sections', '-fdata-sections']
    if args.newlib_include:
        flags.extend(['-isystem', str(args.newlib_include.resolve())])
    if args.binutils_prefix_dir:
        flags.append('-B'+str(args.binutils_prefix_dir.resolve())+'/')
    _run(args.cc, *flags, '-I', str(args.cmsis_dir/'Include'), '-I', str(args.core_dir/'CMSIS/Core/Include'),
         '-T', str(work/'stereo.ld'), f'-Wl,--gc-sections,--defsym,stack_top={stack}', str(work/'test.c'),
         str(args.cmsis_dir/'Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c'), '-o', str(elf),
         timeout=180)
    return elf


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
        (work/'stereo.ld').write_text(LINKER.replace('  .bss :', '''  . = stack_top - 0x10000;
  .bss (NOLOAD) :''') + 'ASSERT(SIZEOF(.bss) < 0x8000, "Data and stack overlap")\n', encoding='ascii')
        for board, (cpu, stack) in BOARDS.items():
            elf = _build(args, work, cpu, stack)
            # Deterministic virtual time drives SysTick in QEMU. Its values
            # are deliberately excluded from timing and deadline results.
            qemu = [args.qemu, '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none',
                    '-icount', 'shift=4,sleep=off', '-semihosting-config', 'enable=on,target=native',
                    '-kernel', str(elf)]
            target = dict(cpu=cpu, board=board, elf_sha256=hashlib.sha256(elf.read_bytes()).hexdigest(),
                          qemu=_replay(qemu, work/board, expected))
            print(source.name, cpu, 'QEMU parity passed', flush=True)
            if cpu == 'cortex-m55' and args.fvp:
                target['fvp'] = []
                for hz in FVP_CLOCKS:
                    command = [str(args.fvp.resolve()), *FVP_OPTIONS, '-C', f'core_clk.mul={hz}', '-a', str(elf)]
                    row = _replay(command, work/str(hz), expected, hz)
                    target['fvp'].append(row)
                    print(source.name, cpu, 'FVP', hz, 'Hz, p95 us', row['p95_us'],
                          'model deadline misses', row['missed_blocks'], flush=True)
            case['targets'].append(target)
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
    report = dict(schema='dexted-dsp/cortex-m-stereo/v1', cmsis_dsp=UPSTREAM_CMSIS, cmsis_core=CORE_COMMIT,
                  compiler=_run(args.cc, '--version').splitlines()[0], qemu=_run(args.qemu, '--version').splitlines()[0],
                  blocks=BLOCKS, sample_rate=RATE, frames=FRAMES, channels=2, deadline_us=FRAMES*1e6/RATE,
                  scope='functional parity and optional model ticks only', physical_board=None)
    if args.fvp:
        report.update(fvp=_run(str(args.fvp.resolve()), '--version').strip().splitlines()[0],
                      fvp_options=FVP_OPTIONS)
    policy = CmsisDeploymentPolicy.from_bytes((EXAMPLE/'policy.json').read_bytes())
    if policy != CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar', RATE, max_input=.25, post_shift=1):
        raise ValueError('unexpected ten-stage benchmark policy')
    report['cases'] = [_case(args, EXAMPLE/'preset.txt', policy, PIN),
                       _case(args, ROOM, CmsisDeploymentPolicy(policy.profile_id, RATE, max_input=.5), ROOM_PIN)]
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='utf-8')


if __name__ == '__main__':
    main()
