#!/usr/bin/env python3
"""Prevent regression from Dexted DSP's documentation-first repository layout.

This checks *source layout*, not algorithmic proofs or external links.
Temporary build directories are ignored.
"""
from pathlib import Path
import json
import re
from datetime import datetime

ROOT = Path(__file__).resolve().parents[3]
ROOT_FILES = {"README.md", "AGENTS.md", "LICENSE", ".gitignore", ".gitattributes"}
ROOT_DIRS = {"docs", "src", "dev", "benchmarks", "validation"}
GENERATED_DIRS = {".git", ".venv", ".wheel-test", ".pytest_cache", "build", "dist", "local-install", "_build", "__pycache__"}
REQUIRED_DOCS = (
    "docs/README.md", "docs/project/OVERVIEW.md", "docs/project/RELEASING.md",
    "docs/guides/USER_GUIDE.md", "docs/guides/TESTING.md", "docs/benchmarks/BENCHMARKS.md",
    "docs/research/MATHEMATICS.md", "docs/research/PROVENANCE.md", "docs/reference/README.md",
    "docs/research/README.md", "docs/project/README.md", "docs/CONTRIBUTING.md",
    "docs/SECURITY.md", "docs/ISSUE_TEMPLATE/bug_report.md", "docs/legal/NOTICE.md", "validation/README.md",
    "dev/github/README.md", "dev/tools/documentation/check_links.py",
    "docs/project/CITATION.cff", "src/cpp/CMakeLists.txt", "src/python/pyproject.toml",
    "src/python/MANIFEST.in", "src/python/packaging/_dexted_build_backend.py",
)
ROLE_DIRS = {
    "src": {"cpp", "python"},
    "dev": {"examples", "github", "tests", "tools"},
    "dev/tests": {"computation", "proof", "runtime", "integration"},
    "dev/tools": {"benchmark", "build", "documentation", "validation"},
    "src/python/dexted_dsp": {"certification", "experimental", "filters", "io", "runtime"},
}
LOCALE_DIRS = {"en", "ko", "zh-CN", "ja"}
LEGACY_RUNS = {"v0.1.0"}
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
RUN_NAME = re.compile(rf"(?P<timestamp>[0-9]{{8}}-[0-9]{{6}})-{SLUG}")


def check_runs():
    failures = []
    for suite in sorted((ROOT / "validation/runs").iterdir()):
        if not suite.is_dir() or suite.name in LEGACY_RUNS:
            continue
        if not re.fullmatch(SLUG, suite.name):
            failures.append(f"invalid run suite: {suite.relative_to(ROOT)}")
        for run in sorted(suite.iterdir()):
            if not run.is_dir():
                continue
            match = RUN_NAME.fullmatch(run.name)
            try:
                if not match:
                    raise ValueError
                datetime.strptime(match.group("timestamp"), "%Y%m%d-%H%M%S")
            except ValueError:
                failures.append(f"invalid UTC run path: {run.relative_to(ROOT)}")
            for required in ("README.md", "manifest.json"):
                if not (run / required).is_file():
                    failures.append(f"missing: {(run / required).relative_to(ROOT)}")
    return failures


def check():
    files = {p.name for p in ROOT.iterdir() if p.is_file() and p.name != ".git"}
    folders = {p.name for p in ROOT.iterdir() if p.is_dir() and p.name not in GENERATED_DIRS and not p.name.endswith('.egg-info')}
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
    if len((ROOT/'README.md').read_bytes())>8000:
        failures.append('root README should be a concise landing page')
    if failures: raise ValueError('; '.join(failures))
    return {'status':'passed','root_file_count':len(files),'root_folder_count':len(folders),'documentation_language':'en'}

if __name__=='__main__':
    print(json.dumps(check(), indent=2))
