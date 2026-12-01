"""Check allocation, historical exceptions and fail-closed run bookkeeping."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "dev/tools/benchmark"), str(ROOT / "dev/tools/documentation")]
from run_evidence import SCHEMA, reserve
from check_repository_layout import check_runs


class BenchmarkEvidenceLayoutTest(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.local_time = datetime(2026, 12, 1, 10, 40, 48, tzinfo=timezone(timedelta(hours=9)))

    def test_utc_allocation_never_overwrites(self):
        run = reserve(self.root, "biquad", "case-one", self.local_time)
        self.assertEqual(run.name, "20261201-014048-case-one")
        (run / "report.json").write_text("original")
        with self.assertRaises(FileExistsError):
            reserve(self.root, "biquad", "case-one", self.local_time)
        self.assertEqual((run / "report.json").read_text(), "original")
        for title in ("../escape", "Title", "two words"):
            with self.subTest(title=title), self.assertRaises(ValueError):
                reserve(self.root, "biquad", title, self.local_time)

    def test_legacy_member_allowed_but_reject_new_loose_items(self):
        anchor = self.root / "validation" / "runs"
        history = anchor / "v0.1.0"
        history.mkdir(parents=True)
        (history / "summary.json").write_text("{}")
        self.assertEqual(check_runs(self.root), [])
        (history / "new.log").write_text("not a legacy member")
        (anchor / "loose.json").write_text("{}")
        (anchor / "biquad").mkdir()
        (anchor / "biquad" / "loose.log").write_text("not a run")
        issues = "\n".join(check_runs(self.root))
        for name in ("v0.1.0/new.log", "runs/loose.json", "biquad/loose.log"):
            self.assertIn(name, issues)

    def test_incomplete_attempt_and_completed_hash_checks(self):
        run = reserve(self.root, "biquad", "case-one", self.local_time)
        manifest = {"schema": SCHEMA, "suite": "biquad", "title": "case-one",
                    "started_utc": "2026-12-01T01:40:48+00:00",
                    "status": "incomplete", "process_exits": []}
        (run / "README.md").write_text("Incomplete run; no outcome recorded.")
        (run / "manifest.json").write_text(json.dumps(manifest))
        self.assertEqual(check_runs(self.root), [])
        names = ("command-1.stdout.log", "command-1.stderr.log", "result.json")
        for name in names:
            (run / name).write_bytes(b"recorded")
        manifest.update(status="completed", process_exits=[0], expected_artifact="result.json",
                        artifact_sha256={name: hashlib.sha256(b"recorded").hexdigest() for name in names})
        (run / "manifest.json").write_text(json.dumps(manifest))
        self.assertEqual(check_runs(self.root), [])
        (run / "command-1.stdout.log").write_bytes(b"changed")
        self.assertTrue(any("hash mismatch" in i for i in check_runs(self.root)))
