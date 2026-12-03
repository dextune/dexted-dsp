import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]

def run(*command, cwd, expect=0):
    process = subprocess.run(command, cwd=cwd, check=False, capture_output=True, text=True, timeout=45)
    if process.returncode != expect:
        raise RuntimeError((command, process.returncode, process.stdout, process.stderr))
    return process.stdout.strip()

def main():
    parser = argparse.ArgumentParser(description='Measure first use with a prebuilt Dexted DSP wheel')
    parser.add_argument('wheel', type=lambda value: Path(value).resolve())
    parser.add_argument('--trials', type=int, default=5)
    args = parser.parse_args()
    if args.trials < 1:
        parser.error('--trials must be positive')
    repo, wheel = ROOT, args.wheel
    fixture = repo/'examples/20261203-portable-sos-proof/sos.json'
    for repeat in range(args.trials):
        with tempfile.TemporaryDirectory(prefix='dexted-first-use-') as directory:
            folder = Path(directory)
            start = perf_counter()
            run(sys.executable, '-m', 'venv', folder/'venv', cwd=folder)
            scripts = folder/'venv'/('Scripts' if os.name == 'nt' else 'bin')
            python = scripts/('python.exe' if os.name == 'nt' else 'python')
            cli = scripts/('dexted-dsp.exe' if os.name == 'nt' else 'dexted-dsp')
            run(python, '-m', 'pip', 'install', '--no-index', '--no-deps', wheel, cwd=folder)
            install_seconds = perf_counter()-start
            demo = json.loads(run(cli, 'demo', 'hidden-peak', cwd=folder))
            assert demo['contradiction']
            first_result = perf_counter()-start
            run(cli, 'prepare', fixture, '--sample-rate', '48000', '--precision', 'float32',
                '--max-gain', '1', '--output', 'request.json', cwd=folder)
            run(cli, 'check', 'request.json', '--output', 'proof.json', cwd=folder)
            assert json.loads(run(cli, 'verify', 'request.json', 'proof.json', cwd=folder))['verified']
            run(cli, 'prepare', fixture, '--max-gain', '0.1', '--output', 'rejected.json', cwd=folder)
            run(cli, 'check', 'rejected.json', cwd=folder, expect=1)
            run(cli, 'check', repo/'dev/examples/budget_limited.json', '--max-depth', '0', cwd=folder, expect=3)
            print(json.dumps(dict(trial=repeat+1, wheel_install_seconds=round(install_seconds,3),
                                  first_result_seconds=round(first_result,3), verified=True,
                                  reject_exit=1, unknown_exit=3, flow_seconds=round(perf_counter()-start,3))), flush=True)


if __name__ == '__main__':
    main()
