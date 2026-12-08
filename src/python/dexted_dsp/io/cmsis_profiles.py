"""Pinned scalar Arm CMSIS-DSP arithmetic and externally supplied policy."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import math
import re
from types import MappingProxyType

from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_json_object

UPSTREAM_CMSIS = 'd5717e454fec0337bef114a21f1d2d01d74f2701'
POLICY_SCHEMA = 'dexted-dsp/cmsis-policy/v1'
_RATIONAL = re.compile(r'(?:0|[1-9][0-9]{0,159})/[1-9][0-9]{0,159}', re.ASCII)
_SYMBOL = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,62}', re.ASCII)


@dataclass(frozen=True, slots=True)
class HardwareProfile:
    fmt: str
    fractional_bits: int
    max_post_shift: int
    row_width: int
    output_saturates: bool

    @property
    def profile_id(self) -> str:
        return f'cmsis-v1.16.2-df1-{self.fmt}-scalar'

    @property
    def full_scale(self) -> int:
        return 1 << self.fractional_bits

    def taps(self, row) -> tuple[int, ...]:
        if not isinstance(row, (tuple, list)) or len(row) != self.row_width:
            raise ValueError('wrong coefficient row width for profile')
        if any(type(v) is not int or not -self.full_scale <= v < self.full_scale for v in row):
            raise ValueError('coefficient is outside the stored signed grid')
        if self.row_width == 6:
            if row[1] != 0:
                raise ValueError('Q15 padding must be zero')
            return (row[0], *row[2:])
        return tuple(row)

    def check_shift(self, shift) -> None:
        if type(shift) is not int or not 0 <= shift <= self.max_post_shift:
            raise ValueError(f'{self.fmt} postShift must be an integer in 0..{self.max_post_shift}')


_PROFILES = tuple(HardwareProfile(*args) for args in (
    ('q15', 15, 15, 6, True), ('q31', 31, 30, 5, False),
))
PROFILES = MappingProxyType({p.profile_id: p for p in _PROFILES})
PROFILE_FOR_FORMAT = MappingProxyType({p.fmt: p for p in _PROFILES})


@dataclass(frozen=True, slots=True)
class CmsisDeploymentPolicy:
    """Trusted contract for scalar DF1 and continuous streams reset to zero."""

    profile_id: str
    sample_rate_hz: float = 48000.0
    max_gain: float = 1.0
    max_input: Fraction = Fraction(1)
    allow_int_min: bool = True
    symbol: str = 'dexted_eq'
    post_shift: int | None = None
    accumulator_guard_bits: int | None = None

    def __post_init__(self) -> None:
        if type(self.profile_id) is not str or self.profile_id not in PROFILES:
            raise ValueError('unsupported CMSIS-DSP profile')
        for name in ('sample_rate_hz', 'max_gain'):
            value = getattr(self, name)
            if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
                raise ValueError(f'{name} must be finite and positive')
            object.__setattr__(self, name, float(value))
        if type(self.max_input) not in (int, float, Fraction):
            raise ValueError('max_input must be a finite number')
        maximum = Fraction(self.max_input)
        if not 0 < maximum <= 1 or max(maximum.numerator.bit_length(), maximum.denominator.bit_length()) > 512:
            raise ValueError('max_input must be in (0, 1] with at most 512-bit components')
        object.__setattr__(self, 'max_input', maximum)
        if type(self.allow_int_min) is not bool:
            raise ValueError('allow_int_min must be a boolean')
        if not isinstance(self.symbol, str) or not _SYMBOL.fullmatch(self.symbol):
            raise ValueError('symbol must be a C identifier of up to 63 characters')
        if self.post_shift is not None:
            self.profile.check_shift(self.post_shift)
        guard = 63 - 2 * self.profile.fractional_bits
        if self.accumulator_guard_bits is not None and (
            type(self.accumulator_guard_bits) is not int or not 0 <= self.accumulator_guard_bits <= guard
        ):
            raise ValueError('accumulator guard bits cannot exceed the physical profile')

    @property
    def profile(self) -> HardwareProfile:
        return PROFILES[self.profile_id]

    @property
    def input_limits(self) -> tuple[int, int]:
        full_scale = self.profile.full_scale
        cap = int(self.max_input * full_scale)
        return (-min(cap, full_scale if self.allow_int_min else full_scale - 1),
                min(cap, full_scale - 1))

    @property
    def accumulator_limit(self) -> int:
        guard = self.accumulator_guard_bits
        return 1 << (63 if guard is None else 2 * self.profile.fractional_bits + guard)

    def as_dict(self) -> dict:
        return {
            'schema': POLICY_SCHEMA, 'profile': self.profile_id, 'upstream_commit': UPSTREAM_CMSIS,
            'sample_rate_hex': self.sample_rate_hz.hex(), 'max_gain_hex': self.max_gain.hex(),
            'max_input': f'{self.max_input.numerator}/{self.max_input.denominator}',
            'allow_int_min': self.allow_int_min, 'initial_state': 'zero', 'symbol': self.symbol,
            'post_shift': self.post_shift, 'accumulator_guard_bits': self.accumulator_guard_bits,
        }

    def to_bytes(self) -> bytes:
        return canonical_json_bytes(self.as_dict())

    @classmethod
    def from_bytes(cls, payload: bytes) -> CmsisDeploymentPolicy:
        p = parse_json_object(payload)
        if (type(p.get('max_input')) is not str or not _RATIONAL.fullmatch(p['max_input'])
                or type(p.get('sample_rate_hex')) is not str or type(p.get('max_gain_hex')) is not str):
            raise ValueError('invalid policy numeric encoding')
        try:
            policy = cls(p['profile'], float.fromhex(p['sample_rate_hex']), float.fromhex(p['max_gain_hex']),
                         Fraction(p['max_input']), p['allow_int_min'], p['symbol'], p['post_shift'],
                         p['accumulator_guard_bits'])
        except (KeyError, OverflowError) as exc:
            raise ValueError('invalid CMSIS-DSP policy') from exc
        if canonical_json_bytes(p) != policy.to_bytes():
            raise ValueError('unsupported policy fields or noncanonical policy values')
        return policy
