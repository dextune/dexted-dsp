#!/usr/bin/env python3
"""Verify resolved documentation, Git persistence and exact source inheritance."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / "validation/performance/recursive-v1"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main():
    output = EVIDENCE / "merge-publication-check-v2.json"
    with output.open("x") as stream:
        stream.write('{"status":"running"}\n')
    failures, runs = [], []
    immutable = "validation/performance/recursive-v1/r33-foreign-module-diagnostic.py"
    recorded = git("show", "1969d00:" + immutable)
    assert (ROOT / immutable).read_bytes() == recorded == git("show", ":" + immutable)
    inherited_evidence = {"path": immutable, "published_commit": "1969d00016f3b44ba46033113fe84c46860a8f65", "sha256": hashlib.sha256(recorded).hexdigest(), "byte_identical_to_published_and_staged": True}
    for command in (
        ["git", "diff", "--cached", "--check", "--", ".", ":!validation/performance/recursive-v1/*.patch", ":!validation/performance/recursive-v1/r33-foreign-module-diagnostic.py"],
        [sys.executable, "tools/check_links.py"],
        [sys.executable, "tools/check_documentation.py"],
    ):
        child = subprocess.run(command, cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        runs.append({"argv": command, "actual_exit_status": child.returncode, "output": child.stdout})
        print(json.dumps(runs[-1]), flush=True)
        if child.returncode:
            failures.append("Nonzero child: " + repr(command))
    if git("diff", "--name-only", "--diff-filter=U").strip():
        failures.append("Unresolved merge")
    if git("diff", "1969d00", "--", "src", "tests").strip():
        failures.append("Production/test differs from inherited verified source")
    tracked = set(git("ls-files", "-z").decode().rstrip("\0").split("\0"))
    docs = git("diff", "--name-only", "d7013e0", "--", "*.md").decode().splitlines()
    raw_reports = {(ROOT / row["raw_path"]).resolve() for row in
                   json.loads((EVIDENCE / "archive-index.json").read_text())["runs"]}
    targets, hashes = set(), {}
    for name in docs:
        path = ROOT / name
        if not path.exists():
            continue
        data = path.read_bytes()
        hashes[name] = hashlib.sha256(data).hexdigest()
        kept, in_code = [], False
        for line in data.decode().splitlines():
            if line.lstrip().startswith(chr(96) * 3):
                in_code = not in_code
            elif not in_code:
                kept.append(line)
        text = "\n".join(kept)
        links = re.findall(r"\]\(([^)]+)\)", text)
        links += re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, flags=re.M)
        for raw in links:
            link = raw.split()[0].strip("<>")
            if "://" in link or link.startswith(("#", "mailto:")):
                continue
            value = unquote(link.split("#", 1)[0])
            if not value:
                continue
            target = (path.parent / value).resolve()
            if target in raw_reports:
                failures.append(name + ": unpublished raw report link " + link)
            if not target.is_relative_to(ROOT):
                failures.append(name + ": outside repository " + link)
            elif target.is_file():
                relative = str(target.relative_to(ROOT))
                targets.add(relative)
                if relative not in tracked:
                    failures.append(name + ": unstaged/untracked target " + relative)
            elif target.is_dir():
                prefix = str(target.relative_to(ROOT)).rstrip("/") + "/"
                if not any(entry.startswith(prefix) for entry in tracked):
                    failures.append(name + ": directory without tracked contents")
            else:
                failures.append(name + ": missing target " + link)
    for path in raw_reports:
        if str(path.relative_to(ROOT)) in tracked:
            failures.append("Raw report accidentally staged: " + str(path))
    for name, expected in hashes.items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
            failures.append("Document changed during check: " + name)
    result = {"schema": "dexted-dsp/merge-publication-check/v1",
              "status": "passed" if not failures else "failed",
              "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "previous_attempt": "merge-publication-check.json",
              "known_immutable_evidence": inherited_evidence,
              "recheck_reason": "The initial broad whitespace check found a trailing blank line already present in a hash-bound published diagnostic. Preserve its bytes, verify equality to both published and staged blobs, and exempt only that exact file from the whitespace check. No production/test or performance criterion changed. The actual failed check and all its logs remain retained.",
              "checks": runs, "changed_markdown_sha256": hashes,
              "unique_tracked_local_targets": len(targets),
              "unpublished_raw_report_links": [x for x in failures if "raw report link" in x],
              "source_and_tests_equal_to_remote_1969d00": not bool(git("diff", "1969d00", "--", "src", "tests")),
              "failures": failures,
              "scope": "Documentation/persistence checks only; no performance or regression tests rerun."}
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"status": result["status"], "documents": len(hashes),
                      "tracked_targets": len(targets), "failures": failures}), flush=True)
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
