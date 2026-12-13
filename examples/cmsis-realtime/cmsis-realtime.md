# Stereo Q31 deployment, quality and real-time measurement

**Tested library:** Dexted DSP `0.7.0`

The example uses an original ten-band EQ at 48 kHz. It fixes postShift 1,
a 0.25 FS input cap and the reviewed Q31 coefficient digest. Run from the
repository root with an installed checkout.

## Select and measure one deployment

```bash
fixture=examples/cmsis-realtime
digest=36646e2329302175251e68339c95f5d7881c851749e07085e8e83c631d473dc0
mkdir -p build/realtime
dexted-dsp export-cmsis "$fixture/preset.txt" --policy "$fixture/policy.json" \
  --expected-coefficients-sha256 "$digest" --manifest build/realtime/eq.json
dexted-dsp verify-deployment build/realtime/eq.json --policy "$fixture/policy.json" \
  --expected-coefficients-sha256 "$digest" --output build/realtime/selected.h
dexted-dsp measure-quality build/realtime/eq.json --policy "$fixture/policy.json" \
  --reference "$fixture/preset.txt" --expected-coefficients-sha256 "$digest" \
  --max-response-error-db 0.1
```

The response threshold is an example acceptance criterion. Review the full
report before setting SNR or silence limits. The digest binds the represented
taps and shift. Keep the source reference and policy under independent control.

## Run the 48-stage room filter

Select the supplied 48 kHz REW room crossover with a 0.5 FS cap. The policy
allows shift selection. The digest pins the reviewed order, coefficients and
postShift 1. Keep the two examples in separate build directories.

```bash
fixture=examples/cmsis-realtime
room=examples/high-order-room-eq/room_crossover_48_rew.txt
digest=6eb1d21497f1affc21075b11a94c2d215ad434e563df8a6a29f4692405d335b1
mkdir -p build/room
dexted-dsp export-cmsis "$room" --policy "$fixture/room-policy.json" \
  --expected-coefficients-sha256 "$digest" --manifest build/room/room.json
dexted-dsp verify-deployment build/room/room.json --policy "$fixture/room-policy.json" \
  --expected-coefficients-sha256 "$digest" --output build/room/selected.h
```

## Optimize scalar Q31

The optional [C11 adapter](fixed_q31.h) works with an approved scalar Q31
header called `selected.h` using the default `dexted_eq` symbol. Use
`dexted_eq_reset` once on each channel and replace the call to
`dexted_eq_process` with `dexted_eq_process_fixed`. The adapter builds the
CMSIS instance from verified constants on each call. The state stays in
the caller's object across blocks. Invalid input leaves output and state
unchanged. Buffers may be identical or disjoint.

For the [board runner](board.h), put the selected directory on the include
path and define `DEXTED_EQ_FIXED_Q31`. Also define `DEXTED_EQ_ROOM_48`
when using the room filter. Compile the application and pinned Q31 kernel
with GCC `-O3 -flto -funroll-loops` and link through GCC with the same
options. Keep `ARM_MATH_LOOPUNROLL` disabled. The compiler can unroll
the approved scalar loop while the CMSIS macro selects a different source
path. The measured Cortex-M builds also used
`-U__ARM_FEATURE_DSP` and `-U__ARM_FEATURE_MVE`. Keep kernel flags local to these translation units.

For an M55 experiment, enable integer MVE access at startup and compile both
units with `-mfloat-abi=softfp -DARM_MATH_AUTOVECTORIZE` in place of the
two feature undefines, using a compatible ABI throughout. Define
`DEXTED_EQ_MVE_CHECK` alongside `DEXTED_EQ_FIXED_Q31`. This vectorizes
the input check only. The upstream MVE Q31 filter has a different rounding
path. See the [scalar and SIMD comparison](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md)
before selecting a kernel. The fixed scalar adapter is the recommended
starting point for these two Cortex-M experiments.

## POSIX host

Use a clean checkout of upstream CMSIS-DSP at commit
`d5717e454fec0337bef114a21f1d2d01d74f2701` and a C11 compiler.

```bash
python dev/tools/validation/measure_cmsis_realtime.py --cmsis-dir "$CMSIS_DSP" \
  --output build/realtime/host.json
python dev/tools/validation/measure_cmsis_realtime.py --cmsis-dir "$CMSIS_DSP" \
  --room --fixed --output build/room/host-fixed.json
```

Create the output directories first. Omit `--room` to select the ten-stage
EQ and omit `--fixed` for the original wrapper. Replace `--fixed` with
`--compare` for 12 rounds that rotate through all six orderings of the
baseline, compiler-only and fixed-adapter builds twice. Each build has one
warm-up run. The harness compares all 131,072 outputs and the full channel state
after each of 1,024 stereo blocks with the Python integer interpreter.
It separately tests timer wrap, stopped timers and the exact deadline.
The timed region contains both input scans and both scalar DF1 kernel calls.
It excludes generation, logging, audio drivers, scheduling between calls and
state comparison. It records elapsed monotonic wall time including any
preemption inside the interval. It cannot predict a particular MCU's cycles.

## Replay without a board

Follow the [Cortex-M simulation steps](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md)
to cross-build the ten-stage EQ and a 48-stage room filter. QEMU checks
every sample and state on three cores. An optional Corstone-300 run reuses
the M55 firmware and records simulated SysTick intervals. Use the physical
port below for hardware deadlines.

## Physical Cortex-M port

Build [board.h](board.h) with [meter.h](meter.h), the selected header on
the include path, your device's CMSIS-Core header and the pinned
`arm_biquad_cascade_df1_q31.c` compiled for the scalar profile. Turn off
loop unrolling and MVE kernels in every translation unit. Use a free-running
32-bit cycle counter. On devices where the DWT cycle counter is available,
enable it using your BSP before the call and confirm its frequency and that
it advances. A representative integration follows.

```c
#include "board.h"
static stereo_run measurement;
static uint32_t read_cycles(void) { return DWT->CYCCNT; }

int measure_audio(void) {
    return stereo_measure_board(&measurement, read_cycles, SystemCoreClock);
}
```

Call after clock setup, with the CPU frequency fixed. A zero return invalidates
the run. Discard any run where one block could span a full counter wrap.
The harness generates independent deterministic inputs using seeds 17 and 29.
For live audio, call `stereo_reset` once, then fill the two planar inputs and
call `stereo_step` in the audio callback. After 1,024 successful blocks,
call `stereo_p95` outside the callback. The percentile sorts the ticks in place.

Record the board, clock, compiler flags, memory placement, cache and interrupt
settings. Archive `core_hz`, `p95_cycles`, `meter.maximum`, `meter.missed`,
`meter.total`, `audio_bytes` and `measurement_bytes`. Mean processing duty is
`meter.total * 48000 / (1024 * 64 * core_hz)` using floating-point or wide
arithmetic. One deadline is 64/48000 s. A duration exactly equal to it fits.
Count stack high-water usage, DMA buffers and other firmware separately.
Run a callback soak test with real I/O before claiming deadline compliance.
