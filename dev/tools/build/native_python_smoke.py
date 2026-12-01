#!/usr/bin/env python3
"""Test a built wheel and native library in a clean, offline virtual environment.

The wheel is installed without dependencies or an index. The native precision,
independent checker and portable proof tests are copied outside the checkout,
then run by isolated Python against the installed wheel. A missing library, an
empty test suite or a skipped native test is an error. This tool neither builds
artifacts nor downloads dependencies; supply a wheel and CMake build directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parents[3]
TEST_MODULES = ('test_native_precision.py', 'test_native_verifier.py', 'test_native_proof.py')

ISOLATED_RUNNER = r'''
import importlib.metadata
import json
from pathlib import Path
import sys
import unittest

import dexted_dsp

package = Path(dexted_dsp.__file__).resolve()
environment = Path(sys.prefix).resolve()
if environment not in package.parents or sys.prefix == sys.base_prefix:
    raise RuntimeError('package was not imported from the clean wheel environment')
if importlib.metadata.version('dexted-dsp') != dexted_dsp.__version__:
    raise RuntimeError('installed wheel metadata and package versions differ')
suite = unittest.defaultTestLoader.discover(sys.argv[1], pattern='test_native_*.py')
if suite.countTestCases() == 0:
    raise RuntimeError('native test suite is empty')
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped:
    raise RuntimeError('installed native tests failed or skipped: ' + repr(result.skipped))
print(json.dumps({'status': 'passed', 'tests': result.testsRun,
                  'skipped': len(result.skipped), 'installed_package': str(package)}))
'''


def native_library(build_dir: Path) -> Path:
    """Resolve ordinary single- and multi-configuration CMake output locations."""
    name = ('dexted_dsp.dll' if sys.platform == 'win32' else
            'libdexted_dsp.dylib' if sys.platform == 'darwin' else 'libdexted_dsp.so')
    for directory in (build_dir/'Release', build_dir, build_dir/'bin', build_dir/'lib'):
        candidate = directory/name
        if candidate.is_file():
            return candidate.resolve()
    raise ValueError(f'built shared library {name} was not found under {build_dir}')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build-dir', type=Path, default=ROOT/'build')
    parser.add_argument('--wheel-dir', type=Path, default=ROOT/'dist')
    args = parser.parse_args()
    library = native_library(args.build_dir.resolve())
    wheels = sorted(args.wheel_dir.resolve().glob('dexted_dsp-*.whl'))
    if len(wheels) != 1:
        parser.error('--wheel-dir must contain exactly one dexted_dsp wheel')
    wheel = wheels[0]
    wheel_sha256 = hashlib.sha256(wheel.read_bytes()).hexdigest()
    library_sha256 = hashlib.sha256(library.read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory(prefix='dexted-wheel-',
                                     ignore_cleanup_errors=(os.name == 'nt')) as temporary:
        folder = Path(temporary).resolve()
        environment = folder/'environment'
        venv.EnvBuilder(with_pip=True, system_site_packages=False).create(environment)
        scripts = environment/('Scripts' if os.name == 'nt' else 'bin')
        python = scripts/('python.exe' if os.name == 'nt' else 'python')
        env = os.environ.copy()
        env.pop('PYTHONPATH', None)
        env.pop('PYTHONHOME', None)
        env['DEXTED_DSP_NATIVE_LIBRARY'] = str(library)
        env['PIP_DISABLE_PIP_VERSION_CHECK'] = '1'
        subprocess.run([str(python), '-I', '-m', 'pip', '--isolated', 'install',
                        '--no-index', '--no-deps', '--disable-pip-version-check',
                        str(wheel)], check=True, cwd=folder, env=env)
        tests = folder/'tests'
        tests.mkdir()
        for name in TEST_MODULES:
            shutil.copyfile(ROOT/'dev/tests/integration'/name, tests/name)
        runner = folder/'run_native_tests.py'
        runner.write_text(ISOLATED_RUNNER, encoding='utf-8')
        subprocess.run([str(python), '-I', str(runner), str(tests)],
                       check=True, cwd=folder, env=env)
        # Exercise the wheel's console entry point from outside the source tree.
        request = folder/'safe.json'
        shutil.copyfile(ROOT/'dev/examples/safe.json', request)
        cli = scripts/('dexted-dsp.exe' if os.name == 'nt' else 'dexted-dsp')
        subprocess.run([str(cli), 'check', str(request)], check=True, cwd=folder, env=env)
    if hashlib.sha256(wheel.read_bytes()).hexdigest() != wheel_sha256:
        raise RuntimeError('wheel changed during the smoke check')
    if hashlib.sha256(library.read_bytes()).hexdigest() != library_sha256:
        raise RuntimeError('native library changed during the smoke check')
    print(json.dumps({'status': 'passed', 'wheel': wheel.name,
                      'wheel_sha256': wheel_sha256, 'library_sha256': library_sha256,
                      'scope': 'clean wheel install, native Python tests, installed CLI'}, indent=2))


if __name__ == '__main__':
    main()
