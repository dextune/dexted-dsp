#!/usr/bin/env python3
"""Read-only, independent exact-sample audit of the four historical R31 runs.

This script never imports production or benchmark modules and never runs a
benchmark. It writes a new audit output only; original artifacts are immutable.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path

STEMS = ("r31-bulk-norm", "r31-matrix-confirm",
         "r31-distinct-supplement", "r31-supplement-confirm")
ORIGINAL = ("scalar", "dense2", "dense3", "dense4", "constant", "zero")
SUPPLEMENT = ("distinct-m1-d0", "distinct-m1-d1", "distinct-m2-d8",
              "distinct-m2-d16", "distinct-m3-d4", "distinct-m3-d8",
              "distinct-m4-d4", "distinct-m4-d8", "repeat-first-m2-d16",
              "repeat-tail-m2-d16", "repeat-first-m4-d8", "repeat-tail-m4-d8")
MODES = (("one-shot", 8), ("prepared", 32), ("prepared", 128))
DRIVERS = {"tools/benchmark_recursive_optimization.py":
           "086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5",
           "tools/benchmark_recursive_supplement.py":
           "ef822d9ead860f77637005135df7e90f0d90bf1aa156143c87119995ace5a94b"}
FIXTURE = "500d2e106af784e28b777ce896d4d8d50ab8309d688235dabf2936cd516cf5a3"
BASELINE = "84d0fc5d8e0ba98f4d71b726eb66655e0d6d57f3"
TAIL = "src/dexted_dsp/experimental/matrix_tail.py"
SOURCE = "0a81047cb509ceec88d1474ac4e737cfb04766114133548a828f832559090cb8"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def percentile(values, numerator):
    values = sorted(values)
    at = Fraction((len(values)-1)*numerator, 100)
    lo = at.numerator // at.denominator
    return Fraction(values[lo]) + (at-lo)*(values[min(lo+1, len(values)-1)]-values[lo])


def median(values):
    values = sorted(values)
    n = len(values)
    return values[n//2] if n % 2 else (values[n//2-1]+values[n//2])/2


def close(observed, expected):
    return math.isclose(observed, float(expected), rel_tol=1e-12, abs_tol=1e-12)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("refusing to replace an existing audit")
    root = args.evidence_dir.resolve()
    findings = []
    exact_rows = {}
    runs = []
    reference_sources = None

    def require(condition, reason):
        if not condition:
            findings.append(reason)

    for number, stem in enumerate(STEMS):
        path = root/(stem+".json")
        raw = path.read_bytes()
        data = json.loads(raw)
        receipt_path = root/(stem+".launcher.json")
        receipt = json.loads(receipt_path.read_bytes())
        cwd = Path(receipt["cwd"])
        checks_start = len(findings)
        expected = ORIGINAL if number < 2 else SUPPLEMENT
        ids = [f"matrix/{case}/{mode}/{size}" for case in expected for mode, size in MODES]
        require([x["spec"]["id"] for x in data["records"]] == ids, stem+": case population/order")
        require(data["passed"] is True and data["failures"] == [], stem+": report status")
        require(data["seed"] == 20261130 and data["trials"] == 30 and data["warmups"] == 3,
                stem+": seed/trial/warmup contract")
        require(data["inputs_unchanged"] is True, stem+": inputs_unchanged")
        require(data["sources_before"] == data["sources_after"], stem+": complete source identity changed")
        if reference_sources is None:
            reference_sources = data["sources_before"]
        require(data["sources_before"] == reference_sources, stem+": source differs from first run")
        require(receipt["exit_status"] == 0 and receipt["status"] == "finished", stem+": child exit")
        require(receipt["argv"][1:] == data["argv"], stem+": argv receipt/report disagreement")
        require(receipt["log_sha256"] == sha(root/(stem+".log")), stem+": log hash")
        require(receipt["wrapper_sha256_before"] == receipt["wrapper_sha256_after"] == sha(Path(receipt["wrapper"])),
                stem+": launcher wrapper hash")
        driver = data["argv"][0]
        require(data["driver_sha256"] == data["driver_sha256_after"] == DRIVERS[driver] == sha(cwd/driver),
                stem+": frozen driver hash")
        require(data["fixture_sha256"] == FIXTURE == sha(cwd/"benchmarks/suites/fixtures/hybrid_pilot_v1.json"),
                stem+": frozen fixture hash")
        if number >= 2:
            dependency = {"tools/benchmark_recursive_optimization.py": DRIVERS["tools/benchmark_recursive_optimization.py"]}
            require(data["driver_dependencies_before"] == data["driver_dependencies_after"] == dependency
                    and data["driver_dependencies_unchanged"] is True, stem+": driver dependency hash")
            require(data["supplement"]["expected_corpus_hex_stream_sha256"] ==
                    "2372949eb60407d011b4d92078b2bfeac2337ec7b0404f7fc5c89689326bf18a", stem+": supplement identity")
        require(datetime.fromisoformat(receipt["started_at"]) <= datetime.fromisoformat(data["started_at"])
                <= datetime.fromisoformat(data["completed_at"]) <= datetime.fromisoformat(receipt["completed_at"]),
                stem+": receipt/report chronology")
        for lane in ("baseline", "candidate"):
            source = data["sources_before"][lane]
            source_root = Path(data["argv"][data["argv"].index("--"+lane)+1])
            require(source["commit"] == BASELINE, stem+": "+lane+" commit")
            for rel, digest in source["source_sha256"].items():
                require(sha(source_root/rel) == digest, stem+": current "+lane+" source "+rel)
        a = data["sources_before"]["baseline"]["source_sha256"]
        b = data["sources_before"]["candidate"]["source_sha256"]
        require(set(a) == set(b) and [p for p in a if a[p] != b[p]] == [TAIL], stem+": unexpected production changes")
        require(b[TAIL] == SOURCE, stem+": frozen candidate hash")

        rows = []
        exact_rows[stem] = {}
        for record in data["records"]:
            name = record["spec"]["id"]
            where = stem+" "+name
            require(record["errors"] == [], where+": errors")
            first = record["baseline"][0]
            reference_proof = (first["proof_sha256"], first["proof_bytes"], first["statuses"])
            require(len(first["proof_sha256"]) == record["spec"]["batch_size"], where+": proof population")
            elapsed = {}
            cpu = {}
            output = {"id": name, "summary_ms": {}, "cpu_summary_ms": {}}
            for lane in ("baseline", "candidate"):
                samples = record[lane]
                require(len(samples) == 34, where+" "+lane+": sample count")
                require([x["trial"] for x in samples] == list(range(34)), where+" "+lane+": trial sequence")
                require([x["phase"] for x in samples] == ["first"]+["warmup"]*3+["measured"]*30,
                        where+" "+lane+": phase sequence")
                require(samples[0].get("old_consumer_valid") is True, where+" "+lane+": first proof old-consumer audit")
                require(all((x["proof_sha256"], x["proof_bytes"], x["statuses"]) == reference_proof for x in samples),
                        where+" "+lane+": proof/status mismatch")
                require(all(type(x["elapsed_ns"]) is int and x["elapsed_ns"] > 0
                            and type(x["cpu_ns"]) is int and x["cpu_ns"] > 0 for x in samples), where+": invalid times")
                elapsed[lane] = [x["elapsed_ns"] for x in samples[4:]]
                cpu[lane] = [x["cpu_ns"] for x in samples[4:]]
                output["summary_ms"][lane] = {}
                output["cpu_summary_ms"][lane] = {}
                for q in (50, 95, 99):
                    value = percentile(elapsed[lane], q)/1000000
                    require(close(record["summary"][lane][f"p{q}_ms"], value), where+f": {lane} p{q}")
                    output["summary_ms"][lane][f"p{q}"] = float(value)
                    output["cpu_summary_ms"][lane][f"p{q}"] = float(percentile(cpu[lane], q)/1000000)
            paired = [1-Fraction(c, a) for a, c in zip(elapsed["baseline"], elapsed["candidate"])]
            gain = median(paired)
            p95loss = percentile(elapsed["candidate"], 95)/percentile(elapsed["baseline"], 95)-1
            require(len(record["paired_reductions"]) == 30 and all(close(a, b) for a,b in zip(record["paired_reductions"], paired)),
                    where+": stored paired reductions")
            require(close(record["median_paired_reduction"], gain), where+": stored paired median")
            output.update(paired_median_reduction_pct=float(100*gain), p95_increase_pct=float(100*p95loss),
                          cpu_paired_median_reduction_pct=float(100*median([1-Fraction(c,a) for a,c in zip(cpu["baseline"],cpu["candidate"])])),
                          cpu_p95_increase_pct=float(100*(percentile(cpu["candidate"],95)/percentile(cpu["baseline"],95)-1)))
            rows.append(output)
            exact_rows[stem][name] = (gain, p95loss, output)
        gz = root/(stem+".json.gz")
        if gz.exists():
            require(gzip.decompress(gz.read_bytes()) == raw, stem+": lossless gzip")
        runs.append({"name": stem, "raw_sha256": hashlib.sha256(raw).hexdigest(),
                     "receipt_sha256": sha(receipt_path), "receipt_exit_status": receipt["exit_status"],
                     "started_at": data["started_at"], "completed_at": data["completed_at"],
                     "cpu": data["cpu"], "cpu_model": data["cpu_model"], "python": data["python"],
                     "source_hashes": data["sources_before"], "record_count": len(rows),
                     "lossless_gzip_present": gz.exists(), "archive_manifest_present": (root/(stem+".manifest.json")).exists(),
                     "findings": findings[checks_start:], "cases": rows})
    cohorts = {}
    for cohort, (left, right) in {"original18": STEMS[:2], "supplement36": STEMS[2:]}.items():
        a, b = exact_rows[left], exact_rows[right]
        rows = [{"id": name, "paired_median_reduction_pct": [a[name][2]["paired_median_reduction_pct"], b[name][2]["paired_median_reduction_pct"]],
                 "p95_increase_pct": [a[name][2]["p95_increase_pct"], b[name][2]["p95_increase_pct"]]}
                for name in a]
        cohorts[cohort] = {"all_cases": rows,
            "repeat_median_gain_at_least_5pct": [r for r in rows if a[r["id"]][0] >= Fraction(1,20) and b[r["id"]][0] >= Fraction(1,20)],
            "repeat_p95_increase_over_5pct": [r for r in rows if a[r["id"]][1] > Fraction(1,20) and b[r["id"]][1] > Fraction(1,20)],
            "repeat_negative_medians": [r for r in rows if a[r["id"]][0] < 0 and b[r["id"]][0] < 0]}
    report = {"schema": "r31-independent-historical-quantitative-audit/v1",
              "recorded_at": datetime.now(timezone.utc).isoformat(),
              "assertion_tested": "All stored observations, source maps, receipt/log/driver hashes and statistics in the four declared historical R31 comparisons match their raw samples and currently preserved frozen files.",
              "non_claims": ["Not correctness qualification: independent review has identified a protocol compatibility blocker in the measured source.",
                             "Not qualification of a repaired source, universal nonregression, or performance adoption.",
                             "AB/BA order and worker limits are established by the frozen driver implementation; raw reports do not independently log each process start or scheduling order.",
                             "Supplement corpus fingerprint is declared by the frozen wrapper; it was not observed independently per worker."],
              "script_sha256": sha(Path(__file__)), "evidence_directory": str(root),
              "audit_passed": not findings, "findings": findings, "runs": runs, "cohorts": cohorts}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as output:
        json.dump(report, output, indent=2, sort_keys=True)
        output.write("\n")
    print(json.dumps({"audit_passed": report["audit_passed"], "findings": findings,
                      "cohorts": {k:{"repeat_gains":v["repeat_median_gain_at_least_5pct"],
                                      "repeat_tails":v["repeat_p95_increase_over_5pct"],
                                      "repeat_negative_median_count":len(v["repeat_negative_medians"])} for k,v in cohorts.items()}}, indent=2))
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
