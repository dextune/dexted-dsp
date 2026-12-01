#!/usr/bin/env python3
"""Two clean, offline-resolution builds from a pinned git source (Linux pilot)."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tarfile
import venv
import zipfile

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def members(p):
    if p.suffix == '.whl':
        with zipfile.ZipFile(p) as z:
            return {m.filename: {'sha256':hashlib.sha256(z.read(m)).hexdigest(),
                    'mtime':m.date_time,'mode':m.external_attr}
                    for m in z.infolist()}
    with tarfile.open(p,'r:gz') as t:
        return {m.name:{'sha256':hashlib.sha256(t.extractfile(m).read()).hexdigest()
                       if m.isfile() else None,'mtime':m.mtime,'uid':m.uid,'gid':m.gid,
                       'uname':m.uname,'gname':m.gname,'mode':m.mode,'pax':m.pax_headers}
                for m in t.getmembers()}

def differences(a,b):
    x,y=members(a),members(b)
    return [{'name':k,'a':x.get(k),'b':y.get(k)}
            for k in sorted(x.keys()|y.keys()) if x.get(k)!=y.get(k)]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--repo',type=Path,required=True)
    parser.add_argument('--source',required=True)
    parser.add_argument('--wheelhouse',type=Path,required=True)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    repo=a.repo.resolve();work=a.work.resolve();wh=a.wheelhouse.resolve()
    output=a.output.resolve()
    if not sys.platform.startswith('linux') or sys.version_info[:2]!=(3,12):
        parser.error('v1 pilot requires Linux CPython 3.12')
    work.mkdir(parents=True,exist_ok=False)
    output.parent.mkdir(parents=True,exist_ok=True)
    if output.exists():parser.error('refusing to overwrite evidence')
    def git(*args):
        return subprocess.check_output(['git','-C',str(repo),*args],text=True).strip()
    sha=git('rev-parse',a.source+'^{commit}');epoch=git('show','-s','--format=%ct',sha)
    source_tree=git('rev-parse',sha+'^{tree}')
    env={k:v for k,v in os.environ.items() if not k.startswith(('PIP_','PYTHON'))}
    env.update(SOURCE_DATE_EPOCH=epoch,TZ='UTC',LC_ALL='C.UTF-8',PYTHONHASHSEED='0',
               PYTHONNOUSERSITE='1',PIP_CONFIG_FILE=os.devnull,PIP_NO_INDEX='1',
               PIP_DISABLE_PIP_VERSION_CHECK='1')
    report={'schema':'dexted-dsp/python-distribution-pilot/v1','source_sha':sha,
            'source_tree':source_tree,'epoch':epoch,'host':platform.platform(),
            'python':sys.version,'wheelhouse_sha256':{p.name:digest(p) for p in sorted(wh.glob('*.whl'))},
            'driver_sha256':digest(Path(__file__)),'environment':{k:env[k] for k in
              ('SOURCE_DATE_EPOCH','TZ','LC_ALL','PYTHONHASHSEED','PYTHONNOUSERSITE','PIP_NO_INDEX')},
            'commands':[],'builds':[],'errors':[],
            'scope':'Single host, Python-only; offline pip resolution, not OS network isolation.'}
    def run(args,cwd,log):
        result=subprocess.run([str(x) for x in args],cwd=cwd,env=env,capture_output=True,text=True)
        dest=work/log;dest.write_text(result.stdout+result.stderr)
        report['commands'].append({'argv':[str(x) for x in args],'cwd':str(cwd),
                                   'returncode':result.returncode,'log':log,
                                   'log_sha256':digest(dest)})
        if result.returncode:raise RuntimeError(log+' failed: '+result.stderr[-1500:])
        return result.stdout
    def python_env(name,lock=None):
        folder=work/name
        venv.EnvBuilder(with_pip=True).create(folder)
        py=folder/'bin/python'
        if lock:
            run([py,'-m','pip','install','--no-index','--find-links',wh,
                 '--require-hashes','-r',lock],work,name+'-lock.log')
            run([py,'-m','pip','check'],work,name+'-check.log')
            run([py,'-m','pip','freeze','--all'],work,name+'-versions.log')
        return py
    def get_artifacts(dist):
        wheels=list(dist.glob('*.whl'));sdists=list(dist.glob('*.tar.gz'))
        if len(wheels)!=1 or len(sdists)!=1:raise RuntimeError('unexpected artifact count')
        return wheels[0],sdists[0]
    def install_smoke(wheel,i,example):
        py=python_env('install-'+str(i))
        # No dependency requirements for this package; install exact produced wheel.
        run([py,'-m','pip','install','--no-index','--no-deps',wheel],work,f'install-{i}.log')
        run([py,'-m','pip','check'],work,f'install-{i}-check.log')
        smoke="""import dexted_dsp as d
from dexted_dsp.experimental import prepare_quotient_matrix,prepare_quotient_verifier
import pathlib,sys
assert pathlib.Path(d.__file__).is_relative_to(pathlib.Path(sys.prefix))
f=d.Biquad.from_coefficients([.25,0,0,-.5,0],precision='float32')
p=d.certify(f,1.)
assert p.certified and d.verify_biquad(p.as_dict(),f)
assert not d.certify(d.Biquad.from_coefficients([1,0,0,0,0]),1.).certified
a=[[.75,.125],[0.,.75]];b=[[[.125]],[[.25]],[[.5]]]
q=prepare_quotient_matrix(a,2).bound(b)
assert prepare_quotient_verifier(a,q,2).verify(q,b)
print(d.__version__,d.__file__)"""
        run([py,'-I','-c',smoke],work,f'install-{i}-api.log')
        run([py,'-I','-m','dexted_dsp','check',example],work,f'install-{i}-cli.log')
    try:
        archive=work/'source.tar'
        with archive.open('wb') as f:
            subprocess.run(['git','-C',str(repo),'archive','--format=tar',sha],stdout=f,check=True)
        report['source_archive_sha256']=digest(archive)
        artifacts=[];rebuilt=[]
        for i in (1,2):
            source=work/f'source-{i}';source.mkdir()
            with tarfile.open(archive) as t:t.extractall(source,filter='data')
            lock=next((source/path for path in (
                'dev/tools/build/requirements-release-build.lock',
                'dev/tools/requirements-release-build.lock',
                'tools/requirements-release-build.lock',
            ) if (source/path).is_file()), None)
            if lock is None:
                raise RuntimeError('missing build dependency lock in pinned source')
            package=source/'src/python'
            if not (package/'pyproject.toml').is_file():  # Older pinned revisions.
                package=source
            py=python_env(f'build-{i}',lock)
            dist=work/f'dist-{i}'
            run([py,'-m','build','--no-isolation','--wheel','--sdist','--outdir',dist,package],
                work,f'build-{i}.log')
            wheel,sdist=get_artifacts(dist);artifacts.append((wheel,sdist))
            entry={'wheel':{'name':wheel.name,'sha256':digest(wheel)},
                   'sdist':{'name':sdist.name,'sha256':digest(sdist)},'installed_smoke':False}
            report['builds'].append(entry)
            safe=source/'dev/examples/safe.json'
            if not safe.is_file():  # Preserve historical release reproduction.
                safe=source/'examples/safe.json'
            install_smoke(wheel,i,safe);entry['installed_smoke']=True
            extract=work/f'sdist-{i}';extract.mkdir()
            with tarfile.open(sdist) as t:t.extractall(extract,filter='data')
            roots=list(extract.iterdir())
            if len(roots)!=1 or not roots[0].is_dir():raise RuntimeError('unexpected sdist tree')
            py2=python_env(f'rebuild-{i}',lock)
            out=work/f'rebuilt-{i}'
            run([py2,'-m','build','--no-isolation','--wheel','--outdir',out,roots[0]],work,f'rebuild-{i}.log')
            ws=list(out.glob('*.whl'))
            if len(ws)!=1:raise RuntimeError('unexpected rebuilt wheel count')
            rebuilt.append(ws[0]);entry['sdist_rebuilt_wheel_sha256']=digest(ws[0])
        w1,s1=artifacts[0];w2,s2=artifacts[1]
        report['wheel_equal']=digest(w1)==digest(w2)
        report['sdist_equal']=digest(s1)==digest(s2)
        report['rebuild_equal']=digest(w1)==digest(w2)==digest(rebuilt[0])==digest(rebuilt[1])
        report['sdist_member_differences']=differences(s1,s2) if not report['sdist_equal'] else []
        report['wheel_member_differences']=differences(w1,w2) if not report['wheel_equal'] else []
        report['passed']=all(report[k] for k in ('wheel_equal','sdist_equal','rebuild_equal'))
    except Exception as exc:
        report['errors'].append(repr(exc));report['passed']=False
    output.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    if not report['passed']:raise SystemExit(1)

if __name__=='__main__':main()

