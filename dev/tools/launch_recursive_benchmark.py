#!/usr/bin/env python3
"""Run the unchanged benchmark command with a durable observed exit receipt.

The launcher does not modify environment, affinity, resources, inputs, timing,
warmups or repetitions. It waits for the child and records its actual status.
Existing logs and receipts are never overwritten.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def stamp():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--log', required=True, type=Path)
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command:
        parser.error('a child command is required')
    receipt, log = args.receipt.resolve(), args.log.resolve()
    if receipt == log or receipt.exists() or log.exists():
        parser.error('receipt and log must be distinct new paths')
    receipt.parent.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    wrapper = Path(__file__).resolve()
    record = {
        'schema': 'dexted-dsp/observed-launcher/v1',
        'argv': command,
        'cwd': str(Path.cwd()),
        'wrapper': str(wrapper),
        'wrapper_sha256_before': digest(wrapper),
        'launcher_python': sys.executable,
        'started_at': stamp(),
        'status': 'starting',
        'exit_status': None,
    }
    with receipt.open('x') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')
    status = None
    try:
        with log.open('x') as stream:
            result = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT)
        status = result.returncode
        record['exit_status'] = status
        record['status'] = 'finished'
    except OSError as error:
        record['status'] = 'launcher_error'
        record['launcher_error'] = str(error)
    finally:
        record['completed_at'] = stamp()
        record['wrapper_sha256_after'] = digest(wrapper)
        if log.exists():
            record['log_sha256'] = digest(log)
        receipt.write_text(json.dumps(record, indent=2, sort_keys=True)+'\n')
    print(json.dumps({'receipt': str(receipt), 'status': record['status'],
                      'observed_child_exit_status': status}, sort_keys=True))
    return (status if status >= 0 else 128-status) if status is not None else 127


if __name__ == '__main__':
    raise SystemExit(main())
