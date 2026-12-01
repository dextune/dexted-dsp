"""Preserve the legacy private worker launcher and module identity."""
import sys

from .runtime import _worker_process as _implementation

if __name__ == '__main__':
    raise SystemExit(_implementation._child_main(sys.argv[1:]))

sys.modules[__name__] = _implementation
