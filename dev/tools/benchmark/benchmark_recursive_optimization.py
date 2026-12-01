#!/usr/bin/env python3
"""Frozen paired, isolated Python roundtrip ablation; retain every observation.

See docs/plan/RECURSIVE_OPTIMIZATION_V1.md. No public-baseline/score claim.
The worker imports only the explicitly selected source. AB/BA execution is
sequential, even though the two worker interpreters remain alive and idle.
"""
from __future__ import annotations

import argparse
import cProfile
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import pstats
import random
import resource
import select
import signal
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
SEED = 20261130
MATRIX = (("scalar",1,1,8),("dense2",2,2,8),("dense3",3,2,6),
          ("dense4",4,2,16),("constant",2,1,0),("zero",3,2,8))
FIXTURE = "benchmarks/suites/fixtures/hybrid_pilot_v1.json"
FIXTURE_SHA = "500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3"


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False)


def digest(value):
    return hashlib.sha256(value).hexdigest()


def corpus():
    rng = random.Random(SEED)
    def matrix(n):
        return [[complex(rng.randint(-4,4)/8,rng.randint(-4,4)/8)
                 for _ in range(n)] for _ in range(n)]
    result = {}
    for name,n,m,d in MATRIX:
        a = matrix(n)
        polynomials = [[matrix(m) for _ in range(d+1)] for _ in range(128)]
        if name == "zero":
            polynomials = [[[[0j for _ in range(m)] for _ in range(m)]
                            for _ in range(d+1)] for _ in range(128)]
        result[name] = (a,polynomials,d)
    return result


def specifications(family):
    records = []
    if family in ("all","matrix"):
        for name,_,_,_ in MATRIX:
            for mode,n in (("one-shot",8),("prepared",32),("prepared",128)):
                records.append({"id":f"matrix/{name}/{mode}/{n}","family":"matrix",
                                "case":name,"mode":mode,"batch_size":n})
    if family in ("all","hybrid"):
        raw = (ROOT/FIXTURE).read_bytes()
        if digest(raw) != FIXTURE_SHA:
            raise ValueError("frozen SOS fixture digest mismatch")
        for case in json.loads(raw)["cases"]:
            records.append({"id":"hybrid/"+case["id"],"family":"hybrid",
                            "case":case,"batch_size":8})
    return records


def worker(source, cpu):
    # Limit only this isolated experiment process. Never change host policies.
    if cpu is not None and hasattr(os,"sched_setaffinity"):
        os.sched_setaffinity(0,{cpu})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,2*1024**3))
    src = source/"src/python" if (source/"src/python/dexted_dsp").is_dir() else source/"src"
    sys.path.insert(0,str(src))
    from dexted_dsp import Biquad
    from dexted_dsp.experimental import (bound_quotient_matrix_polynomial,
        verify_quotient_matrix_certificate,prepare_quotient_matrix,prepare_quotient_verifier)
    from dexted_dsp.hybrid import certify_hybrid_cascade
    from dexted_dsp.verify_hybrid import verify_hybrid_cascade,verify_hybrid_rejection
    matrices = corpus()
    spec = None
    def configure(value):
        nonlocal spec
        spec = value
        if spec["family"] == "hybrid":
            c = spec["case"]
            rows = tuple(Biquad.from_coefficients([float.fromhex(x) for x in row])
                         for row in c["sections_hex"])
            return rows,float.fromhex(c["max_gain_hex"]),c["precision"]
        return matrices[spec["case"]]
    context = None
    def batch():
        wires = []
        if spec["family"] == "matrix":
            a,polys,d = context
            producer = prepare_quotient_matrix(a,d) if spec["mode"] == "prepared" else None
            verifier = None
            for b in polys[:spec["batch_size"]]:
                report = producer.bound(b) if producer else bound_quotient_matrix_polynomial(a,b)
                wire = canonical(report)
                report = json.loads(wire)
                if producer:
                    if verifier is None:
                        verifier = prepare_quotient_verifier(a,report,d)
                    valid = verifier.verify(report,b)
                else:
                    valid = verify_quotient_matrix_certificate(report,a,b)
                if not valid:
                    raise AssertionError("matrix certificate rejected: "+report.get("status","missing"))
                wires.append(wire)
        else:
            rows,gamma,precision = context
            for _ in range(spec["batch_size"]):
                wire = canonical(certify_hybrid_cascade(rows,gamma,precision=precision))
                report = json.loads(wire)
                if report["status"] != spec["case"]["expected"]:
                    raise AssertionError("unexpected SOS verdict: "+report["status"])
                verify = verify_hybrid_cascade if report["certified"] else verify_hybrid_rejection
                if not verify(report,rows,gamma,precision=precision):
                    raise AssertionError("SOS certificate rejected")
                wires.append(wire)
        return wires
    def audit(wires):
        if spec["family"] == "matrix":
            a,polys,_ = context
            return len(wires)==spec["batch_size"] and all(
                verify_quotient_matrix_certificate(json.loads(w),a,b)
                for w,b in zip(wires,polys))
        rows,gamma,precision = context
        for w in wires:
            report=json.loads(w)
            verify=verify_hybrid_cascade if report["certified"] else verify_hybrid_rejection
            if not verify(report,rows,gamma,precision=precision):return False
        return len(wires)==spec["batch_size"]
    for line in sys.stdin:
        try:
            req=json.loads(line)
            if req["action"]=="configure":
                context=configure(req["spec"]);out={"configured":True}
            elif req["action"]=="audit":out={"valid":audit(req["wires"])}
            elif req["action"]=="profile":
                p=cProfile.Profile();p.enable();batch();p.disable()
                stream=io.StringIO()
                pstats.Stats(p,stream=stream).strip_dirs().sort_stats("cumulative").print_stats(35)
                out={"profile":stream.getvalue()}
            elif req["action"]=="batch":
                start=time.perf_counter_ns();cpu_start=time.process_time_ns()
                wires=batch()
                elapsed=time.perf_counter_ns()-start;cpu_elapsed=time.process_time_ns()-cpu_start
                out={"elapsed_ns":elapsed,"cpu_ns":cpu_elapsed,
                     "proof_sha256":[digest(w.encode()) for w in wires],
                     "proof_bytes":sum(len(w.encode()) for w in wires),
                     "peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     "statuses":[json.loads(w)["status"] for w in wires]}
                if req.get("wires"):out["wires"]=wires
            else:raise ValueError("unknown request")
        except Exception as error:
            out={"error":repr(error)}
        print(canonical(out),flush=True)


def quantiles(xs):
    if not xs:return None
    xs=sorted(xs)
    def q(p):
        pos=(len(xs)-1)*p;i=int(pos)
        return (xs[i]+(pos-i)*(xs[min(i+1,len(xs)-1)]-xs[i]))/1e6
    return {"p50_ms":q(.5),"p95_ms":q(.95),"p99_ms":q(.99)}


def source_identity(root):
    def git(*args):
        return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
    package = root/"src/python/dexted_dsp" if (root/"src/python/dexted_dsp").is_dir() else root/"src/dexted_dsp"
    paths=sorted(package.rglob("*.py"))
    return {"commit":git("rev-parse","HEAD"),"status":git("status","--porcelain"),
            "source_sha256":{str(p.relative_to(root)):digest(p.read_bytes()) for p in paths}}


def request(proc,payload):
    proc.stdin.write(canonical(payload)+"\n");proc.stdin.flush()
    if not select.select([proc.stdout],[],[],240)[0]:
        raise TimeoutError("isolated benchmark batch exceeded 240 seconds")
    line=proc.stdout.readline()
    if not line:raise RuntimeError("isolated worker exited: "+str(proc.poll()))
    return json.loads(line)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--baseline",type=Path)
    ap.add_argument("--candidate",type=Path,default=ROOT)
    ap.add_argument("--output",type=Path)
    ap.add_argument("--family",choices=("all","matrix","hybrid"),default="all")
    ap.add_argument("--worker",type=Path)
    ap.add_argument("--cpu",type=int)
    args=ap.parse_args()
    if args.worker:
        worker(args.worker.resolve(),args.cpu);return
    if not args.baseline or not args.output:ap.error("--baseline and --output required")
    if args.output.exists():ap.error("refusing to replace existing evidence")
    args.output.parent.mkdir(parents=True,exist_ok=True)
    cpu=args.cpu
    if cpu is None and hasattr(os,"sched_getaffinity"):cpu=min(os.sched_getaffinity(0))
    roots={"baseline":args.baseline.resolve(),"candidate":args.candidate.resolve()}
    before={k:source_identity(v) for k,v in roots.items()}
    env={**os.environ,"PYTHONDONTWRITEBYTECODE":"1","OMP_NUM_THREADS":"1",
         "OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1","PYTHONHASHSEED":"0"}
    start=time.perf_counter();processes={};logs={}
    report={"schema":"dexted-dsp/recursive-optimization/v1","seed":SEED,
        "started_at":datetime.now(timezone.utc).isoformat(),"argv":sys.argv,
        "python":sys.version,"platform":platform.platform(),"cpu":cpu,
        "cpu_model":next((l.split(":",1)[1].strip() for l in Path("/proc/cpuinfo").read_text().splitlines()
                          if l.startswith("model name")),platform.processor()),
        "load_before":os.getloadavg(),"sources_before":before,
        "driver_sha256":digest(Path(__file__).read_bytes()),"fixture_sha256":FIXTURE_SHA,
        "trials":30,"warmups":3,"records":[],"failures":[],
        "scope":"internal same-language exact-proof roundtrip; no public comparator or score",
        "rss_scope":"Linux process high-water RSS including interpreter, corpus and audits"}
    try:
        for label,root in roots.items():
            log=args.output.with_suffix("."+label+".stderr.txt")
            logs[label]=log.open("x")
            cmd=[sys.executable,str(Path(__file__).resolve()),"--worker",str(root)]
            if cpu is not None:cmd.extend(["--cpu",str(cpu)])
            processes[label]=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                stderr=logs[label],text=True,bufsize=1,env=env,start_new_session=True)
        for spec in specifications(args.family):
            entry={"spec":spec,"baseline":[],"candidate":[],"errors":[]}
            report["records"].append(entry)
            for p in processes.values():
                res=request(p,{"action":"configure","spec":spec})
                if res.get("configured") is not True:raise RuntimeError(res)
            expected=None
            for trial in range(34):
                order=("baseline","candidate") if trial%2==0 else ("candidate","baseline")
                for label in order:
                    row=request(processes[label],{"action":"batch","wires":trial==0})
                    row["phase"]="first" if trial==0 else "warmup" if trial<=3 else "measured"
                    row["trial"]=trial
                    wires=row.pop("wires",None)
                    if row.get("error"):
                        entry["errors"].append({"lane":label,"trial":trial,"error":row["error"]})
                    elif expected is None:expected=row["proof_sha256"]
                    elif row["proof_sha256"]!=expected:
                        entry["errors"].append({"lane":label,"trial":trial,"error":"proof-byte mismatch"})
                    if trial==0 and wires is not None:
                        audited=request(processes["baseline"],{"action":"audit","wires":wires})
                        row["old_consumer_valid"]=audited.get("valid") is True
                        if not row["old_consumer_valid"]:
                            entry["errors"].append({"lane":label,"trial":trial,"error":"old-consumer rejection"})
                    entry[label].append(row)
            entry["summary"]={label:quantiles([x["elapsed_ns"] for x in entry[label]
                if x["phase"]=="measured" and "elapsed_ns" in x]) for label in roots}
            entry["paired_reductions"]=[1-c["elapsed_ns"]/b["elapsed_ns"]
                for b,c in zip(entry["baseline"][4:],entry["candidate"][4:])
                if "elapsed_ns" in b and "elapsed_ns" in c]
            entry["median_paired_reduction"]=statistics.median(entry["paired_reductions"]) if entry["paired_reductions"] else None
            entry["profiles"]={label:request(p,{"action":"profile"}) for label,p in processes.items()}
            args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
            print(canonical({"id":spec["id"],"summary":entry["summary"],
                "paired_reduction":entry["median_paired_reduction"],"errors":len(entry["errors"])}),flush=True)
    except Exception as error:
        report["failures"].append(repr(error))
    finally:
        for p in processes.values():
            if p.poll() is None:
                p.stdin.close()
                try:p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid,signal.SIGKILL);p.wait()
        for log in logs.values():log.close()
        report["sources_after"]={k:source_identity(v) for k,v in roots.items()}
        report["inputs_unchanged"]=all(before[k]["source_sha256"]==report["sources_after"][k]["source_sha256"] for k in roots)
        report["driver_sha256_after"]=digest(Path(__file__).read_bytes())
        report["load_after"]=os.getloadavg();report["runtime_seconds"]=time.perf_counter()-start
        report["completed_at"]=datetime.now(timezone.utc).isoformat()
        report["passed"]=(not report["failures"] and not any(r["errors"] for r in report["records"])
            and report["inputs_unchanged"] and report["driver_sha256"]==report["driver_sha256_after"]
            and len(report["records"])==len(specifications(args.family)))
        args.output.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    if not report["passed"]:raise SystemExit(1)


if __name__=="__main__":main()
