# External DSP integration

## CMSIS-DSP headers

`export-cmsis` emits Direct Form I (`q15`, `q31`, `f32`) or Direct Form II Transposed (`df2t_f32`, `df2t_f64`) coefficients after quantization and independent whole-band verification of the resulting fixed coefficient transfer. A rejected export returns a failure and preserves any existing destination. The Python API returns an empty `header_text` when `verified` is false. `raw_coefficients` continues to expose the values for inspection, and `from_cmsis_q` / `from_cmsis_float` decode exported rows back into exact `Biquad` sections.

| Format | Topology | CMSIS type | Values per stage | State per stage | Exported postShift |
| --- | --- | --- | --- | ---: | --- |
| `q15` | Direct Form I | `q15_t` | `b0, 0, b1, b2, -a1, -a2` | 4 | 0–15 |
| `q31` | Direct Form I | `q31_t` | `b0, b1, b2, -a1, -a2` | 4 | 0–30 |
| `f32` | Direct Form I | `float32_t` | `b0, b1, b2, -a1, -a2` | 4 | Unused |
| `df2t_f32` | Direct Form II Transposed | `float32_t` | `b0, b1, b2, -a1, -a2` | 2 | Unused |
| `df2t_f64` | Direct Form II Transposed | `float64_t` | `b0, b1, b2, -a1, -a2` | 2 | Unused |

The exporter starts with the smallest shift that fits ties-to-even coefficient rounding. Hardware-safe Q31 can retry larger shifts after an accumulator refusal. A pinned shift is never changed. The Q15 decoder also accepts legacy unpadded rows. Headers include `arm_math.h`, define `<SYMBOL>_STATE_LEN`, and encode floating-point coefficients as exact C99 hexadecimal literals.

For a **transfer-only** header, allocate the indicated state length and initialize it with the matching `arm_biquad_cascade_df1_init_*` or `arm_biquad_cascade_df2T_init_*` function. Check rounding, intermediate range and state behavior separately. The floating-point CMake example below follows this path.

For **scalar Q15 and Q31**, the default deployment check also covers the pinned kernel's accumulator and register bounds under a trusted input limit. Verify the bundle against the independent policy and expected coefficient digest. Use the extracted header only when `deployment_approved` is true. The legacy `_VERIFIED` macro alone can indicate transfer-only verification. See [policy and replay](../reference/cmsis-deployment.md#policy-export-and-replay).

## Scalar Q31 firmware

Generate `release.h` with the [one-stage CLI example](../reference/cli.md#deploy-scalar-q31-and-check-quality). The policy sets the symbol to `release_eq` and bounds input to ±0.5 full scale. Build the caller and the CMSIS-DSP kernel with the [pinned scalar profile](../reference/cmsis-deployment.md#arithmetic-and-runtime-contract).

```c
#include "release.h"

static release_eq_deployment eq;

void eq_init(void)
{
    release_eq_reset(&eq);
}

int eq_block(const q31_t *input, q31_t *output, uint32_t count)
{
    return release_eq_process(&eq, input, output, count);
}
```

Call `eq_init()` once before the stream starts. The object points to its own state. Keep it at a fixed address and preserve it across blocks. For stereo, use a separate instance for each channel and pass one channel at a time. Input and output may be identical or disjoint.

The C wrapper returns **1 on success**. If any sample lies outside `RELEASE_EQ_INPUT_MIN` through `RELEASE_EQ_INPUT_MAX`, it returns **0** before changing state or output. Handle this case explicitly in the callback to avoid playing stale samples. The CLI uses exit **0** for success.

For larger cascades, [compare the scalar builds](../../examples/cmsis-realtime/cmsis-realtime.md#optimize-scalar-q31) and [replay the firmware](TESTING.md#scalar-cmsis-dsp-qualification). Measure the final board with its actual clock, memory placement, interrupts and DMA before relying on a deadline.

## CamillaDSP, AutoEq, and Room EQ Wizard (REW)

Install `.[camilladsp]` for YAML. The parser follows the configured processing sample rate, channel assignment, bypass flags, reference order, and repeated filters. It supports static `Gain` in dB or linear scale with inversion and mute, `Free` biquads, and supported Q-parameter RBJ biquads. An active mixer, processor, resampler, or unsupported filter is rejected. Parametric import computes model coefficients from the configuration. A `Free` stage carries supplied coefficients directly.

When channels have different filter paths, call `check` or `headroom` with `--channel 0` or the desired zero-based channel. Automatic CamillaDSP patching requires a complete pipeline with identical channel paths and inserts an additional first Gain stage. A filter-definition fragment can be analyzed in declaration order. The verified patch output reparses the whole edited configuration before writing the file.

AutoEq and Room EQ Wizard (REW) `.txt` import supports `Preamp: <dB> dB`, REW export headers (`Filter Settings file`, `Room EQ V...`, `Dated:`, `Notes:`, `Equaliser:`), unused `Filter N: ON None` slots, disabled `OFF` lines, and active RBJ filter types `PK`/`PEQ`, `LSC`/`LS`, `HSC`/`HS`, `LP`/`LPQ`, `HP`/`HPQ`, `NO`/`NOTCH`, `AP`/`ALLPASS`, and `BP`/`BANDPASS`. Unsupported active commands (`GraphicEQ`, `Include`, `Channel`, `Convolution`, `BW Oct`), duplicate `Preamp` lines, and partially parsed filters fail closed with exit 2. AutoEq/REW patching replaces or inserts the `Preamp` line after computing attenuation on the underlying filters and verifies the serialized decimal result.

The gain policy applies to the modeled whole-band transfer. The [BIBO enclosure](../research/proofs/bibo-l1.md) covers arbitrary bounded inputs under exact zero-state arithmetic. Actual devices can add resampling, dynamic volume, numeric error, or clipping outside the coefficient model.

## Downstream build and repository gates

Consumer firmware and audio projects can enforce verified filter generation at build or commit time. Require exit code `0` on every step; exit `1` (mathematical rejection), `2` (invalid input), and `3` (inconclusive/budget-limited) must all stop deployment.

### CMake firmware header gate

```cmake
find_package(Python3 REQUIRED COMPONENTS Interpreter)

set(EQ_PRESET "${CMAKE_CURRENT_SOURCE_DIR}/dsp/room_eq.txt")
set(EQ_HEADER "${CMAKE_CURRENT_BINARY_DIR}/generated/room_eq.h")

add_custom_command(
    OUTPUT "${EQ_HEADER}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${CMAKE_CURRENT_BINARY_DIR}/generated"
    COMMAND "${Python3_EXECUTABLE}" -m dexted_dsp export-cmsis "${EQ_PRESET}"
            --sample-rate 48000
            --fmt df2t_f32
            --symbol room_eq
            --safe-preamp
            --max-gain 1.0
            --output "${EQ_HEADER}"
    DEPENDS "${EQ_PRESET}"
    COMMENT "Quantizing and proving CMSIS-DSP DF2T biquad cascade"
    VERBATIM
)
add_custom_target(verify_eq_headers DEPENDS "${EQ_HEADER}")
```

### Makefile request and detached proof gate

```makefile
.PHONY: verify-eq
verify-eq: build/eq.proof.json
	python3 -m dexted_dsp verify build/eq.request.json build/eq.proof.json

build/eq.request.json: dsp/sos.json
	@mkdir -p build
	python3 -m dexted_dsp prepare dsp/sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output build/eq.request.json

build/eq.proof.json: build/eq.request.json
	python3 -m dexted_dsp check build/eq.request.json --output build/eq.proof.json
```

### `pre-commit` local hook for tracked EQ presets

Install the package in the hook's Python environment. This POSIX hook checks each selected preset separately and stops on the first failure.

```yaml
repos:
  - repo: local
    hooks:
      - id: dexted-dsp-eq-gate
        name: Verify tracked EQ presets under 0 dBFS ceiling
        entry: >-
          sh -ec 'for preset do
            python -m dexted_dsp check --sample-rate 48000 --max-gain 1.0 "$preset";
          done' --
        language: system
        files: ^dsp/.*\.(txt|yml|yaml|json)$
```

[Arm CMSIS-DSP Direct Form I](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF1.html) · [Arm CMSIS-DSP Direct Form II Transposed](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF2T.html) · [CamillaDSP v3.0.1 source](https://github.com/HEnquist/camilladsp/tree/v3.0.1) · [Equalizer APO reference](https://sourceforge.net/p/equalizerapo/wiki/Configuration%20reference/)
