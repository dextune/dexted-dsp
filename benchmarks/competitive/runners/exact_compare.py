#!/usr/bin/env python3
"""Preregistered exact SOS comparison. See exact-protocol-v1.md."""
from __future__ import annotations
import argparse
import hashlib
import importlib.metadata as md
import json
import math
import os
from pathlib import Path
import platform
import resource
import signal
import statistics
import struct
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
DRIVER = Path(__file__).resolve()
SCHEMA = "dexted-dsp/exact-competitive/v1"
FIXTURE = ROOT / "benchmarks/suites/fixtures/designed_sos_pilot_v1.json"
FIX_SHA = "ddf123b7bcd6176629b29fd1ce287656de9dcad9662b4ccd3527b8b9d9b7a8a3"
METHODS = ("dexted_proof", "sympy_decision", "flint_decision", "sympy_flint_checked")
PINS = {"sympy": "1.14.0", "python-flint": "0.9.0", "mpmath": "1.3.0"}
REPEAT = 15
CPU = 0
MEMORY = 1 << 30
CPU_SECONDS = 20
WALL_SECONDS = 25
sys.path.insert(0, str(ROOT / "src/python"))
sys.path.insert(0, str(ROOT / "dev/tools/validation"))

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def file_sha(path):
    return sha(Path(path).read_bytes())

def cases():
    if file_sha(FIXTURE) != FIX_SHA:
        raise ValueError("fixture changed")
    items = json.loads(FIXTURE.read_bytes())["cases"]
    assert len(items) == 25
    rows = list(items)
    for n in (8, 16, 32):
        for kind, b, expected in (
            ("half", [0.5, -0.125, 0.0625], "certified"),
            ("unity", [1., -0.25, 0.125], "condition_failed"),
        ):
            rows.append(dict(id=f"analytic-{kind}-{n}", precision="float32",
                             sos=[b + [1., -0.25, 0.125] for _ in range(n)],
                             max_gain=1., expected=expected))
    rows.append(dict(id="analytic-unstable-cancellation", precision="float32",
                     sos=[[1., 0., 1., 1., 0., 1.]], max_gain=2.,
                     expected="denominator_not_schur"))
    rows.append(dict(id="analytic-invalid-a0", precision="float32",
                     sos=[[0.5, 0., 0., 2., 0., 0.]], max_gain=1.,
                     expected="invalid"))
    assert len(rows) == 33 and len({r["id"] for r in rows}) == 33
    return rows

def input_bytes(case):
    return canonical({k:case[k] for k in ("sos", "precision", "max_gain")})

def decode(raw):
    inp = json.loads(raw)
    sos, g, precision = inp["sos"], inp["max_gain"], inp["precision"]
    if precision != "float32" or not 1 <= len(sos) <= 32 or not math.isfinite(g) or g <= 0:
        raise ValueError("outside frozen input contract")
    for row in sos:
        if len(row) != 6 or row[3] != 1.:
            raise ValueError("invalid normalized SOS")
        if any(not math.isfinite(x) or struct.unpack("f", struct.pack("f", x))[0] != x for x in row):
            raise ValueError("not exactly represented float32")
    return sos, g, precision

def sympy_decision(raw):
    from sympy_oracle_audit import oracle_verdict
    sos, g, _ = decode(raw)
    verdict = oracle_verdict(sos, g)
    return "condition_failed" if verdict == "gain_limit_not_met" else verdict

def flint_decision(raw):
    from flint import fmpq, fmpq_poly
    sos, gamma, _ = decode(raw)
    def q(x):
        return fmpq(*float(x).as_integer_ratio())
    # Derivation via |u + v z^-1 + w z^-2|^2 on the unit circle:
    # coefficient order constant, cos(w), cos(w)^2.
    def power(r):
        u,v,w = r
        return fmpq_poly([(u-w)**2+v*v, 2*v*(u+w), 4*u*w])
    n = fmpq_poly([1])
    d = fmpq_poly([1])
    for row in sos:
        r = [q(x) for x in row]
        if abs(r[5]) >= 1 or 1+r[4]+r[5] <= 0 or 1-r[4]+r[5] <= 0:
            return "denominator_not_schur"
        n *= power(r[:3])
        d *= power(r[3:])
    p = q(gamma)**2*d - n
    if p.is_zero() or p(-1) <= 0 or p(1) <= 0:
        return "condition_failed"
    # Exact distinct real root count on open interval; endpoints nonzero.
    def variations(vals):
        signs = [(v>0)-(v<0) for v in vals if v != 0]
        return sum(a!=b for a,b in zip(signs, signs[1:]))
    left, right = [p(-1)], [p(1)]
    a,b = p,p.derivative()
    while not b.is_zero():
        left.append(b(-1)); right.append(b(1))
        a,b = b,-divmod(a,b)[1]
    count = variations(left)-variations(right)
    if not 0 <= count <= p.degree():
        raise ArithmeticError("invalid Sturm count")
    return "certified" if count == 0 else "condition_failed"

def dexted_proof(raw, *, max_bits=None):
    from dexted_dsp import (from_sos, certify_hybrid_cascade, parse_certificate_json,
                            verify_hybrid_cascade, verify_hybrid_rejection)
    sos, g, precision = decode(raw)
    rows = from_sos(sos, precision=precision)
    kwargs = {} if max_bits is None else {"max_integer_bits":max_bits}
    t0 = time.perf_counter_ns()
    report = certify_hybrid_cascade(rows, g, precision=precision, **kwargs)
    t1 = time.perf_counter_ns()
    payload = canonical(report)
    parsed = parse_certificate_json(payload)
    t2 = time.perf_counter_ns()
    # Reconstruct from caller-controlled raw input, not from producer's rows.
    sos2, g2, p2 = decode(raw)
    expected = from_sos(sos2, precision=p2)
    status = parsed["status"]
    if status == "certified":
        verified = verify_hybrid_cascade(parsed, expected, g2, precision=p2, **kwargs)
    elif status in ("condition_failed", "denominator_not_schur"):
        verified = verify_hybrid_rejection(parsed, expected, g2, precision=p2, **kwargs)
    else:
        verified = False
    t3 = time.perf_counter_ns()
    return dict(status=status, verified=verified, payload_hex=payload.hex(),
                payload_sha256=sha(payload), kind=(parsed["proof"] or {}).get("kind"),
                producer_ns=t1-t0, json_ns=t2-t1, independent_ns=t3-t2,
                resources=parsed["resources"])

def checked(raw):
    result = sympy_decision(raw)
    payload = canonical({"schema":"exact-decision-recomputation/v1",
                         "input_sha256":sha(raw),"status":result})
    parsed = json.loads(payload)
    # Separate exact reconstruction on raw input; do not reuse SymPy values.
    verified = (parsed["input_sha256"] == sha(raw)
                and parsed["status"] == flint_decision(raw))
    return dict(status=result, verified=verified, payload_hex=payload.hex(),
                payload_sha256=sha(payload))

def run_call(method, raw):
    if method == "dexted_proof":
        return dexted_proof(raw)
    if method == "sympy_flint_checked":
        return checked(raw)
    fn = sympy_decision if method == "sympy_decision" else flint_decision
    return dict(status=fn(raw))

def preload(method):
    if method in ("sympy_decision","sympy_flint_checked"):
        import sympy
        from sympy.external.gmpy import GROUND_TYPES
        if sympy.__version__ != PINS["sympy"] or GROUND_TYPES != "python":
            raise RuntimeError(f"SymPy version/backend mismatch: {sympy.__version__}, {GROUND_TYPES}")
    if method in ("flint_decision","sympy_flint_checked"):
        import flint
        if flint.__version__ != PINS["python-flint"]:
            raise RuntimeError("FLINT version mismatch")
        flint.ctx.threads = 1
    if method == "dexted_proof":
        import dexted_dsp
        if not Path(dexted_dsp.__file__).is_relative_to(ROOT/"src/python"):
            raise RuntimeError("wrong production checkout")

def emit(obj):
    print(json.dumps(obj, sort_keys=True, allow_nan=False), flush=True)

def worker(method, idx):
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY,MEMORY))
    resource.setrlimit(resource.RLIMIT_CPU, (CPU_SECONDS,CPU_SECONDS))
    signal.alarm(WALL_SECONDS)
    if os.sched_getaffinity(0) != {CPU}:
        raise RuntimeError("affinity drift")
    preload(method)
    case = cases()[idx]
    raw = input_bytes(case)
    emit(dict(event="begin", method=method, id=case["id"], input_sha256=sha(raw),
              limits=[MEMORY,CPU_SECONDS,WALL_SECONDS], affinity=[CPU]))
    for trial in range(-1, REPEAT):
        t0, c0 = time.perf_counter_ns(), time.process_time_ns()
        try:
            result = run_call(method, raw)
        except ValueError as exc:
            result = dict(status="invalid" if case.get("expected")=="invalid" else "error",
                          exception=type(exc).__name__, message=str(exc))
        except Exception as exc:
            result = dict(status="error", exception=type(exc).__name__, message=str(exc))
        elapsed, cpu = time.perf_counter_ns()-t0, time.process_time_ns()-c0
        emit(dict(event="trial", trial=trial, wall_ns=elapsed, cpu_ns=cpu,
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, **result))
    emit(dict(event="end"))

def process_snapshot():
    output = subprocess.check_output(["ps","-eo","pid,ppid,etime,comm,args"],text=True)
    names = ("pytest", "ctest", "cmake --build", "npm run test", "npm run build",
             "benchmark_recursive", "browser-render-perf.py", "papercraft-redesign-r6.")
    return [line for line in output.splitlines()
            if any(n in line for n in names) and "exact_compare.py" not in line
            and "ps -eo" not in line and "grep" not in line]

def observe_child(method, idx, block):
    env = dict(os.environ, SYMPY_GROUND_TYPES="python", OPENBLAS_NUM_THREADS="1",
               OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONHASHSEED="0")
    argv = ["taskset","-c",str(CPU),sys.executable,str(DRIVER),
            "--worker",method,str(idx)]
    before = process_snapshot()
    if before:
        return dict(method=method,index=idx,block=block,not_started=True,
                    overlap_before=before)
    # Untrimmed streams; preserve malformed/partial bytes on any exit.
    import tempfile
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        start = time.perf_counter_ns()
        proc = subprocess.Popen(argv,stdout=out,stderr=err,env=env,cwd=ROOT)
        timed_out = False
        deadline = time.monotonic()+WALL_SECONDS+2
        while True:
            pid,status,usage = os.wait4(proc.pid,os.WNOHANG)
            if pid:
                break
            if time.monotonic()>=deadline:
                timed_out=True
                os.kill(proc.pid,signal.SIGKILL)
                pid,status,usage=os.wait4(proc.pid,0)
                break
            time.sleep(.002)
        elapsed=time.perf_counter_ns()-start
        proc.returncode=os.waitstatus_to_exitcode(status)
        out.seek(0); err.seek(0)
        stdout,stderr=out.read(),err.read()
    events=[]
    parse_errors=[]
    for line in stdout.splitlines():
        try:
            events.append(json.loads(line))
        except Exception as exc:
            parse_errors.append(str(exc))
    after=process_snapshot()
    return dict(method=method,index=idx,block=block,argv=argv,actual_exit=proc.returncode,
                timed_out=timed_out, cold_wall_ns=elapsed,
                child_cpu_ns=round((usage.ru_utime+usage.ru_stime)*1e9),
                child_peak_rss_kib=usage.ru_maxrss, stdout_hex=stdout.hex(),
                stderr_hex=stderr.hex(),events=events,parse_errors=parse_errors,
                overlap_before=before,overlap_after=after)

def source_identity():
    tracked=subprocess.check_output(["git","ls-files","-z","src","dev/tools/validation/sympy_oracle_audit.py",
                                    "benchmarks/competitive/runners/exact_compare.py",
                                    "benchmarks/competitive/exact-protocol-v1.md"],cwd=ROOT).decode().split("\0")
    return {f:file_sha(ROOT/f) for f in tracked if f}

def environment():
    for name,version in PINS.items():
        if md.version(name)!=version:
            raise RuntimeError("dependency version mismatch "+name)
    # Parent does not import the math libraries during timing.
    return dict(python=sys.version, platform=platform.platform(), hostname=platform.node(),
                cpu_model=next(x.split(":",1)[1].strip() for x in Path("/proc/cpuinfo").read_text().splitlines()
                               if x.startswith("model name")),
                affinity=sorted(os.sched_getaffinity(0)),
                versions={name:md.version(name) for name in PINS},
                distribution_records={name:sha(md.distribution(name).read_text("RECORD").encode())
                                      for name in PINS},
                executable=sys.executable,
                thread_environment={name:os.environ.get(name) for name in
                                    ("SYMPY_GROUND_TYPES","OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS")})

def parent(out):
    if os.sched_getaffinity(0)!={CPU}:
        raise RuntimeError("parent affinity mismatch")
    rows=cases()
    identity=source_identity()
    with out.open("x") as f:
        def write(record):
            f.write(json.dumps(record,sort_keys=True,allow_nan=False)+"\n")
            f.flush()
            os.fsync(f.fileno())
        write(dict(event="header",schema=SCHEMA,environment=environment(),
                   source=identity,commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                   fixture_sha256=FIX_SHA,driver_sha256=file_sha(DRIVER),cases=rows,
                   methods=METHODS,repeat=REPEAT,limits=[MEMORY,CPU_SECONDS,WALL_SECONDS],
                   expected_children=len(rows)*len(METHODS)*2))
        stopped=False
        for block in range(2):
            # Each lane takes each position equally often up to one case; second block reverses it.
            for idx in range(len(rows)):
                order=METHODS[idx%4:]+METHODS[:idx%4]
                if block: order=order[::-1]
                for method in order:
                    obs=observe_child(method,idx,block)
                    write(dict(event="child",**obs))
                    if obs.get("not_started") or obs.get("overlap_after"):
                        stopped=True
                        break
                if stopped: break
            if stopped: break
        write(dict(event="footer",stopped_on_overlap=stopped,source=source_identity(),
                   source_unchanged=source_identity()==identity,fixture_sha256=file_sha(FIXTURE)))
    return int(stopped or source_identity()!=identity)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--worker",nargs=2)
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    if args.worker:
        worker(args.worker[0],int(args.worker[1]))
    elif args.out:
        return parent(args.out)
    else:
        p.error("require --out or --worker")

if __name__=="__main__":
    sys.exit(main() or 0)
