"""Canonical representation and independent replay of one CMSIS deployment bundle."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re

from dexted_dsp.certification.verify_cmsis_bounds import CmsisBoundsBudgetError, check_cmsis_bounds
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy
from dexted_dsp.io.envelope import MAX_PROOF_BYTES, parse_json_object, verify_serialized_certificate
from dexted_dsp.io.formats import from_cmsis_q

SCHEMA = 'dexted-dsp/deployment/v1'
MAX_DEPLOYMENT_BYTES = MAX_PROOF_BYTES
MAX_HEADER_BYTES = 65_536


def _digest(domain: str, payload: bytes) -> str:
    return hashlib.sha256(f'{SCHEMA}/{domain}\n'.encode('ascii') + payload).hexdigest()


def _literal(value: int) -> str:
    if value == -(1 << 31):
        return 'INT32_MIN'
    return f'INT32_C({value})' if value >= 0 else f'-INT32_C({-value})'


def _header(policy, rows, shift, receipts) -> str:
    """Encode the complete reviewed header deterministically from verified inputs."""
    symbol = policy.symbol
    macro = symbol.upper()
    guard = f'DEXTED_DSP_{macro}_DEPLOYMENT_H'
    fmt = policy.profile.fmt
    low, high = map(_literal, policy.input_limits)
    scalar_guard = ' || defined(ARM_MATH_DSP)' if fmt == 'q15' else ''
    guard_bits = policy.accumulator_limit.bit_length() - 1 - 2 * policy.profile.fractional_bits
    declarations = '\n'.join(
        '    ' + ', '.join(map(_literal, row)) + ',' for row in rows
    )
    return f'''/* Dexted DSP scalar DF1 deployment. Use the verified bundle and trusted policy.
 * WCPG Non-Overflow:  CERTIFIED_PASS (DF1, truncate, acc_guard={guard_bits}b, zero initial state)
 */
#ifndef {guard}
#define {guard}
#include <stdint.h>
#include <arm_math.h>

#if defined(ARM_MATH_LOOPUNROLL) || (defined(ARM_MATH_MVEI) && !defined(ARM_MATH_AUTOVECTORIZE)){scalar_guard}
#error "Dexted DSP deployment requires the pinned scalar CMSIS-DSP profile"
#endif

#define {macro}_NUM_STAGES ({len(rows)}U)
#define {macro}_STATE_LEN ({4 * len(rows)}U)
#define {macro}_POST_SHIFT ({shift})
#define {macro}_VERIFIED (1)
#define {macro}_WCPG_VERIFIED (1)
#define {macro}_WCPG_ACC_GUARD_BITS ({guard_bits}U)
#define {macro}_DEPLOYMENT_APPROVED (1)
#define {macro}_HARDWARE_PROFILE "{policy.profile_id}"
#define {macro}_INPUT_MIN ({low})
#define {macro}_INPUT_MAX ({high})
#define {macro}_REQUIRES_ZERO_STATE (1)
#define {macro}_COEFFS_SHA256 "{receipts['coefficients']}"
#define {macro}_POLICY_SHA256 "{receipts['policy']}"
#define {macro}_TRANSFER_PROOF_SHA256 "{receipts['transfer_proof']}"
#define {macro}_BOUNDS_PROOF_SHA256 "{receipts['bounds_proof']}"

static const {fmt}_t {symbol}_coeffs[{len(rows) * policy.profile.row_width}] = {{
{declarations}
}};

typedef struct {{
    arm_biquad_casd_df1_inst_{fmt} instance;
    {fmt}_t state[{macro}_STATE_LEN];
}} {symbol}_deployment;

static inline void {symbol}_reset({symbol}_deployment *filter)
{{
    for (uint32_t i = 0; i < {macro}_STATE_LEN; ++i) filter->state[i] = 0;
    filter->instance.numStages = {macro}_NUM_STAGES;
    filter->instance.pCoeffs = {symbol}_coeffs;
    filter->instance.pState = filter->state;
    filter->instance.postShift = {macro}_POST_SHIFT;
}}

/* Reset before use. Keep this object and its coefficient array fixed between calls.
 * Input and output buffers may be identical or disjoint. */
static inline int {symbol}_process({symbol}_deployment *filter, const {fmt}_t *input,
                                  {fmt}_t *output, uint32_t count)
{{
    for (uint32_t i = 0; i < count; ++i) {{
        const int64_t value = input[i];
        if (value < {macro}_INPUT_MIN || value > {macro}_INPUT_MAX) return 0;
    }}
    if (count) arm_biquad_cascade_df1_{fmt}(&filter->instance, input, output, count);
    return 1;
}}
#endif /* {guard} */
'''


def deployment_coefficients_sha256(policy, rows, shift):
    return _digest('coefficients', canonical_json_bytes({
        'profile': policy.profile_id, 'post_shift': shift, 'rows': rows,
    }))


def _receipts(policy, rows, shift, transfer, bounds):
    return {
        'policy': _digest('policy', policy.to_bytes()),
        'coefficients': deployment_coefficients_sha256(policy, rows, shift),
        'transfer_proof': _digest('transfer-proof', canonical_json_bytes(transfer)),
        'bounds_proof': _digest('bounds-proof', canonical_json_bytes(bounds)),
    }


def assemble_cmsis_bundle(policy, rows, shift, transfer, bounds) -> bytes:
    """Serialize a proposed generation for the independent consumer."""
    receipts = _receipts(policy, rows, shift, transfer, bounds)
    header = _header(policy, rows, shift, receipts)
    return canonical_json_bytes({
        'schema': SCHEMA, 'policy': policy.as_dict(), 'post_shift': shift,
        'input_limits': list(policy.input_limits), 'coefficients': rows,
        'transfer_proof': transfer, 'bounds_proof': bounds,
        'digests': {**receipts, 'header': _digest('header', header.encode('ascii'))},
        'header': header,
    })


@dataclass(frozen=True, slots=True)
class CmsisDeploymentVerification:
    status: str
    header: bytes | None = None
    bounds: tuple[tuple[int, ...], ...] = ()

    @property
    def deployment_approved(self) -> bool:
        return self.status == 'certified'


def verify_cmsis_deployment(payload: bytes, expected_policy: CmsisDeploymentPolicy, *,
                            header: bytes | None = None,
                            expected_coefficients_sha256: str | None = None) -> CmsisDeploymentVerification:
    """Recheck against external policy, optional header and independently selected coefficients.

    The expected digest must come from a trusted release selection, not from the
    bundle being checked. Omitting it preserves policy-only verification.
    """
    try:
        if type(expected_policy) is not CmsisDeploymentPolicy or (header is not None and type(header) is not bytes):
            raise ValueError('a trusted CMSIS policy and optional header bytes are required')
        document = parse_json_object(payload, max_bytes=MAX_DEPLOYMENT_BYTES)
        if set(document) != {'schema', 'policy', 'post_shift', 'input_limits', 'coefficients',
                             'transfer_proof', 'bounds_proof', 'digests', 'header'}:
            raise ValueError('invalid deployment fields')
        if (document['schema'] != SCHEMA or canonical_json_bytes(document) != payload
                or canonical_json_bytes(document['policy']) != expected_policy.to_bytes()
                or canonical_json_bytes(document['input_limits']) != canonical_json_bytes(expected_policy.input_limits)):
            raise ValueError('schema, canonical bytes, or external policy mismatch')

        profile = expected_policy.profile
        rows, shift = document['coefficients'], document['post_shift']
        profile.check_shift(shift)
        if expected_policy.post_shift is not None and expected_policy.post_shift != shift:
            raise ValueError('unexpected pinned postShift')
        if type(rows) is not list or not 1 <= len(rows) <= 64:
            raise ValueError('invalid stage count')
        for row in rows:
            profile.taps(row)

        transfer, witness = document['transfer_proof'], document['bounds_proof']
        if type(transfer) is not dict or transfer.get('schema') not in (
            'dexted-dsp/cascade/v1', 'dexted-dsp/cascade-partitioned/v1',
        ):
            raise ValueError('unsupported deployment transfer certificate')
        receipts = _receipts(expected_policy, rows, shift, transfer, witness)
        if expected_coefficients_sha256 is not None and (
            type(expected_coefficients_sha256) is not str
            or re.fullmatch(r'[0-9a-f]{64}', expected_coefficients_sha256, re.ASCII) is None
            or receipts['coefficients'] != expected_coefficients_sha256
        ):
            raise ValueError('external coefficient digest mismatch')
        expected_header = _header(expected_policy, rows, shift, receipts).encode('ascii')
        if (document['digests'] != {**receipts, 'header': _digest('header', expected_header)}
                or type(document['header']) is not str or document['header'].encode('ascii') != expected_header
                or (header is not None and header != expected_header)):
            raise ValueError('header or digest mismatch')

        sections = from_cmsis_q(rows, fmt=profile.fmt, post_shift=shift)
        if not verify_serialized_certificate(canonical_json_bytes(transfer), sections, expected_policy.max_gain):
            return CmsisDeploymentVerification('invalid_transfer_proof')
        status, bounds = check_cmsis_bounds(witness, rows, shift, expected_policy)
        return CmsisDeploymentVerification(status, expected_header if status == 'certified' else None, bounds)
    except (MemoryError, CmsisBoundsBudgetError):
        return CmsisDeploymentVerification('resource_limited')
    except (TypeError, ValueError, KeyError, ArithmeticError, RecursionError):
        return CmsisDeploymentVerification('invalid_bundle')
