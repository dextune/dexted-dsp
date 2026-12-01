#!/usr/bin/env python3
"""Archive a completed recursive benchmark without changing its observations.

This is a post-run, manual provenance adapter, not the mathematical runner.
It never executes a command taken from evidence. Supply the observed launcher,
working directory and exit status, which the benchmark JSON does not capture.
The experiment root must contain the actual executed baseline/candidate clones.

Example (paths abbreviated only in this documentation):
  python3 dev/tools/archive_recursive_evidence.py validation/.../run.json \
    --decision rejected --experiment-root /actual/common/workspace \
    --run-cwd /actual/common/workspace/dexted-dsp --launcher python3 \
    --exit-status 0 --validator /installed/skill/scripts/validate_manifest.py

No Git operation, benchmark, publication or original-record rewrite occurs.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import fcntl
import gzip
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zlib


REPOSITORY = Path(__file__).resolve().parents[3]
SCHEMA = "dexted-dsp/recursive-optimization/v1"
FROZEN_DRIVER_SHA = "086294ac7bcc8fdd7c9139a91648b4339eb5416d3a2afc844f1342aec92d9bc5"
LAYOUT_DRIVER_SHA = "39ca7120272e4d8cd042792eda4672a2ff7d4fdfca991417f2c0324409f75d3c"
ROLE_DRIVER_SHA = "fe492cda2d6d8fcb03dc3b338a6780f0ffa3de5a16e9917e28879d6e1beb4e0c"
DECISIONS = ("adopted", "rejected", "diagnostic", "inconclusive", "pending")


def require(condition,message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b""):
            value.update(chunk)
    return value.hexdigest()


def checksum(value,label):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}",value),
            label+" is not an observed SHA-256")
    return value


def relative(path,root):
    resolved = path.resolve()
    require(resolved.is_relative_to(root),"artifact escapes experiment/index root: "+str(path))
    return resolved.relative_to(root).as_posix()


def run_path(value,cwd):
    path = Path(value)
    return (path if path.is_absolute() else cwd/path).resolve()


def option(argv,name,default=None):
    result = default
    for index,value in enumerate(argv[1:],1):
        if value == name:
            require(index+1<len(argv),"missing value for captured "+name)
            result = argv[index+1]
        elif value.startswith(name+"="):
            result = value.split("=",1)[1]
    require(result is not None,"captured argv does not specify "+name)
    return result


def read_completed(path):
    require(path.is_file() and not path.is_symlink(),"raw result must be a regular, owned file")
    data = path.read_bytes()
    record = json.loads(data)
    require(record.get("schema")==SCHEMA,"unsupported benchmark record schema")
    require(type(record.get("passed")) is bool,"raw result is incomplete: passed boolean missing")
    for field in ("started_at","completed_at","python","platform","driver_sha256_after"):
        require(type(record.get(field)) is str and record[field],"completed record missing "+field)
    started = datetime.fromisoformat(record["started_at"])
    completed = datetime.fromisoformat(record["completed_at"])
    require(completed>=started,"completion precedes start")
    runtime = record.get("runtime_seconds")
    require(type(runtime) in (int,float) and math.isfinite(runtime) and runtime>=0,
            "invalid captured runtime")
    require(type(record.get("argv")) is list and record["argv"] and
            all(type(value) is str and value for value in record["argv"]),"invalid captured argv")
    for field in ("records","failures"):
        require(type(record.get(field)) is list,"completed record missing "+field)
    for field in ("sources_before","sources_after"):
        require(type(record.get(field)) is dict and set(record[field])=={"baseline","candidate"},
                "completed record missing both source lanes: "+field)
    return data,record


def pinned_inputs(record,cwd,root):
    argv = record["argv"]
    driver = run_path(argv[0],cwd)
    require(driver.name in ("benchmark_recursive_optimization.py","benchmark_recursive_supplement.py"),
            "unsupported benchmark driver")
    # Current and pinned legacy invocations record different driver locations and
    # byte identities, without changing either frozen mathematical protocol.
    layout = {
        ("dev", "tools", "benchmark"): (3, ROLE_DRIVER_SHA),
        ("dev", "tools"): (2, LAYOUT_DRIVER_SHA),
        ("tools",): (1, FROZEN_DRIVER_SHA),
    }
    for suffix, (depth, expected_driver) in layout.items():
        if driver.parent.parts[-len(suffix):] == suffix:
            driver_root = driver.parents[depth]
            dependency = "/".join((*suffix, "benchmark_recursive_optimization.py"))
            break
    else:
        raise ValueError("unsupported benchmark driver layout")
    artifacts = {}

    def add(path,before,after,role):
        name = relative(path,root)
        before = checksum(before,"before hash for "+name)
        after = checksum(after,"after hash for "+name)
        require(path.is_file(),"executed input is no longer present: "+str(path))
        require(hash_file(path)==after,"executed input changed since run: "+str(path))
        item = {"path":name,"sha256":before,"sha256_after":after}
        if name in artifacts:
            require(all(artifacts[name][key]==value for key,value in item.items()),
                    "conflicting observations for shared input: "+name)
            artifacts[name]["roles"].append(role)
        else:
            artifacts[name] = {**item,"roles":[role]}

    add(driver,record["driver_sha256"],record["driver_sha256_after"],"benchmark driver")
    if driver.name == "benchmark_recursive_optimization.py":
        require(record["driver_sha256"]==expected_driver,"original driver differs from frozen protocol")
    else:
        before = record.get("driver_dependencies_before")
        after = record.get("driver_dependencies_after")
        require(type(before) is dict and before and type(after) is dict and set(before)==set(after),
                "supplement lacks captured dependency before/after hashes")
        for name,value in sorted(before.items()):
            add(driver_root/name,value,after[name],"supplement driver dependency")
        require(before.get(dependency)==expected_driver,"supplement did not pin the frozen driver")

    lanes = {}
    for lane in ("baseline","candidate"):
        # The frozen driver's optional candidate defaults to its own ROOT.
        default = str(driver_root) if lane=="candidate" else None
        source = run_path(option(argv,"--"+lane,default),cwd)
        before = record["sources_before"][lane]
        after = record["sources_after"][lane]
        require(type(before.get("commit")) is str and type(before.get("status")) is str,
                "missing captured repository identity: "+lane)
        first,last = before.get("source_sha256"),after.get("source_sha256")
        require(type(first) is dict and first and type(last) is dict and set(first)==set(last),
                "source path set changed or observations are incomplete: "+lane)
        for name,value in sorted(first.items()):
            add(source/name,value,last[name],lane+" executed source")
        lanes[lane] = {"path":relative(source,root),
                       "before":{"commit":before["commit"],"status":before["status"]},
                       "after":{"commit":after["commit"],"status":after["status"]}}
    return [artifacts[name] for name in sorted(artifacts)],lanes


def archive_bytes(path,raw):
    if path.exists():
        require(path.is_file() and not path.is_symlink(),"archive is not a regular file")
        data = path.read_bytes()
        require(len(data)>=10 and data[:2]==b"\x1f\x8b" and data[4:8]==b"\0"*4,
                "existing archive does not use gzip mtime=0")
        require(gzip.decompress(data)==raw,"refusing to overwrite an archive containing different data")
        return data
    stream = io.BytesIO()
    with gzip.GzipFile(filename="",mode="wb",fileobj=stream,compresslevel=9,mtime=0) as zipped:
        zipped.write(raw)
    return stream.getvalue()


def publish_new_or_identical(path,data):
    """Atomically create an immutable artifact; never replace different bytes."""
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        require(path.is_file() and not path.is_symlink() and path.read_bytes()==data,
                "refusing to overwrite different artifact: "+str(path))
        return
    descriptor,temporary = tempfile.mkstemp(prefix="archive-evidence-",suffix=".tmp",dir=path.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(data)
        try:
            os.link(temporary,path)
        except FileExistsError:
            require(path.is_file() and not path.is_symlink() and path.read_bytes()==data,
                    "artifact appeared with different data: "+str(path))
    finally:
        temporary.unlink()


def output_artifacts(raw_path,raw,archive,compressed,logs,root):
    outputs = [{"path":relative(raw_path,root),"sha256":digest(raw),"kind":"result"},
               {"path":relative(archive,root),"sha256":digest(compressed),
                "role":"archival replica of the raw result","generated_after_run":True}]
    # These two files are created by the frozen driver. Other launcher logs
    # must be supplied explicitly; a similarly named file is not attribution.
    observed_logs = [raw_path.with_suffix("."+lane+".stderr.txt")
                     for lane in ("baseline","candidate")]
    observed_logs.extend(logs)
    names = {item["path"] for item in outputs}
    for path in observed_logs:
        require(path.is_file() and not path.is_symlink(),"declared/driver log is missing: "+str(path))
        name = relative(path,root)
        if name not in names:
            outputs.append({"path":name,"sha256":hash_file(path),"kind":"log"})
            names.add(name)
    return outputs


def observation_counts(record):
    phases = {};roundtrips = {}
    for lane in ("baseline","candidate"):
        rows = [row for item in record["records"] for row in item[lane]]
        phases[lane] = dict(Counter(row.get("phase","missing") for row in rows))
        roundtrips[lane] = sum(len(row.get("proof_sha256",[])) for row in rows)
    return phases,roundtrips


def make_manifest(args,record,raw,inputs,lanes,outputs,phases,roundtrips):
    raw_name = relative(args.raw,args.experiment_root)
    status = "completed" if record["passed"] and args.exit_status==0 else "failed"
    old_adapter = None
    if args.manifest.exists():
        existing = json.loads(args.manifest.read_text())
        old_adapter = existing.get("manual_adapter")
        require(type(old_adapter) is dict and old_adapter.get("raw_sha256")==digest(raw),
                "existing manifest is not this adapter's record for the same raw result")
    adapter = old_adapter or {
        "kind":"post-run manual adapter","generated_after_run":True,
        "generated_at":datetime.now(timezone.utc).isoformat(),
        "script_sha256":hash_file(Path(__file__).resolve()),"python":sys.version,
        "zlib_version":zlib.ZLIB_VERSION,"raw_sha256":digest(raw),
        "operator_observations":{"run_cwd":str(args.run_cwd),"launcher":args.launcher,
                                 "exit_status":args.exit_status},
        "validator":{"path":str(args.validator),"sha256":hash_file(args.validator)},
        "archive":"gzip mtime=0; lossless post-run replica, not a previously declared result",
    }
    require(adapter["operator_observations"]=={
        "run_cwd":str(args.run_cwd),"launcher":args.launcher,"exit_status":args.exit_status},
        "operator observations differ from an existing immutable manifest")
    families = sorted({item["spec"]["family"] for item in record["records"]})
    return {
        "schema_version":2,"claim_id":args.claim_id,
        "repository":{"commit":lanes["candidate"]["before"]["commit"],
                      "dirty":bool(lanes["candidate"]["before"]["status"]),
                      "scope":"candidate executed clone; both captured lane identities follow",
                      "lanes":lanes},
        "command":[args.launcher,*record["argv"]],
        "working_directory":relative(args.run_cwd,args.experiment_root),
        "environment":{"software":[{"name":"benchmark Python","version":record["python"]},
                                     {"name":"benchmark schema","version":record["schema"]}],
                       "hardware":record.get("cpu_model",record["platform"]),
                       "platform":record["platform"],"selected_worker_cpu":record.get("cpu")},
        "mathematics":{
            "assertion_tested":(
                "For the recorded finite workloads, compare baseline/candidate canonical certificate "
                "hashes and independent consumer acceptance, retaining matched complete-roundtrip timings."),
            "coefficient_domain":"Represented binary64 inputs and exact rational proof arithmetic; timings are observations.",
            "conventions":"Canonical sorted JSON; matrix coefficients in ascending order and base-space-first tensor order; all preparation included.",
            "inputs":[item["spec"] for item in record["records"]],
            "bounds":{"families":families,"record_count":len(record["records"]),
                      "trials_declared":record.get("trials"),"warmups_declared":record.get("warmups"),
                      "observed_phases_by_lane":phases,"recorded_roundtrips_by_lane":roundtrips,
                      "roundtrip_count_scope":"reported first/warmup/measured batches; excludes extra profiles and audits"},
            "non_claims":["Finite agreement is not a universal correctness proof or global optimality.",
                          "No external-library superiority, public score or release qualification is asserted.",
                          "Performance adoption is an explicit index decision, not inferred from the benchmark passed flag."]},
        "randomness":{"used":"matrix" in families,"generator":"random.Random",
                      "seed":record.get("seed"),"scope":"matrix corpus; hybrid inputs are frozen fixture cases"},
        "run":{"started_at":record["started_at"],"completed_at":record["completed_at"],
               "runtime_seconds":record["runtime_seconds"],"exit_status":args.exit_status,"status":status,
               "exit_status_source":"explicit observed launcher status supplied to manual adapter",
               "resource_limits":{"memory_bytes":None,"cpu_seconds":None,"max_cores":None,"max_threads":None},
               "resource_limits_scope":"coordinator limits were not captured; null is not an assertion of unlimited resources",
               "worker_policy":{"address_space_bytes":2*1024**3,
                                "logical_cpu_count":1 if type(record.get("cpu")) is int else None,
                                "selected_cpu":record.get("cpu"),"cpu_seconds":None,
                                "thread_environment":{"OMP_NUM_THREADS":"1","OPENBLAS_NUM_THREADS":"1","MKL_NUM_THREADS":"1"},
                                "hash_environment":{"PYTHONHASHSEED":"0"},
                                "scope":"pinned driver policy for initialized workers, not coordinator caps or independent OS telemetry",
                                "thread_limit_is_os_enforced":False},
               "benchmark_passed":record["passed"]},
        "input_artifacts":inputs,"execution_artifacts":[item["path"] for item in inputs],
        "declared_results":[raw_name],"outputs":outputs,
        "checks":[{"check":"raw result matches original captured --output declaration","passed":True},
                  {"check":"current executed inputs match captured after hashes","passed":True},
                  {"check":"raw bytes retained losslessly in gzip archival replica","passed":True},
                  {"check":"benchmark equality/completion gate","passed":record["passed"]},
                  {"check":"recorded source hashes unchanged","passed":record.get("inputs_unchanged")},
                  {"check":"recorded driver hashes unchanged","passed":record["driver_sha256"]==record["driver_sha256_after"]}],
        "result":("Benchmark reports passed="+str(record["passed"])+"; launcher exit="+
                   str(args.exit_status)+". All original observations are retained; interpretation requires review."),
        "residual_risks":[
            "This manifest was generated after the run; it is not bounded-runner capture.",
            "The launcher name/CWD/OS exit status are explicit operator observations, not fields captured in raw JSON.",
            "Only captured source/driver hashes are pinned; external dependency closure is not established.",
            "fixture_sha256 in the raw driver record is an expected SOS digest, not separate observed before/after fixture hashes; it is unused by matrix-only workloads.",
            "Thread environment variables can be ignored by libraries and are not OS thread limits.",
            "The gzip replica was created after execution; only the original --output raw JSON was declared beforehand."],
        "manual_adapter":adapter,
    }


def update_index(args,record,raw,compressed,roundtrips):
    before = args.index.read_bytes() if args.index.exists() else None
    index = json.loads(before) if before is not None else {
        "compression":"gzip, mtime=0; lossless original JSON retained","runs":[]}
    require(type(index.get("runs")) is list,"archive index has no runs array")
    name = relative(args.raw,args.index_root)
    matches = [item for item in index["runs"] if item.get("raw_path")==name]
    require(len(matches)<=1,"archive index has duplicate raw paths")
    old = matches[0] if matches else {}
    if old:
        require(old.get("raw_sha256")==digest(raw),"index already pins different raw data")
    entry = {**old,"raw_path":name,"archive_path":relative(args.archive,args.index_root),
             "raw_sha256":digest(raw),"archive_sha256":digest(compressed),
             "raw_bytes":len(raw),"archive_bytes":len(compressed),
             "roundtrips_by_lane":roundtrips,"passed_equality_and_completion":record["passed"],
             "performance_adoption":args.decision,"runtime_seconds":record["runtime_seconds"],
             "manifest_path":relative(args.manifest,args.index_root),
             "manifest_sha256":hash_file(args.manifest),
             "manifest_experiment_root":str(args.experiment_root),
             "roundtrip_count_scope":"recorded first/warmup/measured batches; excludes profiles/audits"}
    if len(set(roundtrips.values()))==1:
        entry["canonical_roundtrips_per_lane"] = next(iter(roundtrips.values()))
    else:
        entry.pop("canonical_roundtrips_per_lane",None)
    if not old or old.get("performance_adoption")!=args.decision:
        history = list(old.get("decision_history",[]))
        if old and not history:
            history.append({"decision":old.get("performance_adoption"),"recorded_at":None,
                            "source":"pre-existing index; timestamp unavailable"})
        history.append({"decision":args.decision,"recorded_at":datetime.now(timezone.utc).isoformat(),
                        "reason":args.reason})
        entry["decision_history"] = history
    if matches:
        index["runs"][index["runs"].index(old)] = entry
    else:
        index["runs"].append(entry)
    data = (json.dumps(index,indent=2,sort_keys=True)+"\n").encode()
    if data==before:
        return
    args.index.parent.mkdir(parents=True,exist_ok=True)
    descriptor,temporary = tempfile.mkstemp(prefix="archive-index-",suffix=".tmp",dir=args.index.parent)
    temporary = Path(temporary)
    try:
        with os.fdopen(descriptor,"wb") as stream:
            stream.write(data)
        current = args.index.read_bytes() if args.index.exists() else None
        require(current==before,"archive index changed concurrently; retry without overwriting")
        os.replace(temporary,args.index)
    finally:
        if temporary.exists():temporary.unlink()


def locked_index_update(args,record,raw,compressed,roundtrips):
    """Serialize cooperating helpers; external editors must also serialize."""
    lock_name = "dexted-evidence-index-"+digest(str(args.index).encode())+".lock"
    lock_path = Path(tempfile.gettempdir())/lock_name
    with lock_path.open("a+b") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        update_index(args,record,raw,compressed,roundtrips)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw",type=Path)
    parser.add_argument("--decision",required=True,choices=DECISIONS)
    parser.add_argument("--reason",default="explicit operator decision; see the experiment ledger")
    parser.add_argument("--experiment-root",required=True,type=Path)
    parser.add_argument("--run-cwd",required=True,type=Path)
    parser.add_argument("--launcher",required=True,help="observed launcher name, e.g. python3; never resolved after the run")
    parser.add_argument("--exit-status",required=True,type=int)
    parser.add_argument("--validator",required=True,type=Path)
    parser.add_argument("--claim-id")
    parser.add_argument("--archive",type=Path)
    parser.add_argument("--manifest",type=Path)
    parser.add_argument("--index",type=Path,default=REPOSITORY/"validation/performance/recursive-v1/archive-index.json")
    parser.add_argument("--index-root",type=Path,default=REPOSITORY)
    parser.add_argument("--log",action="append",type=Path,default=[])
    args = parser.parse_args()
    try:
        for field in ("raw","experiment_root","run_cwd","validator","index","index_root"):
            setattr(args,field,getattr(args,field).resolve())
        args.archive = (args.archive or args.raw.with_suffix(args.raw.suffix+".gz")).resolve()
        args.manifest = (args.manifest or args.raw.with_suffix(".manifest.json")).resolve()
        args.log = [path.resolve() for path in args.log]
        args.claim_id = args.claim_id or args.raw.stem
        require(args.validator.is_file(),"skill manifest validator is missing")
        require(args.experiment_root.is_dir() and args.run_cwd.is_dir(),"actual experiment root/CWD missing")
        raw,record = read_completed(args.raw)
        require(args.decision!="adopted" or (record["passed"] and args.exit_status==0),
                "adoption requires passed=true and an observed zero launcher exit status")
        require(run_path(option(record["argv"],"--output"),args.run_cwd)==args.raw,
                "raw path does not match the original --output resolved against observed CWD")
        inputs,lanes = pinned_inputs(record,args.run_cwd,args.experiment_root)
        compressed = archive_bytes(args.archive,raw)
        outputs = output_artifacts(args.raw,raw,args.archive,compressed,args.log,args.experiment_root)
        phases,roundtrips = observation_counts(record)
        manifest = make_manifest(args,record,raw,inputs,lanes,outputs,phases,roundtrips)
        # Immutable raw/archive hashes are known before writing; the validator
        # then checks every actual output/input before any index publication.
        publish_new_or_identical(args.archive,compressed)
        publish_new_or_identical(args.manifest,(json.dumps(manifest,indent=2,sort_keys=True)+"\n").encode())
        validation = subprocess.run([sys.executable,str(args.validator),str(args.manifest),
                                     "--root",str(args.experiment_root)],text=True,capture_output=True)
        if validation.stdout:print(validation.stdout,end="")
        if validation.stderr:print(validation.stderr,end="",file=sys.stderr)
        require(validation.returncode==0,"mathbox manifest validation failed; index was not changed")
        require(args.raw.read_bytes()==raw,"raw result changed during archival; index was not changed")
        locked_index_update(args,record,raw,compressed,roundtrips)
        print(json.dumps({"raw_sha256":digest(raw),"archive_sha256":digest(compressed),
                          "manifest":str(args.manifest),"decision":args.decision,
                          "run_status":manifest["run"]["status"]},sort_keys=True))
    except (OSError,ValueError,TypeError,KeyError) as error:
        print("archive refused: "+str(error),file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
