#!/usr/bin/env python3
"""Build a pinned 48 kHz stereo example, time the host and compare every block."""
from __future__ import annotations

import argparse
import hashlib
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
BLOCKS, FRAMES, RATE = 1024, 64, 48000


def _check_blocks(raw, result):
    states = [None, None]
    seeds = [17, 29]
    offset = 0
    for i in range(BLOCKS):
        out = struct.unpack_from('=128i', raw, offset)
        memory = struct.unpack_from('=80i', raw, offset + 512)
        offset += 832
        for ch in range(2):
            samples = []
            for _ in range(FRAMES):
                seeds[ch] = (1664525 * seeds[ch] + 1013904223) & 0xffffffff
                samples.append((seeds[ch] >> 2) - (1 << 29))
            run = replay_scalar_df1(result.raw_coefficients, result.post_shift, samples,
                                    result.deployment_policy, state=states[ch])
            states[ch] = run.states
            if (run.fault or out[64*ch:64*(ch+1)] != run.samples
                    or memory[40*ch:40*(ch+1)] != tuple(x for s in run.states for x in s)):
                raise RuntimeError(f'kernel mismatch at block {i}, channel {ch}')
    ticks = struct.unpack_from(f'={BLOCKS}I', raw, offset)
    missed, worst, p95, filters, buffers, audio, meter, coeffs = struct.unpack('=8I', raw[offset+4*BLOCKS:])
    if (not min(ticks) or max(ticks) != worst or sorted(ticks)[math.ceil(.95*BLOCKS)-1] != p95
            or sum(t*RATE > FRAMES*10**9 for t in ticks) != missed):
        raise RuntimeError('timer summary mismatch')
    return dict(blocks=BLOCKS, samples_checked=2*BLOCKS*FRAMES, channel_states_checked=2*BLOCKS,
                frames=FRAMES, channels=2, stages_per_channel=10, rate_hz=RATE, deadline_us=FRAMES*1e6/RATE,
                missed_blocks=missed, mean_us=statistics.mean(ticks)/1000, p50_us=statistics.median(ticks)/1000,
                p95_us=p95/1000, max_us=worst/1000, mean_budget_fraction=statistics.mean(ticks)*RATE/(FRAMES*1e9),
                static_bytes=dict(filter_instances_including_state=filters, io=buffers,
                                  audio_total=audio, meter=meter, const_coefficients=coeffs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cmsis-dir', required=True, type=Path)
    parser.add_argument('--cc', default='cc')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    root = args.cmsis_dir.resolve()
    _verify_source(root, UPSTREAM_CMSIS)
    kernel = root/'Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c'
    policy = CmsisDeploymentPolicy.from_bytes((EXAMPLE/'policy.json').read_bytes())
    if policy != CmsisDeploymentPolicy('cmsis-v1.16.2-df1-q31-scalar', RATE, max_input=.25, post_shift=1):
        raise ValueError('unexpected benchmark policy')
    sections = load_filter_file(EXAMPLE/'preset.txt', sample_rate_hz=RATE).sections
    result = export_cmsis_c_header(sections, deployment_policy=policy, diagnostics=False,
                                   expected_coefficients_sha256=PIN)
    if not result.deployment_approved:
        raise RuntimeError('no approved benchmark filter')
    checked = verify_cmsis_deployment(result.deployment_bundle, policy, expected_coefficients_sha256=PIN)
    if not checked.deployment_approved:
        raise RuntimeError('rejected benchmark bundle')
    flags = ['-O3', '-std=c11', '-D__GNUC_PYTHON__']
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work/'selected.h').write_bytes(checked.header)
        exe = work/'run'
        subprocess.run([args.cc, *flags, '-I', work, '-I', root/'Include', '-I', root/'PrivateInclude',
                        EXAMPLE/'host.c', kernel, '-o', exe, '-lm'], check=True)
        raw = subprocess.run([exe], check=True, stdout=subprocess.PIPE).stdout
    report = _check_blocks(raw, result)
    report.update(schema='dexted-dsp/cmsis-realtime/v1', mode='host_monotonic_ns', physical_board=None,
                  cpu_cycles=None, platform=platform.system()+' '+platform.machine(), flags=flags,
                  compiler=subprocess.check_output([args.cc, '--version'], text=True).splitlines()[0],
                  coefficients_sha256=PIN, cmsis_dsp=UPSTREAM_CMSIS,
                  kernel_sha256=hashlib.sha256(kernel.read_bytes()).hexdigest())
    text = json.dumps(report, indent=2, allow_nan=False)
    if args.output:
        args.output.write_text(text+'\n', encoding='utf-8')
    print(text)


if __name__ == '__main__':
    main()
