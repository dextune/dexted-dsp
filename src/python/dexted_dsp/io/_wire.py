"""Shared JSON byte encoding, without proof judgment or digest binding."""
import json


def canonical_json_bytes(value) -> bytes:
    """Encode deterministic compact ASCII JSON, rejecting non-finite numbers."""
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False).encode('ascii')
