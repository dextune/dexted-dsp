"""Read-only R41 diagnostic audit: independently recompute identities and stats."""
import gzip, hashlib, json, math, statistics, subprocess
from pathlib import Path

D = Path(__file__).resolve().parent
ROOT = D.parents[2]
PREFIX = "r41-2126-"
FIX = D / "r37-1735-profile.json"
LIB = Path("/home/dextune/project/dexted-dsp-r37-1735-f82a/_build/native/libdexted_dsp.so")
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
def sha(p):
    return digest(p.read_bytes())
def read(p):
    return json.loads(p.read_bytes())
def check_q(values,p):
    q=statistics.quantiles(values,n=100,method="inclusive")
    return q[p-1]
def close(a,b):
    assert math.isclose(a,b,rel_tol=1e-12,abs_tol=1e-9),(a,b)
fixture=read(FIX)
expected=fixture["records"]
assert len(expected)==66
assert sha(LIB)==fixture["library_sha256"]
assert not subprocess.check_output(["git","-C",str(ROOT),"diff","d6b37e941404d99db3cf92ae7c8806a63ea0dd4f","--","src","cpp","tests","CMakeLists.txt"])
assert sha(D/(PREFIX+"batch.py"))==digest(subprocess.check_output(["git","-C",str(ROOT),"show","f0db168c4d691a84da1012b37509c46fb52f0605:validation/performance/recursive-v1/"+PREFIX+"batch.py"]))
summary={}
for tag in ("screen","pair-a","pair-b"):
    base=D/(PREFIX+tag)
    raw=base.with_suffix(".json").read_bytes()
    gz=base.with_suffix(".json.gz").read_bytes()
    assert gzip.decompress(gz)==raw
    report=json.loads(raw)
    assert report["passed"] and not report["failures"]
    assert report["source_before"]==report["source_after"]
    ident=report["source_before"]
    assert ident["commit"]=="f0db168c4d691a84da1012b37509c46fb52f0605"
    assert ident["driver"]==sha(D/(PREFIX+"batch.py")) and ident["library"]==sha(LIB) and ident["fixture"]==sha(FIX)
    for p,h in ident["source"].items():
        assert sha(ROOT/p)==h
    receipt=read(base.with_suffix(".launcher.json"))
    assert receipt["exit_status"]==0 and receipt["status"]=="finished"
    assert receipt["log_sha256"]==sha(base.with_suffix(".log"))
    assert receipt["wrapper_sha256_before"]==receipt["wrapper_sha256_after"]==sha(ROOT/"tools/launch_recursive_benchmark.py")
    assert receipt["argv"][0:3]==["taskset","-c","0,1"]
    for side in ("before","after"):
        assert len((D/(PREFIX+tag+".host-"+side+".log")).read_text().splitlines())==1
    assert report["affinity"]==[0,1] and len(report["rounds"])==(2 if tag=="screen" else 34)
    exits=jobs=errors=0
    for trial,row in enumerate(report["rounds"]):
        assert row["trial"]==trial and row["equal"]
        order=["serial","parallel"]
        if (trial+(tag=="pair-b"))%2: order.reverse()
        assert row["order"]==order
        results=[]
        for lane in ("serial","parallel"):
            b=row[lane]
            assert not b["failures"] and not b["competing_after"]
            specs=[(0,66,0)] if lane=="serial" else [(0,33,0),(33,66,1)]
            assert len(b["workers"])==len(specs)
            children=[]
            for (lo,hi,core),w in zip(specs,b["workers"]):
                assert w["exit"]==0 and w["stderr"]=="" and w["affinity"]==[core]
                assert w["argv"][0:3]==["taskset","-c",str(core)]
                assert w["argv"][-3:]==[str(lo),str(hi),str(int(tag=="screen" and trial==1))]
                assert digest(w["stdout"].encode())==w["stdout_sha256"]
                child=json.loads(w["stdout"])
                assert child["affinity"]==[core] and child["peak_rss_kib"]==w["peak_rss_kib"]
                assert [r["index"] for r in child["records"]]==list(range(lo,hi))
                children.extend(child["records"]); exits+=1
            assert children==b["ordered_rows"]
            assert b["worker_peak_sum_kib"]==sum(w["peak_rss_kib"] for w in b["workers"])
            assert b["elapsed_ns"]>0 and b["cpu_ns"]>0
            close(b["cpu_ns"],round(sum(b["cpu_seconds_by_scope"])*1e9))
            semantic=[]
            for i,r in enumerate(children):
                assert r["id"]==expected[i]["input"]["id"] and r["precision"]==expected[i]["input"]["precision"]
                if tag=="screen" and trial==1 and i in (1,34):
                    assert r["error_type"]=="ValueError"
                    errors+=1
                else:
                    assert r["canonical"] and r["proof_sha256"]==expected[i]["proof_sha256"]==digest(expected[i]["proof"].encode())
                    assert r["proof_bytes"]==len(expected[i]["proof"].encode())
                    assert r["native"]==r["python"]==r["certified"]==json.loads(expected[i]["proof"])["certified"]
                    assert r["status"]==expected[i]["status"]
                jobs+=1
                semantic.append({k:v for k,v in r.items() if k not in ("elapsed_ns","cpu_ns","peak_rss_kib")})
            results.append(semantic)
        assert results[0]==results[1]
    item=dict(raw_bytes=len(raw),raw_sha256=digest(raw),gzip_sha256=digest(gz),gzip_bytes=len(gz),worker_exits=exits,job_observations=jobs,expected_errors=errors,launcher_exit=0)
    if tag!="screen":
        item["stats"]={}
        for field in ("elapsed_ns","cpu_ns","worker_peak_sum_kib"):
            a=[r["serial"][field] for r in report["rounds"][4:]]
            b=[r["parallel"][field] for r in report["rounds"][4:]]
            assert len(a)==len(b)==30
            stats=report["stats"][field]
            for lane,data in (("serial",a),("parallel",b)):
                for p in (50,95,99):
                    close(stats[lane]["p"+str(p)],check_q(data,p))
            close(stats["paired_median_reduction"],statistics.median((x-y)/x for x,y in zip(a,b)))
            close(stats["p95_change"],check_q(b,95)/check_q(a,95)-1)
            item["stats"][field]=stats
    summary[tag]=item
print(json.dumps(dict(passed=True,report_count=len(summary),total_worker_exits=sum(v["worker_exits"] for v in summary.values()),total_job_observations=sum(v["job_observations"] for v in summary.values()),reports=summary),indent=2))
