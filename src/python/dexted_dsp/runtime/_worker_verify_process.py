"""Private second-process checker; accepts only bounded request and proof files."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

from dexted_dsp.io.envelope import parse_json_object, parse_certificate_json, read_bounded_file
from dexted_dsp.io.request import parse_filter_request
from dexted_dsp.certification.verify import verify_biquad, verify_cascade
from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade
from dexted_dsp.runtime.worker import WorkerLimits, _install_address_limit, _unsupported_reason, _write_terminal


def _policy_metadata_ok(proof, limits):
    """Check claimed producer limits as well as the independent math check.

    Producer accounting is not an OS resource receipt. The second process is
    independently supervised by the parent's remaining deadline and AS cap.
    """
    if proof['schema'] in ('dexted-dsp/cascade/v1', 'dexted-dsp/cascade-partitioned/v1'):
        fields = {'nodes': limits.max_nodes, 'max_depth': limits.max_depth}
        source = proof
    elif proof['schema'] == 'dexted-dsp/cascade/v2':
        fields = {'bernstein_nodes': limits.max_nodes,
                  'bernstein_max_depth': limits.max_depth,
                  'sturm_steps': limits.max_sturm_steps}
        source = proof.get('resources')
        if type(source) is not dict:
            return False
    else:
        return True
    return all(type(source.get(key)) is int and 0 <= source[key] <= cap
               for key,cap in fields.items())


def _verified_identity(request, proof, limits):
    """Recompute the original gate digest and check the expected engine schema."""
    raw = {'sections_hex': [s.hex_coefficients() for s in request.sections],
           'gamma_hex': request.max_gain.hex()}
    if limits.engine == 'hybrid':
        raw['precision'] = request.precision
        schema = 'dexted-dsp/cascade/v2'
        valid = (proof['schema'] == schema and _policy_metadata_ok(proof, limits)
                 and verify_hybrid_cascade(proof, request.sections, request.max_gain,
                                           precision=request.precision))
    elif limits.engine == 'partitioned':
        from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
        raw['precision'] = request.precision
        schema = 'dexted-dsp/cascade-partitioned/v1'
        valid = (proof['schema'] == schema and _policy_metadata_ok(proof, limits)
                 and verify_partitioned_cascade(proof, request.sections, request.max_gain,
                                                precision=request.precision))
    elif request.kind == 'biquad':
        schema = 'dexted-dsp/biquad/v1'
        valid = (proof['schema'] == schema
                 and verify_biquad(proof, request.sections[0], request.max_gain))
    else:
        schema = 'dexted-dsp/cascade/v1'
        valid = (proof['schema'] == schema and _policy_metadata_ok(proof, limits)
                 and verify_cascade(proof, request.sections, request.max_gain))
    if not valid:
        return None
    return hashlib.sha256(json.dumps(raw, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _verification_main(arguments):
    if len(arguments) != 4:
        return 2
    request_path, proof_path, receipt_path, policy_path = map(Path, arguments)
    try:
        policy = read_bounded_file(policy_path, max_bytes=4096)
        limits = WorkerLimits(**parse_json_object(policy, max_bytes=4096))
        if _unsupported_reason(limits):
            return 2
        enforcement = _install_address_limit(limits)
        payload = read_bounded_file(request_path, max_bytes=limits.max_input_bytes)
        raw_proof = read_bounded_file(proof_path, max_bytes=limits.max_proof_bytes)
        request = parse_filter_request(payload, max_bytes=limits.max_input_bytes)
        proof = parse_certificate_json(raw_proof, max_bytes=limits.max_proof_bytes)
        digest = _verified_identity(request, proof, limits)
        if digest is None:
            return 3
        _write_terminal(receipt_path, {
            'schema': 'dexted-dsp/isolated-proof-receipt/v1',
            'status': 'verified',
            'request_digest': request.payload_digest,
            'proof_digest': hashlib.sha256(raw_proof).hexdigest(),
            'policy_digest': hashlib.sha256(policy).hexdigest(),
            'input_digest': digest,
            'memory_enforcement': enforcement,
            'address_space_bytes': limits.address_space_bytes,
        })
        return 0
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, MemoryError, RecursionError):
        return 2


if __name__ == '__main__':
    raise SystemExit(_verification_main(sys.argv[1:]))
