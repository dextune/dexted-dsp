"""Cold-process batch diagnostic, not a public API or arithmetic change."""
import datetime
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
FIX = D / "r37-1735-profile.json"
LIB = Path("/home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so")
DRIVER = Path(__file__).resolve()
N = 66
DEADLINE = 240

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def identity():
    files = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z", "src", "cpp", "tests", "CMakeLists.txt"]).decode().split("\0")
    return dict(commit=subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip(),
                source={f: sha(ROOT / f) for f in files if f},
                fixture=sha(FIX), library=sha(LIB), driver=sha(DRIVER))

def worker(lo, hi, invalid):
    from dexted_dsp import Biquad, parse_certificate_json, verify_cascade
    from dexted_dsp.native import NativeCascade, NativeCascadeVerifier
    fixtures = json.loads(FIX.read_text())["records"]
    assert len(fixtures) == N
    results = []
    for i in range(lo, hi):
        rec = fixtures[i]
        inp = rec["input"]
        p = inp["precision"]
        start, cpu = time.perf_counter_ns(), time.process_time_ns()
        result = dict(index=i, id=inp["id"], precision=p)
        try:
            # Screen-only invalid job; no change to measured corpus.
            g = float.fromhex("not-a-float" if invalid and i in (1, 34) else inp["gamma"])
            rows = tuple(Biquad.from_coefficients([float.fromhex(x) for x in row], precision=p) for row in inp["rows"])
            payload = NativeCascade(LIB, precision=p).certify_bytes(rows, g)
            proof = parse_certificate_json(payload)
            native = NativeCascadeVerifier(LIB, precision=p).verify(proof, rows, g)
            python = verify_cascade(proof, rows, g)
            result.update(proof_sha256=hashlib.sha256(payload).hexdigest(), proof_bytes=len(payload),
                          canonical=payload == rec["proof"].encode(), native=native, python=python,
                          certified=proof["certified"], status=proof["status"])
            if not result["canonical"]:
                result["unexpected_payload"] = payload.hex()
        except Exception as exc:
            result.update(error_type=type(exc).__name__, error=str(exc))
        result.update(elapsed_ns=time.perf_counter_ns()-start, cpu_ns=time.process_time_ns()-cpu,
                      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        results.append(result)
    print(json.dumps(dict(affinity=sorted(os.sched_getaffinity(0)), records=results,
                          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss),
                     separators=(",", ":")), flush=True)

def cpu_total():
    return [getattr(resource.getrusage(scope), field)
            for scope in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)
            for field in ("ru_utime", "ru_stime")]

def batch(mode, invalid=False):
    specs = [(0, N, 0)] if mode == "serial" else [(0, 33, 0), (33, N, 1)]
    procs, workers, rows, failures = [], [], [], []
    start, cpu_start = time.perf_counter_ns(), cpu_total()
    deadline = time.monotonic()+DEADLINE
    with tempfile.TemporaryDirectory(prefix="r41-") as tmp:
        try:
            for lo, hi, core in specs:
                cmd = ["taskset", "-c", str(core), sys.executable, str(DRIVER), "worker", str(lo), str(hi), str(int(invalid))]
                outpath, errpath = Path(tmp)/f"{lo}.out", Path(tmp)/f"{lo}.err"
                with outpath.open("wb") as out, errpath.open("wb") as err:
                    proc = subprocess.Popen(cmd, stdout=out, stderr=err, cwd=ROOT)
                procs.append((proc, cmd, outpath, errpath))
            for proc, *_ in procs:
                proc.wait(timeout=max(0, deadline-time.monotonic()))
        except Exception as exc:
            failures.append(repr(exc))
        finally:
            for proc, cmd, outpath, errpath in procs:
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                raw = outpath.read_bytes()
                w = dict(argv=cmd, exit=proc.returncode, stdout_sha256=hashlib.sha256(raw).hexdigest(),
                         stderr=errpath.read_text(errors="replace"))
                try:
                    obj = json.loads(raw)
                    w.update(affinity=obj["affinity"], peak_rss_kib=obj["peak_rss_kib"])
                    rows.extend(obj["records"])
                    # Retain the entire parsed stdout losslessly as original text.
                    w["stdout"] = raw.decode()
                except Exception as exc:
                    w["raw_stdout_hex"] = raw.hex()
                    failures.append(repr(exc))
                workers.append(w)
    rows.sort(key=lambda r:r["index"])
    if [r["index"] for r in rows] != list(range(N)):
        failures.append("missing or duplicate ordered outcomes")
    for r in rows:
        expected_error = invalid and r["index"] in (1,34)
        if expected_error:
            if r.get("error_type") != "ValueError":
                failures.append(dict(index=r["index"], expected_error=True, result=r))
        elif r.get("canonical") is not True or not (r.get("native")==r.get("python")==r.get("certified")) or "error" in r:
            failures.append(dict(index=r["index"], result=r))
    if len(workers)!=len(specs) or any(w["exit"]!=0 or w.get("affinity") != [s[2]] for w,s in zip(workers,specs)):
        failures.append("worker exit/affinity mismatch")
    elapsed = time.perf_counter_ns()-start
    cpu_end = cpu_total()
    cpu = [b-a for a,b in zip(cpu_start,cpu_end)]
    return dict(mode=mode, elapsed_ns=elapsed, cpu_ns=round(sum(cpu)*1e9),
                cpu_seconds_by_scope=cpu, workers=workers, ordered_rows=rows,
                parent_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                worker_peak_sum_kib=sum(w.get("peak_rss_kib",0) for w in workers),
                failures=failures)

def semantic(b):
    return [{k:v for k,v in r.items() if k not in ("elapsed_ns","cpu_ns","peak_rss_kib")} for r in b["ordered_rows"]]

def quantile(values, p):
    a=sorted(values)
    pos=(len(a)-1)*p
    i=int(pos)
    return a[i]+(pos-i)*(a[min(i+1,len(a)-1)]-a[i])

def competing_work():
    # Outside timed regions. Observe actual other build/test/benchmark commands;
    # exclude our launcher, our driver and long-lived idle browser services.
    lines = subprocess.check_output(["ps", "-eo", "pid,ppid,comm,args"], text=True).splitlines()
    matches = []
    for line in lines[1:]:
        fields = line.split(None, 3)
        if len(fields) != 4:
            continue
        _, _, comm, args = fields
        if comm not in ("python3", "python", "node", "npm", "cmake", "ctest", "pytest", "g++", "c++", "cc1plus", "flock", "MainThread"):
            continue
        if "r41-2126-batch.py" in args or "launch_recursive_benchmark.py" in args:
            continue
        if any(token in args for token in ("papercraft-redesign/run.lock", "papercraft-redesign-r5.", "pytest", "ctest", "cmake --build", "npm run build", "npm run test", "benchmark_recursive", "browser-render-perf.py")):
            matches.append(line)
    return matches

def run(tag):
    assert tag in ("screen","pair-a","pair-b")
    out=D/f"r41-2126-{tag}.json"
    before=identity()
    fixture=json.loads(FIX.read_text())
    assert before["library"]==fixture["library_sha256"]
    assert all(before["source"][f]==h for f,h in fixture["source_hashes"].items() if f.startswith(("src/","cpp/")))
    report=dict(schema="dexted-dsp/r41-cold-batch-diagnostic/v1",tag=tag,started=stamp(),source_before=before,
                python=sys.version,platform=platform.platform(),affinity=sorted(os.sched_getaffinity(0)),
                load_before=os.getloadavg(),rounds=[],failures=[])
    assert report["affinity"]==[0,1]
    with out.open("x") as f:
        f.write("{}\n")
    def save():
        tmp=out.with_suffix(".tmp")
        tmp.write_text(json.dumps(report,separators=(",",":"))+"\n")
        os.replace(tmp,out)
    try:
        for trial in range(2 if tag=="screen" else 34):
            order=["serial","parallel"]
            if (trial+(tag=="pair-b"))%2:
                order.reverse()
            vals={}
            for lane in order:
                other=competing_work()
                if other:
                    report["failures"].append(dict(trial=trial,lane=lane,competing_before=other))
                    break
                val=batch(lane, invalid=(tag=="screen" and trial==1))
                val["competing_after"]=competing_work()
                vals[lane]=val
                if val["competing_after"]:
                    report["failures"].append(dict(trial=trial,lane=lane,competing_after=val["competing_after"]))
                    break
            ok=len(vals)==2 and all(not v["failures"] and not v["competing_after"] for v in vals.values()) and semantic(vals["serial"])==semantic(vals["parallel"])
            report["rounds"].append(dict(trial=trial,order=order,equal=ok,**vals))
            if not ok:
                report["failures"].append(dict(trial=trial,error="batch equality or child failure"))
            save()
            print(tag,trial,ok,[(k,round(v["elapsed_ns"]/1e6,3)) for k,v in vals.items()],flush=True)
            if not ok:
                break
        if tag!="screen" and len(report["rounds"])==34 and not report["failures"]:
            rounds=report["rounds"][4:]
            report["stats"]={}
            for field in ("elapsed_ns","cpu_ns","worker_peak_sum_kib"):
                a=[r["serial"][field] for r in rounds]; b=[r["parallel"][field] for r in rounds]
                report["stats"][field]=dict(serial={f"p{int(p*100)}":quantile(a,p) for p in (.5,.95,.99)},
                    parallel={f"p{int(p*100)}":quantile(b,p) for p in (.5,.95,.99)},
                    paired_median_reduction=statistics.median(1-y/x for x,y in zip(a,b)),
                    p95_change=quantile(b,.95)/quantile(a,.95)-1)
    except Exception as exc:
        report["failures"].append(repr(exc))
    finally:
        report.update(source_after=identity(),finished=stamp(),load_after=os.getloadavg())
        report["passed"]=not report["failures"] and len(report["rounds"])==(2 if tag=="screen" else 34) and before==report["source_after"]
        save()
    return int(not report["passed"])

if __name__=="__main__":
    if sys.argv[1]=="worker":
        worker(int(sys.argv[2]),int(sys.argv[3]),bool(int(sys.argv[4])))
    else:
        sys.exit(run(sys.argv[1]))
