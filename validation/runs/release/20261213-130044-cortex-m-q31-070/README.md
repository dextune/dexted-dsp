# Dexted DSP 0.7.0 fixed Q31 and SIMD comparison

Use the [fixed Q31 adapter](../../../../examples/cmsis-realtime/fixed_q31.h)
to try the 48-stage room filter on Cortex-M. In the M55 model, the adapter
and GCC options reduced p95 by 45.2% at the 100 MHz setting. At that setting
the model went from missing all 1,024 deadlines to missing none.
The upstream Helium Q31 filter failed scalar equivalence.

## Scalar builds

Each filter ran 1,024 blocks of 64 frames at 48 kHz. A block has 1,333.33 µs.
Inputs were planar Q31, seeded independently with 17 and 29 and bounded by
0.25 FS. The 10-stage policy caps input at 0.25 FS and the 48-stage policy
at 0.5 FS. Both selected postShift 1.

| Stages | Model setting | Baseline p95 µs | GCC flags p95 µs | Fixed adapter p95 µs | Fixed budget used | Late blocks across the three builds |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 100 MHz | 375.64 | 272.71 | 212.11 | 15.9% | 0 / 0 / 0 |
| 10 | 160 MHz | 234.71 | 170.41 | 132.52 | 9.9% | 0 / 0 / 0 |
| 48 | 100 MHz | 1,757.33 | 1,270.28 | 963.20 | 72.2% | 1,024 / 0 / 0 |
| 48 | 160 MHz | 1,098.28 | 793.91 | 602.00 | 45.2% | 0 / 0 / 0 |

The baseline uses GCC 14.2.1 at `-O2`. The compiler build uses
`-O3 -flto -funroll-loops`. The fixed build adds an immutable per-call
instance with the same taps, shift, stage count and persistent state buffer.
The adapter alone reduced p95 by 24.2% relative to the compiler build for
48 stages at 100 MHz. The two builds use the same upstream scalar C kernel.
The resulting 370 µs of model margin excludes audio I/O, interrupts and DMA.

The [stereo report](stereo.json) includes tool versions, options, reference
and ELF hashes, model tick histograms and maximum intervals. A SysTick
measurement spans both channel calls and input validation. Input generation
and semihosted logging occur outside it. The runner takes nearest-rank
p95 and counts late blocks using integer cross multiplication. These are
functional model intervals. Physical board timing is unmeasured.

For each build and filter, QEMU checked 131,072 samples and 2,048 complete
channel states on M4, M7 and M55. The M55 ELF ran on the Corstone-300 FVP at
both clock settings. The fixed builds also checked lengths 0 through 64,
in-place operation, exact cap values and positive and negative violations
in every lane. Invalid calls preserved the output and running state.

A fourth M55 build uses Helium to check input bounds and retains the scalar
recurrence. Disassembly includes `vminv.s32` and `vmaxv.s32`. It matched
every output and state. We excluded its timing from the table. For the same
48-stage block, the model reported about 2.76 million ticks at 100 MHz
and 1.77 million at 160 MHz. The raw histograms are retained for diagnosis.
Do not use them to rank vector performance.

## Upstream SIMD arithmetic

The [differential audit](simd.json) calls the upstream kernels directly
on raw fixtures in a separate test program. It verifies each scalar source
bundle, checks the selected instructions and compares the output and
every state word with the integer reference. The test uses independent
zeroed channel histories and 64-frame blocks. Input and output arrays have
eight accessible elements of padding on each side for vector loads. Guards
detect writes beyond the output. These experiments grant no deployment
approval to a different arithmetic profile.

| Kernel | Cases | Result |
| --- | --- | --- |
| Q15 DSP, `smlald` | Endpoints, INT_MIN feedback, three-stage cascade, postShift 15 | All four matched on M4, M7, M55 |
| Q15 Helium, `vmlalv.s16` | Same four, 16 stereo blocks each | All matched on M55 |
| Q31 Helium, `vrmlalvh.s32` | 10 stages, 1,024 blocks | All samples and states matched |
| Q31 Helium | One-tap boundary, 16 blocks | Two outputs differed by one LSB |
| Q31 Helium | 48 stages, 1,024 blocks | 45,006 output samples and 68,325 state words differed |

With raw `b0 = 536870913`, other taps zero, postShift 0 and input `-4`,
the product is −2,147,483,652. An arithmetic shift by 31 yields −2.
The MVE kernel returned −1. This is a negative control for the test suite.
For the room preset the first output difference occurred at zero-based
block 389, channel 0, offset 26. The scalar result was −101586098 and
the MVE result was −101586097. The peak absolute difference was 919 Q31
units. This establishes a difference in arithmetic. Audibility was not tested.

## Host comparison

Two series used Linux x86-64 and GCC 14.2.0. Each variant ran once to warm
up and 12 more times, with all six execution orders repeated twice.
The comparison checked every trace against the same integer reference.
The table shows the median of each trial's p95, in microseconds.

| Series | Host baseline at -O3 | Add LTO and loop unrolling | Add fixed adapter |
| --- | ---: | ---: | ---: |
| [Pilot](host-pilot.json) | 14.34 | 24.51 | 14.96 |
| [Repeat](host.json) | 14.11 | 12.87 | 13.11 |

Both series used a shared host, including scheduling delays. The relative
order changed between runs and every variant had late blocks. There is
no consistent desktop speedup in these data. The pilot records nanoseconds,
the repeat microseconds. The desktop default remains unchanged.

## Reproduce

Install the checkout and use the clean CMSIS-DSP and CMSIS-Core commits
recorded in [stereo.json](stereo.json). Follow the [previous setup](../20261213-124000-cortex-m-070/README.md)
for the Arm compiler, QEMU and optional FVP. The functional SIMD audit uses
the model's default synchronization. Only the timed stereo comparison
overrides it. Omit both `--fvp` arguments to run with QEMU alone.

```bash
set -eu
mkdir -p build/arm
python dev/tools/validation/verify_cortex_m_stereo.py --compare \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --fvp "$FVP" --output build/arm/stereo.json
python dev/tools/validation/verify_cortex_m_simd.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --fvp "$FVP" --output build/arm/simd.json
python dev/tools/validation/measure_cmsis_realtime.py --room --compare \
  --cmsis-dir "$CMSIS_DSP" --output build/arm/host.json
```

The [manifest](manifest.json) records the library base and SHA-256 digests
of the validation sources and artifacts. See the [firmware workflow](../../../../examples/cmsis-realtime/cmsis-realtime.md)
to build the 48-stage header and measure a physical callback.
