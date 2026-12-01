#!/usr/bin/env python3
"""Independent evidence accounting; archive exact raw bytes and summarize frozen matrix lanes."""
import collections
import gzip
import hashlib
import json
import statistics
import sys
from fractions import Fraction
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from pinned_sources import matches_source
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/"dev/tools/benchmark"))
from archive_recursive_evidence import archive_bytes,publish_new_or_identical

def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def read(p):return json.loads(p.read_text())
def frac(v):return Fraction(int(v[0],16),int(v[1],16))
def quantile(v,q):
    s=sorted(v); i=(len(s)-1)*q;lo=int(i)
    return s[lo]+(s[min(lo+1,len(s)-1)]-s[lo])*(i-lo)
def stats(v):
    return {f"p{q}":quantile(v,q/100) for q in (50,95,99)}
def archive(p):
    b=p.read_bytes();dst=p.with_name(p.name+".gz")
    gz=archive_bytes(dst,b)
    publish_new_or_identical(dst,gz)
    assert gzip.decompress(dst.read_bytes())==b
    return dict(raw_sha256=sha(b),raw_bytes=len(b),archive=dst.name,archive_sha256=sha(gz),archive_bytes=len(gz))

def main(d):
    result={"schema":"dexted-dsp/public-matrix-evidence-summary/v1","archives":{},"launchers":{}}
    for p in sorted(d.glob("*.launcher.json")):
        r=read(p);log=p.with_name(p.name.replace(".launcher.json",".log"))
        assert r["status"]=="finished" and sha(log.read_bytes())==r["log_sha256"],p
        result["launchers"][p.name]=r
    for p in sorted(list(d.glob("*.raw.json"))+list(d.glob("*.raw.jsonl"))):
        result["archives"][p.name]=archive(p)
    legacy=read(d/"legacy.raw.json")
    assert legacy["cases"]==9 and legacy["timed_observations"]==810
    assert any(matches_source(path, legacy["driver_sha256"], archived=True, revision=legacy.get("source_sha"))
               for path in ("dev/tools/benchmark/benchmark_matrix_quotient.py",
                            "dev/tools/benchmark_matrix_quotient.py", "tools/benchmark_matrix_quotient.py"))
    assert sha((ROOT/"benchmarks/mathematics/matrix_polynomial_centered_cases_v1.json").read_bytes())==legacy["fixture_sha256"]
    assert result["launchers"]["legacy.launcher.json"]["exit_status"]==0
    for name,h in legacy["source_hashes"].items():
        # The legacy schema records basenames only, so check both declared layouts.
        assert any(matches_source(prefix+name, h, archived=True, revision=legacy.get("source_sha"))
                   for prefix in ("src/python/dexted_dsp/experimental/matrix/",
                                  "src/dexted_dsp/experimental/")), name
    lrows=[]
    for case in legacy["results"]:
        outputs=case["outputs"];samples=case["samples_ns"]
        assert all(o["status"]=="certified" and o["gram_psd_check"] for o in outputs.values())
        assert all(len(v)==30 for v in samples.values())
        q,f=frac(outputs["quotient"]["norm_upper"]),frac(outputs["flint-direct"]["norm_upper"])
        lrows.append(dict(id=case["id"],metrics={m:stats(v) for m,v in samples.items()},
                          exact_uppers={m:o["norm_upper"] for m,o in outputs.items()},
                          quotient_over_flint_upper=float(q/f) if f else None,
                          quotient_no_looser=q<=f,flint_over_quotient_speed=statistics.median(samples["flint-direct"])/statistics.median(samples["quotient"])))
    result["legacy"]=dict(cases=lrows,observations=810,gram_passes=27,source=legacy["source_sha"],
                          limits="original scope; no per-method CPU/RSS or fixture prep")
    for key in ("screen","screen-fixed"):
        p=d/(key+".raw.json")
        if p.exists():
            s=read(p)
            result[key]=dict(passed=s["passed"],count=len(s["observations"]),failures=[{k:v for k,v in x.items() if k!="payload_hex"} for x in s["observations"] if not x["ok"]])
    p=d/"expanded.raw.jsonl"
    if p.exists():
        records=[json.loads(line) for line in p.read_bytes().splitlines()]
        header=records[0];assert header["event"]=="header"
        footer=records[-1] if records[-1]["event"]=="footer" else None
        source_ok=bool(footer and footer["source_unchanged"] and footer["source"]==header["source"] and all(matches_source(k, v, archived=True, revision=header.get("commit")) for k,v in header["source"].items()))
        groups=collections.defaultdict(list);exits=collections.Counter();failures=[];observed=0;raw_trials=0
        for c in records[1:]:
            if c["event"]!="child":continue
            key=(c["index"],c["method"]);case=header["cases"][key[0]]
            events=c.get("events",[]);trials=[x for x in events if x["event"]=="trial"];measured=[x for x in trials if x["trial"]>=0]
            observed+=len(measured);raw_trials+=len(trials)
            exits[str(c.get("actual_exit"))]+=1
            reasons=[]
            if c.get("actual_exit")!=0 or c.get("timed_out") or c.get("parse_errors") or c.get("overlap_before") or c.get("overlap_after"):reasons.append("process/overlap/parse failure")
            try:
                assert [json.loads(x) for x in bytes.fromhex(c["stdout_hex"]).splitlines()]==events
                begin=events[0];assert begin["event"]=="begin" and begin["id"]==case["id"] and begin["method"]==key[1]
                assert begin["input_sha256"]==sha(canonical(case)) and begin["affinity"]==[0] and begin["limits"]==header["limits"]
                assert events[-1]["event"]=="end"
                assert [x["trial"] for x in trials]==list(range(-1,15))
                audit=[x for x in events if x["event"]=="audit"];assert len(audit)==1
                a=audit[0];assert a["gram_psd"] and a["exact_horner_powers"] and a["tamper_rejected"] and (not a["expected_zero"] or a["exact_zero"])
                for t in trials:
                    assert t["status"]=="certified" and t["verified"]
                    b=bytes.fromhex(t["payload_hex"]);o=json.loads(b)
                    assert canonical(o)==b and len(b)==t["proof_bytes"] and sha(b)==t["payload_sha256"]
                    assert o["norm_upper"]==t["norm_upper"] and frac(t["norm_upper"])>=0
                assert len({t["payload_sha256"] for t in trials})==1
            except Exception as e:reasons.append("mathematical/evidence audit failed: "+repr(e))
            if reasons:failures.append(dict(id=case["id"],method=key[1],block=c["block"],reasons=reasons))
            groups[key].append((c,measured,reasons))
        rows=[]
        for i,case in enumerate(header["cases"]):
            methods={}
            for m in header["methods"]:
                gs=groups[(i,m)]
                complete=len(gs)==2 and {c["block"] for c,_,_ in gs}=={0,1} and all(not e and len(t)==15 for _,t,e in gs)
                ts=[x for _,t,_ in gs for x in t]
                complete=complete and len({x.get("payload_sha256") for x in ts})==1
                mm=dict(complete=bool(complete),observed=len(ts))
                if complete:
                    mm.update(wall_ns=stats([t["wall_ns"] for t in ts]),cpu_ns=stats([t["cpu_ns"] for t in ts]),
                              rss_kib=stats([c["child_peak_rss_kib"] for c,_,_ in gs]),
                              child_cpu_ns=stats([c["child_cpu_ns"] for c,_,_ in gs]),
                              cold_wall_ns=stats([c["cold_wall_ns"] for c,_,_ in gs]),
                              blocks_p50_ns={str(c["block"]):statistics.median([x["wall_ns"] for x in t]) for c,t,_ in gs},
                              phases_ns={k:stats([t[k] for t in ts]) for k in ("prepare_ns","producer_ns","json_ns","independent_ns")},
                              norm_upper=ts[0]["norm_upper"],proof_bytes=ts[0]["proof_bytes"],
                              throughput_s=1e9/statistics.median([t["wall_ns"] for t in ts]))
                methods[m]=mm
            comparisons=[]
            for dm in ("disk","quotient"):
                for fm in ("flint-direct","flint-independent"):
                    q,f=methods[dm],methods[fm]
                    if not(q["complete"] and f["complete"]):continue
                    u,v=frac(q["norm_upper"]),frac(f["norm_upper"])
                    ratios=[f["blocks_p50_ns"][k]/q["blocks_p50_ns"][k] for k in ("0","1")]
                    speed=f["wall_ns"]["p50"]/q["wall_ns"]["p50"]
                    p95=q["wall_ns"]["p95"]/f["wall_ns"]["p95"]
                    comparisons.append(dict(dexted=dm,comparator=fm,speed=speed,block_speed=ratios,p95_ratio=p95,
                       exact_no_looser=u<=v,upper_ratio=float(u/v) if v else None,
                       dominance=bool(source_ok and u<=v and min(ratios)>=1/.95 and p95<=1.05)))
            rows.append(dict(id=case["id"],methods=methods,comparisons=comparisons))
        result["expanded"]=dict(expected_children=header["expected_children"],observed_children=sum(exits.values()),
           measured_observations=observed,all_trial_observations=raw_trials,exits=dict(exits),source_ok=source_ok,
           failures=failures,complete=bool(source_ok and sum(exits.values())==header["expected_children"] and not failures and all(m["complete"] for r in rows for m in r["methods"].values())),
           environment=header["environment"],cases=rows)
    out=d/"summary.json";out.write_text(json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k in ("screen","screen-fixed")},default=str)[:1000])
    if "expanded" in result:print({k:v for k,v in result["expanded"].items() if k not in ("cases","environment","failures")})
if __name__=="__main__":main(Path(sys.argv[1]))
