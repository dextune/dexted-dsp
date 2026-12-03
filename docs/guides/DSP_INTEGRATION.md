# External DSP integration

## CMSIS-DSP headers

`export-cmsis` emits Direct Form I coefficients after quantization and independent whole-band verification of the resulting fixed coefficient transfer. A rejected export returns a failure and preserves any existing destination. The Python API returns an empty `header_text` when `verified` is false. `raw_coefficients` continues to expose the values for inspection.

| Format | CMSIS type | Values per stage | Exported postShift |
| --- | --- | --- | --- |
| Q15 | `q15_t` | `b0, 0, b1, b2, -a1, -a2` | 0–15 |
| Q31 | `q31_t` | `b0, b1, b2, -a1, -a2` | 0–30 |
| F32 | `float32_t` | `b0, b1, b2, -a1, -a2` | Unused |

Fixed-point shifts are chosen from the ranges above. The exporter chooses the smallest shift for which rounding to nearest, ties to even fits every coefficient, or rejects an unrepresentable explicit shift. The Q15 decoder also accepts legacy unpadded rows for existing callers. Headers include `arm_math.h`, use exact C99 hexadecimal float literals, and bind the actual coefficient layout and postShift by SHA-256. Use four zero-initialized state values per stage through the corresponding CMSIS initialization function. The recorded run covers host scalar kernels and C99/C++20 consumers. Check the Arm-specific DSP/MVE kernels and deployed input range on the target when evaluating overflow, saturation, or fixed-point feedback effects.

The exporter uses the default v1 independent checker, which can approve up to 32 sections. `export-cmsis` reports the result in `verification_status`. Exit 1 indicates a mathematical failure. Exit 3 indicates an inconclusive or resource-limited check. Both preserve an existing output file. A build must require exit 0 and check the intended header identity.

## CamillaDSP and AutoEq

Install `./src/python[camilladsp]` for YAML. The parser follows the configured processing sample rate, channel assignment, bypass flags, reference order, and repeated filters. It supports static `Gain` in dB or linear scale with inversion and mute, `Free` biquads, and supported Q-parameter RBJ biquads. An active mixer, processor, resampler, or unsupported filter is rejected. Parametric import computes model coefficients from the configuration. A `Free` stage carries supplied coefficients directly.

When channels have different filter paths, call `check` or `headroom` with `--channel 0` or the desired zero-based channel. Automatic CamillaDSP patching requires a complete pipeline with identical channel paths and inserts an additional first Gain stage. A filter-definition fragment can be analyzed in declaration order. The verified patch output reparses the whole edited configuration before writing the file.

AutoEq import supports the documented parametric EQ subset. Unsupported active commands, duplicate Preamp commands, and partially parsed filters are errors. AutoEq patching replaces the Preamp value after computing attenuation on the underlying filters and verifies the serialized decimal result.

The gain policy applies to the modeled whole-band transfer. The [BIBO enclosure](../research/proofs/bibo-l1.md) covers arbitrary bounded inputs under exact zero-state arithmetic. Actual devices can add resampling, dynamic volume, numeric error, or clipping outside the coefficient model.

[Arm CMSIS-DSP Direct Form I](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF1.html) · [CamillaDSP v3.0.1 source](https://github.com/HEnquist/camilladsp/tree/v3.0.1) · [Equalizer APO reference](https://sourceforge.net/p/equalizerapo/wiki/Configuration%20reference/)
