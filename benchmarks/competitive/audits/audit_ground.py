"""Audit the frozen SOS cohort; retain all raw bytes and incomplete lanes."""
import collections
import json
import statistics
import sys
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from pinned_sources import matches_source, matches_competitive_driver
from audit_matrix_external import archive, canonical, sha, stats

ROOT = Path(__file__).resolve().parents[3]

def main(d):
    raw = d / "timing.raw.jsonl"
    records = [json.loads(x) for x in raw.read_bytes().splitlines()]
    h = records[0]
    assert h["schema"] == "dexted-dsp/exact-ground-competitive/v1"
    assert len(h["cases"]) == 33 and h["repeat"] == 15
    foot = records[-1]
    source_ok = (foot["event"] == "footer" and foot["source_unchanged"]
                 and foot["source"] == h["source"]
                 and all(matches_source(k, v, archived=True, revision=h.get("commit")) for k,v in h["source"].items())
                 and sha((ROOT/"benchmarks/suites/fixtures/designed_sos_pilot_v1.json").read_bytes()) == h["fixture_sha256"]
                 and matches_competitive_driver("benchmarks/competitive/runners/ground_compare.py", h["driver_sha256"], archived=True, revision=h.get("commit")))
    receipts = {}
    # The current audit launcher receipt is necessarily in progress. Audit only
    # completed measurement/regression receipts; preserve audit receipts separately.
    for p in (d/"timing.launcher.json", d/"regression.launcher.json"):
        r = json.loads(p.read_text())
        assert r["status"] == "finished"
        assert sha(p.with_name(p.name.replace(".launcher.json",".log")).read_bytes()) == r["log_sha256"]
        assert r["wrapper_sha256_before"] == r["wrapper_sha256_after"]
        receipts[p.name] = r
    groups = collections.defaultdict(list)
    failures, exits, seen = [], collections.Counter(), set()
    measured = warmup = 0
    for c in records[1:]:
        if c["event"] != "child":
            continue
        i,m,b = c["index"],c["method"],c["block"]
        assert (i,m,b) not in seen
        seen.add((i,m,b))
        case=h["cases"][i]
        events=c.get("events",[])
        trials=[t for t in events if t["event"]=="trial"]
        ts=[t for t in trials if t["trial"]>=0]
        measured += len(ts)
        warmup += len(trials)-len(ts)
        exits[str(c.get("actual_exit"))]+=1
        reasons=[]
        if c.get("actual_exit")!=0 or c.get("timed_out") or c.get("parse_errors") or c.get("overlap_before") or c.get("overlap_after"):
            reasons.append("process/parse/overlap failure")
        try:
            assert events == [json.loads(x) for x in bytes.fromhex(c["stdout_hex"]).splitlines()]
            inp=canonical({k:case[k] for k in ("sos","precision","max_gain")})
            assert events[0]["input_sha256"]==sha(inp) and events[0]["id"]==case["id"]
            assert events[0]["method"]==m and events[0]["affinity"]==[0] and events[0]["limits"]==h["limits"]
            if m in ("sympy_decision", "sympy_flint_ground"):
                assert events[0]["backend"]["ground"] == ("flint" if m == "sympy_flint_ground" else "python")
            assert events[-1]["event"]=="end"
            assert [t["trial"] for t in trials]==list(range(-1,15))
            assert len({t["status"] for t in trials})==1
            for t in trials:
                status=t["status"]
                assert status in ("certified","condition_failed","denominator_not_schur","unknown","invalid"),status
                assert status!="invalid" or case.get("expected")=="invalid"
                if m in ("dexted_proof",) and status!="invalid":
                    payload=bytes.fromhex(t["payload_hex"]); p=json.loads(payload)
                    assert canonical(p)==payload and sha(payload)==t["payload_sha256"]
                    assert p["status"]==status
                    if m=="sympy_flint_checked":
                        assert p["input_sha256"]==sha(inp) and t["verified"]
                    else:
                        sections = [[float(x).hex() for x in row[:3]+row[4:]] for row in case["sos"]]
                        ident = dict(precision=case["precision"], sections_hex=sections, model="fixed-real-lti-sos")
                        assert p["sections_hex"]==sections and p["input_digest"]==sha(canonical(ident))
                        assert p["precision"]==case["precision"] and p["max_gain_hex"]==float(case["max_gain"]).hex()
                        assert p["strict"] is True
                        assert t["verified"] == (status!="unknown")
            assert len({t.get("payload_sha256") for t in trials})==1
        except (AssertionError,KeyError,ValueError,TypeError,IndexError) as e:
            reasons.append("evidence/decision failure: "+repr(e))
        if reasons:
            failures.append(dict(id=case["id"],method=m,block=b,exit=c.get("actual_exit"),reasons=reasons,
                                 statuses=dict(collections.Counter(t["status"] for t in trials))))
        groups[i,m].append((b,c,ts,reasons))
    rows=[]
    disagreements=[]
    for i,case in enumerate(h["cases"]):
        lanes={}
        for m in h["methods"]:
            blocks=groups[i,m]
            ts=[t for _,_,samples,_ in blocks for t in samples]
            complete=len(blocks)==2 and {b for b,_,_,_ in blocks}=={0,1} and all(not e and len(t)==15 for _,_,t,e in blocks)
            complete=complete and len({t["status"] for t in ts})==1 and len({t.get("payload_sha256") for t in ts})==1
            lane=dict(complete=bool(complete),observations=len(ts),statuses=dict(collections.Counter(t["status"] for t in ts)))
            if complete:
                lane.update(status=ts[0]["status"],wall_ns=stats([t["wall_ns"] for t in ts]),
                            cpu_ns=stats([t["cpu_ns"] for t in ts]),rss_kib=stats([t["rss_kib"] for t in ts]),
                            cold_wall_ns=stats([c["cold_wall_ns"] for _,c,_,_ in blocks]),
                            child_cpu_ns=stats([c["child_cpu_ns"] for _,c,_,_ in blocks]),
                            child_peak_rss_kib=stats([c["child_peak_rss_kib"] for _,c,_,_ in blocks]),
                            block_p50_ns={str(b):statistics.median(t["wall_ns"] for t in v) for b,_,v,_ in blocks},
                            throughput_s=1e9*len(ts)/sum(t["wall_ns"] for t in ts))
                if m=="dexted_proof" and "producer_ns" in ts[0]:
                    lane["phases_ns"]={k:stats([t[k] for t in ts]) for k in ("producer_ns","json_ns","independent_ns")}
            lanes[m]=lane
        exact=[lanes[m].get("status") for m in ("sympy_decision","flint_decision","sympy_flint_ground")]
        truth=exact[0] if all(x is not None and x==exact[0] for x in exact) else None
        known=case.get("expected")
        observed={m:l.get("status") for m,l in lanes.items() if l["complete"]}
        conclusive={v for v in observed.values() if v!="unknown"}
        if len(conclusive)>1 or (known and any(v not in (known,"unknown") for v in observed.values())):
            disagreements.append(dict(id=case["id"],expected=known,observed=observed))
        row=dict(id=case["id"],sections=len(case["sos"]),analytic_expected=known,external_consensus=truth,lanes=lanes,comparisons={})
        q=lanes["dexted_proof"]
        for m in h["methods"][1:]:
            f=lanes[m]
            if truth not in ("certified","condition_failed","denominator_not_schur") or q.get("status")!=truth or f.get("status")!=truth:
                continue
            ratios=[f["block_p50_ns"][b]/q["block_p50_ns"][b] for b in ("0","1")]
            p95=q["wall_ns"]["p95"]/f["wall_ns"]["p95"]
            row["comparisons"][m]=dict(speed=f["wall_ns"]["p50"]/q["wall_ns"]["p50"],block_speed=ratios,p95_ratio=p95,
                                       win=bool(source_ok and min(ratios)>=1/.95 and p95<=1.05))
        rows.append(row)
    result=dict(schema="dexted-dsp/exact-ground-summary/v1",source=h["commit"],source_ok=bool(source_ok),environment=h["environment"],
                expected_children=h["expected_children"],observed_children=sum(exits.values()),actual_exits=dict(exits),
                measured=measured,warmup=warmup,failures=failures,disagreements=disagreements,rows=rows,receipts=receipts,
                archives={raw.name:archive(raw)},stopped_on_overlap=foot.get("stopped_on_overlap"))
    (d/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","receipts","environment","archives")}))
    for m in h["methods"]:
        print(m,collections.Counter(r["lanes"][m].get("status","incomplete") for r in rows),
              "wins",sum(r["comparisons"].get(m,{}).get("win",False) for r in rows))
    for row in rows:
        print(row["id"], {m:(l.get("status"),round(l.get("wall_ns",{}).get("p50",0)/1e6,3)) for m,l in row["lanes"].items()},
              {m:(round(c["speed"],3),c["win"]) for m,c in row["comparisons"].items()})
if __name__=="__main__":
    main(Path(sys.argv[1]))
