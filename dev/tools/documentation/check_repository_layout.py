#!/usr/bin/env python3
"""Prevent regression from Dexted DSP's documentation-first repository layout.

This checks *source layout*, not algorithmic proofs or external links.
Temporary build directories are ignored.
"""
from pathlib import Path
import json
import hashlib
import re
from datetime import datetime, timedelta

ROOT = Path(__file__).resolve().parents[3]
ROOT_FILES = {"README.md", "AGENTS.md", "LICENSE", "pyproject.toml", ".gitignore", ".gitattributes"}
ROOT_DIRS = {"docs", "src", "dev", "benchmarks", "validation", "examples"}
GITHUB_COMPAT_FILES = {"action.yml"}
GITHUB_COMPAT_DIRS = {".github"}
GENERATED_DIRS = {".git", ".venv", ".wheel-test", ".pytest_cache", "build", "dist", "local-install", "_build", "__pycache__"}
REQUIRED_DOCS = (
    "docs/README.md", "docs/project/OVERVIEW.md", "docs/project/RELEASING.md",
    "docs/guides/USER_GUIDE.md", "docs/guides/TESTING.md", "docs/benchmarks/BENCHMARKS.md",
    "docs/research/MATHEMATICS.md", "docs/research/PROVENANCE.md", "docs/reference/README.md",
    "docs/research/README.md", "docs/project/README.md", "docs/CONTRIBUTING.md",
    "docs/SECURITY.md", "docs/ISSUE_TEMPLATE/bug_report.md", "docs/legal/NOTICE.md", "docs/plan/README.md", "validation/README.md",
    "dev/github/README.md", "dev/tools/documentation/check_links.py",
    "docs/project/CITATION.cff", "pyproject.toml", "src/cpp/CMakeLists.txt", "src/python/pyproject.toml",
    "src/python/MANIFEST.in", "src/python/packaging/LICENSE", "src/python/packaging/NOTICE",
    "benchmarks/README.md", "dev/tools/benchmark/run_evidence.py", "examples/README.md",
)
ROLE_DIRS = {
    "src": {"cpp", "python"},
    "dev": {"examples", "github", "tests", "tools"},
    "dev/tests": {"computation", "proof", "runtime", "integration"},
    "dev/tools": {"benchmark", "build", "documentation", "validation"},
    "benchmarks": {"biquad", "competitive", "figures", "numerical", "results", "shared", "suites"},
    "benchmarks/competitive": {"audits", "figures", "results", "runners"},
    "benchmarks/numerical": {"runners"},
    "benchmarks/suites": {"audits", "fixtures", "runners"},
    "src/python/dexted_dsp": {"certification", "filters", "io", "runtime"},
}
LOCALE_DIRS = {"en", "ko", "zh-CN", "ja"}
LEGACY_RUNS = {"v0.1.0"}
# Exact historical members only; new output may not be added to the archive.
LEGACY_RUN_FILES = {
    'benchmark_before_input_validation.json',
    'benchmark_before_input_validation.log',
    'benchmark_before_review.json',
    'benchmark_before_review.log',
    'benchmark_run.log',
    'cli_safe.log',
    'cli_verify.log',
    'cmake_build.log',
    'cmake_configure.log',
    'cmake_consumer.log',
    'cmake_install.log',
    'ctest.log',
    'installed_examples.log',
    'installed_wheel_tests.log',
    'links.log',
    'native_wrapper.log',
    'package_build.log',
    'python_tests.log',
    'safe_certificate.json',
    'sanitizers.log',
    'sdist_rebuild.log',
    'summary.json',
    'wheel_install.log',
}
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
RUN_NAME = re.compile(rf"(?P<timestamp>[0-9]{{8}}-[0-9]{{6}})-{SLUG}")


def _check_launcher_manifest(run, data, label):
    if data.get("schema") != "dexted-dsp/benchmark-run/v1":
        return []
    errors = []
    status = data.get("status")
    try:
        began = datetime.fromisoformat(data["started_utc"])
        name = f'{began:%Y%m%d-%H%M%S}-{data["title"]}'
        if began.utcoffset() != timedelta(0) or run.name != name or data.get("suite") != run.parent.name:
            errors.append(f"run start/suite disagree with manifest: {label}")
    except (KeyError, TypeError, ValueError):
        errors.append(f"invalid launcher timestamp: {label}")
    if status not in {"incomplete", "interrupted", "failed", "completed"}:
        errors.append(f"invalid launcher outcome: {label}")
    if status == "incomplete":
        if data.get("process_exits") != []:
            errors.append(f"incomplete run must not claim process exits: {label}")
        return errors
    exits = data.get("process_exits")
    if status == "completed" and (not isinstance(exits, list) or not exits
                                  or any(type(code) is not int or code != 0 for code in exits)):
        errors.append(f"completed run lacks successful process exits: {label}")
    artifacts = data.get("artifact_sha256")
    if not isinstance(artifacts, dict):
        return errors + [f"invalid run artifact manifest: {label}"]
    if status == "completed":
        expected_artifact = data.get("expected_artifact")
        if not {"command-1.stdout.log", "command-1.stderr.log"} <= artifacts.keys():
            errors.append(f"completed run lacks raw logs: {label}")
        if not isinstance(expected_artifact, str) or expected_artifact not in artifacts:
            errors.append(f"completed run lacks the expected result artifact: {label}")
    for name, expected in artifacts.items():
        rel = Path(name)
        target = run / rel
        if (rel.is_absolute() or ".." in rel.parts or target.is_symlink()
                or not target.resolve().is_relative_to(run.resolve()) or not target.is_file()):
            errors.append(f"invalid run artifact path: {label}/{name}")
            continue
        with target.open("rb") as raw:
            digest = hashlib.sha256()
            for block in iter(lambda: raw.read(65536), b""):
                digest.update(block)
        if digest.hexdigest() != expected:
            errors.append(f"run artifact hash mismatch: {label}/{name}")
    return errors


def check_runs(root=ROOT):
    failures = []
    for suite in sorted((root / "validation/runs").iterdir()):
        if not suite.is_dir() or suite.is_symlink():
            failures.append(f"unexpected loose run item: {suite.relative_to(root)}")
            continue
        if suite.name in LEGACY_RUNS:
            for item in suite.rglob("*"):
                if (item.is_symlink() or not item.is_file()
                        or item.relative_to(suite).as_posix() not in LEGACY_RUN_FILES):
                    failures.append(f"unexpected new item in immutable legacy runs: {item.relative_to(root)}")
            continue
        if not re.fullmatch(SLUG, suite.name):
            failures.append(f"invalid run suite: {suite.relative_to(root)}")
        for run in sorted(suite.iterdir()):
            label = run.relative_to(root)
            if not run.is_dir() or run.is_symlink():
                failures.append(f"unexpected loose run item: {label}")
                continue
            match = RUN_NAME.fullmatch(run.name)
            try:
                if not match:
                    raise ValueError
                datetime.strptime(match.group("timestamp"), "%Y%m%d-%H%M%S")
            except ValueError:
                failures.append(f"invalid UTC run path: {label}")
            for required in ("README.md", "manifest.json"):
                file = run / required
                if not file.is_file() or file.is_symlink():
                    failures.append(f"missing: {file.relative_to(root)}")
            try:
                manifest = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
                if not isinstance(manifest, dict):
                    raise ValueError
            except (OSError, ValueError):
                failures.append(f"invalid run manifest: {label}")
            else:
                failures.extend(_check_launcher_manifest(run, manifest, label))
    return failures


def check_public_examples(root=ROOT):
    failures = []
    base = root / "examples"
    for item in sorted(base.iterdir()):
        if item.name == "README.md" and item.is_file() and not item.is_symlink():
            continue
        m_dated = re.fullmatch(rf"([0-9]{{8}})-({SLUG})", item.name)
        m_topic = re.fullmatch(SLUG, item.name)
        if not item.is_dir() or item.is_symlink() or not (m_dated or m_topic):
            failures.append(f"invalid public example folder: {item.name}")
            continue
        if m_dated:
            try:
                datetime.strptime(m_dated[1], "%Y%m%d")
            except ValueError:
                failures.append(f"invalid public example date: {item.name}")
            slug = m_dated[2]
        else:
            slug = item.name
        guide = item / f"{slug}.md"
        if not guide.is_file() or guide.is_symlink():
            failures.append(f"missing public example guide: {guide.relative_to(root)}")
        elif not re.search(r"^\*\*Tested library:\*\* Dexted DSP `[0-9]+\.[0-9]+(?:\.[0-9]+)?`",
                           guide.read_text(encoding="utf-8"), re.MULTILINE):
            failures.append(f"missing tested version: {guide.relative_to(root)}")
    return failures


def check_plan_docs(root=ROOT):
    failures = []
    base = root / "docs" / "plan"
    if not base.is_dir():
        return [f"missing: {base.relative_to(root)}"]
    for item in sorted(base.iterdir()):
        if item.name == "README.md" and item.is_file() and not item.is_symlink():
            continue
        match = re.fullmatch(rf"([0-9]{{8}})-({SLUG})", item.name)
        if not item.is_dir() or item.is_symlink() or not match:
            failures.append(f"invalid plan entry (expected YYYYMMDD-<slug>/): {item.relative_to(root)}")
            continue
        try:
            datetime.strptime(match[1], "%Y%m%d")
        except ValueError:
            failures.append(f"invalid plan folder date: {item.relative_to(root)}")
        readme = item / "README.md"
        if not readme.is_file() or readme.is_symlink():
            failures.append(f"missing plan folder index: {readme.relative_to(root)}")
    return failures


def check():
    files = {p.name for p in ROOT.iterdir() if p.is_file() and p.name != ".git"}
    folders = {p.name for p in ROOT.iterdir() if p.is_dir() and p.name not in GENERATED_DIRS and not p.name.endswith('.egg-info')}
    files -= GITHUB_COMPAT_FILES
    folders -= GITHUB_COMPAT_DIRS
    failures=[]
    if files!=ROOT_FILES:
        failures.append(f'root files: unexpected={sorted(files-ROOT_FILES)}, missing={sorted(ROOT_FILES-files)}')
    if folders!=ROOT_DIRS:
        failures.append(f'root folders: unexpected={sorted(folders-ROOT_DIRS)}, missing={sorted(ROOT_DIRS-folders)}')
    for parent, expected in ROLE_DIRS.items():
        folder = ROOT / parent
        actual = {p.name for p in folder.iterdir() if p.is_dir() and p.name != "__pycache__"} if folder.is_dir() else set()
        if actual != expected:
            failures.append(f"{parent} role folders: unexpected={sorted(actual-expected)}, missing={sorted(expected-actual)}")
        if parent == "benchmarks" and folder.is_dir():
            flat = sorted(p.name for p in folder.iterdir() if not p.is_dir() and p.name != "README.md")
            if flat:
                failures.append(f"unclassified files in {parent}: {flat}")
        if parent in ("dev/tests", "dev/tools") and folder.is_dir():
            flat = sorted(p.name for p in folder.glob("*.py") if p.name != "__init__.py")
            if flat:
                failures.append(f"unclassified Python files in {parent}: {flat}")
    for directory in LOCALE_DIRS:
        if (ROOT / "docs" / directory).exists():
            failures.append(f"retired locale directory: docs/{directory}")
    for path in REQUIRED_DOCS:
        if not (ROOT / path).is_file():
            failures.append(f"missing: {path}")
    failures.extend(check_runs())
    failures.extend(check_plan_docs())
    if (ROOT / "examples").is_dir():
        failures.extend(check_public_examples())
    if len((ROOT/'README.md').read_bytes())>16000:
        failures.append('root README should remain a concise landing page (<= 16 KB)')
    if failures: raise ValueError('; '.join(failures))
    return {'status':'passed','root_file_count':len(files),'root_folder_count':len(folders),'documentation_language':'en'}

if __name__=='__main__':
    print(json.dumps(check(), indent=2))
