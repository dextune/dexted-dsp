"""One finite separate native predicate diagnostic. Not adoption timing."""
import ctypes as C
import gzip, hashlib, json, math, os, pathlib, platform, random, resource, struct, sys, time
from dexted_dsp import Biquad
from dexted_dsp.reference import reference_decision
H=pathlib.Path(__file__).resolve().parent
R=H.parents[2]
N=4096
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def source():
    return {str(p.relative_to(R)):sha(p) for p in sorted((R/'cpp').rglob('*')) if p.is_file()}
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def main():
    os.sched_setaffinity(0,{0})
    lib=R/'_build/native/libdexted_dsp.so'
    helper=R/'_build/r34-paths.so'
    native=C.CDLL(str(lib)); diag=C.CDLL(str(helper))
    report={'schema':'r34-native-path-diagnostic/v1','scope':'predicate only, instrumented phases not achievable gains','cpu':list(os.sched_getaffinity(0)),
            'python':sys.version,'platform':platform.platform(),'cpu_model':next(x.split(':',1)[1].strip() for x in pathlib.Path('/proc/cpuinfo').read_text().splitlines() if x.startswith('model name')),
            'load_before':os.getloadavg(),'library_sha256':sha(lib),'helper_sha256':sha(helper),'driver_sha256':sha(pathlib.Path(__file__)),'helper_source_sha256':sha(H/'r34-1323-native-paths.cpp'),
            'source_before':source(),'records':[],'failures':[]}
    rng=random.Random(20261130)
    for precision,typ,fmt in [('f32',C.c_float,'f'),('f64',C.c_double,'d')]:
        batch=getattr(native,'dexted_dsp_batch_'+precision);batch.argtypes=[C.POINTER(typ),C.c_size_t,C.c_double,C.POINTER(C.c_int)];batch.restype=None
        path=getattr(diag,'paths_'+precision);path.argtypes=batch.argtypes+[C.POINTER(C.c_ulonglong),C.POINTER(C.c_ulonglong)];path.restype=None
        tiny=math.ldexp(1.,-149 if precision=='f32' else -1074)
        huge=float.fromhex('0x1.fffffep+127' if precision=='f32' else '0x1.fffffffffffffp+1023')
        controls=[[1,0,0,0,0],[tiny,0,0,0,0],[huge,0,0,0,0],[0,0,0,0,0],[0,0,0,0,1],[math.nan,0,0,0,1],[0,math.inf,0,0,0],[.5,-0.,0,-0.,0],[tiny,huge,-tiny,0,0],[.5,0,0,-1,.25]]
        for group in ['dyadic','random','mixed']:
            for gamma in [1.,.1,math.ulp(0.)]:
                if group=='dyadic': rows=[[rng.randint(-8,8)/16 for _ in range(5)] for _ in range(N)]
                elif group=='random':rows=[[rng.uniform(-1.,1.) for _ in range(5)] for _ in range(N)]
                else:rows=[controls[i%len(controls)] for i in range(N)]
                flat=(typ*(5*N))(*(v for r in rows for v in r)); out=(C.c_int*N)();check=(C.c_int*N)()
                cnt=(C.c_ulonglong*7)();ns=(C.c_ulonglong*3)()
                start=time.perf_counter_ns();cpu=time.process_time_ns();batch(flat,N,gamma,out)
                wall=time.perf_counter_ns()-start;cpu=time.process_time_ns()-cpu
                path(flat,N,gamma,check,cnt,ns)
                fixture=[struct.pack('<'+fmt,float(v)).hex() for v in flat]
                expected=[]
                for i in range(N):
                    row=list(flat[5*i:5*i+5])
                    if not all(math.isfinite(v) for v in row):expected.append(-1)
                    else:expected.append(int(reference_decision(Biquad.from_coefficients(row),gamma)))
                mismatches=[i for i in range(N) if out[i]!=check[i] or out[i]!=expected[i]]
                rec={'precision':precision,'group':group,'gamma_hex':gamma.hex(),'fixture_bits':fixture,'fixture_sha256':hashlib.sha256(canon(fixture)).hexdigest(),
                     'abi_wall_ns':wall,'abi_cpu_ns':cpu,'rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     'path_counts':dict(zip(['invalid','early_unstable','fixed64','fixed128','cpp_int','overflow_fallback','exception'],cnt)),
                     'instrumented_ns':dict(zip(['gate','decode','evaluate'],ns)),'statuses':list(out),'diagnostic_statuses':list(check),'oracle_statuses':expected,'mismatch_indices':mismatches}
                report['records'].append(rec)
                if mismatches:report['failures'].append({'case':[precision,group,gamma.hex()],'indices':mismatches})
    report['source_after']=source();report['load_after']=os.getloadavg()
    report['passed']=not report['failures'] and report['source_before']==report['source_after']
    raw=canon(report)
    with (H/'r34-1323-native-profile.json.gz').open('xb') as f:f.write(gzip.compress(raw,mtime=0))
    print(json.dumps({'raw_sha256':hashlib.sha256(raw).hexdigest(),'records':len(report['records']),'rows':N*len(report['records']),'passed':report['passed'],'failures':report['failures'],
                      'summary':[{k:r[k] for k in ('precision','group','gamma_hex','abi_wall_ns','abi_cpu_ns','rss_kib','path_counts','instrumented_ns')} for r in report['records']]},indent=2))
    return int(not report['passed'])
if __name__=='__main__':sys.exit(main())
