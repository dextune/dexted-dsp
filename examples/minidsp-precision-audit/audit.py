"""Compare three published representations and recheck the approved proofs."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("fixture", type=Path)
a = p.parse_args()
case = json.loads(a.fixture.read_text(encoding="utf-8"))
expected = {"binary64_reference": 0, "ordinary_binary32": 1, "optimized_binary32": 0}
if set(case["rows"]) != set(expected):
    raise SystemExit("unexpected exported rows")
def run(*args):
    r = subprocess.run([sys.executable, "-m", "dexted_dsp", *map(str, args)],
                       text=True, capture_output=True, timeout=10)
    return r.returncode, json.loads(r.stdout or r.stderr)
with TemporaryDirectory(prefix="dexted-precision-") as td:
    work = Path(td)
    for name, want in expected.items():
        row = case["rows"][name]
        c = (row["coefficients"] if "coefficients" in row else
             [n / 2**row["denominator_power_of_two"] for n in row["numerators"]])
        request, proof = work / f"{name}.json", work / f"{name}.proof.json"
        request.write_text(json.dumps({"type": "cascade", "precision": row["precision"],
                                      "sample_rate_hz": case["sample_rate_hz"],
                                      "max_gain": case["strict_max_gain"], "sections": [c]}))
        code, verdict = run("check", request, "--output", proof)
        if code != want:
            raise SystemExit(f"{name}: unexpected status {code}: {verdict}")
        verified = False
        if code == 0:
            check, result = run("verify", request, proof)
            verified = (check == 0 and result.get("verified") is True)
            if not verified:
                raise SystemExit(f"{name}: independent proof recheck failed")
        print(json.dumps({"export": name, "status": verdict["status"],
                          "cli_exit": code, "proof_rechecked": verified}))
