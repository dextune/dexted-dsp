"""Deterministic signal-quality measurements on a rechecked scalar deployment."""
from __future__ import annotations

import cmath
import json
import math

from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.io.cmsis_manifest import verify_cmsis_deployment
from dexted_dsp.io.formats import from_cmsis_q
from dexted_dsp.runtime.fixed_point import replay_scalar_df1


def _db(value):
    return 20 * math.log10(value) if value > 0 else None


def _magnitude(sections, z):
    h = 1.0
    for section in sections:
        b0, b1, b2, a1, a2 = section.coefficients
        h *= (b0 + z*(b1 + b2*z)) / (1 + z*(a1 + a2*z))
    return abs(h)


def _response(reference, shipped, fs, points):
    upper = min(20_000.0, fs/2)
    peak, worst, nulls = 0.0, 20.0, 0
    for i in range(points):
        hz = 20 * (upper/20)**(i/(points-1))
        z = cmath.exp(-2j*math.pi*hz/fs)
        a, b = _magnitude(reference, z), _magnitude(shipped, z)
        if not math.isfinite(a+b):
            raise ValueError('nonfinite frequency response')
        if min(a, b) == 0:
            nulls += a != b
            continue
        delta = 0.0 if a == b else abs(_db(a) - _db(b))
        if delta > peak:
            peak, worst = delta, hz
    return dict(points=points, band_hz=[20.0, upper], unmatched_nulls=nulls,
                max_error_db=None if nulls else peak, worst_hz=None if nulls else worst)


def _signal(reference, active, scale):
    data = [x/scale for x in active]
    for section in reference:
        a, b, c, u, v = section.coefficients
        x1 = x2 = y1 = y2 = 0.0
        for i, x in enumerate(data):
            y = a*x + b*x1 + c*x2 - u*y1 - v*y2
            data[i] = y
            x2, x1, y2, y1 = x1, x, y1, y
    if not all(map(math.isfinite, data)):
        raise ValueError('nonfinite float64 reference output')
    return data


def _snr(signal, errors, remove_dc):
    def power(data):
        offset = math.fsum(data)/len(data) if remove_dc else 0
        return math.fsum((x-offset)**2 for x in data)

    sig, err = power(signal), power(errors)
    if not math.isfinite(sig+err):
        raise ValueError('nonfinite signal energy')
    return dict(db=10*(math.log10(sig)-math.log10(err)) if sig and err else None,
                zero_signal=sig == 0, zero_error=err == 0)


def _measured_stream(rows, shift, policy, active, silence):
    # The verified bundle already proves no narrowing for this bounded
    # zero-state stream. Compute the same unbounded floor recurrence stage by
    # stage, then use the independent streaming interpreter for cycle detection.
    bits = policy.profile.fractional_bits - shift
    period_window = min(silence, 256)
    data = active + [0]*(silence-period_window)
    state = []
    for row in rows:
        a, b, c, f, g = policy.profile.taps(row)
        x1 = x2 = y1 = y2 = 0
        for i, x in enumerate(data):
            y = (a*x + b*x1 + c*x2 + f*y1 + g*y2) >> bits
            data[i] = y
            x2, x1, y2, y1 = x1, x, y1, y
        state.append((x1, x2, y1, y2))
    state = tuple(state)
    seen = {state: 0}
    period = None
    for index in range(1, period_window+1):
        step = replay_scalar_df1(rows, shift, [0], policy, state=state)
        if step.fault:
            raise ValueError('unexpected fault on approved deployment')
        data.extend(step.samples)
        state = step.states
        if state in seen and any(any(stage) for stage in state):
            period = index - seen[state]
        seen[state] = index
    return data, period


def measure_cmsis_quality(payload, policy, reference, *, expected_coefficients_sha256=None,
                          samples=None, points=8192, max_response_error_db=None,
                          min_snr_db=None, max_silence_dbfs=None):
    """Measure a multitone followed by silence. Thresholds apply only to this experiment."""
    checked = verify_cmsis_deployment(payload, policy, expected_coefficients_sha256=expected_coefficients_sha256)
    if checked.status == 'resource_limited':
        raise MemoryError('deployment verification budget exhausted')
    if not checked.deployment_approved:
        raise ValueError('a verified deployment under the supplied policy is required')
    obj = json.loads(payload)
    rows, shift = obj['coefficients'], obj['post_shift']
    original = validate_sections(reference)
    if len(original) != len(rows):
        raise ValueError('reference and deployment must have the same stage count')
    fs = policy.sample_rate_hz
    samples = round(fs) if samples is None else samples
    if (not 40 < fs <= 768000 or type(samples) is not int or not 64 <= samples <= 768000
            or type(points) is not int or not 2 <= points <= 65536):
        raise ValueError('unsupported quality measurement rate, duration or grid')
    limits = dict(max_response_error_db=max_response_error_db, min_snr_db=min_snr_db,
                  max_silence_dbfs=max_silence_dbfs)
    if any(x is not None and (type(x) not in (float, int) or not math.isfinite(x)) for x in limits.values()):
        raise ValueError('quality thresholds must be finite')
    scale = policy.profile.full_scale
    peak = min(-policy.input_limits[0], policy.input_limits[1])
    tones = [f for f in (64, 251, 997, 5003) if 2*f < fs]
    if not tones or peak < 2:
        raise ValueError('insufficient bandwidth or input range for multitone')
    amplitude = 0.96 * peak / len(tones)
    active = [round(amplitude * sum(math.sin(2*math.pi*f*i/fs) for f in tones)) for i in range(samples)]
    if max(map(abs, active)) > peak or not any(active):
        raise ValueError('invalid multitone input')
    shipped = from_cmsis_q(rows, fmt=policy.profile.fmt, post_shift=shift)
    response = _response(original, shipped, fs, points)
    output, period = _measured_stream(rows, shift, policy, active, samples)
    target = _signal(original, active, scale)
    error = [y/scale-x for x, y in zip(target, output[:samples], strict=True)]
    snr = _snr(target, error, False)
    tail = output[-(samples//4):]
    tail_rms = _db(math.sqrt(sum(y*y for y in tail)/len(tail))/scale)
    failures = []
    if max_response_error_db is not None and (
            response['max_error_db'] is None or response['max_error_db'] > max_response_error_db):
        failures.append('response')
    if min_snr_db is not None and (snr['zero_signal'] or (not snr['zero_error'] and snr['db'] < min_snr_db)):
        failures.append('snr')
    if max_silence_dbfs is not None and tail_rms is not None and tail_rms > max_silence_dbfs:
        failures.append('silence')
    return dict(schema='dexted-dsp/cmsis-quality/v1', coefficients_sha256=obj['digests']['coefficients'],
                sample_rate_hz=fs, format=policy.profile.fmt, tones_hz=tones, tone_amplitude_fs=amplitude/scale,
                samples_per_phase=samples, response=response, snr=snr, snr_ac=_snr(target, error, True),
                active_bias_lsb=math.fsum(error)*scale/samples,
                silence=dict(samples=len(tail), dc_lsb=sum(tail)/len(tail), peak_lsb=max(map(abs, tail)),
                             rms_dbfs=tail_rms, nonzero_state_period=period),
                thresholds=limits, failed_metrics=failures,
                quality_passed=not failures if any(x is not None for x in limits.values()) else None)
