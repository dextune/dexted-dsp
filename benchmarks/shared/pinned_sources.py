"""Validate current or explicitly pinned pre-layout benchmark source bytes."""
import hashlib
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
LAYOUT_ARCHIVE = ROOT / "benchmarks/archive/layout-20261201"


def matches_source(path, expected, *, archived=False, revision=None):
    """Compare a source digest; consult the exact recorded Git blob only for archives.

    Source-only distributions may have no Git objects. The original revision
    (or exact legacy snapshot) is needed for migrated paths in that case.
    An archive match never asserts that the live checkout still has the bytes.
    """
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts:
        return False
    target = ROOT / relative
    if target.resolve().is_relative_to(ROOT) and target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
        return True
    if not archived:
        return False
    pinned = LAYOUT_ARCHIVE / (relative.as_posix() + ".frozen")
    if (pinned.resolve().is_relative_to(LAYOUT_ARCHIVE) and pinned.is_file()
            and hashlib.sha256(pinned.read_bytes()).hexdigest() == expected):
        return True
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        return False
    try:
        blob = subprocess.run(
            ["git", "cat-file", "blob", f"{revision}:{relative.as_posix()}"],
            cwd=ROOT, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return False
    return hashlib.sha256(blob).hexdigest() == expected


def matches_competitive_driver(path, expected, *, archived=False, revision=None):
    """Authenticate the current driver or its explicitly pinned old path."""
    if matches_source(path, expected, archived=archived, revision=revision):
        return True
    prefix = "benchmarks/competitive/runners/"
    if not archived or not path.startswith(prefix):
        return False
    legacy = "benchmarks/competitive/" + path[len(prefix):]
    return matches_source(legacy, expected, archived=True, revision=revision)
