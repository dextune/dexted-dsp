"""Independent oracle statuses from the lossless baseline diagnostic."""
import ctypes as C
import gzip,hashlib,json,math,pathlib,struct,sys
H=pathlib.Path(__file__).resolve().parent
B=H.parents[2]
K=B.with_name(B.name+'-candidate')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    doc=json.load(gzip.open(H/'r34-1323-native-profile.json.gz'))
    libs=[C.CDLL(str(p/'_build/native/libdexted_dsp.so')) for p in (B,K)]
    report={'fixture_archive_sha256':digest(H/'r34-1323-native-profile.json.gz'),'driver_sha256':digest(pathlib.Path(__file__)),'library_hashes':{p.name:digest(p/'_build/native/libdexted_dsp.so') for p in (B,K)},'records':[]}
    for rec in doc['records']:
        typ,fmt=(C.c_float,'f') if rec['precision']=='f32' else (C.c_double,'d')
        raw=b''.join(bytes.fromhex(x) for x in rec['fixture_bits'])
        n=len(raw)//(C.sizeof(typ)*5)
        buf=(typ*(5*n)).from_buffer_copy(raw)
        gamma=float.fromhex(rec['gamma_hex'])
        oracle=rec['oracle_statuses']
        statuses=[]
        for lib in libs:
            batch=getattr(lib,'dexted_dsp_batch_'+rec['precision'])
            scalar=getattr(lib,'dexted_dsp_biquad_'+rec['precision'])
            batch.argtypes=[C.POINTER(typ),C.c_size_t,C.c_double,C.POINTER(C.c_int)]
            batch.restype=None
            scalar.argtypes=[C.POINTER(typ),C.c_double];scalar.restype=C.c_int
            out=(C.c_int*(n+2))(*([991]+[0]*n+[992]))
            batch(buf,n,gamma,C.cast(C.byref(out,C.sizeof(C.c_int)),C.POINTER(C.c_int)))
            vals=[scalar(C.cast(C.byref(buf,i*5*C.sizeof(typ)),C.POINTER(typ)),gamma) for i in range(n)]
            statuses.extend([list(out)[1:-1],vals])
            assert out[0]==991 and out[n+1]==992
        diff=[i for i in range(n) if any(v[i]!=oracle[i] for v in statuses)]
        report['records'].append({'precision':rec['precision'],'group':rec['group'],'gamma_hex':rec['gamma_hex'],'n':n,'fixture_sha256':rec['fixture_sha256'],'mismatches':diff,'status_sha256':[hashlib.sha256(bytes(v+2 for v in a)).hexdigest() for a in statuses+[oracle]]})
    report['passed']=not any(x['mismatches'] for x in report['records'])
    out=H/'r34-1323-exact-gate.json'
    with out.open('x') as f:json.dump(report,f,indent=2,sort_keys=True)
    print(json.dumps({'passed':report['passed'],'records':len(report['records']),'rows':sum(r['n'] for r in report['records']),'status_comparisons':4*sum(r['n'] for r in report['records'])}))
    return int(not report['passed'])
if __name__=='__main__':sys.exit(main())
