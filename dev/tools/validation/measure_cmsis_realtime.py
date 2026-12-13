#!/usr/bin/env python3
"""Build a pinned 48 kHz stereo example, time the host and compare every block."""
from __future__ import annotations

import argparse
import hashlib
from itertools import permutations
import json
import math
from pathlib import Path
import platform
import statistics
import struct
import subprocess
import tempfile

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, load_filter_file, verify_cmsis_deployment
from dexted_dsp.io.cmsis_profiles import UPSTREAM_CMSIS
from dexted_dsp.runtime.fixed_point import replay_scalar_df1
from verify_cortex_m_cmsis import _verify_source

EXAMPLE = Path(__file__).resolve().parents[3]/'examples'/'cmsis-realtime'
PIN = '36646e2329302175251e68339c95f5d7881c851749e07085e8e83c631d473dc0'
ROOM = EXAMPLE.parent/'high-order-room-eq'/'room_crossover_48_rew.txt'
ROOM_PIN = '6eb1d21497f1affc21075b11a94c2d215ad434e563df8a6a29f4692405d335b1'
BLOCKS, FRAMES, RATE = 1024, 64, 48000


def _benchmark(room):
    profile = 'cmsis-v1.16.2-df1-q31-scalar'
    if room:
        source, pin, filename = ROOM, ROOM_PIN, 'room-policy.json'
        expected = CmsisDeploymentPolicy(profile, RATE, max_input=.5)
    else:
        source, pin, filename = EXAMPLE/'preset.txt', PIN, 'policy.json'
        expected = CmsisDeploymentPolicy(profile, RATE, max_input=.25, post_shift=1)
    policy = CmsisDeploymentPolicy.from_bytes((EXAMPLE/filename).read_bytes())
    if policy != expected:
        raise ValueError('unexpected benchmark policy')
    return source, policy, pin


def _check_blocks(raw, result):
    states = [None, None]
    seeds = [17, 29]
    stages = len(result.raw_coefficients)
    history = 4*stages
    offset = 0
    for i in range(BLOCKS):
        out = struct.unpack_from(f'={2*FRAMES}i', raw, offset)
        memory = struct.unpack_from(f'={2*history}i', raw, offset + 8*FRAMES)
        offset += 8*(FRAMES + history)
        for ch in range(2):
            samples = []
            for _ in range(FRAMES):
                seeds[ch] = (1664525 * seeds[ch] + 1013904223) & 0xffffffff
                samples.append((seeds[ch] >> 2) - (1 << 29))
            run = replay_scalar_df1(result.raw_coefficients, result.post_shift, samples,
                                    result.deployment_policy, state=states[ch])
            states[ch] = run.states
            if (run.fault or out[FRAMES*ch:FRAMES*(ch+1)] != run.samples
                    or memory[history*ch:history*(ch+1)] != tuple(x for s in run.states for x in s)):
                raise RuntimeError(f'kernel mismatch at block {i}, channel {ch}')
    return _timing(raw, offset, stages)


def _timing(raw, offset, stages):
    ticks = struct.unpack_from(f'={BLOCKS}I', raw, offset)
    missed, worst, p95, filters, buffers, audio, meter, coeffs = struct.unpack('=8I', raw[offset+4*BLOCKS:])
    if (not min(ticks) or max(ticks) != worst or sorted(ticks)[math.ceil(.95*BLOCKS)-1] != p95
            or sum(t*RATE > FRAMES*10**9 for t in ticks) != missed):
        raise RuntimeError('timer summary mismatch')
    return dict(blocks=BLOCKS, samples_checked=2*BLOCKS*FRAMES, channel_states_checked=2*BLOCKS,
                frames=FRAMES, channels=2, stages_per_channel=stages, rate_hz=RATE, deadline_us=FRAMES*1e6/RATE,
                missed_blocks=missed, mean_us=statistics.mean(ticks)/1000, p50_us=statistics.median(ticks)/1000,
                p95_us=p95/1000, max_us=worst/1000, mean_budget_fraction=statistics.mean(ticks)*RATE/(FRAMES*1e9),
                static_bytes=dict(filter_instances_including_state=filters, io=buffers,
                                  audio_total=audio, meter=meter, const_coefficients=coeffs))


def _compare(executables, result):
    """Check one warm-up against the integer oracle and every later trace against it."""
    stages = len(result.raw_coefficients)
    size = BLOCKS * 8 * (FRAMES + 4*stages)
    warmup = subprocess.check_output([executables['baseline']])
    _check_blocks(warmup, result)
    reference = warmup[:size]

    def trial(name):
        raw = subprocess.check_output([executables[name]])
        if raw[:size] != reference:
            raise RuntimeError(f'{name} output or state mismatch')
        row = _timing(raw, size, stages)
        return dict(variant=name, p50_us=row['p50_us'], p95_us=row['p95_us'],
                    max_us=row['max_us'], missed_blocks=row['missed_blocks'])

    for name in executables:
        if name != 'baseline':
            trial(name)
    rounds = [[trial(name) for name in order] for order in list(permutations(executables))*2]
    summary = {}
    for name in executables:
        rows = [r for group in rounds for r in group if r['variant'] == name]
        summary[name] = dict(median_p50_us=statistics.median(r['p50_us'] for r in rows),
                             median_p95_us=statistics.median(r['p95_us'] for r in rows),
                             max_us=max(r['max_us'] for r in rows),
                             missed_blocks=sum(r['missed_blocks'] for r in rows))
    return dict(blocks_per_trial=BLOCKS, frames=FRAMES, channels=2, rate_hz=RATE, stages_per_channel=stages,
                trace_sha256=hashlib.sha256(reference).hexdigest(), warmups_per_variant=1,
                rounds=rounds, summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmsis-dir', required=True, type=Path)
    parser.add_argument('--cc', default='cc')
    parser.add_argument('--room', action='store_true', help='run the 48-stage REW case')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--fixed', action='store_true', help='use the fixed Q31 adapter and compiler LTO')
    mode.add_argument('--compare', action='store_true', help='time each of three variants in 12 balanced rounds')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    root = args.cmsis_dir.resolve()
    _verify_source(root, UPSTREAM_CMSIS)
    kernel = root/'Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c'
    source, policy, pin = _benchmark(args.room)
    sections = load_filter_file(source, sample_rate_hz=RATE).sections
    result = export_cmsis_c_header(sections, deployment_policy=policy, diagnostics=False,
                                   expected_coefficients_sha256=pin)
    if not result.deployment_approved:
        raise RuntimeError('no approved benchmark filter')
    checked = verify_cmsis_deployment(result.deployment_bundle, policy, expected_coefficients_sha256=pin)
    if not checked.deployment_approved:
        raise RuntimeError('rejected benchmark bundle')
    flags = ['-O3', '-std=c11', '-D__GNUC_PYTHON__']
    if args.room:
        flags.append('-DDEXTED_EQ_ROOM_48')
    tuned = ['-flto', '-funroll-loops']
    variants = dict(baseline=flags, compiler=flags+tuned, fixed=flags+tuned+['-DDEXTED_EQ_FIXED_Q31'])
    selected = 'fixed' if args.fixed else 'baseline'
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/'selected.h').write_bytes(checked.header)
        executables = {}
        for name in variants if args.compare else [selected]:
            executables[name] = work/name
            subprocess.run([args.cc, *variants[name], '-I', work, '-I', root/'Include', '-I', root/'PrivateInclude',
                            EXAMPLE/'host.c', kernel, '-o', executables[name], '-lm'], check=True)
        if args.compare:
            report = _compare(executables, result)
            report.update(schema='dexted-dsp/cmsis-host-comparison/v1', flags=variants)
        else:
            report = _check_blocks(subprocess.check_output([executables[selected]]), result)
            report.update(schema='dexted-dsp/cmsis-realtime/v1', flags=variants[selected])
    report.update(mode='host_monotonic_ns', physical_board=None,
                  cpu_cycles=None, platform=platform.system()+' '+platform.machine(),
                  compiler=subprocess.check_output([args.cc, '--version'], text=True).splitlines()[0],
                  coefficients_sha256=pin, cmsis_dsp=UPSTREAM_CMSIS,
                  kernel_sha256=hashlib.sha256(kernel.read_bytes()).hexdigest())
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(text+'\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
