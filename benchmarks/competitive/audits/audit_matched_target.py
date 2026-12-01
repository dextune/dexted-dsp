"""Audit the separate fixed-target cohort and archive original bytes."""
from pathlib import Path
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "shared"))
from pinned_sources import matches_source
from collections import defaultdict,Counter
from fractions import Fraction
import json,sys,statistics
from audit_matrix_external import archive,sha,canonical,stats,frac
ROOT=Path(__file__).resolve().parents[3]
def main(d):
    report=d/"timing.raw.jsonl"
    records=[json.loads(x) for x in report.read_bytes().splitlines()]
    head=records[0];foot=records[-1]
    assert head["schema"]=="dexted-dsp/matched-target/v1" and len(head["cases"])==28
    assert foot["event"]=="footer" and foot["source_unchanged"] and head["source"]==foot["source"]
    assert all(matches_source(k, v, archived=True, revision=head.get("commit")) for k,v in head["source"].items())
    receipts={}
    for p in sorted(d.glob("*.launcher.json")):
        r=json.loads(p.read_text());assert r["status"]=="finished" and sha(p.with_name(p.name.replace(".launcher.json",".log")).read_bytes())==r["log_sha256"]
        receipts[p.name]=r
    screen=json.loads((d/"screen.log").read_text());assert screen["passed"] and len(screen["observations"])==126
    g=defaultdict(list);fails=[];exits=Counter();n=0
    for child in records[1:-1]:
        assert child["event"]=="child"
        idx,method,block=child["index"],child["method"],child["block"]
        case=head["cases"][idx];e=child.get("events",[])
        measured=[x for x in e if x["event"]=="trial" and x["trial"]>=0]
        n+=len(measured);exits[str(child.get("actual_exit"))]+=1
        try:
            assert child["actual_exit"]==0 and not child["timed_out"] and not child["parse_errors"] and not child["overlap_after"] and not child["overlap_before"]
            assert e==[json.loads(x) for x in bytes.fromhex(child["stdout_hex"]).splitlines()]
            assert e[0]["input_sha256"]==sha(canonical(case)) and e[0]["id"]==case["id"] and e[0]["affinity"]==[0] and e[0]["limits"]==head["limits"]
            assert e[-1]["event"]=="end" and [x["trial"] for x in e if x["event"]=="trial"]==list(range(-1,5))
            for t in e[1:-1]:
                assert t["verified"]
                b=bytes.fromhex(t["payload_hex"]);p=json.loads(b)
                assert canonical(p)==b and sha(b)==t["payload_sha256"]
                if method=="flint-target":
                    assert p["input_sha256"]==sha(canonical(case)) and p["target"]==case["target"]
                    assert t["status"]==("positive" if p["positive"] else "negative")
                else:
                    assert p["norm_upper"]==t["norm_upper"]
                    assert t["status"]==("positive" if t["bound_status"]=="certified" and frac(p["norm_upper"])<=frac(case["target"]) else "unknown")
            assert len({t["payload_sha256"] for t in measured})==1
            g[idx,method].append((block,measured,child))
        except (AssertionError,KeyError,ValueError,TypeError) as exc:
            fails.append(dict(id=case["id"],method=method,block=block,exit=child.get("actual_exit"),reason=str(exc),trial_statuses=[x.get("status") for x in measured]))
    rows=[]
    for idx,case in enumerate(head["cases"]):
        row={"id":case["id"],"target":case["target"],"lanes":{}}
        for method in head["methods"]:
            blocks=g[idx,method]
            if len(blocks)!=2:
                row["lanes"][method]={"complete":False,"blocks":len(blocks)};continue
            ts=[t for _,samples,_ in blocks for t in samples]
            assert len({t["status"] for t in ts})==1 and len({t["payload_sha256"] for t in ts})==1
            lane=dict(complete=True,status=ts[0]["status"],observations=len(ts),
                      wall_ns=stats([t["wall_ns"] for t in ts]),cpu_ns=stats([t["cpu_ns"] for t in ts]),
                      rss_kib=stats([t["rss_kib"] for t in ts]),
                      cold_wall_ns=stats([c["cold_wall_ns"] for _,_,c in blocks]),
                      child_cpu_ns=stats([c["child_cpu_ns"] for _,_,c in blocks]),
                      child_peak_rss_kib=stats([c["child_peak_rss_kib"] for _,_,c in blocks]),
                      block_p50_ns={str(b):statistics.median(t["wall_ns"] for t in samples) for b,samples,_ in blocks},
                      throughput_per_second=1e9*len(ts)/sum(t["wall_ns"] for t in ts))
            row["lanes"][method]=lane
        q,f=(row["lanes"][k] for k in ("quotient-target","flint-target"))
        if q["complete"] and f["complete"]:
            assert not(q["status"]=="positive" and f["status"]=="negative")
            if q["status"]==f["status"]=="positive":
                ratios=[f["block_p50_ns"][b]/q["block_p50_ns"][b] for b in ("0","1")]
                row.update(speed=f["wall_ns"]["p50"]/q["wall_ns"]["p50"],block_speed=ratios,
                           p95_ratio=q["wall_ns"]["p95"]/f["wall_ns"]["p95"],
                           win=all(x>=1/.95 for x in ratios) and q["wall_ns"]["p95"]<=1.05*f["wall_ns"]["p95"])
        rows.append(row)
    result=dict(schema="dexted-dsp/matched-target-summary/v1",source=head["commit"],environment=head["environment"],
                expected_children=head["expected_children"],observed_children=sum(exits.values()),actual_exits=exits,
                measured=n,screen=126,failures=fails,rows=rows,receipts=receipts,
                archives={report.name:archive(report)},stopped_on_overlap=foot["stopped_on_overlap"])
    (d/"summary.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
    print(json.dumps(dict(measured=n,exits=exits,failures=fails,positive={m:sum(r["lanes"][m].get("status")=="positive" for r in rows) for m in head["methods"]},both_positive=sum("speed" in r for r in rows),wins=sum(r.get("win",False) for r in rows))))
    for row in rows:
        q,f=(row["lanes"][k] for k in ("quotient-target","flint-target"))
        print(row["id"],q.get("status"),f.get("status"),round(row.get("speed",0),3),row.get("win"),[round(x,3) for x in row.get("block_speed",[])])
if __name__=="__main__":main(Path(sys.argv[1]))
