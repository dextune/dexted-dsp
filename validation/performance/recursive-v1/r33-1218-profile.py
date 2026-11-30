"""Separate current-main diagnostic, not an adoption timing run.
Exactly one instrumented batch per original18, supplement36, hybrid37 case.
Use unchanged worker configure/profile actions, expanding only profile output.
"""
import datetime, hashlib, importlib.util, json, os, pathlib, platform, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
ROOT=HERE.parents[2]
DRIVER=ROOT/'tools/benchmark_recursive_optimization.py'
SUPPLEMENT=ROOT/'tools/benchmark_recursive_supplement.py'
OUT=HERE/'r33-1218-profile.json'
def load(path):
    spec=importlib.util.spec_from_file_location('diagnostic_driver',path)
    m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
if len(sys.argv)>1 and sys.argv[1]=='--child':
    import pstats
    old=pstats.Stats.print_stats
    def full(self,*args):return old(self)
    pstats.Stats.print_stats=full
    module=load(pathlib.Path(sys.argv[2]))
    getattr(module,'bench',module).worker(ROOT,0)
    sys.exit(0)
def main():
    original=load(DRIVER); supplement=load(SUPPLEMENT).bench
    assert original.digest((ROOT/original.FIXTURE).read_bytes())==original.FIXTURE_SHA
    assert 0 in os.sched_getaffinity(0)
    before=original.source_identity(ROOT)
    report={'schema':'dexted-dsp/r33-current-baseline-profile/v1','started_at':stamp(),
      'source_before':before,'driver_sha256':sha(DRIVER),'supplement_sha256':sha(SUPPLEMENT),
      'fixture_sha256':sha(ROOT/original.FIXTURE),'script_sha256':sha(pathlib.Path(__file__)),
      'python':sys.version,'platform':platform.platform(),'cpu':0,
      'cpu_model':next(l.split(':',1)[1].strip() for l in pathlib.Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')),
      'load_before':os.getloadavg(),'scope':'one instrumented complete batch per case; no paired timings or adoption inference','records':[],'workers':[],'failures':[]}
    with OUT.open('x') as stream: json.dump(report,stream)
    def save():OUT.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'1','OPENBLAS_NUM_THREADS':'1','MKL_NUM_THREADS':'1','PYTHONHASHSEED':'0'}
    for name, driver, module, family in [('original',DRIVER,original,'all'),('supplement',SUPPLEMENT,supplement,'matrix')]:
        log=HERE/('r33-1218-profile-'+name+'.stderr.txt')
        with log.open('x') as stderr:
            cmd=[sys.executable,str(pathlib.Path(__file__)),'--child',str(driver)]
            p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=stderr,text=True,bufsize=1,env=env)
            try:
                for spec in module.specifications(family):
                    config=original.request(p,{'action':'configure','spec':spec})
                    assert config.get('configured') is True,config
                    result=original.request(p,{'action':'profile'})
                    report['records'].append({'cohort':name,'spec':spec,'result':result})
                    if 'error' in result:report['failures'].append({'spec':spec,'error':result['error']})
                    save()
            except Exception as exc: report['failures'].append({'cohort':name,'error':repr(exc)})
            finally:
                p.stdin.close()
                try:p.wait(timeout=10)
                except subprocess.TimeoutExpired:p.kill();p.wait()
                report['workers'].append({'cohort':name,'argv':cmd,'actual_exit':p.returncode,'stderr_sha256':sha(log)})
                save()
    report['source_after']=original.source_identity(ROOT)
    report['load_after']=os.getloadavg();report['completed_at']=stamp()
    report['passed']=not report['failures'] and len(report['records'])==91 and all(w['actual_exit']==0 for w in report['workers']) and report['source_before']['source_sha256']==report['source_after']['source_sha256']
    save();print(json.dumps({'passed':report['passed'],'records':len(report['records']),'failures':report['failures']}))
    return 0 if report['passed'] else 1
if __name__=='__main__':sys.exit(main())
