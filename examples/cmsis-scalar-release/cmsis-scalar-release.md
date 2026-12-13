# Verify a CMSIS-DSP firmware candidate

**Tested library:** Dexted DSP `0.7.0`

This workflow checks a one-stage Q31 preset under a trusted scalar policy with input magnitude at most one half of full scale. It verifies the expected represented-coefficient digest, extracts the exact approved header, and optionally replays the linked firmware on Cortex-M4, M7, and M55 in QEMU.

Run from the repository root after installing Dexted DSP.

```bash
example=examples/cmsis-scalar-release
work=$(mktemp -d)
expected=$(cat "$example/expected-coefficients.sha256")

dexted-dsp export-cmsis "$example/preset.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --manifest "$work/release.json"
dexted-dsp verify-deployment "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --output "$work/release.h"
```

The policy and hash are committed independently of the generated bundle. Keep the corresponding production pins in the firmware release configuration. The release build consumes the header returned by verification. Review quantization or ordering changes before approving a new coefficient digest.

With the Arm bare-metal GCC toolchain, newlib headers, `qemu-system-arm`, and clean upstream checkouts at the pins in the [testing guide](../../docs/guides/TESTING.md#scalar-cmsis-dsp-qualification), set `CMSIS_DSP` and `CMSIS_CORE` to those Git roots. Adjust the newlib path and run in the same shell as the export.

```bash
python dev/tools/validation/verify_cortex_m_cmsis.py \
  --cmsis-dir "$CMSIS_DSP" --core-dir "$CMSIS_CORE" --newlib-include /usr/include/newlib \
  --deployment-bundle "$work/release.json" --deployment-policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --receipt-dir "$work/receipts"
```

The harness compiles the exact verified header with the checked scalar kernel objects. The per-board receipt records sources, build command and tool identities, object and linker map hashes, the ELF, and successful sample/state parity for the executed firmware. Use the same build contract in the downstream project. See the [deployment reference](../../docs/reference/cmsis-deployment.md) for input, state, and hardware scope.

The 0.7.0 wheel replayed this preset and nine built-in fixtures on each of
M4, M7 and M55 in QEMU. For larger filters, see the [stereo Q31
workflow](../cmsis-realtime/cmsis-realtime.md) and its [timing and SIMD
results](../../validation/runs/release/20261213-130044-cortex-m-q31-070/README.md).
