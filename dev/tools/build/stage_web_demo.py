#!/usr/bin/env python3
"""Stage or verify a self-contained browser demo directory with a SHA-256 pinned wheel.

Avoids unpinned package-index lookups in the browser and keeps built `.whl`
binaries outside the tracked Git tree (`_build/web-demo/` by default).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "src" / "python"))

from dexted_dsp import __version__  # noqa: E402

SCHEMA = "dexted-dsp/web-demo-manifest/v1"
HTML_SOURCE = ROOT / "docs" / "web-demo" / "index.html"
DEFAULT_OUT = ROOT / "_build" / "web-demo"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def stage_demo(out_dir: Path, *, wheel_path: Path | None = None) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old_whl in out_dir.glob("dexted_dsp-*.whl"):
        old_whl.unlink()

    if wheel_path is not None:
        if not wheel_path.is_file():
            raise FileNotFoundError(f"wheel not found: {wheel_path}")
        staged_wheel = out_dir / wheel_path.name
        if wheel_path.resolve() != staged_wheel.resolve():
            shutil.copy2(wheel_path, staged_wheel)
    else:
        subprocess.run(
            [sys.executable, "-m", "pip", "wheel", "--no-deps", "--wheel-dir", str(out_dir), str(ROOT / "src" / "python")],
            check=True,
        )
        wheels = sorted(out_dir.glob("dexted_dsp-*.whl"))
        if len(wheels) != 1:
            raise RuntimeError(f"expected exactly one built wheel in {out_dir}, found {len(wheels)}")
        staged_wheel = wheels[0]

    wheel_bytes = staged_wheel.read_bytes()
    digest = _sha256_bytes(wheel_bytes)
    shutil.copy2(HTML_SOURCE, out_dir / "index.html")

    manifest = {
        "schema": SCHEMA,
        "version": __version__,
        "wheel": staged_wheel.name,
        "sha256": digest,
        "bytes": len(wheel_bytes),
    }
    (out_dir / "web-demo-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest


def verify_staged_demo(out_dir: Path) -> dict:
    html_file = out_dir / "index.html"
    manifest_file = out_dir / "web-demo-manifest.json"
    if not html_file.is_file() or not manifest_file.is_file():
        raise ValueError("staged web demo is missing index.html or web-demo-manifest.json")
    html_text = html_file.read_text(encoding="utf-8")
    if "micropip.install" in html_text:
        raise ValueError("index.html must not perform unpinned micropip index installs")

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    if manifest.get("schema") != SCHEMA:
        raise ValueError("unexpected web-demo manifest schema")
    wheel_name = manifest.get("wheel")
    if not isinstance(wheel_name, str) or "/" in wheel_name or "\\" in wheel_name:
        raise ValueError("invalid wheel filename in manifest")
    wheel_file = out_dir / wheel_name
    if not wheel_file.is_file():
        raise ValueError(f"missing staged wheel: {wheel_file}")
    wheel_bytes = wheel_file.read_bytes()
    if len(wheel_bytes) != manifest.get("bytes") or _sha256_bytes(wheel_bytes) != manifest.get("sha256"):
        raise ValueError("staged wheel size or SHA-256 mismatch against manifest")
    with zipfile.ZipFile(wheel_file) as zf:
        if "dexted_dsp/__init__.py" not in zf.namelist():
            raise ValueError("staged wheel does not contain dexted_dsp/__init__.py")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="target static directory")
    parser.add_argument("--wheel", type=Path, help="existing local wheel to copy instead of building")
    parser.add_argument("--verify-only", action="store_true", help="verify an already staged directory")
    args = parser.parse_args(argv)

    if args.verify_only:
        manifest = verify_staged_demo(args.out)
    else:
        stage_demo(args.out, wheel_path=args.wheel)
        manifest = verify_staged_demo(args.out)
    print(json.dumps({"status": "passed", "out": str(args.out), "manifest": manifest}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
