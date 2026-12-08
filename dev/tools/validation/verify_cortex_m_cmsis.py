#!/usr/bin/env python3
"""Cross-build approved CMSIS headers and replay them on three QEMU Cortex-M targets."""
from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, verify_cmsis_deployment
from dexted_dsp.io.cmsis_profiles import UPSTREAM_CMSIS
from dexted_dsp.runtime.fixed_point import replay_scalar_df1

CORE_COMMIT = 'b0bbb0423b278ca632cfe1474eb227961d835fd2'
BOARDS = {
    'mps2-an386': ('cortex-m4', '0x20010000'),
    'mps2-an500': ('cortex-m7', '0x20010000'),
    'mps3-an547': ('cortex-m55', '0x21010000'),
}
BLOCK_SIZES = (1, 3, 7, 31, 64, 127)
FIXTURES = (
    ('endpoints', ((.125, -.03125, .015625, -.25, .125),), Fraction(1), 0),
    ('feedback_int_min', ((.125, 0., 0., 1., .5),), Fraction(1, 4), 0),
    ('cascade', ((.5, -.125, .0625, -.25, 0.), (.25, .125, .03125, .125, .0625),
                 (.75, -.25, 0., -.25, .125)), Fraction(1, 2), None),
    ('large_shift', ((0., 0., 0., 0., 0.),), Fraction(1, 4), 'max'),
)
Q31_ESCALATION = ('escalation', ((.9, .855, .81, .95, .9),), Fraction(1), None)

STARTUP = r'''
#include <stddef.h>
#include <stdint.h>
extern uint8_t stack_top;
void reset_handler(void);
__attribute__((section(".vectors"), used))
const uintptr_t vectors[] = {(uintptr_t)&stack_top, (uintptr_t)reset_handler};

static int semihost(int op, const void *arg) {
    register int r0 __asm__("r0") = op;
    register const void *r1 __asm__("r1") = arg;
    __asm__ volatile("bkpt 0xab" : "+r"(r0) : "r"(r1) : "memory");
    return r0;
}

void *memset(void *destination, int value, size_t size) {
    volatile uint8_t *out = destination;
    for (size_t i = 0; i < size; ++i) out[i] = (uint8_t)value;
    return destination;
}
'''
LINKER = '''ENTRY(reset_handler)
SECTIONS {
  . = 0;
  .vectors : { KEEP(*(.vectors)) }
  .text : { *(.text*) *(.rodata*) }
  .ARM.exidx : { *(.ARM.exidx*) }
  .data : { *(.data*) }
  .bss : { *(.bss*) *(COMMON) }
}
'''


def _run(*cmd, timeout=60):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f'{cmd[0]} exited {result.returncode}\n{result.stdout}{result.stderr}')
    return result.stdout + result.stderr


def _verify_source(path, pin):
    head = _run('git', '-C', str(path), 'rev-parse', 'HEAD').strip()
    changes = _run('git', '-C', str(path), 'status', '--porcelain', '--untracked-files=no').strip()
    if head != pin or changes:
        raise ValueError(f'expected a clean checkout of {pin} at {path}')


def _literal(value):
    return 'INT32_MIN' if value == -(1 << 31) else str(value)


def _values(sequence):
    return ', '.join(map(_literal, sequence))


def _fixture_c(folder, fmt, case, section_rows, cap, shift):
    name = f'{fmt}_{case}'
    if shift == 'max':
        shift = 15 if fmt == 'q15' else 30
    policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', max_input=cap,
                                   symbol=name, post_shift=shift)
    result = export_cmsis_c_header(section_rows, fmt=fmt, deployment_policy=policy, optimize_stages=False)
    if not result.deployment_approved or (case == 'escalation' and len(result.post_shift_attempts) < 2):
        raise RuntimeError(f'{name}: {result.verification_status} / {result.post_shift_attempts}')
    checked = verify_cmsis_deployment(result.deployment_bundle, policy)
    if checked.header is None:
        raise RuntimeError(f'{name}: detached verification failed')
    (folder / f'{name}.h').write_bytes(checked.header)

    low, high = policy.input_limits
    seed = random.Random(2683)
    sequence = (low, high, 0, high, low, 0, -1, 1) + tuple(
        seed.randint(low, high) for _ in range(119)
    )
    expected = replay_scalar_df1(result.raw_coefficients, result.post_shift, sequence, policy)
    if expected.fault:
        raise RuntimeError(f'{name}: generated an invalid replay: {expected.fault}')
    stem = name.upper()
    lines = [
        f'#include "{name}.h"',
        f'static const {fmt}_t {name}_input[] = {{ {_values(sequence)} }};',
        f'static const {fmt}_t {name}_expected[] = {{ {_values(expected.samples)} }};',
        f'static int test_{name}(void) {{',
        f'    {name}_deployment filter;',
        f'    {fmt}_t output[{len(sequence)}];',
    ]
    for size in BLOCK_SIZES:
        states = None
        lines.append(f'    {name}_reset(&filter);')
        for offset in range(0, len(sequence), size):
            block = sequence[offset:offset + size]
            trace = replay_scalar_df1(result.raw_coefficients, result.post_shift, block, policy, state=states)
            if trace.fault or trace.samples != expected.samples[offset:offset + len(block)]:
                raise RuntimeError(f'{name}: reference block splitting changed the verdict')
            states = trace.states
            flat = tuple(value for stage in states for value in stage)
            lines.extend([
                f'    if (!{name}_process(&filter, {name}_input + {offset}, output + {offset}, {len(block)})) return 0;',
                f'    {{ const {fmt}_t state[] = {{ {_values(flat)} }};',
                f'      for (uint32_t j = 0; j < {stem}_STATE_LEN; ++j) if (filter.state[j] != state[j]) return 0; }}',
            ])
        lines.append(f'    for (uint32_t j = 0; j < {len(sequence)}; ++j) if (output[j] != {name}_expected[j]) return 0;')
    if high < policy.profile.full_scale - 1:
        lines.extend([
            f'    const {fmt}_t rejected[] = {{ 0, {high + 1} }};',
            f'    {fmt}_t untouched[] = {{ 13, 17 }};',
            f'    const {fmt}_t previous[] = {{ {_values(value for st in expected.states for value in st)} }};',
            f'    if ({name}_process(&filter, rejected, untouched, 2)) return 0;',
            '    if (untouched[0] != 13 || untouched[1] != 17) return 0;',
            f'    for (uint32_t j = 0; j < {stem}_STATE_LEN; ++j) if (filter.state[j] != previous[j]) return 0;',
        ])
    lines.extend(['    return 1;', '}', ''])
    return name, '\n'.join(lines)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--cmsis-dir', required=True, type=Path)
    cli.add_argument('--core-dir', required=True, type=Path)
    cli.add_argument('--cc', default='arm-none-eabi-gcc')
    cli.add_argument('--qemu', default='qemu-system-arm')
    cli.add_argument('--newlib-include', type=Path)
    cli.add_argument('--binutils-prefix-dir', type=Path)
    cli.add_argument('--board', choices=tuple(BOARDS), action='append')
    args = cli.parse_args(argv)
    cmsis_dir, core_dir = args.cmsis_dir.resolve(), args.core_dir.resolve()
    _verify_source(cmsis_dir, UPSTREAM_CMSIS)
    _verify_source(core_dir, CORE_COMMIT)
    compiler = _run(args.cc, '--version').splitlines()[0]
    qemu = _run(args.qemu, '--version').splitlines()[0]
    print(json.dumps({'compiler': compiler, 'emulator': qemu, 'cmsis_dsp': UPSTREAM_CMSIS,
                      'cmsis_core': CORE_COMMIT, 'mode': 'emulated_arm_scalar'}, sort_keys=True), flush=True)
    kernels = cmsis_dir / 'Source' / 'FilteringFunctions'
    with tempfile.TemporaryDirectory(prefix='dexted-cortex-m-') as temporary:
        folder = Path(temporary)
        fixture_code = [STARTUP]
        names = []
        for fmt in ('q15', 'q31'):
            cases = FIXTURES if fmt == 'q15' else (*FIXTURES, Q31_ESCALATION)
            for fixture in cases:
                name, source = _fixture_c(folder, fmt, *fixture)
                names.append(name)
                fixture_code.append(source)
        fixture_code.extend(['void reset_handler(void) {', '    uint32_t status = 0;'])
        for index, name in enumerate(names, 1):
            fixture_code.append(f'    if (!status && !test_{name}()) {{ semihost(4, "FAIL {name}\\n"); status = {index}; }}')
        fixture_code.extend([
            '    if (!status) semihost(4, "PASS sample and per-block state parity\\n");',
            '    const uint32_t request[] = {0x20026, status};',
            '    semihost(0x20, request);', '    for (;;) {}', '}',
        ])
        source = folder / 'harness.c'
        linker = folder / 'baremetal.ld'
        source.write_text('\n'.join(fixture_code), encoding='ascii')
        linker.write_text(LINKER, encoding='ascii')
        for board in args.board or BOARDS:
            cpu, stack = BOARDS[board]
            elf = folder / f'{board}.elf'
            extra = []
            if args.newlib_include:
                extra.extend(['-isystem', str(args.newlib_include.resolve())])
            if args.binutils_prefix_dir:
                extra.append('-B' + str(args.binutils_prefix_dir.resolve()) + os.sep)
            command = [args.cc, *extra, f'-mcpu={cpu}', '-mthumb', '-O2', '-U__ARM_FEATURE_DSP',
                       '-U__ARM_FEATURE_MVE', '-ffunction-sections', '-fdata-sections', '-nostdlib',
                       '-I', str(cmsis_dir / 'Include'), '-I', str(core_dir / 'CMSIS' / 'Core' / 'Include'),
                       '-T', str(linker), f'-Wl,--gc-sections,--defsym,stack_top={stack}',
                       str(source), str(kernels / 'arm_biquad_cascade_df1_q15.c'),
                       str(kernels / 'arm_biquad_cascade_df1_q31.c'), '-o', str(elf)]
            _run(*command, timeout=120)
            output = _run(args.qemu, '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none',
                          '-semihosting-config', 'enable=on,target=native', '-kernel', str(elf), timeout=15)
            if 'PASS sample and per-block state parity' not in output:
                raise RuntimeError(f'{board}: did not produce the required parity verdict')
            print(json.dumps({'board': board, 'cpu': cpu, 'status': 'passed', 'fixtures': len(names),
                              'samples_per_fixture': 127, 'block_sizes': BLOCK_SIZES,
                              'elf_sha256': hashlib.sha256(elf.read_bytes()).hexdigest()}, sort_keys=True), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
