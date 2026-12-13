"""Bounded, owning iterable adapter for input-cardinality safety.

At most limit+1 next() calls; a blocking next() or malicious __float__
requires an isolated process supervisor for an elapsed-time bound.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from typing import Iterable, TypeVar, TYPE_CHECKING

if TYPE_CHECKING:
    from dexted_dsp.filters.model import Biquad

T = TypeVar('T')


def bounded_take(values: Iterable[T], limit: int, field: str) -> tuple[T, ...]:
    if type(limit) is not int or not 0 <= limit <= 100000:
        raise ValueError('invalid iterable limit')
    try:
        it = iter(values)
    except TypeError as exc:
        raise ValueError(f'{field} must be iterable') from exc
    result = []
    for _ in range(limit):
        try:
            result.append(next(it))
        except StopIteration:
            return tuple(result)
    try:
        next(it)
    except StopIteration:
        return tuple(result)
    raise ValueError(f'{field} exceeds maximum of {limit} elements')


@dataclass(frozen=True, slots=True)
class FilterRequest:
    """Owning filter snapshot; identity includes represented bits and precision.

    ``payload_digest`` identifies the original bytes, including formatting.
    ``input_digest`` identifies the parsed mathematical request and metadata.
    Neither digest attests deployment policy or executable device behavior.
    """
    kind: str
    precision: str
    sections: tuple[Biquad, ...]
    max_gain: float
    sample_rate_hz: float | None
    payload_digest: str
    input_digest: str
    gain_declared: bool = False


def parse_filter_request(payload: bytes, *, max_bytes: int = 131_072) -> FilterRequest:
    """Freeze the legacy five-column CLI format from a bounded byte string.

    Only JSON numeric values are accepted. Explicit float32 conversion happens
    once, before identity is computed. This function never consumes arbitrary
    caller iterators or invokes caller-defined numeric conversion methods.
    """
    from dexted_dsp.io.envelope import MAX_INPUT_BYTES, parse_json_object
    from dexted_dsp.filters.model import Biquad, positive_gamma
    if type(max_bytes) is not int or not 1 <= max_bytes <= MAX_INPUT_BYTES:
        raise ValueError('invalid maximum input length')
    obj = parse_json_object(payload, max_bytes=max_bytes)
    kind = obj.get('type')
    if kind not in ('biquad', 'cascade'):
        raise ValueError('type must be biquad or cascade; executable formats are unsupported')
    field = 'coefficients' if kind == 'biquad' else 'sections'
    allowed = {'type', 'precision', 'max_gain', 'sample_rate_hz', field}
    if set(obj) - allowed:
        raise ValueError('unknown filter field')
    precision = obj.get('precision', 'float64')
    if precision not in ('float32', 'float64'):
        raise ValueError('precision must be float32 or float64')
    gamma = positive_gamma(obj.get('max_gain', 1.0))
    data = obj.get(field)
    if not isinstance(data, list):
        raise ValueError(f'{field} must be a JSON array')
    raw_rows = [data] if kind == 'biquad' else data
    if not 1 <= len(raw_rows) <= 64:
        raise ValueError('one to 64 sections are required')
    if any(not isinstance(row, list) or len(row) != 5 for row in raw_rows):
        raise ValueError('each section must contain five coefficients')
    rows = tuple(Biquad.from_coefficients(row, precision=precision) for row in raw_rows)
    sample_rate = obj.get('sample_rate_hz')
    if sample_rate is not None:
        sample_rate = positive_gamma(sample_rate)
    identity = {'type': kind, 'precision': precision,
                'sections_hex': [row.hex_coefficients() for row in rows],
                'max_gain_hex': gamma.hex(),
                'sample_rate_hex': None if sample_rate is None else sample_rate.hex()}
    canonical = json.dumps(identity, sort_keys=True, separators=(',', ':')).encode('ascii')
    return FilterRequest(kind, precision, rows, gamma, sample_rate,
                         hashlib.sha256(payload).hexdigest(),
                         hashlib.sha256(canonical).hexdigest(), 'max_gain' in obj)
