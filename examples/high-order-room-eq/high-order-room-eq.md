# Verify 48-section room correction and active crossover cascades

**Tested library:** Dexted DSP `0.2.0` on Windows x86-64 (Python 3.10.4).

Multi-way active loudspeaker crossovers and dense room-correction pipelines routinely exceed the 32-section ceiling of expanded-polynomial verifiers (`cascade/v1` and `cascade/v2`). Expanding 48 or 64 biquads into a single cosine polynomial produces degree 96 to 128 with rapid binomial coefficient growth, while naive section-by-section peak multiplication discards cross-section frequency compensation.

Dexted DSP `0.2.0` adds `dexted-dsp/cascade-partitioned/v1` (selected automatically above 32 sections by `--engine auto`, or explicitly via `--engine partitioned`), which evaluates exact per-section quadratic Bernstein bounds over a shared dyadic cover of `[−1, 1]`. Every cover leaf bounds all 1..64 sections on the **same** subinterval, preserving cross-cascade compensation without polynomial expansion.

## Input fixture: 48-section REW pipeline with cross-stage compensation

[`room_crossover_48_rew.txt`](room_crossover_48_rew.txt) defines 48 active `PEQ` sections at 48 kHz with `Preamp: -5.0 dB`:

- **Section 1** boosts 200 Hz by `+8.0 dB` (`Q = 2.00`), which alone exceeds `1.0` even after the `−5.0 dB` preamp.
- **Sections 2–47** apply 46 alternating room-correction bands from 40 Hz to 3,557 Hz (`Q = 3.50`).
- **Section 48** attenuates 200 Hz by `−9.0 dB` (`Q = 1.80`), compensating Section 1 across the full cascade.

## Observed engine comparison (`max_gain = 1.0`)

| Engine / command | Outcome | Exit | Notes |
| --- | --- | ---: | --- |
| `check --engine legacy` | `unknown` | `3` | Expanded polynomial exceeds the 32-section v1 verifier ceiling; fails closed. |
| `check --engine hybrid` | `unknown` | `3` | Degree-96 expanded cascade exceeds the degree-64 v2 polynomial budget; fails closed. |
| `check --engine partitioned` | **`certified` & independently verified** | **`0`** | `2,089` dyadic nodes (`max_depth = 22`), serialized proof independently rechecked. |
| `verify` (detached) | `{"verified": true}` | **`0`** | Reconstructs exact rational quadratics and verifies the 1,045-leaf cover on `[0, 1]`. |
| `headroom` (`--peak-bits 10`) | `−4.300 dB .. −4.292 dB` | **`0`** | Certified whole-band peak enclosure across all 48 binary64 sections. |
| `export-cmsis --engine partitioned --fmt df2t_f32` | **`CERTIFIED_PASS`** | **`0`** | Quantizes all 48 stages to binary32 (`peak_upper_db = −4.2241 dB`), emits `ROOM_48_STATE_LEN (96U)`. |

## Run commands

```bash
# 1. Freeze canonical 48-section request, generate partitioned proof, and independently verify:
python -m dexted_dsp prepare examples/high-order-room-eq/room_crossover_48_rew.txt \
  --sample-rate 48000 --max-gain 1.0 --output room48.request.json
python -m dexted_dsp check room48.request.json --engine partitioned --output room48.proof.json
python -m dexted_dsp verify room48.request.json room48.proof.json

# 2. Export a verified 48-stage CMSIS-DSP Direct Form II Transposed float32 header:
python -m dexted_dsp export-cmsis examples/high-order-room-eq/room_crossover_48_rew.txt \
  --sample-rate 48000 --fmt df2t_f32 --symbol room_48 --no-optimize-stages \
  --engine partitioned --max-gain 1.0 --output room_48.h
```

Remove the temporary `room48.request.json`, `room48.proof.json`, and `room_48.h` files after inspection.

## Pass/fail boundaries and scope

- If `max_gain` is tightened below the true cascade peak (for example `--max-gain 0.5`, i.e. `−6.02 dB`), `check --engine partitioned` finds an exact dyadic violation witness and returns exit `1` (`condition_failed`).
- If `--max-depth` or `--max-nodes` is set too low to complete the dyadic cover, `check --engine partitioned` returns exit `3` (`unknown`) and never approves deployment.
- As with v1 and v2 proofs, certification applies to the exact transfer of represented coefficients; target floating-point or fixed-point accumulation error requires target-kernel validation.
