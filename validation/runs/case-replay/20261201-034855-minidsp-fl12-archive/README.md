# miniDSP FL12 historical driver replay

The [case guide](../../../minidsp_fl12/README.md) had pointed readers at a
driver written for the old repository layout. A fresh detached checkout of
the public case commit `00f2ffc3fc49c103fc0b75459712aab22d474c36` reproduces its
results without altering the archive or using current-layout compatibility
wrappers. The original report records a different engine revision; this replay
tested the documented, publicly reachable case commit, not the original run's
engine revision and not current main.

The frozen input and driver match byte-for-byte. The CLI, exact SymPy oracle,
and C++20 agree on **pass / fail / pass**; both positive CLI proofs verify.
All 12 numerical observations match the [original report](../../../minidsp_fl12/results-20261129.json)
exactly on this host. No device was tested, no timings were collected, and
this is not a new mathematical research checkpoint.

After using the dependencies and historical checkout in the
[case guide](../../../minidsp_fl12/README.md#reproduce), run:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 taskset -c 0 \
  python validation/minidsp_fl12/reproduce.py --cxx g++ \
  --boost-include /path/to/boost/include --output /tmp/fl12-replay.json
```

Adjust the affinity to an allowed CPU on the host, and omit the Boost include
switch when the headers are on the default compiler search path. Choose a new
output filename. The historical check ran with Python 3.13.5.

[Raw replay output](raw.json) · [Check notes](checks.log) · [Run manifest](manifest.json)
