"""Common coefficient construction for supported parametric EQ formats."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from dexted_dsp.filters.model import Biquad, finite_float, positive_gamma


@dataclass(frozen=True, slots=True)
class ParsedFilterInput:
    """Normalized filter cascade parsed from an external DSP format."""
    format: str
    sections: tuple[Biquad, ...]
    precision: str
    sample_rate_hz: float | None
    preamp_db: float | None = None
    max_gain: float = 1.0
    channel: int | None = None
    kind: str = 'cascade'
    gain_declared: bool = False


def _rbj_biquad(
    filter_type: str,
    fc: float,
    fs: float,
    *,
    gain_db: float = 0.0,
    q: float = 0.7071067811865476,
    precision: str = 'float64',
) -> Biquad:
    """Compute RBJ Audio EQ Cookbook biquad coefficients normalized by a0."""
    fc = positive_gamma(fc)
    fs = positive_gamma(fs)
    q = positive_gamma(q)
    gain_db = finite_float(gain_db)
    if fc >= 0.5 * fs:
        raise ValueError(f'center frequency {fc} Hz must be below Nyquist ({0.5 * fs} Hz)')

    w0 = 2.0 * math.pi * fc / fs
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / (2.0 * q)
    a_amp = 10.0 ** (gain_db / 40.0)

    ft = filter_type.upper()
    if ft in ('PK', 'PEQ', 'PEAKING'):
        b0 = 1.0 + alpha * a_amp
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * a_amp
        a0 = 1.0 + alpha / a_amp
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / a_amp
    elif ft in ('LSC', 'LS', 'LOWSHELF'):
        sqrt_a = math.sqrt(a_amp)
        two_sqrt_a_alpha = 2.0 * sqrt_a * alpha
        b0 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha)
        b1 = 2.0 * a_amp * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha)
        a0 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha
        a1 = -2.0 * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha
    elif ft in ('HSC', 'HS', 'HIGHSHELF'):
        sqrt_a = math.sqrt(a_amp)
        two_sqrt_a_alpha = 2.0 * sqrt_a * alpha
        b0 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha)
        b1 = -2.0 * a_amp * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha)
        a0 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha
        a1 = 2.0 * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha
    elif ft in ('LP', 'LPQ', 'LOWPASS'):
        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft in ('HP', 'HPQ', 'HIGHPASS'):
        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft in ('NO', 'NOTCH'):
        b0 = 1.0
        b1 = -2.0 * cos_w0
        b2 = 1.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft in ('AP', 'ALLPASS'):
        b0 = 1.0 - alpha
        b1 = -2.0 * cos_w0
        b2 = 1.0 + alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft in ('BP', 'BANDPASS'):
        b0 = alpha
        b1 = 0.0
        b2 = -alpha
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    else:
        raise ValueError(f'unsupported biquad filter type: {filter_type}')

    return Biquad.from_coefficients(
        [b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0],
        precision=precision,
    )


def _apply_preamp_to_first(sections: Sequence[Biquad], preamp_db: float, precision: str) -> tuple[Biquad, ...]:
    """Fold a scalar preamp gain (in dB) into the numerator of the first section."""
    scale = 10.0 ** (preamp_db / 20.0)
    first = sections[0]
    scaled = Biquad.from_coefficients(
        [first.b[0] * scale, first.b[1] * scale, first.b[2] * scale, first.a[1], first.a[2]],
        precision=precision,
    )
    return (scaled, *sections[1:])
