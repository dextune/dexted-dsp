"""Separate, stronger SymPy FLINT ground baseline; see ground-protocol-v1.md."""
import os
import sys
import exact_compare as base

base.DRIVER = base.ROOT / "benchmarks/competitive/runners/ground_compare.py"
base.SCHEMA = "dexted-dsp/exact-ground-competitive/v1"
base.METHODS = ("dexted_proof", "sympy_decision", "flint_decision", "sympy_flint_ground")
original_preload = base.preload
original_run = base.run_call
original_identity = base.source_identity
original_emit = base.emit
active_backend = None

def preload(method):
    global active_backend
    if method == "sympy_flint_ground":
        import sympy, flint
        from sympy.external.gmpy import GROUND_TYPES
        from sympy.polys.domains import QQ
        if (sympy.__version__ != base.PINS["sympy"] or flint.__version__ != base.PINS["python-flint"]
                or GROUND_TYPES != "flint" or not isinstance(QQ(1), flint.fmpq)):
            raise RuntimeError("FLINT ground backend not active")
        flint.ctx.threads = 1
        active_backend = {"ground": GROUND_TYPES, "qq": str(type(QQ(1))), "flint": flint.__FLINT_VERSION__}
    else:
        original_preload(method)
        if method == "sympy_decision":
            from sympy.external.gmpy import GROUND_TYPES
            from sympy.polys.domains import QQ
            active_backend = {"ground": GROUND_TYPES, "qq": str(type(QQ(1)))}

def run_call(method, raw):
    if method == "sympy_flint_ground":
        return dict(status=base.sympy_decision(raw))
    return original_run(method, raw)

def identity():
    result = original_identity()
    for name in ("ground_compare.py", "ground-protocol-v1.md", "audit_ground.py"):
        path = ("benchmarks/competitive/audits/" if name.startswith("audit_") else "benchmarks/competitive/runners/" if name.endswith(".py") else "benchmarks/competitive/") + name
        result[path] = base.file_sha(base.ROOT / path)
    return result

def emit(obj):
    if obj["event"] == "begin":
        obj["backend"] = active_backend
    original_emit(obj)

base.preload, base.run_call, base.source_identity, base.emit = preload, run_call, identity, emit
if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--worker" and sys.argv[2] == "sympy_flint_ground":
        os.environ["SYMPY_GROUND_TYPES"] = "flint"
    sys.exit(base.main() or 0)
