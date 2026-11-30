#!/usr/bin/env python3
"""Check merged evidence without rerunning or pooling performance trials.

Historical output paths map by their exact repository evidence suffix.
Original raw bytes are decoded in memory from committed gzip archives.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "validation/performance/recursive-v1/"
EVIDENCE = ROOT / PREFIX
REMOTE = "1969d00016f3b44ba46033113fe84c46860a8f65"
SOURCE_ORIGIN = "25c759214edc89628bb991cc476f4d470d26f53d"
LOCAL = "3907d686719f8ab359fd8812df4bb4a0f278fb0a"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    output = parser.parse_args().output.resolve()
    started = datetime.now(timezone.utc).isoformat()
    with output.open("x") as stream:
        json.dump({"status": "running", "started_at": started}, stream)
        stream.write("\n")
    failures, checked = [], {}

    def check(condition, label):
        if not condition:
            failures.append(label)

    def read(path, expected=None):
        data = path.read_bytes()
        name = str(path.relative_to(ROOT))
        got = sha(data)
        checked[name] = {"sha256": got, "bytes": len(data)}
        if expected:
            check(got == expected, name + ": hash mismatch")
        return data

    entries = []
    for item in git("ls-tree", "-r", "-z", REMOTE, "--", "src", "tests").split(b"\0"):
        if item:
            metadata, name = item.split(b"\t", 1)
            _, kind, object_id = metadata.split()
            check(kind == b"blob", "Unexpected non-blob source entry")
            entries.append((name.decode(), object_id))
    request = b"".join(object_id + b"\n" for _, object_id in entries)
    blobs = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input=request,
                           stdout=subprocess.PIPE, check=True).stdout
    offset, mismatches = 0, []
    for name, object_id in entries:
        end = blobs.index(b"\n", offset)
        got, kind, size = blobs[offset:end].split()
        size = int(size)
        check(got == object_id and kind == b"blob", "Wrong Git blob: " + name)
        if (ROOT / name).read_bytes() != blobs[end + 1:end + 1 + size]:
            mismatches.append(name)
        offset = end + size + 2
    tracked = set(git("ls-files", "-z").decode().rstrip("\0").split("\0"))
    paths = {p for p in tracked if p.startswith(("src/", "tests/"))}
    check(paths == {name for name, _ in entries}, "Production path set changed")
    check(not mismatches, "Production/test bytes differ: " + repr(mismatches))
    check(not git("ls-files", "--others", "--exclude-standard", "--", "src", "tests").strip(),
          "Untracked source/test files exist")
    check(not git("diff", SOURCE_ORIGIN, REMOTE, "--", "src", "tests").strip(),
          "Remote evidence-only follow-up changed production/test bytes")

    index_data = read(EVIDENCE / "archive-index.json")
    index = json.loads(index_data)
    rows = [row for row in index["runs"]
            if re.match(r"r(?:26|27|28|29|30[bcd]?|31|32)-", Path(row["raw_path"]).name)]
    check(len(index["runs"]) == 134, "Unexpected total indexed report count")
    check(len(rows) == 53, "Unexpected merged phase report count")
    check(len({row["raw_path"] for row in index["runs"]}) == len(index["runs"]),
          "Duplicate indexed raw report path")
    reports, raw_tracked = [], []
    qualifications, exits = Counter(), Counter()
    cohorts = defaultdict(lambda: {"reports": 0, "case_observations": 0, "runs": []})
    for row in rows:
        label = Path(row["raw_path"]).stem
        archive_bytes = read(ROOT / row["archive_path"], row["archive_sha256"])
        raw_bytes = gzip.decompress(archive_bytes)
        check(len(archive_bytes) == row["archive_bytes"], label + ": archive byte count")
        check(len(raw_bytes) == row["raw_bytes"] and sha(raw_bytes) == row["raw_sha256"],
              label + ": original raw hash/length")
        if row["raw_path"] in tracked:
            raw_tracked.append(row["raw_path"])
        local_raw = ROOT / row["raw_path"]
        if local_raw.exists():
            check(local_raw.read_bytes() == raw_bytes, label + ": retained raw changed")
        raw = json.loads(raw_bytes)
        manifest = json.loads(read(ROOT / row["manifest_path"], row["manifest_sha256"]))
        outputs = {}
        for artifact in manifest["outputs"]:
            historical = artifact["path"]
            check(historical.count(PREFIX) == 1, label + ": ambiguous output path")
            suffix = PREFIX + historical.split(PREFIX, 1)[1]
            check(".." not in Path(suffix).parts, label + ": output path escape")
            outputs[suffix] = artifact["sha256"]
            if suffix == row["raw_path"]:
                check(sha(raw_bytes) == artifact["sha256"], label + ": raw output hash")
            else:
                read(ROOT / suffix, artifact["sha256"])
        log_name = PREFIX + label + ".log"
        receipt_name = PREFIX + label + ".launcher.json"
        check({row["raw_path"], row["archive_path"], log_name, receipt_name} <= outputs.keys(),
              label + ": required output missing from manifest")
        receipt = json.loads(read(ROOT / receipt_name))
        read(ROOT / log_name, receipt["log_sha256"])
        check(receipt["status"] == "finished", label + ": unfinished actual launcher")
        check(receipt["exit_status"] == manifest["run"]["exit_status"] == 0,
              label + ": actual exit mismatch/nonzero")
        check(receipt["wrapper_sha256_before"] == receipt["wrapper_sha256_after"],
              label + ": launcher changed")
        check(raw["passed"] is True and raw["inputs_unchanged"] is True and
              row["passed_equality_and_completion"] is True and
              manifest["run"]["benchmark_passed"] is True,
              label + ": equality/completion/source gate")
        check(all(item["sha256"] == item["sha256_after"] for item in manifest["input_artifacts"]),
              label + ": captured input hash changed")
        count = len(raw["records"])
        qualifications[row["performance_adoption"]] += 1
        exits[str(receipt["exit_status"])] += 1
        cohort = json.dumps(manifest["environment"], sort_keys=True)
        cohorts[cohort]["reports"] += 1
        cohorts[cohort]["case_observations"] += count
        cohorts[cohort]["runs"].append(label)
        reports.append({"run": label, "case_observations": count,
                        "current_qualification": row["performance_adoption"],
                        "raw_sha256": row["raw_sha256"]})
    observations = sum(item["case_observations"] for item in reports)
    check(observations == 1659, "Unexpected merged report-case observation count")
    check(dict(qualifications) == {"rejected": 44, "diagnostic": 5, "adopted": 4},
          "Unexpected qualification counts: " + repr(qualifications))
    check(not raw_tracked, "Large raw phase reports were accidentally staged")
    for label in ("r27-integer-jury", "r27-hybrid-confirm"):
        row = next(row for row in rows if Path(row["raw_path"]).stem == label)
        check(row["performance_adoption"] == "rejected" and
              row["decision_history"][-1]["decision"] == "rejected" and
              any(item["decision"] == "adopted" for item in row["decision_history"]),
              label + ": initial adoption and withdrawal not both retained")
    check((EVIDENCE / "archive-index.json").read_bytes() == index_data, "Index changed during audit")

    doc_checks = []
    for tool in ("tools/check_links.py", "tools/check_documentation.py"):
        child = subprocess.run([sys.executable, tool], cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        doc_checks.append({"tool": tool, "actual_exit_status": child.returncode, "output": child.stdout})
        check(child.returncode == 0, tool + " failed")
        print(tool, "exit", child.returncode, child.stdout, flush=True)
    check(not git("diff", "--name-only", "--diff-filter=U").strip(), "Unresolved merge conflicts")
    result = {
        "schema": "dexted-dsp/merged-checkpoint-integrity/v1",
        "status": "passed" if not failures else "failed",
        "started_at": started, "completed_at": datetime.now(timezone.utc).isoformat(),
        "script_sha256": sha(Path(__file__).read_bytes()), "parents": [LOCAL, REMOTE],
        "production": {"source_origin": SOURCE_ORIGIN, "inherited_remote_commit": REMOTE,
                       "source_and_test_files_compared": len(entries), "mismatches": mismatches},
        "historical_audit": "final-checkpoint-integrity.json is unchanged historical 3907d68/84d0 evidence, not merged-source qualification.",
        "archive_index_sha256": sha(index_data), "total_index_entries": len(index["runs"]),
        "merged_phase_reports": len(rows), "report_case_observations": observations,
        "current_qualifications": dict(qualifications), "actual_benchmark_exit_counts": dict(exits),
        "cohorts": [{"environment": json.loads(key), **value} for key, value in cohorts.items()],
        "reports": reports, "artifact_count": len(checked), "artifacts": checked,
        "documentation_checks": doc_checks, "failures": failures,
        "scope": ["No performance trials were rerun, dropped, pooled or reweighted.",
                  "Report-case observations include repeat/control runs, not distinct workloads.",
                  "Original R32 speed gains qualify 84d0 on EPYC; module repair qualification is a separate N100 comparison.",
                  "No claim of global nonregression or practical optimization exhaustion."]}
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "reports": len(rows),
                      "observations": observations, "artifacts": len(checked), "failures": failures}), flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
