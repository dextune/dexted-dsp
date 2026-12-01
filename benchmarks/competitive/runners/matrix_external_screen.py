#!/usr/bin/env python3
"""Finite pre-timing exact and admission screen, not comparative timing."""
from pathlib import Path
import json
import sys
import matrix_external_compare as m
import exact_compare as h

def main():
    import flint
    flint.ctx.threads=1
    observations=[]
    for case in m.cases():
        raw=h.canonical(case)
        for method in m.METHODS:
            try:
                result=m.run_call(method,raw)
                proof=json.loads(bytes.fromhex(result["payload_hex"]))
                a,b=m.inputs(raw)
                producer,consumer=m.lane(method)
                audit=m.audit(raw,{**result,"method":method})
                changed=[[complex(v) for v in row] for row in a]
                changed[0][0]+=0.125
                binding_rejected=not consumer(proof,changed,b)
                ok=(result["status"]=="certified" and result["verified"]
                    and audit["exact_horner_powers"] and audit["gram_psd"]
                    and audit["tamper_rejected"] and binding_rejected
                    and (not audit["expected_zero"] or audit["exact_zero"]))
                observations.append(dict(id=case["id"],method=method,ok=ok,
                    upper=result["norm_upper"],proof_sha256=result["payload_sha256"],
                    payload_hex=result["payload_hex"],audit=audit,binding_rejected=binding_rejected))
            except Exception as e:
                observations.append(dict(id=case["id"],method=method,ok=False,
                                         error=type(e).__name__,message=str(e)))
    base=[[complex(int(i==j)) for j in range(5)] for i in range(5)]
    for name,a,b in (("invalid-base5",base,[[[1+0j]]]),
                     ("invalid-degree17",[[.5+0j]],[[[1+0j]]]*18)):
        for method in m.METHODS:
            p,c=m.lane(method)
            try:
                proof=p(a,b)
                ok=proof["status"]!="certified"
                result=dict(status=proof["status"],payload_hex=h.canonical(proof).hex())
            except (ValueError,ArithmeticError,TypeError,MemoryError) as e:
                ok=True;result=dict(error=type(e).__name__,message=str(e))
            except Exception as e:
                ok=False;result=dict(error=type(e).__name__,message=str(e))
            observations.append(dict(id=name,method=method,ok=ok,**result))
    # Explicit tangent and endpoint checks for independent exact Gram routine.
    from flint import fmpq_mat
    from fractions import Fraction
    for name,t,u,expected in (
        ("gram-zero",(fmpq_mat(1,1,[0]),fmpq_mat(1,1,[0])),Fraction(0),True),
        ("gram-equality",(fmpq_mat(1,1,[1]),fmpq_mat(1,1,[0])),Fraction(1),True),
        ("gram-below",(fmpq_mat(1,1,[1]),fmpq_mat(1,1,[0])),Fraction(1,2),False),
        ("gram-nonnormal",(fmpq_mat(2,2,[0,1,0,0]),fmpq_mat(2,2)),Fraction(1),True),
    ):
        actual=m.gram_psd(t,u)
        observations.append(dict(id=name,ok=actual==expected,actual=actual,expected=expected))
    report=dict(schema="dexted-dsp/public-matrix-screen/v1",flint=flint.__version__,
                flint_library=flint.__FLINT_VERSION__,driver=h.file_sha(m.__file__),
                screen=h.file_sha(__file__),observations=observations,
                passed=all(o["ok"] for o in observations))
    p=Path(sys.argv[1])
    with p.open("x") as stream:json.dump(report,stream,sort_keys=True,indent=2)
    print(json.dumps(dict(count=len(observations),passed=report["passed"],
                         failures=[{k:v for k,v in o.items() if k!="payload_hex"} for o in observations if not o["ok"]])))
    return 0 if report["passed"] else 1

if __name__=="__main__":sys.exit(main())
