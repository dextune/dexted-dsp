# R35b independent super-resolution review (declared before review code)

The frozen 2299033 feasibility driver completed its one execution, all
17 case groups equal, all 35 child exits 0, all three actual tangent claims
admitted. Four synthetic cases admit, twelve decline. This is not production
qualification. Keep this source and the complete raw observations.

Static inspection identifies a missing dependency: Fraction.__new__ and
_from_coprime_ints invoke super(Fraction, cls).__new__, which is NOT the
same as the direct MRO resolution of Fraction.__new__. A new descriptor on
a later base class could be invisible to the current signature. Independently
test the unchanged frozen gate with numbers.Rational.__new__ forwarding and
raising variants, plus a clean control, using separate literal/candidate
isolated processes and the same clean reference. Record exact callbacks,
errors, remaining work, cache state, admission, and actual child exit. One
execution, no performance timing. If a mismatch exists, reject this admission
identity even though the initial screen passed; keep the integer arithmetic
result separately. A later repair must cover raw super resolution (including
inherited and metaclass metadata) rather than simply add another threshold.
