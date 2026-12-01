"""Private subprocess launcher for the supervised public worker API."""
import sys

from dexted_dsp.runtime.worker import _child_main

if __name__ == '__main__':
    raise SystemExit(_child_main(sys.argv[1:]))
