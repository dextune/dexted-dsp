"""Validate current or explicitly pinned pre-layout benchmark source bytes."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAYOUT_ARCHIVE = ROOT / "benchmarks/archive/layout-20261201"


def matches_source(path, expected, *, archived=False):
    """An archive match proves old bytes only, never current source identity."""
    relative = Path(path)
    if relative.is_absolute() or ".." in relative.parts:
        return False
    target = ROOT / relative
    if target.resolve().is_relative_to(ROOT) and target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == expected:
        return True
    if not archived:
        return False
    pinned = LAYOUT_ARCHIVE / (relative.as_posix() + ".frozen")
    return pinned.resolve().is_relative_to(LAYOUT_ARCHIVE) and pinned.is_file() and hashlib.sha256(pinned.read_bytes()).hexdigest() == expected
