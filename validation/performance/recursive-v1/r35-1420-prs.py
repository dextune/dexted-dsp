"""Standalone P3 arithmetic feasibility kernel, NOT a production dispatcher.

Inputs are owned, canonical integer ratio pairs. No producer imports.
The caller must establish native protocol semantics separately; this module
does not authorize bypassing Fraction, ABC or budget callbacks.
"""
from math import gcd

class Decline(Exception):
    pass

def bits(x):
    return abs(x).bit_length()

def trim(a):
    while len(a)>1 and a[-1]==0:
        a.pop()
    return a

def primitive(a):
    g=0
    for x in a:
        g=gcd(g,abs(x))
    return [x//g for x in a] if g>1 else a

def sgn(x):
    return (x>0)-(x<0)

def kernel(ratios, cap, allowance):
    """Return (claim, debit, trace); decline with no external debit otherwise.

    The common numerators/denominators dominate corresponding reduced ones.
    All original scalar estimates are conservatively covered before using
    scaled arithmetic. No assertion about optional allocation or callbacks.
    """
    work=0
    trace=[]
    def require(condition, why):
        if not condition:
            raise Decline(why)
    def debit(n):
        nonlocal work
        require(work+n<=allowance,'work')
        work+=n
    def height(a):
        return max(map(bits,a))
    def bound(a,d,why):
        require(height(a)<=cap and bits(d)<=cap,why)
    def normalize(a,d):
        if a==[0]:
            return a
        h,t,z=height(a),bits(d),bits(a[-1])
        # Literal value times reciprocal of abs(leading); numerator and
        # denominator estimates include zero and unreduced upper bounds.
        require(h+t<=cap+1 and t+z<=cap+1,'normalization-estimate')
        bound(a,abs(a[-1]),'normalization-result')
        debit(len(a))
        return primitive(a)
    def endpoint(a,d,x):
        h,t=height(a),bits(d)
        # Each partial Horner sum uses at most len(a) entries, denominator
        # divides d; multiplication by +/-1 and addition are both checked.
        require(2*t<=cap+1,'endpoint-sum-estimate')
        require(h+(len(a)-1).bit_length()<=cap,'endpoint-prefix')
        require(cap>=1,'endpoint-factor')
        debit(2*len(a))
        y=0
        for v in reversed(a):
            y=x*y+v
        return sgn(y)
    def remainder(a,b):
        r=a[:]
        d,s=abs(a[-1]),abs(b[-1])
        sb,bh=bits(s),height(b)
        turns=[]
        while r!=[0] and len(r)>=len(b):
            shift=len(r)-len(b)
            h,t=height(r),bits(d)
            # factor is r[-1]/d multiplied by +/-1. Its product
            # with b[j]/s is bounded before the literal sum, including
            # leading-term cancellation and the checks on zero factors.
            require(h+bh<=cap and t+sb<=cap,'remainder-product')
            require(2*t+sb<=cap+1,'remainder-sum-estimate')
            debit(1+2*len(b))
            factor=sgn(b[-1])*r[-1]
            r=[s*v for v in r]
            for j,v in enumerate(b):
                r[j+shift]-=factor*v
            d*=s
            trim(r)
            bound(r,d,'remainder-prefix')
            turns.append({'shift':shift,'length':len(r),'numerator_bits':height(r),'denominator_bits':bits(d)})
        trace.append({'dividend_degree':len(a)-1,'divisor_degree':len(b)-1,
                      'divisor_leading_sign':sgn(b[-1]),'turns':turns})
        return normalize([-v for v in r],d)
    try:
        require(type(ratios) in (list,tuple) and 1<=len(ratios)<=65,'shape')
        for n,d in ratios:
            require(type(n) is int and type(d) is int and d>0 and gcd(n,d)==1,'ratio')
        if len(ratios)==1 and ratios[0][0]==0:
            return {'admitted':True,'claim':None,'work':0,'trace':[]}
        require(ratios[-1][0]!=0,'untrimmed')
        scale=1
        for n,d in ratios:
            require(bits(n)<=cap and bits(d)<=cap,'input')
            factor=d//gcd(scale,d)
            require(bits(scale)+bits(factor)<=cap+1,'compiler-scale')
            scale*=factor
            require(bits(scale)<=cap,'compiler-scale')
        p=[]
        for n,d in ratios:
            factor=scale//d
            require(bits(n)+bits(factor)<=cap+1,'compiler-numerator')
            p.append(n*factor)
        bound(p,scale,'compiler-numerator')
        if not endpoint(p,scale,-1) or not endpoint(p,scale,1):
            return {'admitted':True,'claim':None,'work':work,'trace':trace}
        zero_sign=sgn(p[0])
        a=normalize(p,scale)
        if len(a)>1:
            d=abs(a[-1])
            require(height(a)+(len(a)-1).bit_length()<=cap,'derivative-product')
            debit(len(a)-1)
            b=normalize([i*a[i] for i in range(1,len(a))],d)
        else:
            b=[0]
        minus,plus=[],[]
        while True:
            minus.append(endpoint(a,abs(a[-1]),-1))
            plus.append(endpoint(a,abs(a[-1]),1))
            if b==[0]:
                break
            a,b=b,remainder(a,b)
        def changes(signs):
            nonzero=[x for x in signs if x]
            return sum(x!=y for x,y in zip(nonzero,nonzero[1:]))
        vm,vp=changes(minus),changes(plus)
        claim={'kind':'sturm','variations_minus':vm,'variations_plus':vp,
               'roots_open_interval':vm-vp,'sign_at_zero':zero_sign}
        return {'admitted':True,'claim':claim,'work':work,'trace':trace}
    except Decline as exc:
        return {'admitted':False,'reason':str(exc),'speculative_work':work,'trace':trace}
