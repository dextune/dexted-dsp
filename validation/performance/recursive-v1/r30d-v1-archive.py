#!/usr/bin/env python3
import argparse,datetime,hashlib,json,pathlib,subprocess
ap=argparse.ArgumentParser();ap.add_argument('--decision',required=True,choices=('adopted','rejected'));ap.add_argument('--reason',required=True);a=ap.parse_args()
root=pathlib.Path.cwd();e=root/'validation/performance/recursive-v1'
validator=pathlib.Path('/home/dextune/project/dexted-dsp-continue-20261130/_build/validate_manifest.py')
records=[];started=datetime.datetime.now(datetime.timezone.utc).isoformat()
for stem in ('r30d-v1-matrix','r30d-v1-matrix-confirm','r30d-v1-supplement','r30d-v1-supplement-confirm'):
 receipt=json.loads((e/(stem+'.launcher.json')).read_text())
 assert receipt['status']=='finished' and receipt['exit_status']==0
 assert hashlib.sha256((e/(stem+'.log')).read_bytes()).hexdigest()==receipt['log_sha256']
 argv=['python3','tools/archive_recursive_evidence.py',str(e/(stem+'.json')),'--decision',a.decision,'--reason',a.reason,'--experiment-root',str(root),'--run-cwd',receipt['cwd'],'--launcher',receipt['argv'][0],'--exit-status',str(receipt['exit_status']),'--validator',str(validator),'--index',str(e/'r30d-v1-archive-index.json'),'--index-root',str(root),'--log',str(e/(stem+'.log')),'--log',str(e/(stem+'.launcher.json'))]
 p=subprocess.run(argv,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 log=e/(stem+'.archive.log');log.write_text(p.stdout)
 records.append({'argv':argv,'exit_status':p.returncode,'log':str(log.relative_to(root)),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()})
 print(stem,p.returncode,p.stdout.strip(),flush=True)
 if p.returncode:break
(e/'r30d-v1-archival.json').write_text(json.dumps({'schema':'dexted-dsp/post-run-archival/v1','started_at':started,'completed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'records':records},indent=2)+'\n')
raise SystemExit(any(r['exit_status'] for r in records) or len(records)!=4)
