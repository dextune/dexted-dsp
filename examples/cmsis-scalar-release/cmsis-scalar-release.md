# Verify a CMSIS-DSP firmware candidate

**Tested library:** Dexted DSP `0.5.1`

This workflow checks a one-stage Q31 preset under a trusted scalar policy with input magnitude at most one half of full scale. It verifies the expected represented-coefficient digest, extracts the exact approved header, and optionally replays the linked firmware on Cortex-M4, M7, and M55 in QEMU.

Run from the repository root after installing Dexted DSP.

```bash
example=examples/cmsis-scalar-release
work=$(mktemp -d)
expected=$(cat "$example/expected-coefficients.sha256")

dexted-dsp export-cmsis "$example/preset.json" --policy "$example/policy.json" \
  --manifest "$work/release.json"
dexted-dsp verify-deployment "$work/release.json" --policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --output "$work/release.h"
```

The policy and hash are committed independently of the generated bundle. Keep the corresponding production pins in the firmware release configuration. The release build consumes the header returned by verification. Review quantization or ordering changes before approving a new coefficient digest.

With the Arm bare-metal GCC toolchain, newlib headers, `qemu-system-arm`, and clean upstream checkouts at the pins in the [testing guide](../../docs/guides/TESTING.md), run:

```bash
python dev/tools/validation/verify_cortex_m_cmsis.py \
  --cmsis-dir /path/to/cmsis-dsp --core-dir /path/to/cmsis-core \
  --deployment-bundle "$work/release.json" --deployment-policy "$example/policy.json" \
  --expected-coefficients-sha256 "$expected" --receipt-dir "$work/receipts"
```

The harness compiles the exact verified header with the checked scalar kernel objects. The per-board receipt records sources, build command and tool identities, object and linker map hashes, the ELF, and successful sample/state parity for the executed firmware. Use the same build contract in the downstream project. See the [deployment reference](../../docs/reference/cmsis-deployment.md) for input, state, and hardware scope.
