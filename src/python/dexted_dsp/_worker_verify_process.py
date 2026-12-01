"""Preserve the legacy private worker launcher and module identity."""
import sys

from .runtime import _worker_verify_process as _implementation

if __name__ == '__main__':
    raise SystemExit(_implementation._verification_main(sys.argv[1:]))

sys.modules[__name__] = _implementation
