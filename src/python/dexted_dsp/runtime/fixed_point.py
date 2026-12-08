"""Executable integer reference for the pinned scalar CMSIS DF1 profiles."""
from __future__ import annotations

from dataclasses import dataclass

from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy


@dataclass(frozen=True, slots=True)
class ScalarDf1Fault:
    sample: int
    stage: int
    position: str
    value: int
    minimum: int
    maximum: int


@dataclass(frozen=True, slots=True)
class ScalarDf1Replay:
    samples: tuple[int, ...]
    states: tuple[tuple[int, ...], ...]
    fault: ScalarDf1Fault | None = None


def replay_scalar_df1(rows, shift, samples, policy: CmsisDeploymentPolicy, *,
                      state: tuple[tuple[int, ...], ...] | None = None) -> ScalarDf1Replay:
    """Replay zero or explicitly supplied state, stopping at the first out-of-range operation.

    Discard the partially computed sample on fault. A signed Q31 accumulator
    overflow has no portable C result to compare against.
    """
    profile = policy.profile
    profile.check_shift(shift)
    taps = tuple(profile.taps(row) for row in rows)
    if not 1 <= len(taps) <= 64:
        raise ValueError('invalid number of DF1 stages')
    lo, hi = -profile.full_scale, profile.full_scale - 1
    states = [(0, 0, 0, 0) for _ in taps] if state is None else list(state)
    if len(states) != len(taps) or any(
        len(registers) != 4 or any(type(v) is not int or not lo <= v <= hi for v in registers)
        for registers in states
    ):
        raise ValueError('invalid DF1 state')
    outputs: list[int] = []
    left, right = policy.input_limits
    shift_right = profile.fractional_bits - shift

    def failed(n, stage, position, value, minimum, maximum):
        return ScalarDf1Replay(tuple(outputs), tuple(states),
                               ScalarDf1Fault(n, stage, position, value, minimum, maximum))

    for n, x in enumerate(samples):
        if type(x) is not int or not left <= x <= right:
            return failed(n, 0, 'input', x, left, right)
        pending = []
        for stage, (row, (x1, x2, y1, y2)) in enumerate(zip(taps, states), 1):
            acc = 0
            for step, (tap, value) in enumerate(zip(row, (x, x1, x2, y1, y2)), 1):
                acc += tap * value
                if not -(1 << 63) <= acc < (1 << 63):
                    return failed(n, stage, f'mac_{step}', acc, -(1 << 63), (1 << 63) - 1)
            y = acc >> shift_right
            if not -(1 << 31) <= y < (1 << 31):
                return failed(n, stage, 'int32_narrowing', y, -(1 << 31), (1 << 31) - 1)
            if not lo <= y <= hi:
                return failed(n, stage, 'output_register', y, lo, hi)
            pending.append((x, x1, y, y1))
            x = y
        states = pending
        outputs.append(x)
    return ScalarDf1Replay(tuple(outputs), tuple(states))
