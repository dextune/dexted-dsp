"""Convert one explicit channel of fixed CamillaDSP Free biquads, not arbitrary YAML."""
import argparse
import json
import math
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("preset", type=Path)
parser.add_argument("--sample-rate", type=int, required=True)
parser.add_argument("--precision", choices=("float32", "float64"), required=True)
parser.add_argument("--cap", type=float, required=True)
args = parser.parse_args()
raw = args.preset.read_bytes()
if len(raw) > 65536:
    parser.error("example configuration exceeds 64 KiB")


def distinct(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            parser.error(f"duplicate key: {k}")
        obj[k] = v
    return obj


src = json.loads(raw, object_pairs_hook=distinct)
if not isinstance(src, dict) or set(src) != {"filters", "pipeline"}:
    parser.error("expected a filters/pipeline excerpt only")
if not isinstance(src["filters"], dict) or not isinstance(src["pipeline"], list):
    parser.error("invalid filters/pipeline excerpt")
if not (1 <= args.sample_rate <= 768000 and math.isfinite(args.cap) and args.cap > 0):
    parser.error("invalid caller policy")
columns = ["b0", "b1", "b2", "a1", "a2"]
sections = []
for stage in src["pipeline"]:
    if (not isinstance(stage, dict) or set(stage) != {"type", "channels", "names"} or
            stage["type"] != "Filter" or stage["channels"] != [0] or
            not isinstance(stage["names"], list) or not stage["names"]):
        parser.error("supports only enabled single-channel Filter stages on channel 0")
    for name in stage["names"]:
        if not isinstance(name, str) or len(sections) >= 32:
            parser.error("unsupported filter name/count")
        filt = src["filters"].get(name, {})
        if not isinstance(filt, dict) or set(filt) != {"type", "parameters"} or filt["type"] != "Biquad":
            parser.error(f"expected a fixed Biquad: {name}")
        p = filt["parameters"]
        if (not isinstance(p, dict) or set(p) != {*columns, "type"} or p["type"] != "Free"
                or not all(type(p[k]) in (float, int) and math.isfinite(p[k]) for k in columns)):
            parser.error(f"expected five finite Free coefficients: {name}")
        sections.append([p[k] for k in columns])
if not sections:
    parser.error("no filters selected")
print(json.dumps({"type": "cascade", "sample_rate_hz": args.sample_rate,
                  "precision": args.precision, "max_gain": args.cap,
                  "sections": sections}, allow_nan=False))
