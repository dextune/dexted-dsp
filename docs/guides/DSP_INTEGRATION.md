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

The exporter begins with the smallest shift that fits ties-to-even coefficient rounding. Hardware-safe Q31 can retry larger shifts after an accumulator refusal. A pinned shift is never changed. The Q15 decoder also accepts legacy unpadded rows for existing callers. Headers include `arm_math.h`, emit `#define <SYMBOL>_STATE_LEN` (`4 * numStages` for DF1, `2 * numStages` for DF2T), use exact C99 hexadecimal float literals (`float32_t` with `f` suffix, `float64_t` without suffix), and bind the topology, coefficient layout, and `postShift` by domain-separated SHA-256. Zero-initialize `<SYMBOL>_STATE_LEN` state elements through the matching `arm_biquad_cascade_df1_init_*` or `arm_biquad_cascade_df2T_init_*` function. Check Arm DSP/Helium (MVE) kernels and deployed input range on the target when evaluating overflow, saturation, or fixed-point feedback effects.

The exporter uses `--engine auto` by default (`dexted-dsp/cascade/v1` for 1–32 sections and `dexted-dsp/cascade-partitioned/v1` for 33–64 sections), and optionally balances intermediate section dynamic range via `scale_stage_gains=True` (`--scale-gains`). Use `analyze_fixed_point` (`dexted-dsp fixed-point-audit`) to compute exact rational Parseval $L_2$ output quantization noise (dBFS), required accumulator guard bits, and zero-input granular limit-cycle bounds before deploying `q15` or `q31` Direct Form I cascades. `export-cmsis` reports the verification verdict in `verification_status`. Exit 1 indicates a mathematical failure. Exit 3 indicates an inconclusive or resource-limited check. Both preserve an existing output file. A build must require exit 0 and check the intended header identity.

Fixed-point exports default to the pinned scalar hardware-safe profile. Use [the scalar deployment contract](../reference/cmsis-deployment.md) for trusted policy creation, separate proof replay, and header extraction. The examples below using floating-point kernels retain transfer-only verification.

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

### POSIX Makefile request + detached proof gate

```makefile
build/eq.request.json build/eq.proof.json: dsp/sos.json
	@mkdir -p build
	python3 -m dexted_dsp prepare dsp/sos.json --sample-rate 48000 --precision float32 --max-gain 1.0 --output build/eq.request.json
	python3 -m dexted_dsp check build/eq.request.json --output build/eq.proof.json
	python3 -m dexted_dsp verify build/eq.request.json build/eq.proof.json
```

### `pre-commit` local hook for tracked EQ presets

```yaml
repos:
  - repo: local
    hooks:
      - id: dexted-dsp-eq-gate
        name: Verify tracked EQ presets under 0 dBFS ceiling
        entry: python -m dexted_dsp check --sample-rate 48000 --max-gain 1.0
        language: system
        files: ^dsp/.*\.(txt|yml|yaml|json)$
```

[Arm CMSIS-DSP Direct Form I](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF1.html) · [Arm CMSIS-DSP Direct Form II Transposed](https://arm-software.github.io/CMSIS-DSP/latest/group__BiquadCascadeDF2T.html) · [CamillaDSP v3.0.1 source](https://github.com/HEnquist/camilladsp/tree/v3.0.1) · [Equalizer APO reference](https://sourceforge.net/p/equalizerapo/wiki/Configuration%20reference/)
