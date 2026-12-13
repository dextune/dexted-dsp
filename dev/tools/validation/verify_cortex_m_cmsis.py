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
import re
import shutil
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
    changes = _run('git', '-C', str(path), 'status', '--porcelain').strip()
    if head != pin or changes:
        raise ValueError(f'expected a clean checkout of {pin} at {path}')


def _literal(value):
    return 'INT32_MIN' if value == -(1 << 31) else str(value)


def _values(sequence):
    return ', '.join(map(_literal, sequence))


def _fixture_c(folder, fmt, case, section_rows, cap, shift, *, external=None):
    name = f'{fmt}_{case}'
    if shift == 'max':
        shift = 15 if fmt == 'q15' else 30
    if external is None:
        policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar', max_input=cap,
                                       symbol=name, post_shift=shift)
        result = export_cmsis_c_header(section_rows, fmt=fmt, deployment_policy=policy, optimize_stages=False)
        if not result.deployment_approved or (case == 'escalation' and len(result.post_shift_attempts) < 2):
            raise RuntimeError(f'{name}: {result.verification_status} / {result.post_shift_attempts}')
        bundle = result.deployment_bundle
        document = json.loads(bundle)
        digest = document['digests']['coefficients']
    else:
        policy, bundle, digest = external
        document = json.loads(bundle)
        name = policy.symbol
    checked = verify_cmsis_deployment(bundle, policy, expected_coefficients_sha256=digest)
    if checked.header is None:
        raise RuntimeError(f'{name}: detached verification failed')
    rows, post_shift = document['coefficients'], document['post_shift']
    (folder / f'{name}.h').write_bytes(checked.header)
    (folder / f'{name}.json').write_bytes(bundle)

    low, high = policy.input_limits
    seed = random.Random(2683)
    sequence = (low, high, 0, high, low, 0, -1, 1) + tuple(
        seed.randint(low, high) for _ in range(119)
    )
    expected = replay_scalar_df1(rows, post_shift, sequence, policy)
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
    # Keep expected vectors in read-only storage. Copying long state arrays
    # onto the stack can introduce a libc memcpy call in this freestanding ELF.
    for size in BLOCK_SIZES:
        states = None
        lines.append(f'    {name}_reset(&filter);')
        for offset in range(0, len(sequence), size):
            block = sequence[offset:offset + size]
            trace = replay_scalar_df1(rows, post_shift, block, policy, state=states)
            if trace.fault or trace.samples != expected.samples[offset:offset + len(block)]:
                raise RuntimeError(f'{name}: reference block splitting changed the verdict')
            states = trace.states
            flat = tuple(value for stage in states for value in stage)
            lines.extend([
                f'    if (!{name}_process(&filter, {name}_input + {offset}, output + {offset}, {len(block)})) return 0;',
                f'    {{ static const {fmt}_t state[] = {{ {_values(flat)} }};',
                f'      for (uint32_t j = 0; j < {stem}_STATE_LEN; ++j) if (filter.state[j] != state[j]) return 0; }}',
            ])
        lines.append(f'    for (uint32_t j = 0; j < {len(sequence)}; ++j) if (output[j] != {name}_expected[j]) return 0;')
    if high < policy.profile.full_scale - 1:
        lines.extend([
            f'    const {fmt}_t rejected[] = {{ 0, {high + 1} }};',
            f'    {fmt}_t untouched[] = {{ 13, 17 }};',
            f'    static const {fmt}_t previous[] = {{ {_values(value for st in expected.states for value in st)} }};',
            f'    if ({name}_process(&filter, rejected, untouched, 2)) return 0;',
            '    if (untouched[0] != 13 || untouched[1] != 17) return 0;',
            f'    for (uint32_t j = 0; j < {stem}_STATE_LEN; ++j) if (filter.state[j] != previous[j]) return 0;',
        ])
    lines.extend(['    return 1;', '}', ''])
    return name, '\n'.join(lines), {'coefficients_sha256': digest,
                                    'header_sha256': hashlib.sha256(checked.header).hexdigest(),
                                    'bundle_sha256': hashlib.sha256(bundle).hexdigest()}


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--cmsis-dir', required=True, type=Path)
    cli.add_argument('--core-dir', required=True, type=Path)
    cli.add_argument('--cc', default='arm-none-eabi-gcc')
    cli.add_argument('--qemu', default='qemu-system-arm')
    cli.add_argument('--newlib-include', type=Path)
    cli.add_argument('--binutils-prefix-dir', type=Path)
    cli.add_argument('--board', choices=tuple(BOARDS), action='append')
    cli.add_argument('--deployment-bundle', type=Path)
    cli.add_argument('--deployment-policy', type=Path)
    cli.add_argument('--expected-coefficients-sha256')
    cli.add_argument('--receipt-dir', type=Path, help='retain build inputs, objects, ELF, map, and JSON receipts')
    args = cli.parse_args(argv)
    external_args = (args.deployment_bundle, args.deployment_policy, args.expected_coefficients_sha256)
    if any(value is not None for value in external_args) and not all(value is not None for value in external_args):
        cli.error('--deployment-bundle, --deployment-policy and --expected-coefficients-sha256 are required together')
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
        fixture_receipts = {}
        for fmt in ('q15', 'q31'):
            cases = FIXTURES if fmt == 'q15' else (*FIXTURES, Q31_ESCALATION)
            for fixture in cases:
                name, source, fixture_receipt = _fixture_c(folder, fmt, *fixture)
                names.append(name)
                fixture_receipts[name] = fixture_receipt
                fixture_code.append(source)
        if args.deployment_bundle:
            policy = CmsisDeploymentPolicy.from_bytes(args.deployment_policy.read_bytes())
            if policy.symbol in names:
                raise ValueError('deployment policy symbol conflicts with built-in fixtures')
            external = (policy, args.deployment_bundle.read_bytes(), args.expected_coefficients_sha256)
            name, fixture_source, fixture_receipt = _fixture_c(folder, policy.profile.fmt, 'external',
                                                               None, None, None, external=external)
            names.append(name)
            fixture_code.append(fixture_source)
            fixture_receipts[name] = fixture_receipt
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
            flags = [*extra, f'-mcpu={cpu}', '-mthumb', '-O2', '-U__ARM_FEATURE_DSP',
                     '-U__ARM_FEATURE_MVE', '-ffunction-sections', '-fdata-sections', '-nostdlib',
                     '-I', str(cmsis_dir / 'Include'), '-I', str(core_dir / 'CMSIS' / 'Core' / 'Include')]
            objects = []
            sources = [source, *(kernels / f'arm_biquad_cascade_df1_{fmt}.c' for fmt in ('q15', 'q31'))]
            commands = []
            for input_file in sources:
                obj = folder / f'{board}-{input_file.stem}.o'
                command = [args.cc, *flags, '-c', str(input_file), '-o', str(obj)]
                _run(*command, timeout=120)
                commands.append(command)
                objects.append(obj)
            map_file = folder / f'{board}.map'
            command = [args.cc, *flags, '-T', str(linker),
                       f'-Wl,--gc-sections,--defsym,stack_top={stack},-Map={map_file}',
                       *(str(obj) for obj in objects), '-o', str(elf)]
            _run(*command, timeout=120)
            commands.append(command)
            # The harness must reference each kernel, its dedicated object must define
            # it, and the final ELF and link map must retain that object and symbol.
            nm = str(args.binutils_prefix_dir / 'nm') if args.binutils_prefix_dir else 'arm-none-eabi-nm'
            harness_symbols = _run(nm, '-u', str(objects[0]))
            elf_symbols = _run(nm, '--defined-only', str(elf))
            link_map = map_file.read_text(encoding='utf-8')
            for fmt, obj in zip(('q15', 'q31'), objects[1:]):
                symbol = f'arm_biquad_cascade_df1_{fmt}'
                defined = _run(nm, '--defined-only', str(obj))
                if not (re.search(r'\bU\s+' + symbol + r'$', harness_symbols, re.MULTILINE)
                        and re.search(r'\bT\s+' + symbol + r'$', defined, re.MULTILINE)
                        and re.search(r'\bT\s+' + symbol + r'$', elf_symbols, re.MULTILINE)
                        and re.search(r'\.text\.' + symbol + r'\s+0x[0-9a-f]+\s+0x[0-9a-f]+\s+' + re.escape(str(obj)), link_map)):
                    raise RuntimeError(f'{board}: linked kernel evidence missing for {symbol}')
            replay_command = [args.qemu, '-M', board, '-nographic', '-monitor', 'none', '-serial', 'none',
                              '-semihosting-config', 'enable=on,target=native', '-kernel', str(elf)]
            output = _run(*replay_command, timeout=15)
            if 'PASS sample and per-block state parity' not in output:
                raise RuntimeError(f'{board}: did not produce the required parity verdict')
            sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
            destination = args.receipt_dir.resolve() / board if args.receipt_dir else None
            def retained_command(command):
                return [part.replace(str(folder), str(destination)) for part in command] if destination else command
            receipt = {'schema': 'dexted-dsp/cortex-m-reference-build/v1',
                       'board': board, 'cpu': cpu, 'status': 'passed', 'fixtures': fixture_receipts,
                       'samples_per_fixture': 127, 'block_sizes': BLOCK_SIZES,
                       'compiler': compiler, 'emulator': qemu, 'cmsis_dsp': UPSTREAM_CMSIS,
                       'cmsis_core': CORE_COMMIT, 'commands': [retained_command(cmd) for cmd in commands], 'replay_command': retained_command(replay_command),
                       'source_sha256': {str(path): sha(path) for path in sources},
                       'linker_sha256': sha(linker), 'object_sha256': {path.name: sha(path) for path in objects},
                       'map_sha256': sha(map_file), 'elf_sha256': sha(elf),
                       'replay_output': output.strip(), 'scope': 'reference QEMU replay; not physical hardware'}
            print(json.dumps(receipt, sort_keys=True), flush=True)
            if args.receipt_dir:
                destination.mkdir(parents=True, exist_ok=True)
                for item in [source, linker, elf, map_file, *objects,
                             *(folder / f'{name}{suffix}' for name in names for suffix in ('.h', '.json'))]:
                    shutil.copy2(item, destination / item.name)
                (destination / 'receipt.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
