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

## POSIX host

Use a clean checkout of upstream CMSIS-DSP at commit
`d5717e454fec0337bef114a21f1d2d01d74f2701` and a C11 compiler.

```bash
python dev/tools/validation/measure_cmsis_realtime.py --cmsis-dir "$CMSIS_DSP" \
  --output build/realtime/host.json
```

The harness compares all 131,072 output samples and the full channel state
after each of 1,024 stereo blocks with the Python integer interpreter.
It separately tests timer wrap, stopped timers and the exact deadline.
The timed region contains both input scans and both scalar DF1 kernel calls.
It excludes generation, logging, audio drivers, scheduling between calls and
state comparison. It records elapsed monotonic wall time including any
preemption inside the interval. It cannot predict a particular MCU's cycles.

## Replay without a board

Follow the [Cortex-M simulation steps](../../validation/runs/release/20261213-124000-cortex-m-070/README.md)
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
