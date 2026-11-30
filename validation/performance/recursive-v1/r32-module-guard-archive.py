#!/usr/bin/env python3
import hashlib,json,pathlib,subprocess
root=pathlib.Path('/home/dextune/project/dexted-dsp-continue-20261130')
e=root/'validation/performance/recursive-v1'
records=[]
for stem in ('r32-module-guard-compare','r32-module-guard-confirm'):
 receipt=json.loads((e/(stem+'.launcher.json')).read_text())
 assert receipt['status']=='finished' and receipt['exit_status']==0
 argv=['python3','tools/archive_recursive_evidence.py',str(e/(stem+'.json')),
 '--decision','adopted','--reason','Adopt the module-identity correctness repair. Exactly two declared hybrid37 comparisons preserve all canonical proofs and show no repeated protected p95 increase above 5 percent. No new speedup is claimed; all negative medians and isolated adverse tails remain retained.',
 '--experiment-root',str(root),'--run-cwd',receipt['cwd'],'--launcher',receipt['argv'][0],
 '--exit-status',str(receipt['exit_status']),'--validator',str(root/'_build/validate_manifest.py'),
 '--index',str(e/'r32-module-guard-archive-index.json'),'--index-root',str(root),
 '--log',str(e/(stem+'.log')),'--log',str(e/(stem+'.launcher.json'))]
 p=subprocess.run(argv,cwd=root,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 log=e/(stem+'.archive.log');log.write_text(p.stdout)
 records.append({'argv':argv,'exit_status':p.returncode,'log':str(log.relative_to(root)),'log_sha256':hashlib.sha256(log.read_bytes()).hexdigest()})
 print(stem,p.returncode,p.stdout.strip(),flush=True)
 if p.returncode:break
(e/'r32-module-guard-archival.json').write_text(json.dumps({'schema':'dexted-dsp/post-run-archival/v1','records':records},indent=2)+'\n')
raise SystemExit(any(r['exit_status'] for r in records) or len(records)!=2)
