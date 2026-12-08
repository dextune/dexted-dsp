#!/usr/bin/env python3
"""Run the Linux scalar release checks in a clean source checkout, with a pinned receipt."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
VALIDATION = ROOT / 'dev' / 'tools' / 'validation'
DOCS = ROOT / 'dev' / 'tools' / 'documentation'
EXAMPLE = ROOT / 'examples' / 'cmsis-scalar-release'
LEAN = VALIDATION / 'lean4_verifier'
PYTHON = sys.executable


def _hash(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() if hasattr(hashlib, 'file_digest') else (
            hashlib.sha256(stream.read()).hexdigest()
        )


def _git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def _safe_env(source=False):
    env = dict(os.environ)
    env.pop('PYTHONPATH', None)
    if source:
        env['PYTHONPATH'] = str(ROOT / 'src' / 'python')
    return env


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', type=Path, required=True)
    cli.add_argument('--cmsis-dir', type=Path, required=True)
    cli.add_argument('--core-dir', type=Path, required=True)
    cli.add_argument('--autoeq-dir', type=Path, required=True)
    cli.add_argument('--fetch', action='store_true')
    cli.add_argument('--cc', default='arm-none-eabi-gcc')
    cli.add_argument('--qemu', default='qemu-system-arm')
    cli.add_argument('--qemu-library-path', type=Path)
    cli.add_argument('--newlib-include', type=Path)
    cli.add_argument('--binutils-prefix-dir', type=Path)
    cli.add_argument('--performance-cpu', type=int, help='pin the performance subprocess to a Linux CPU')
    args = cli.parse_args(argv)
    output = args.output.resolve()
    if output.is_relative_to(ROOT) or output.exists():
        cli.error('use a fresh output directory outside the source checkout')
    if _git('status', '--porcelain', '--untracked-files=no'):
        cli.error('validate from a clean, committed checkout')
    source_commit, source_tree = _git('rev-parse', 'HEAD'), _git('rev-parse', 'HEAD^{tree}')
    output.mkdir(parents=True)
    state = dict(schema='dexted-dsp/scalar-release-run/v1', source_commit=source_commit,
                 source_tree=source_tree, platform=platform.platform(), python=platform.python_version(),
                 started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                 status='running', steps={})
    env = _safe_env(True)

    def write_receipt():
        (output / 'release-run.json').write_text(json.dumps(state, indent=2, sort_keys=True) + '\n')

    def run(label, command, *, cwd=ROOT, environment=None, timeout=900):
        print(label, flush=True)
        log = output / f'{label}.log'
        start = time.perf_counter()
        code = None
        try:
            with log.open('wb') as stream:
                code = subprocess.run(command, cwd=cwd, env=environment if environment is not None else env,
                                      stdout=stream, stderr=subprocess.STDOUT, timeout=timeout).returncode
        finally:
            state['steps'][label] = dict(exit_code=code, seconds=round(time.perf_counter()-start, 3),
                                         log_sha256=_hash(log))
            write_receipt()
        if code != 0:
            raise RuntimeError(f'{label}: exit {code}; see {log}')

    def python_step(label, path, *options, **kwargs):
        run(label, [PYTHON, str(path), *map(str, options)], **kwargs)

    try:
        write_receipt()
        build = ROOT / 'build'
        if build.exists():
            cli.error('use a clean checkout without a build directory')
        run('cpp-configure', ['cmake', '-S', 'src/cpp', '-B', str(build), '-DCMAKE_BUILD_TYPE=Release'])
        run('cpp-build', ['cmake', '--build', str(build), '--parallel', '4'])
        run('cpp-tests', ['ctest', '--test-dir', str(build), '--output-on-failure'])
        prefix = output / 'native-install'
        run('cpp-install', ['cmake', '--install', str(build), '--prefix', str(prefix)])
        consumer = output / 'native-consumer'
        run('cpp-consumer-configure', ['cmake', '-S', 'dev/examples/native_consumer', '-B', str(consumer),
                                       f'-DCMAKE_PREFIX_PATH={prefix}'])
        run('cpp-consumer-build', ['cmake', '--build', str(consumer)])
        run('cpp-consumer-test', ['ctest', '--test-dir', str(consumer), '--output-on-failure'])

        library = build / 'libdexted_dsp.so'
        unit_env = {**env, 'DEXTED_DSP_LIBRARY': str(library), 'DEXTED_DSP_NATIVE_LIBRARY': str(library)}
        run('python-tests', [PYTHON, '-m', 'unittest', 'discover', '-s', 'dev/tests', '-v'],
            environment=unit_env)
        summary = (output / 'python-tests.log').read_text(errors='replace')
        state['unittest_disposition'] = [line for line in summary.splitlines() if " ... skipped '" in line]
        python_step('sympy-holdout', VALIDATION / 'sympy_oracle_audit.py', '--count', 64, '--split',
                    'holdout', '--check-reference', ROOT / 'validation/oracle/reference_holdout_64.json')
        python_step('sympy-multidomain', VALIDATION / 'multidomain_sympy_audit.py')
        python_step('legacy-scalar-corpus', VALIDATION / 'qualify_cmsis_scalar.py')
        python_step('official-cmsis-host', VALIDATION / 'verify_official_cmsis_dsp.py', '--cmsis-dir',
                    args.cmsis_dir.resolve())
        vectors = output / 'ReleaseVectors.lean'
        python_step('lean-vectors', LEAN / 'export_lean_vectors.py', '--output', vectors)
        run('lean-build', ['lake', 'build'], cwd=LEAN)
        run('lean-kernel', ['lake', 'exe', 'dexted_verifier'], cwd=LEAN)
        run('lean-live-vectors', ['lake', 'env', 'lean', str(vectors)], cwd=LEAN)
        theorem_names = ('biquadDenEval_eq_sosForm', 'schurStable_den_pos',
                         'quadPositiveCheck_eval_pos', 'verifyRationalSos_sound')
        axioms = output / 'ReleaseAxioms.lean'
        axioms.write_text('import DextedVerifier\n' + ''.join(
            f'#print axioms DextedVerifier.{name}\n' for name in theorem_names))
        run('lean-axiom-audit', ['lake', 'env', 'lean', str(axioms)], cwd=LEAN)
        allowed_axioms = {'propext', 'Quot.sound', 'Classical.choice'}
        axiom_lines = (output/'lean-axiom-audit.log').read_text().splitlines()
        for name in theorem_names:
            line, = (line for line in axiom_lines if f'DextedVerifier.{name}' in line)
            if 'depends on axioms:' in line:
                used = set(line.split('[', 1)[1].rstrip(']').split(', '))
                if not used <= allowed_axioms:
                    raise RuntimeError(f'{name} uses unexpected Lean axioms: {used-allowed_axioms}')
            elif 'does not depend on any axioms' not in line:
                raise RuntimeError(f'{name} returned an unknown Lean axiom response')
        for name in ('check_repository_layout', 'check_documentation', 'check_links'):
            python_step(name, DOCS / f'{name}.py')
        for name in ('render_hidden_peak_svg', 'render_readme_diagrams'):
            python_step(name, DOCS / f'{name}.py', '--check')

        dist = output / 'dist'
        run('python-build', [PYTHON, '-m', 'build', '--no-isolation', '--outdir', str(dist)])
        packages = sorted(dist.iterdir())
        if len(packages) != 2:
            raise RuntimeError('expected one wheel and one sdist')
        run('twine', [PYTHON, '-m', 'twine', 'check', '--strict', *map(str, packages)])
        for tag, package in (('wheel', next(f for f in packages if f.suffix == '.whl')),
                             ('sdist', next(f for f in packages if f.name.endswith('.tar.gz')))):
            venv = output / tag
            run(f'venv-{tag}', [PYTHON, '-m', 'venv', str(venv)])
            run(f'install-{tag}', [str(venv/'bin/python'), '-m', 'pip', 'install', '--no-deps', str(package)],
                environment=_safe_env())
            run(f'installed-tests-{tag}', [str(venv/'bin/python'), '-m', 'unittest', 'discover', '-s',
                                          'dev/tests', '-p', 'test_cmsis_release_cli.py'],
                environment=_safe_env())
        installed = output / 'wheel' / 'bin' / 'python'
        run('installed-documentation', [str(installed), str(DOCS / 'documentation_smoke.py')],
            environment=_safe_env())

        expected = (EXAMPLE / 'expected-coefficients.sha256').read_text().strip()
        bundle = output / 'deployment.json'
        installed_cli = [str(installed), '-m', 'dexted_dsp']
        run('firmware-export', [*installed_cli, 'export-cmsis', str(EXAMPLE / 'preset.json'),
                               '--policy', str(EXAMPLE / 'policy.json'), '--manifest', str(bundle)],
            environment=_safe_env())
        run('firmware-verify', [*installed_cli, 'verify-deployment', str(bundle), '--policy',
                               str(EXAMPLE / 'policy.json'), '--expected-coefficients-sha256', expected,
                               '--output', str(output/'deployment.h')], environment=_safe_env())
        arm = [str(installed), str(VALIDATION / 'verify_cortex_m_cmsis.py'),
               '--cmsis-dir', str(args.cmsis_dir.resolve()), '--core-dir', str(args.core_dir.resolve()),
               '--cc', args.cc, '--qemu', args.qemu, '--deployment-bundle', str(bundle),
               '--deployment-policy', str(EXAMPLE/'policy.json'),
               '--expected-coefficients-sha256', expected, '--receipt-dir', str(output/'firmware')]
        for flag, path in (('--newlib-include', args.newlib_include),
                           ('--binutils-prefix-dir', args.binutils_prefix_dir)):
            if path is not None:
                arm.extend([flag, str(path.resolve())])
        qemu_env = _safe_env()
        if args.qemu_library_path:
            old = qemu_env.get('LD_LIBRARY_PATH', '')
            qemu_env['LD_LIBRARY_PATH'] = str(args.qemu_library_path.resolve()) + (':' + old if old else '')
        run('qemu-linked-firmware', arm, environment=qemu_env, timeout=240)

        timing = ['taskset', '-c', str(args.performance_cpu)] if args.performance_cpu is not None else []
        run('scalar-holdout', [*timing, str(installed), str(VALIDATION / 'qualify_cmsis_release.py'),
                              '--autoeq-dir', str(args.autoeq_dir.resolve()), '--output',
                              str(output/'scalar-holdout.json'), *(('--fetch',) if args.fetch else ())],
            environment=_safe_env())
        state['distribution_sha256'] = {path.name: _hash(path) for path in packages}
        state['qualification_sha256'] = {name: _hash(output/name) for name in (
            'scalar-holdout.json', 'deployment.json', 'deployment.h')}
        if _git('rev-parse', 'HEAD') != source_commit or _git('status', '--porcelain', '--untracked-files=no'):
            raise RuntimeError('source revision changed during validation')
        state['status'] = 'completed'
        write_receipt()
        return 0
    except BaseException:
        state['status'] = 'failed'
        write_receipt()
        raise


if __name__ == '__main__':
    raise SystemExit(main())
