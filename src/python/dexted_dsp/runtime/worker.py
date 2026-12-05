"""Supervised byte-request decisions with an explicit resource contract.

The deadline covers interpreter startup, request parsing, exact production,
serialization and independent verification in one child. Linux RLIMIT_AS caps
address space, not RSS. Hard RSS quotas remain unsupported; requesting one
fails closed. This is a resource supervisor, not a filesystem/network sandbox.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

from dexted_dsp.io.envelope import MAX_INPUT_BYTES, MAX_PROOF_BYTES, parse_json_object, read_bounded_file
from dexted_dsp.certification.gate import CheckResult, DiagnosticWitness, check_biquad, check_sos
from dexted_dsp.io.request import parse_filter_request
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.runtime.worker_cgroup import CgroupMemoryPolicy, CgroupReceipt, _CgroupSession

_SCHEMA = 'dexted-dsp/isolated-result/v1'


@dataclass(frozen=True, slots=True)
class WorkerLimits:
    """Caller-owned limits; request bytes cannot override this policy.

    Set ``address_space_bytes=None`` explicitly on platforms without Linux
    RLIMIT_AS when only a wall deadline is required. ``max_rss_bytes`` is a
    reserved strict requirement: any non-None value currently returns
    ``unsupported`` before launching work.
    """
    wall_seconds: float = 5.0
    address_space_bytes: int | None = 256 * 1024 * 1024
    max_rss_bytes: int | None = None
    max_input_bytes: int = MAX_INPUT_BYTES
    max_proof_bytes: int = MAX_PROOF_BYTES
    max_depth: int = 48
    max_nodes: int = 20_000
    engine: str = 'legacy'
    max_sturm_steps: int = 100_000

    def __post_init__(self):
        if self.engine not in ('legacy', 'hybrid', 'partitioned'):
            raise ValueError('worker engine must be legacy, hybrid, or partitioned')
        if (type(self.wall_seconds) not in (int, float)
                or not math.isfinite(self.wall_seconds)
                or not 0 < self.wall_seconds <= 30):
            raise ValueError('wall_seconds must be finite and in (0,30]')
        for name in ('address_space_bytes', 'max_rss_bytes'):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or not 32*1024*1024 <= value <= 1024**3):
                raise ValueError(f'{name} must be None or 32 MiB..1 GiB')
        for name, lo, hi in [('max_input_bytes', 1, MAX_INPUT_BYTES),
                             ('max_proof_bytes', 1, MAX_PROOF_BYTES),
                             ('max_depth', 0, 128), ('max_nodes', 1, 100_000),
                             ('max_sturm_steps', 0, 1_000_000)]:
            value = getattr(self, name)
            if type(value) is not int or not lo <= value <= hi:
                raise ValueError(f'{name} must be an integer in [{lo},{hi}]')


@dataclass(frozen=True, slots=True)
class IsolatedResult:
    execution_status: str
    reason: str
    request_digest: str
    decision: CheckResult | None
    elapsed_seconds: float
    exit_code: int | None
    worker_pid: int | None
    memory_enforcement: str
    address_space_bytes: int | None
    cgroup_receipt: CgroupReceipt | None = None

    @property
    def verified(self) -> bool:
        return (self.execution_status == 'completed' and self.decision is not None
                and self.decision.verified)

    @property
    def math_status(self) -> str | None:
        if self.decision is not None:
            return self.decision.math_status
        return None if self.execution_status in ('invalid_input', 'unsupported') else 'unknown'

    @property
    def proof_status(self) -> str:
        return 'not_run' if self.decision is None else self.decision.proof_status

    @property
    def deployment_allowed(self) -> bool:
        return False

    def __bool__(self):
        raise TypeError('IsolatedResult has no truth value; check .verified explicitly')

    def as_dict(self) -> dict:
        result = asdict(self)
        if self.cgroup_receipt is None:
            result.pop('cgroup_receipt')
        result.update(schema=_SCHEMA, verified=self.verified,
                      math_status=self.math_status, proof_status=self.proof_status,
                      deployment_allowed=False)
        return result


def _unsupported_reason(limits: WorkerLimits) -> str | None:
    if limits.max_rss_bytes is not None:
        return 'hard RSS quotas are unsupported; RLIMIT_AS is not an RSS quota'
    if limits.address_space_bytes is not None:
        if not sys.platform.startswith('linux'):
            return 'address-space enforcement is supported only on Linux'
        try:
            import resource
            if not hasattr(resource, 'RLIMIT_AS'):
                return 'RLIMIT_AS is unavailable'
        except ImportError:
            return 'RLIMIT_AS is unavailable'
    return None


def _command(request_path: Path, response_path: Path, policy_path: Path) -> list[str]:
    return [sys.executable, '-m', 'dexted_dsp.runtime._worker_process',
            str(request_path), str(response_path), str(policy_path)]


def _stop(process: subprocess.Popen) -> bool:
    """Terminate, then kill/reap. Cleanup bounds are operational targets."""
    if process.poll() is not None:
        return True
    try:
        if os.name == 'posix':
            os.killpg(process.pid, signal.SIGTERM)
        else:
            process.terminate()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=0.25)
        return True
    except subprocess.TimeoutExpired:
        pass
    try:
        if os.name == 'posix':
            os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=0.75)
        return True
    except subprocess.TimeoutExpired:
        return False


def _verification_command(request_path: Path, proof_path: Path, receipt_path: Path,
                          policy_path: Path) -> list[str]:
    return [sys.executable, '-m', 'dexted_dsp.runtime._worker_verify_process',
            str(request_path), str(proof_path), str(receipt_path), str(policy_path)]


def _recheck_pass(payload: bytes, decision: CheckResult, limits: WorkerLimits,
                  deadline: float, group=None) -> tuple[str, str]:
    """Fresh process, independent proof check, original bytes and shared deadline.

    The producer's claimed proof status is not an approval receipt. This is
    fault containment for trusted workers, not a same-UID malicious-code sandbox.
    """
    process = None
    try:
        proof = canonical_json_bytes(decision.proof)
        if len(proof) > limits.max_proof_bytes:
            return 'resource_limited', 'claimed PASS proof exceeds caller byte budget'
        policy = json.dumps(asdict(limits), sort_keys=True, separators=(',', ':')).encode('utf-8')
        with tempfile.TemporaryDirectory(prefix='dexted-verifier-') as directory:
            root = Path(directory)
            request_path, proof_path, receipt_path, policy_path = (
                root/'request.json', root/'proof.json', root/'receipt.json', root/'policy.json')
            # Do not reuse the producer's input path or trust its receipt digest.
            request_path.write_bytes(payload)
            proof_path.write_bytes(proof)
            policy_path.write_bytes(policy)
            if time.monotonic() >= deadline:
                return 'timeout', 'whole-request deadline exhausted before second verifier'
            command = _verification_command(request_path, proof_path, receipt_path, policy_path)
            if group is not None:
                command = group.wrap(command)
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True, start_new_session=(os.name == 'posix'))
            try:
                process.wait(timeout=max(0, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                if not _stop(process):
                    return 'internal_error', 'second verifier could not be reaped'
                return 'timeout', 'whole-request deadline exceeded in second verifier'
            if time.monotonic() >= deadline:
                return 'timeout', 'whole-request deadline exceeded in second verifier'
            if process.returncode != 0:
                return 'internal_error', 'second verifier rejected proof or failed'
            receipt = parse_json_object(read_bounded_file(receipt_path, max_bytes=4096),
                                        max_bytes=4096)
            expected = {
                'schema': 'dexted-dsp/isolated-proof-receipt/v1',
                'status': 'verified',
                'request_digest': hashlib.sha256(payload).hexdigest(),
                'proof_digest': hashlib.sha256(proof).hexdigest(),
                'policy_digest': hashlib.sha256(policy).hexdigest(),
                'input_digest': decision.input_digest,
                'memory_enforcement': 'none' if limits.address_space_bytes is None else 'rlimit_as',
                'address_space_bytes': limits.address_space_bytes,
            }
            if receipt != expected:
                return 'internal_error', 'second verifier receipt does not bind caller request and policy'
            if time.monotonic() >= deadline:
                return 'timeout', 'deadline exhausted while reading second verifier receipt'
            return 'completed', 'independent second verification passed'
    except MemoryError:
        return 'resource_limited', 'second verification transport allocation failed'
    except (OSError, ValueError, TypeError, KeyError, ArithmeticError, RecursionError):
        return 'internal_error', 'second verification transport failed'
    finally:
        if process is not None and process.poll() is None:
            _stop(process)


def _run_isolated(payload: bytes, limits: WorkerLimits | None = None, *,
                  start_time=None, group=None) -> IsolatedResult:
    """Run one JSON filter request in a disposable, supervised child.

    No arbitrary Python objects, iterators, or callables cross this boundary.
    A response is accepted only after a zero child exit before the deadline.
    Every claimed PASS is additionally checked in a fresh process against
    the original caller bytes and the same remaining deadline and resource
    policy. Bounded files replace pipes. KeyboardInterrupt propagates after
    the active child is terminated/reaped.
    """
    if type(payload) is not bytes:
        raise TypeError('isolated requests must be bytes')
    if limits is None:
        limits = WorkerLimits()
    if type(limits) is not WorkerLimits:
        raise TypeError('limits must be a WorkerLimits instance')
    start = time.monotonic() if start_time is None else start_time
    deadline = start + limits.wall_seconds
    # Do not hash an arbitrarily large byte object before the O(1) length cap.
    digest = ''
    process = None
    enforcement = 'none'

    def finish(status, reason, decision=None):
        return IsolatedResult(status, reason, digest, decision, time.monotonic()-start,
                              None if process is None else process.returncode,
                              None if process is None else process.pid, enforcement,
                              limits.address_space_bytes if enforcement == 'rlimit_as' else None)

    if len(payload) > limits.max_input_bytes:
        return finish('invalid_input', 'request exceeds input byte cap')
    digest = hashlib.sha256(payload).hexdigest()
    unsupported = _unsupported_reason(limits)
    if unsupported:
        return finish('unsupported', unsupported)
    try:
        with tempfile.TemporaryDirectory(prefix='dexted-worker-') as directory:
            base = Path(directory)
            request_path, response_path, policy_path = base/'request.json', base/'result.json', base/'policy.json'
            request_path.write_bytes(payload)
            policy_path.write_text(json.dumps(asdict(limits)), encoding='utf-8')
            if time.monotonic() >= deadline:
                return finish('timeout', 'deadline exhausted during request preparation')
            command = _command(request_path, response_path, policy_path)
            if group is not None:
                command = group.wrap(command)
            process = subprocess.Popen(command,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.DEVNULL, close_fds=True,
                                       start_new_session=(os.name == 'posix'))
            enforcement = 'unconfirmed' if limits.address_space_bytes is not None else 'none'
            try:
                process.wait(timeout=max(0, deadline-time.monotonic()))
            except subprocess.TimeoutExpired:
                if not _stop(process):
                    return finish('internal_error', 'worker could not be reaped after hard kill')
                return finish('timeout', 'whole-request worker deadline exceeded')
            if time.monotonic() >= deadline:
                return finish('timeout', 'whole-request worker deadline exceeded')
            if process.returncode != 0:
                return finish('internal_error', 'worker exited without a successful terminal result')
            message = parse_json_object(read_bounded_file(response_path, max_bytes=MAX_PROOF_BYTES),
                                        max_bytes=MAX_PROOF_BYTES)
            if (set(message) != {'schema', 'request_digest', 'execution_status', 'reason',
                                 'decision', 'memory_enforcement', 'address_space_bytes'}
                    or message['schema'] != _SCHEMA or message['request_digest'] != digest
                    or message['address_space_bytes'] != limits.address_space_bytes
                    or type(message['reason']) is not str):
                return finish('internal_error', 'invalid worker terminal envelope')
            expected_enforcement = 'none' if limits.address_space_bytes is None else 'rlimit_as'
            if message['memory_enforcement'] not in ('none', expected_enforcement):
                return finish('internal_error', 'invalid worker enforcement receipt')
            enforcement = message['memory_enforcement']
            status = message['execution_status']
            if status not in ('completed', 'invalid_input', 'resource_limited', 'unsupported', 'internal_error'):
                return finish('internal_error', 'invalid worker execution status')
            if status == 'completed' and enforcement != expected_enforcement:
                return finish('internal_error', 'requested resource policy was not installed')
            decision = None
            if message['decision'] is not None:
                wire = message['decision']
                if (type(wire) is not dict or set(wire) != set(CheckResult.__dataclass_fields__)
                        or wire.get('execution_status') != status
                        or wire.get('math_status') not in ('certified', 'condition_failed', 'unknown',
                                                          'denominator_not_schur', 'gain_limit_not_met')
                        or wire.get('proof_status') not in ('valid', 'invalid', 'not_run')
                        or type(wire.get('input_digest')) is not str
                        or len(wire['input_digest']) != 64
                        or type(wire.get('reason')) is not str
                        or (wire.get('proof') is not None and type(wire['proof']) is not dict)
                        or (wire.get('diagnostic') is not None and type(wire['diagnostic']) is not dict)):
                    return finish('internal_error', 'invalid worker decision envelope')
                diag_wire = wire.get('diagnostic')
                diag_obj = None if diag_wire is None else DiagnosticWitness.from_dict(diag_wire)
                decision = CheckResult(
                    math_status=wire['math_status'],
                    execution_status=wire['execution_status'],
                    proof_status=wire['proof_status'],
                    input_digest=wire['input_digest'],
                    proof=wire['proof'],
                    reason=wire['reason'],
                    diagnostic=diag_obj,
                )
                if decision.proof_status == 'valid' and (decision.math_status != 'certified'
                        or status != 'completed' or decision.proof is None):
                    return finish('internal_error', 'inconsistent worker proof status')
            if status == 'completed' and decision is None:
                return finish('internal_error', 'completed worker has no decision')
            if time.monotonic() >= deadline:
                return finish('timeout', 'deadline exhausted while reading worker result')
            if decision is not None and decision.verified:
                checked_status, checked_reason = _recheck_pass(payload, decision, limits, deadline, group)
                if checked_status != 'completed':
                    return finish(checked_status, checked_reason)
            if time.monotonic() >= deadline:
                return finish('timeout', 'deadline exhausted before returning worker result')
            return finish(status, message['reason'], decision)
    except (OSError, ValueError, TypeError, KeyError, MemoryError, RecursionError):
        return finish('internal_error', 'worker launch, transport, or terminal parse failed')
    finally:
        if process is not None and process.poll() is None:
            _stop(process)


def run_isolated(payload: bytes, limits: WorkerLimits | None = None, *,
                 cgroup_policy: CgroupMemoryPolicy | None = None) -> IsolatedResult:
    """Run the bounded byte-request worker, optionally in a dedicated cgroup.

    The optional Linux policy caps cgroup-v2 charged memory and process
    count for both children, not the caller's RSS. No silent fallback.
    The default call and result serialization remain backwards compatible.
    """
    if cgroup_policy is None:
        return _run_isolated(payload, limits)
    if type(payload) is not bytes:
        raise TypeError('isolated requests must be bytes')
    if type(cgroup_policy) is not CgroupMemoryPolicy:
        raise TypeError('cgroup_policy must be a CgroupMemoryPolicy')
    limits = WorkerLimits() if limits is None else limits
    if type(limits) is not WorkerLimits:
        raise TypeError('limits must be a WorkerLimits instance')
    start = time.monotonic()
    if len(payload) > limits.max_input_bytes or _unsupported_reason(limits):
        return _run_isolated(payload, limits, start_time=start)
    digest = hashlib.sha256(payload).hexdigest()

    def failure(status, reason):
        return IsolatedResult(status, reason, digest, None, time.monotonic()-start,
                              None, None, 'none', None)

    try:
        group = _CgroupSession(cgroup_policy)
    except (OSError, ValueError, KeyError, MemoryError):
        return failure('unsupported', 'requested cgroup-v2 memory policy could not be installed')
    try:
        result = _run_isolated(payload, limits, start_time=start, group=group)
        try:
            receipt = group.finish()
        except (OSError, ValueError, KeyError, MemoryError):
            return failure('internal_error', 'cgroup policy receipt or cleanup failed')
        elapsed = time.monotonic()-start
        # A successful worker decision does not bypass receipt integrity.
        if (type(receipt) is not CgroupReceipt or
                any(type(getattr(receipt, name)) is not int or getattr(receipt, name) < 0
                    for name in ('memory_limit_bytes', 'memory_peak_bytes',
                                 'memory_limit_events', 'oom_events', 'oom_kills',
                                 'pids_limit_events', 'pids_limit', 'swap_limit_bytes')) or
                type(receipt.policy_intact) is not bool or
                type(receipt.residual_processes) is not bool):
            return failure('internal_error', 'invalid cgroup policy receipt')
        result = replace(result, elapsed_seconds=elapsed, cgroup_receipt=receipt)
        if (not receipt.policy_intact or receipt.residual_processes or
                receipt.memory_limit_bytes != cgroup_policy.max_memory_bytes or
                receipt.pids_limit != cgroup_policy.max_processes or
                receipt.swap_limit_bytes != 0):
            return replace(result, execution_status='internal_error', decision=None,
                           reason='cgroup policy mismatch or residual processes required cleanup')
        # memory.events:max means a charge encountered memory.max. Even
        # if reclaim succeeded and no OOM occurred, strict policy blocks PASS.
        if (receipt.memory_limit_events or receipt.oom_events or receipt.oom_kills
                or receipt.pids_limit_events or
                receipt.memory_peak_bytes > receipt.memory_limit_bytes):
            return replace(result, execution_status='resource_limited', decision=None,
                           reason='cgroup resource limit was encountered or exceeded')
        if elapsed >= limits.wall_seconds and result.execution_status == 'completed':
            return replace(result, execution_status='timeout', decision=None,
                           reason='deadline exhausted during cgroup cleanup')
        return result
    finally:
        if not group.closed:
            try:
                group.close()
            except (OSError, ValueError, KeyError):
                # No successful result is returned when finish/cleanup failed.
                pass


def _install_address_limit(limits: WorkerLimits) -> str:
    if limits.address_space_bytes is None:
        return 'none'
    import resource
    cap = limits.address_space_bytes
    resource.setrlimit(resource.RLIMIT_AS, (cap, cap))
    if resource.getrlimit(resource.RLIMIT_AS) != (cap, cap):
        raise OSError('address-space limit installation did not take effect')
    # RLIMIT_AS does not evict existing mappings: reject an already oversized
    # interpreter instead of claiming those mappings fit below the requested cap.
    current = int(Path('/proc/self/statm').read_text().split()[0]) * os.sysconf('SC_PAGE_SIZE')
    if current > cap:
        raise OSError('worker startup mappings already exceed address-space policy')
    return 'rlimit_as'


def _execute(payload: bytes, limits: WorkerLimits) -> CheckResult:
    request = parse_filter_request(payload, max_bytes=limits.max_input_bytes)
    if limits.engine == 'hybrid':
        from dexted_dsp.certification.gate import check_hybrid_sos
        return check_hybrid_sos(request.sections, request.max_gain, precision=request.precision,
                                max_depth=limits.max_depth, max_nodes=limits.max_nodes,
                                max_sturm_steps=limits.max_sturm_steps,
                                max_proof_bytes=limits.max_proof_bytes,
                                sample_rate_hz=request.sample_rate_hz)
    if limits.engine == 'partitioned':
        from dexted_dsp.certification.gate import check_partitioned_sos
        return check_partitioned_sos(request.sections, request.max_gain, precision=request.precision,
                                     max_depth=limits.max_depth, max_nodes=limits.max_nodes,
                                     max_proof_bytes=limits.max_proof_bytes,
                                     sample_rate_hz=request.sample_rate_hz)
    if request.kind == 'biquad':
        return check_biquad(request.sections[0], request.max_gain,
                            max_proof_bytes=limits.max_proof_bytes,
                            sample_rate_hz=request.sample_rate_hz)
    return check_sos(request.sections, request.max_gain, max_depth=limits.max_depth,
                     max_nodes=limits.max_nodes, max_proof_bytes=limits.max_proof_bytes,
                     sample_rate_hz=request.sample_rate_hz)


def _write_terminal(path: Path, result: dict) -> None:
    staging = path.with_suffix('.partial')
    size = 0
    encoder = json.JSONEncoder(sort_keys=True, separators=(',', ':'), allow_nan=False)
    with staging.open('xb') as stream:
        for part in encoder.iterencode(result):
            data = part.encode('utf-8')
            size += len(data)
            if size > MAX_PROOF_BYTES:
                raise ValueError('worker terminal result exceeds transport byte cap')
            stream.write(data)
        stream.flush()
    staging.replace(path)


def _child_main(arguments: list[str]) -> int:
    """Private trusted process entry; never accepts arbitrary callable work."""
    if len(arguments) != 3:
        return 2
    request_path, response_path, policy_path = map(Path, arguments)
    try:
        limits = WorkerLimits(**parse_json_object(read_bounded_file(policy_path, max_bytes=4096),
                                                   max_bytes=4096))
        unsupported = _unsupported_reason(limits)
        if unsupported:
            return 2
        payload = read_bounded_file(request_path, max_bytes=limits.max_input_bytes)
        result = {'schema': _SCHEMA, 'request_digest': hashlib.sha256(payload).hexdigest(),
                  'execution_status': 'internal_error', 'reason': 'worker did not complete',
                  'decision': None, 'memory_enforcement': 'none',
                  'address_space_bytes': limits.address_space_bytes}
        try:
            result['memory_enforcement'] = _install_address_limit(limits)
        except (OSError, ValueError, MemoryError):
            result.update(execution_status='unsupported', reason='requested address-space policy could not be installed')
        else:
            try:
                decision = _execute(payload, limits)
                result.update(execution_status=decision.execution_status, reason=decision.reason,
                              decision=asdict(decision))
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                result.update(execution_status='invalid_input', reason='invalid filter request')
            except MemoryError:
                result.update(execution_status='resource_limited', reason='worker allocation failed')
            except Exception:
                result.update(execution_status='internal_error', reason='unexpected worker execution error')
        try:
            _write_terminal(response_path, result)
        except (OSError, ValueError, MemoryError):
            response_path.with_suffix('.partial').unlink(missing_ok=True)
            result.update(execution_status='resource_limited', reason='terminal result serialization failed', decision=None)
            _write_terminal(response_path, result)
        return 0
    except Exception:
        return 2
