#!/usr/bin/env python3
import hashlib,json,platform,sys,subprocess
from pathlib import Path
root=Path.cwd()
paths=[]
for d in ('src','tests','tools','cpp'):
 paths.extend(p for p in (root/d).rglob('*') if p.is_file() and p.suffix in ('.py','.cpp','.hpp','.h','.json','.lock'))
for f in ('CMakeLists.txt','pyproject.toml'):
 paths.append(root/f)
data={'revision':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'python':sys.version,'platform':platform.platform(),'sha256':{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)}}
native=root/'_build/native/libdexted_dsp.so'
if native.exists(): data['native_sha256']=hashlib.sha256(native.read_bytes()).hexdigest()
Path(sys.argv[1]).write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
