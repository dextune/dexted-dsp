#!/usr/bin/env python3
"""Read-only checkpoint audit; only its new result JSON is written."""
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
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "validation/performance/recursive-v1"
BASELINE = "84d0fc5d8e0ba98f4d71b726eb66655e0d6d57f3"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    started = datetime.now(timezone.utc).isoformat()
    with output.open("x") as stream:
        json.dump({"status": "running", "started_at": started}, stream)
        stream.write("\n")
    failures = []
    artifacts = {}

    def check(condition, message):
        if not condition:
            failures.append(message)

    def file_info(path):
        path = path.resolve()
        if path not in artifacts:
            if not path.is_file():
                failures.append("Missing artifact: " + str(path))
                return None
            content = path.read_bytes()
            artifacts[path] = {"sha256": digest(content), "bytes": len(content)}
        return artifacts[path]

    def expected_hash(path, expected, label):
        info = file_info(path)
        check(info is not None and info["sha256"] == expected, label + " hash mismatch")
        return info

    # Read baseline blobs in one Git batch and compare actual working-tree bytes.
    entries = []
    for entry in git("ls-tree", "-r", "-z", BASELINE, "--", "src", "tests").split(b"\0"):
        if entry:
            metadata, name = entry.split(b"\t", 1)
            _, kind, object_id = metadata.split()
            check(kind == b"blob", "Unexpected non-blob production entry: " + name.decode())
            entries.append((name.decode(), object_id))
    request = b"".join(object_id + b"\n" for _, object_id in entries)
    blobs = subprocess.run(["git", "cat-file", "--batch"], cwd=ROOT, input=request,
                           stdout=subprocess.PIPE, check=True).stdout
    offset = 0
    source_mismatches = []
    for name, object_id in entries:
        end = blobs.index(b"\n", offset)
        got, kind, size = blobs[offset:end].split()
        check(got == object_id and kind == b"blob", "Git batch identity: " + name)
        size = int(size)
        content = blobs[end+1:end+1+size]
        offset = end+size+2
        path = ROOT / name
        if not path.is_file() or path.read_bytes() != content:
            source_mismatches.append(name)
    tracked = set(git("ls-files", "-z").decode().rstrip("\0").split("\0"))
    tracked_production = {p for p in tracked if p.startswith(("src/", "tests/"))}
    expected_production = {name for name, _ in entries}
    untracked_production = git("ls-files", "--others", "--exclude-standard", "--", "src", "tests").decode().splitlines()
    check(not source_mismatches, "Production bytes differ: " + repr(source_mismatches))
    check(tracked_production == expected_production, "Production tracked path set differs from accepted baseline")
    check(not untracked_production, "Untracked production/test files: " + repr(untracked_production))
    source_result = {
        "accepted_commit": BASELINE,
        "observed_main_commit": git("rev-parse", "HEAD").decode().strip(),
        "files_compared_byte_for_byte": len(entries),
        "source_mismatches": source_mismatches,
        "untracked_production_files": untracked_production,
        "tracked_path_sets_equal": tracked_production == expected_production,
    }
    print("Production:", len(entries), "baseline blobs compared; mismatches", len(source_mismatches), flush=True)

    index_path = EVIDENCE / "archive-index.json"
    index_bytes = index_path.read_bytes()
    index = json.loads(index_bytes)
    rows = [row for row in index["runs"]
            if re.match(r"r(?:26|27|28|29|30b?|30c|31|32)-", Path(row["raw_path"]).name)]
    check(len(rows) == 47, "Expected 47 phase reports, observed " + str(len(rows)))
    check(len({row["raw_path"] for row in rows}) == len(rows), "Duplicate phase report paths")
    reports = []
    groups = defaultdict(lambda: {"reports": 0, "case_observations": 0})
    qualifications = Counter()
    exit_statuses = Counter()
    artifact_failure_start = len(failures)
    for row in rows:
        raw_path, archive_path, manifest_path = (ROOT / row[key] for key in
                                               ("raw_path", "archive_path", "manifest_path"))
        label = raw_path.stem
        raw_info = expected_hash(raw_path, row["raw_sha256"], label + " raw")
        archive_info = expected_hash(archive_path, row["archive_sha256"], label + " gzip")
        expected_hash(manifest_path, row["manifest_sha256"], label + " manifest")
        if raw_info is None or archive_info is None or not manifest_path.is_file():
            continue
        check(raw_info["bytes"] == row["raw_bytes"], label + " raw size mismatch")
        check(archive_info["bytes"] == row["archive_bytes"], label + " archive size mismatch")
        raw_bytes = raw_path.read_bytes()
        try:
            check(gzip.decompress(archive_path.read_bytes()) == raw_bytes, label + " gzip is not lossless")
        except (OSError, EOFError) as error:
            failures.append(label + " corrupt gzip: " + str(error))
        raw = json.loads(raw_bytes)
        manifest = json.loads(manifest_path.read_bytes())
        declared_outputs = set()
        for artifact in manifest["outputs"]:
            path = (Path(row["manifest_experiment_root"]) / artifact["path"]).resolve()
            expected_hash(path, artifact["sha256"], label + " output " + artifact["path"])
            declared_outputs.add(path)
        log_path = EVIDENCE / (label + ".log")
        receipt_path = EVIDENCE / (label + ".launcher.json")
        check({raw_path.resolve(), archive_path.resolve(), log_path.resolve(), receipt_path.resolve()} <= declared_outputs,
              label + " manifest omits required raw/archive/log/receipt")
        if not receipt_path.is_file() or not log_path.is_file():
            failures.append(label + " missing actual launcher receipt/log")
            continue
        receipt = json.loads(receipt_path.read_bytes())
        expected_hash(log_path, receipt["log_sha256"], label + " receipt log")
        check(receipt["status"] == "finished", label + " launcher did not finish")
        check(receipt["exit_status"] == manifest["run"]["exit_status"], label + " recorded exit mismatch")
        check(receipt["wrapper_sha256_before"] == receipt["wrapper_sha256_after"], label + " launcher changed")
        check(raw["passed"] == row["passed_equality_and_completion"], label + " equality gate mismatch")
        check(raw["passed"] == manifest["run"]["benchmark_passed"], label + " manifest equality gate mismatch")
        check(raw["inputs_unchanged"] is True, label + " executed inputs changed")
        count = len(raw["records"])
        qualification = row["performance_adoption"]
        if qualification == "adopted":
            check(receipt["exit_status"] == 0 and raw["passed"] is True, label + " adopted without successful execution")
        reports.append({"run": label, "case_observations": count,
                        "current_qualification": qualification})
        family = label.split("-", 1)[0]
        groups[family]["reports"] += 1
        groups[family]["case_observations"] += count
        qualifications[qualification] += 1
        exit_statuses[str(receipt["exit_status"])] += 1
    observations = sum(row["case_observations"] for row in reports)
    adopted = sorted(row["run"] for row in reports if row["current_qualification"] == "adopted")
    check(observations == 1477, "Expected 1477 case observations, observed " + str(observations))
    check(adopted == ["r32-integer-bernstein", "r32-integer-bernstein-confirm"],
          "Current phase adopted set is not exactly the two R32 reports: " + repr(adopted))
    print("Phase archives:", len(reports), "reports;", observations, "case observations;", dict(qualifications), flush=True)

    withdrawal_path = EVIDENCE / "r27-withdrawal-archive-update.json"
    withdrawal = json.loads(withdrawal_path.read_bytes())
    by_name = {Path(row["raw_path"]).stem: row for row in rows}
    withdrawal_failure_start = len(failures)
    for change in withdrawal["changes"]:
        label = change["run"]
        row = by_name[label]
        expected_hash(EVIDENCE / change["initial_manifest"], change["initial_manifest_sha256"], label + " initial manifest")
        expected_hash(ROOT / row["manifest_path"], change["current_manifest_sha256"], label + " current withdrawal manifest")
        expected_hash(ROOT / row["archive_path"], change["archive_sha256"], label + " unchanged withdrawal gzip")
        check(row["performance_adoption"] == "rejected", label + " withdrawal not effective in current index")
        history = row["decision_history"]
        check(any(x["decision"] == "adopted" for x in history) and history[-1]["decision"] == "rejected",
              label + " initial adoption/withdrawal history not retained")
        check(change["archive_bytes_unchanged"] is True, label + " withdrawal archive equality not asserted")
    withdrawal_verified = len(failures) == withdrawal_failure_start
    check(index_path.read_bytes() == index_bytes, "Archive index changed during this audit")
    artifact_integrity_passed = len(failures) == artifact_failure_start

    # Existing repository link and localization/data checks run without alteration.
    docs = git("diff", "--name-only", "--", "*.md").decode().splitlines()
    doc_bytes = {name: (ROOT / name).read_bytes() for name in docs}
    documentation_checks = []
    for tool in ("tools/check_links.py", "tools/check_documentation.py"):
        child = subprocess.run([sys.executable, tool], cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        print("DOCUMENTATION CHECK", tool, "exit", child.returncode, flush=True)
        print(child.stdout, end="" if child.stdout.endswith("\n") else "\n", flush=True)
        documentation_checks.append({"tool": tool, "tool_sha256": digest((ROOT / tool).read_bytes()),
                                     "actual_exit_status": child.returncode, "output": child.stdout})
        check(child.returncode == 0, tool + " failed")

    # Existence alone is insufficient: ignored raw benchmark JSONs are not published.
    all_raw = {(ROOT / row["raw_path"]).resolve() for row in index["runs"]}
    local_targets = set()
    linked_raw_reports = []
    external_repo_targets = []
    for name, content in doc_bytes.items():
        text = re.sub(r"^```[^\n]*\n.*?^```[^\n]*$", "", content.decode(), flags=re.M | re.S)
        links = re.findall(r"\]\(([^)]+)\)", text)
        links += re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, flags=re.M)
        for raw_link in links:
            link = raw_link.split()[0].strip("<>")
            if "://" in link or link.startswith(("#", "mailto:")):
                continue
            value = unquote(link.split("#", 1)[0])
            if not value:
                continue
            target = ((ROOT / name).parent / value).resolve()
            if target in all_raw:
                linked_raw_reports.append({"document": name, "link": link})
            try:
                relative = str(target.relative_to(ROOT))
            except ValueError:
                external_repo_targets.append({"document": name, "link": link})
                continue
            check(target.exists(), name + " missing local target " + link)
            if target.is_file():
                local_targets.add(relative)
            elif target.is_dir():
                check(any(p.startswith(relative.rstrip("/") + "/") for p in tracked),
                      name + " links a directory with no tracked contents " + link)
    untracked_targets = sorted(local_targets - tracked)
    ignored = subprocess.run(["git", "check-ignore", "--", *untracked_targets], cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) if untracked_targets else None
    ignored_targets = ignored.stdout.splitlines() if ignored else []
    if ignored:
        check(ignored.returncode in (0, 1), "git check-ignore failed: " + ignored.stderr)
    check(not linked_raw_reports, "Changed Markdown links unpublished raw reports: " + repr(linked_raw_reports))
    check(not ignored_targets, "Changed Markdown links Git-ignored artifacts: " + repr(ignored_targets))
    check(not external_repo_targets, "Changed Markdown links outside the repository: " + repr(external_repo_targets))
    phase_raw_tracked = [row["raw_path"] for row in rows if row["raw_path"] in tracked]
    check(not phase_raw_tracked, "Raw phase benchmark reports are unexpectedly tracked")
    for name, content in doc_bytes.items():
        check((ROOT / name).read_bytes() == content, "Markdown changed during audit: " + name)
    print("Changed-Markdown persistence:", len(docs), "documents;", len(local_targets),
          "unique local file targets;", len(untracked_targets), "eligible pending Git add;",
          len(linked_raw_reports), "raw-report links", flush=True)

    result = {
        "schema": "dexted-dsp/final-checkpoint-integrity/v1",
        "status": "passed" if not failures else "failed",
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "scope": "R26-R32 phase: r26/r27/r28/r29/r30/r30b/r30c/r31/r32; no benchmarks, builds or regression suite",
        "check_source_sha256": digest(Path(__file__).read_bytes()),
        "production": source_result,
        "archive_index_sha256": digest(index_bytes),
        "indexed_phase_reports": len(rows),
        "verified_reports": len(reports),
        "case_observations": observations,
        "unique_artifacts_checked": len(artifacts),
        "artifact_integrity_passed": artifact_integrity_passed,
        "current_qualifications": dict(qualifications),
        "actual_launcher_exit_counts": dict(exit_statuses),
        "adopted_reports": adopted,
        "by_round": dict(groups),
        "report_observations": reports,
        "withdrawal_update_sha256": digest(withdrawal_path.read_bytes()),
        "r27_initial_manifests_and_unchanged_gzip_verified": withdrawal_verified,
        "documentation_checks": documentation_checks,
        "changed_markdown_sha256": {name: digest(content) for name, content in doc_bytes.items()},
        "git_link_persistence": {
            "unique_local_file_targets": len(local_targets),
            "tracked_targets": len(local_targets & tracked),
            "eligible_pending_git_add": untracked_targets,
            "ignored_targets": ignored_targets,
            "unpublished_raw_report_links": linked_raw_reports,
            "outside_repository_links": external_repo_targets,
            "phase_raw_report_paths_tracked": phase_raw_tracked,
        },
        "failures": failures,
        "limitations": ["Git-eligible untracked link targets still require staging/commit by root.",
                        "Documentation checks do not validate external URLs, anchors, translation quality or mathematical claims.",
                        "1477 counts report-case observations, including repeat/control runs; it is not a count of distinct workloads."],
    }
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"result": str(output), "status": result["status"], "failures": failures}, indent=2), flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
