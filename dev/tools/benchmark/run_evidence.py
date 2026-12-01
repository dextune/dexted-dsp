#!/usr/bin/env python3
"""Run a benchmark into a new UTC evidence folder without overwriting anything."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[3]
SCHEMA = "dexted-dsp/benchmark-run/v1"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
DESIGNED = "benchmarks/suites/fixtures/designed_sos_pilot_v1.json"
HYBRID = "benchmarks/suites/fixtures/hybrid_pilot_v1.json"


class Runner(NamedTuple):
    script: str
    flag: str
    destination: str
    expected: str
    inputs: tuple[str, ...]


RUNNERS = {
    "biquad": Runner("benchmarks/biquad/run.py", "--out", "artifacts/measurement",
                     "artifacts/measurement/benchmark.json", ("benchmarks/biquad/kernels.cpp", "src/cpp/include/dexted_dsp/biquad.hpp")),
    "competitive": Runner("benchmarks/competitive/runners/run.py", "--out", "artifacts/competitive.json",
                          "artifacts/competitive.json", (DESIGNED,)),
    "hybrid": Runner("benchmarks/suites/runners/run_hybrid_v1.py", "--output", "artifacts/hybrid.json",
                     "artifacts/hybrid.json", (HYBRID,)),
    "numerical": Runner("benchmarks/numerical/runners/numerical_compare.py", "--out", "artifacts/numerical.json",
                        "artifacts/numerical.json", (DESIGNED,)),
    "pilot-v2": Runner("benchmarks/suites/runners/run_pilot_v2.py", "--out", "artifacts/pilot.json",
                       "artifacts/pilot.json", (DESIGNED,)),
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def reserve(root: Path, suite: str, title: str, started: datetime) -> Path:
    for label in (suite, title):
        if not re.fullmatch(SLUG, label):
            raise ValueError("suite and title require lowercase hyphenated words")
    if started.utcoffset() is None:
        raise ValueError("run start must be timezone-aware")
    anchor = root / "validation" / "runs"
    folder = anchor / suite
    if any(p.is_symlink() for p in (anchor.parent, anchor, folder)):
        raise ValueError("evidence directories cannot be symlinks")
    folder.mkdir(parents=True, exist_ok=True)
    run = folder / f"{started.astimezone(timezone.utc):%Y%m%d-%H%M%S}-{title}"
    try:
        run.mkdir(exist_ok=False)
    except FileExistsError as exc:
        raise FileExistsError(f"run already exists: {run}; use a distinct title") from exc
    return run


def write_state(run: Path, manifest: dict) -> None:
    # Atomically replace only our own metadata inside the exclusively reserved run.
    records = {
        "manifest.json": json.dumps(manifest, indent=2, ensure_ascii=True) + "\n",
        "README.md": (
            f'# {manifest["suite"]}: {manifest["title"]}\n\n'
            f'UTC start: {manifest["started_utc"]}. Source: {manifest["tested_revision"]}.\n\n'
            f'Outcome: **{manifest["status"]}**. {manifest["note"]}\n\n'
            "See [manifest](manifest.json) for reproduction arguments, input and tool hashes, "
            "actual exit statuses, and artifact identities. The launcher pins known direct inputs; the runner artifacts record full cohort and comparator provenance. Exit zero is not an external audit or "
            "a mathematical/performance comparison verdict.\n"
        ),
    }
    for name, text in records.items():
        temporary = run / (name + ".tmp")
        with temporary.open("x", encoding="utf-8", newline="\n") as out:
            out.write(text)
        temporary.replace(run / name)


def submit(root: Path, suite: str, title: str, supplied: list[str], *, figures=False) -> tuple[Path, int]:
    spec = RUNNERS[suite]
    reserved = {"--out", "--output"}
    if suite == "pilot-v2":
        reserved.add("--fixture")
    if suite == "numerical":
        reserved.add("--repo")
    if any(a.startswith("--") and len(a) > 2
           and any(flag.startswith(a.split("=", 1)[0]) for flag in reserved) for a in supplied):
        raise ValueError("omit output, source checkout, or fixture overrides managed by this suite; use a scratch runner for overrides")
    if figures and suite != "biquad":
        raise ValueError("--figures is available for the biquad suite")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    tracked_status = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"], cwd=root, text=True)
    tools = [spec.script, "dev/tools/benchmark/run_evidence.py"]
    if suite in {"competitive", "numerical"}:
        tools.append("dev/tools/validation/sympy_oracle_audit.py")
    if figures:
        tools.append("benchmarks/biquad/plot.py")
    hashes = {name: sha256(root / name) for name in (*tools, *spec.inputs)}
    started = datetime.now(timezone.utc)
    run = reserve(root, suite, title, started)
    (run / "artifacts").mkdir()
    fixed = ["--repo", "."] if suite == "numerical" else []
    commands = [[spec.script, *supplied, *fixed, spec.flag, f"{{run}}/{spec.destination}"]]
    if figures:
        commands.append(["benchmarks/biquad/plot.py", "--results", f"{{run}}/{spec.expected}",
                         "--out", "{run}/artifacts/figures"])
    state = {
        "schema": SCHEMA, "suite": suite, "title": title,
        "started_utc": started.isoformat(), "tested_revision": revision,
        "tracked_source_dirty": bool(tracked_status),
        "status": "incomplete", "note": "Run reserved; no completed outcome was recorded yet.",
        "environment": {"python": sys.version, "platform": platform.platform(),
                        "thread_config": {k: os.environ.get(k) for k in
                                          ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}},
        "commands": [["python", *command] for command in commands],
        "tool_sha256": {name: hashes[name] for name in tools},
        "launcher_input_sha256": {name: hashes[name] for name in spec.inputs},
        "expected_artifact": spec.expected,
        "process_exits": [], "artifact_sha256": {},
    }
    write_state(run, state)
    returncode = 0
    try:
        for i, command in enumerate(commands, 1):
            argv = [sys.executable, *[a.replace("{run}/", str(run) + "/") for a in command]]
            with (run / f"command-{i}.stdout.log").open("xb") as stdout, \
                    (run / f"command-{i}.stderr.log").open("xb") as stderr:
                process = subprocess.run(argv, cwd=root, stdout=stdout, stderr=stderr, check=False)
            returncode = process.returncode
            state["process_exits"].append(returncode)
            if returncode:
                break
        if not returncode and (run / spec.expected).is_file():
            state.update(status="completed", note="The runner exited normally and produced its expected artifact.")
        elif not returncode:
            returncode = 1
            state.update(status="failed", note="The runner exited zero but did not produce the expected artifact.")
        else:
            state.update(status="failed", note=f"The runner exited with status {returncode}; raw logs are retained.")
    except KeyboardInterrupt:
        returncode = 130
        state.update(status="interrupted", note="Interrupted; partial outputs retained, no exit inferred.")
    except OSError as error:
        returncode = 1
        state.update(status="failed", note=f"The runner could not be completed: {error.strerror or type(error).__name__}.")
    state["finished_utc"] = datetime.now(timezone.utc).isoformat()
    state["artifact_sha256"] = {
        p.relative_to(run).as_posix(): sha256(p) for p in sorted(run.rglob("*"))
        if p.is_file() and not p.is_symlink() and p.parent.resolve().is_relative_to(run.resolve())
        and p.relative_to(run).as_posix() not in {"README.md", "manifest.json"}
    }
    write_state(run, state)
    return run, (128 - returncode if returncode < 0 else returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--suite", choices=tuple(RUNNERS), required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--figures", action="store_true")
    parser.add_argument("runner_args", nargs=argparse.REMAINDER,
                        help="pass runner arguments after --; do not include an output argument")
    args = parser.parse_args()
    raw = args.runner_args
    if raw and raw[0] != "--":
        parser.error("runner arguments must follow --")
    try:
        run, code = submit(ROOT, args.suite, args.title, raw[1:], figures=args.figures)
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        parser.error(str(exc))
    print(run.relative_to(ROOT))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
