# Dexted DSP 0.7.0 Cortex-M simulation

The 10-stage and 48-stage stereo filters matched the integer reference on all
three QEMU targets and on the Corstone-300 model. The 48-stage case exceeded
the 64-frame budget at the 100 MHz model setting. At 160 MHz its p95 left
235 µs for all other work in the model. Measure the complete callback on
the target board before choosing a clock rate or declaring real-time support.

## Results

The [firmware checks](firmware.json) used scalar CMSIS-DSP DF1 with four Q15
fixtures, five Q31 fixtures and the 0.7.0 ten-band Q31 deployment. Each test
ran 127 samples at block sizes 1, 3, 7, 31, 64 and 127 and checked state at
every boundary. All ten passed on M4 (MPS2-AN386), M7 (MPS2-AN500) and M55
(MPS3-AN547). The same M55 ELF passed on the Corstone SSE-300 FVP.

The external ten-stage fixture originally failed to link with GCC 14.2.1
and `-nostdlib`. The compiler emitted calls to `memcpy` for local reference
arrays. The harness now keeps those arrays in static read-only storage.
The deployment header and upstream kernels are unchanged.

The [stereo capture](stereo.json) compared 131,072 Q31 output samples and
2,048 complete channel states per filter per run. Both start from zero
with independent deterministic sequences (seeds 17 and 29, −0.25 to
less than +0.25 FS). The ten-stage input cap is 0.25 FS and the room
filter cap is 0.5 FS. The M55 ELF for each filter was identical across
QEMU and both FVP settings. QEMU contributes functional checks only.

| Stages | M55 model setting | p95 µs | Max µs | p95 share of budget | Late blocks / 1,024 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10 | 100 MHz | 375.64 | 375.64 | 28.2% | 0 |
| 10 | 160 MHz | 234.71 | 234.71 | 17.6% | 0 |
| 48 | 100 MHz | 1,757.33 | 1,757.34 | 131.8% | 1,024 |
| 48 | 160 MHz | 1,098.28 | 1,098.30 | 82.4% | 0 |

The budget is 64 frames at 48 kHz (1,333.33 µs). The firmware reads
SysTick around both planar channel calls, including input validation.
The runner uses nearest-rank p95 and counts a miss when
`ticks × 48000 > core_hz × 64`. Input generation and capture writes
occur outside the timed interval. The table uses simulated ticks and
the selected model clock. Fast Models provide functional simulation.
The timing depends on synchronization and model settings. No physical
cycles, DMA, audio I/O, interrupt contention or board cache effects
were measured. DSP-extension and MVE kernels remain outside this profile.

## Reproduce from the repository root

Install this checkout and put Arm GNU tools and QEMU on PATH. Set
`CMSIS_DSP` and `CMSIS_CORE` to clean Git checkouts at the two commits in
[stereo.json](stereo.json). This run used GCC 14.2.1, QEMU 10.0.13 and
Fast Models 11.15.24. Set `FVP` to the locally installed
`FVP_Corstone_SSE-300_Ethos-U55` executable. For QEMU alone, skip the
direct FVP command and omit `--fvp "$FVP"` from the stereo run.
Adjust the newlib header path for the toolchain.

```bash
set -eu
mkdir -p build/arm
fixture=examples/cmsis-realtime
digest=36646e2329302175251e68339c95f5d7881c851749e07085e8e83c631d473dc0
python -m dexted_dsp export-cmsis "$fixture/preset.txt" --policy "$fixture/policy.json" \
  --expected-coefficients-sha256 "$digest" --manifest build/arm/eq.json
python dev/tools/validation/verify_cortex_m_cmsis.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --deployment-bundle build/arm/eq.json --deployment-policy "$fixture/policy.json" \
  --expected-coefficients-sha256 "$digest" --receipt-dir build/arm/matrix
"$FVP" -C mps3_board.visualisation.disable-visualisation=1 \
  -C mps3_board.visualisation.rate_limit-enable=0 -C cpu0.semihosting-enable=1 \
  -C mps3_board.telnetterminal0.start_telnet=0 -C mps3_board.telnetterminal1.start_telnet=0 \
  -C mps3_board.telnetterminal2.start_telnet=0 -C mps3_board.telnetterminal5.start_telnet=0 \
  --stat --timelimit 90 -a build/arm/matrix/mps3-an547/mps3-an547.elf
python dev/tools/validation/verify_cortex_m_stereo.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --fvp "$FVP" --output build/arm/stereo.json
```

The [manifest](manifest.json) pins the library base, harness files and
reports. See the [host run](../20261213-120939-practical-070/README.md)
for export latency and the [board example](../../../../examples/cmsis-realtime/cmsis-realtime.md)
for physical measurement.
