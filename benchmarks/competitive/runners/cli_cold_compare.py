"""Pair fresh CLI processes against two installed wheel directories on Linux."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import sys
from time import perf_counter_ns

WORKER = """
import resource, runpy, sys
sys.path.insert(0, sys.argv.pop(1))
try:
    runpy.run_module('dexted_dsp', run_name='__main__', alter_sys=True)
finally:
    print(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, file=sys.stderr)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('base', 'candidate', 'input', 'output'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    for path in (args.base, args.candidate):
        if not (path / 'dexted_dsp' / '__init__.py').is_file():
            parser.error(f'no installed package at {path}')
    if args.output.exists():
        parser.error('output must be new')
    cpu = min(os.sched_getaffinity(0))
    os.sched_setaffinity(0, {cpu})
    paths = {'base': args.base.resolve(), 'candidate': args.candidate.resolve()}
    trials = []
    for pair in range(30):
        order = paths if pair % 2 == 0 else reversed(paths)
        for side in order:
            begin = perf_counter_ns()
            result = subprocess.run([sys.executable, '-I', '-B', '-c', WORKER, str(paths[side]),
                                     'check', str(args.input.resolve())],
                                    capture_output=True, check=True, timeout=10)
            elapsed = perf_counter_ns() - begin
            assert json.loads(result.stdout)['certified']
            trials.append({'pair': pair, 'side': side, 'elapsed_ns': elapsed,
                           'rss_kib': int(result.stderr), 'exit': result.returncode,
                           'stdout_sha256': hashlib.sha256(result.stdout).hexdigest()})
    assert len({trial['stdout_sha256'] for trial in trials}) == 1
    summary = {}
    for side in paths:
        samples = [trial for trial in trials if trial['side'] == side]
        milliseconds = [trial['elapsed_ns'] / 1e6 for trial in samples]
        summary[side] = {
            'p50_ms': statistics.median(milliseconds),
            'p95_ms': statistics.quantiles(milliseconds, n=100, method='inclusive')[94],
            'peak_rss_kib': max(trial['rss_kib'] for trial in samples),
        }
    with args.output.open('x') as stream:
        json.dump({'summary': summary, 'trials': trials, 'cpu': cpu, 'platform': platform.platform(),
                   'python': platform.python_version(),
                   'input_sha256': hashlib.sha256(args.input.read_bytes()).hexdigest()}, stream, indent=2)
        stream.write('\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
