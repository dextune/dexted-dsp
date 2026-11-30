"""Verify the frozen R31 candidate and every inherited R32 source/test/tool."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASELINE = '84d0fc5d8e0ba98f4d71b726eb66655e0d6d57f3'
FROZEN = {
    'src/dexted_dsp/experimental/matrix_tail.py':
        '0a81047cb509ceec88d1474ac4e737cfb04766114133548a828f832559090cb8',
    'tests/test_matrix_norm_bulk_squares.py':
        'e0ff6532e3b89878fc31d4bd1101b3e42f9b72711fd6366429101870895cd7ad',
}
NATIVE = Path('/workspace/scratch/784914aa7981/native-build/libdexted_dsp.so')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--compare', type=Path)
    args = parser.parse_args()
    root = args.root.resolve()

    def git(*argv):
        return subprocess.check_output(['git', '-C', str(root), *argv])

    assert git('rev-parse', 'HEAD').decode().strip() == BASELINE
    entries = []
    for row in git('ls-tree', '-rz', BASELINE, '--', 'src', 'tests', 'tools').split(b'\0'):
        if row:
            metadata, name = row.split(b'\t', 1)
            mode, kind, oid = metadata.split()
            assert kind == b'blob', (name, kind)
            entries.append((name.decode(), oid))
    result = subprocess.run(
        ['git', '-C', str(root), 'cat-file', '--batch'],
        input=b'\n'.join(oid for _, oid in entries) + b'\n',
        stdout=subprocess.PIPE, check=True,
    ).stdout
    source_map, inherited, offset = {}, [], 0
    for name, oid in entries:
        end = result.index(b'\n', offset)
        actual_oid, kind, size = result[offset:end].split()
        assert actual_oid == oid and kind == b'blob'
        start = end + 1
        end = start + int(size)
        baseline_sha = digest(result[start:end])
        assert result[end:end+1] == b'\n'
        offset = end + 1
        actual_sha = digest((root/name).read_bytes())
        assert actual_sha == FROZEN.get(name, baseline_sha), name
        source_map[name] = actual_sha
        if name not in FROZEN:
            inherited.append(name)
    assert offset == len(result)
    extra = git('ls-files', '--others', '--exclude-standard', '-z', '--',
                'src', 'tests', 'tools').decode().split('\0')
    extra = [name for name in extra if name]
    assert extra == ['tests/test_matrix_norm_bulk_squares.py'], extra
    for name in extra:
        source_map[name] = digest((root/name).read_bytes())
        assert source_map[name] == FROZEN[name]
    modified = git('diff', '--name-only', BASELINE, '--', 'src', 'tests', 'tools').decode().splitlines()
    assert modified == ['src/dexted_dsp/experimental/matrix_tail.py'], modified
    native_sha = digest(NATIVE.read_bytes())
    if args.compare:
        before = json.loads(args.compare.read_text())
        assert source_map == before['source_map'], 'source/test/tool mutation'
        assert native_sha == before['native_library']['sha256'], 'native library mutation'
    record = {
        'schema': 'dexted-dsp/frozen-source-audit/v1',
        'baseline': BASELINE,
        'root': str(root),
        'recorded_at': datetime.now(timezone.utc).isoformat(),
        'audit_script': str(Path(__file__).resolve()),
        'audit_script_sha256': digest(Path(__file__).read_bytes()),
        'audit_python': sys.executable,
        'source_map': dict(sorted(source_map.items())),
        'inherited_paths_verified': len(inherited),
        'inherited_paths': inherited,
        'frozen_candidate_paths': FROZEN,
        'native_library': {'path': str(NATIVE), 'sha256': native_sha},
        'compared_before': str(args.compare.resolve()) if args.compare else None,
        'status': 'passed',
    }
    with args.output.open('x') as stream:
        json.dump(record, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'status': 'passed', 'inherited_paths_verified': len(inherited),
                      'mapped_paths': len(source_map), 'output': str(args.output)}, sort_keys=True))


if __name__ == '__main__':
    main()
