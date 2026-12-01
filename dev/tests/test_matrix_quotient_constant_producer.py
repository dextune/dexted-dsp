"""Degree-zero producer identity retains the literal checked reduction contract."""
import copy
from fractions import Fraction as F
import json
from math import lcm
import random
import unittest
from unittest.mock import patch

from dexted_dsp.experimental import (
    bound_quotient_matrix_polynomial, prepare_quotient_matrix,
    prepare_quotient_verifier, verify_quotient_matrix_certificate,
)
from dexted_dsp.experimental import _matrix_exact as exact
from dexted_dsp.experimental import matrix_disk as disk
from dexted_dsp.experimental import matrix_quotient as producer
from dexted_dsp.experimental._matrix_exact import Q, ZERO, ONE
from dexted_dsp.experimental.matrix_disk import _int, _mul
from dexted_dsp.experimental.matrix_quotient import (
    _CoefficientRatios, _materialize_coefficient_ratios,
    _quotient_coefficients_ratios, _quotient_weights,
    _Z, _scale, _integral, _add, _product,
)
from dexted_dsp.experimental.matrix_quotient_verify import (
    _binomial_weights, _fraction_reduce,
)

_disk_arithmetic = disk


def _original_coefficients(coefficients,center,scale,c,q,prepared=None):
    """Compute integer quotient weights, then scale once per output entry.

    H=scale*(A-center*I), C=scale*center. The kth weight vector is
    (H+C)^k modulo the monic characteristic polynomial of H.
    """
    if type(coefficients) is _CoefficientRatios:
        try:
            return _quotient_coefficients_ratios(coefficients,scale,c,q,prepared)
        except MemoryError:
            coefficients=_materialize_coefficient_ratios(coefficients)
    n=len(q)-1;d=len(coefficients)-1;m=len(coefficients[0])
    powers,weights,columns=(_quotient_weights(scale,c,q,d) if prepared is None else prepared)
    growth=(2*(d+1)-1).bit_length()
    out=[[[ZERO for _ in range(m)] for _ in range(m)] for _ in range(n)]
    for i in range(m):
        for j in range(m):
            seq=[b[i][j] for b in coefficients]
            den=1
            for x in seq:den=_int(lcm(den,x.real.denominator,x.imag.denominator))
            inputs=[_scale(_integral(x,den),powers[d-k]) for k,x in enumerate(seq)]
            final_den=_mul(den,powers[d])
            if columns is not None:
                input_bits=max(abs(x).bit_length() for entry in inputs for x in entry)
                room=_disk_arithmetic.MAX_BITS-input_bits-growth
            for r in range(n):
                if columns is not None and columns[r][1]<=room:
                    # Every old scalar product has bit-length sum <= MAX_BITS.
                    # Each complex component/prefix contains at most 2*(d+1)
                    # such products, so this bound also proves every old _int
                    # succeeds, including prefixes later canceled to zero.
                    re=im=0
                    for (ar,ai),(br,bi) in zip(inputs,columns[r][0]):
                        re+=ar*br-ai*bi
                        im+=ar*bi+ai*br
                    v=(re,im)
                else:
                    v=_Z
                    for k,entry in enumerate(inputs):
                        v=_add(v,_product(entry,weights[k][r]))
                # H=scale*w, so the coefficient of w^r gains scale^r.
                if v!=_Z:
                    re,im=_scale(v,powers[r])
                    out[r][i][j]=Q(F(re,final_den),F(im,final_den))
    while len(out)>1 and all(x==ZERO for row in out[-1] for x in row):out.pop()
    return tuple(tuple(tuple(row) for row in b) for b in out)


def outcome(function, *args):
    try:
        return 'value', function(*args)
    except (ArithmeticError, ValueError, TypeError, OverflowError) as error:
        return 'error', type(error), str(error)


def plan_for(n, scale=3):
    q=((0,0),)*n+((1,0),)
    return q,producer._quotient_weights(scale,(1,-1),q,0)


def reduce_constant(coefficients, q, plan, function=None):
    if function is None:function=producer._quotient_coefficients
    return function(coefficients,ZERO,3,(1,-1),q,plan)


class ConstantQuotientProducerTests(unittest.TestCase):
    def test_identity_matches_literal_and_independent_fraction_reductions(self):
        rng=random.Random(2026112925)
        for n in (1,2,3,4):
            q,plan=plan_for(n)
            rational=(ZERO,)*n+(ONE,)
            weights=_binomial_weights(Q(F(1,3),F(-1,5)),rational,0)
            for m in (1,2,3,4):
                matrix=tuple(tuple(Q(F(rng.randint(-15,15),rng.choice((1,3,5,7))),
                                     F(rng.randint(-15,15),rng.choice((1,3,5,7))))
                                   for _ in range(m)) for _ in range(m))
                coefficients=(matrix,)
                expected=reduce_constant(coefficients,q,plan,_original_coefficients)
                self.assertEqual(expected,_fraction_reduce(coefficients,weights))
                actual=reduce_constant(coefficients,q,plan)
                self.assertEqual(actual,expected,(n,m))
                self.assertIs(actual[0],matrix)

    def test_identity_omits_products_and_preserves_owned_immutable_values(self):
        values=[[[.5,-.25j],[0.,.125]]]
        coefficients,_=exact.coefficient_input(values)
        q,plan=plan_for(4)
        with patch.object(producer,'_product',side_effect=AssertionError('unit product retained')):
            with patch.object(producer,'_scale',side_effect=AssertionError('unit scale retained')):
                actual=reduce_constant(coefficients,q,plan)
        self.assertIs(actual[0],coefficients[0])
        self.assertIs(actual[0][0][0],coefficients[0][0][0])
        values[0][0][0]=float('nan')
        self.assertEqual(actual[0][0][0],Q(F(1,2)))
        with self.assertRaises(TypeError):actual[0][0][0]=ZERO

    def test_integer_and_fraction_caps_match_the_literal_body(self):
        fixtures=(ZERO,ONE,Q(F(1,2)),Q(F(1,3),F(1,5)),Q(F(12),F(5)),
                  Q(F(1,128)),Q(F(128)),Q(F(0),F(1,2)))
        comparisons=0
        q,plan=plan_for(3)
        for value in fixtures:
            coefficients=(((value,),),)
            for integer_cap in (-1,0,1,2,3,4,7,8,16):
                for fraction_cap in (0,1,2,3,7,8):
                    with patch.object(disk,'MAX_BITS',integer_cap):
                        with patch.object(exact,'MAX_BITS',fraction_cap):
                            self.assertEqual(
                                outcome(reduce_constant,coefficients,q,plan),
                                outcome(reduce_constant,coefficients,q,plan,_original_coefficients),
                                (value,integer_cap,fraction_cap))
                    comparisons+=1
        self.assertEqual(comparisons,432)

    def test_unused_power_setup_and_integral_failures_still_refuse(self):
        q=((0,0),(0,0),(1,0))
        zeros=(((ZERO,),),)
        # Degree zero still builds scale^n. Its overflow cannot be skipped.
        with patch.object(disk,'MAX_BITS',8):
            args=(zeros,ZERO,16,(0,0),q)
            expected=outcome(_original_coefficients,*args)
            self.assertEqual(expected[0],'error')
            self.assertEqual(outcome(producer._quotient_coefficients,*args),expected)
        q,plan=plan_for(2)
        # Both individual denominators fit cap3, while their LCM15 does not.
        for value in (Q(F(1,3),F(1,5)),Q(F(8))):
            coefficients=(((value,),),)
            with patch.object(disk,'MAX_BITS',3):
                expected=outcome(reduce_constant,coefficients,q,plan,_original_coefficients)
                self.assertEqual(expected[0],'error')
                self.assertEqual(outcome(reduce_constant,coefficients,q,plan),expected)

    def test_nonzero_component_order_and_zero_output_skip(self):
        q,plan=plan_for(2)
        half=Q(F(1,2))
        # The first cell's exact cap failure must precede a later integer failure.
        coefficients=(((half,Q(F(16))),(ZERO,ZERO)),)
        with patch.object(disk,'MAX_BITS',4):
            with patch.object(exact,'MAX_BITS',1):
                expected=outcome(reduce_constant,coefficients,q,plan,_original_coefficients)
                self.assertEqual(expected[2],'exact matrix arithmetic bit budget exhausted')
                self.assertEqual(outcome(reduce_constant,coefficients,q,plan),expected)
        # Old zero entries did not reconstruct Q, even if its cap later became0.
        with patch.object(exact,'MAX_BITS',0):
            self.assertEqual(reduce_constant((((ZERO,),),),q,plan),(((ZERO,),),))
            self.assertEqual(outcome(reduce_constant,(((ONE,),),),q,plan),
                             outcome(reduce_constant,(((ONE,),),),q,plan,_original_coefficients))

    def test_nonbasis_and_non_native_private_plans_fall_back(self):
        coefficients=(((Q(F(1,3)),),),)
        q,plan=plan_for(2)
        alternatives=(
            (plan[0],(((2,0),(0,0)),),None),
            ((2,3,9),plan[1],None),
            (plan[0],plan[1],producer._quotient_columns(plan[1])),
        )
        for alternate in alternatives:
            self.assertFalse(producer._constant_identity_supported(
                coefficients,*alternate,2,1))
            self.assertEqual(reduce_constant(coefficients,q,alternate),
                             reduce_constant(coefficients,q,alternate,_original_coefficients))
        class IntegerHook(int):
            def __eq__(self,other):raise AssertionError('untyped metadata equality invoked')
        unsafe=(plan[0],(((IntegerHook(1),0),(0,0)),),None)
        self.assertFalse(producer._constant_identity_supported(coefficients,*unsafe,2,1))
        class FractionSubclass(F):pass
        private_inputs=([[[Q(F(1,3))]]],(((Q(FractionSubclass(1,3)),),),))
        for values in private_inputs:
            self.assertFalse(producer._constant_identity_supported(values,*plan,2,1))
            self.assertEqual(reduce_constant(values,q,plan),
                             reduce_constant(values,q,plan,_original_coefficients))

    def test_instrumented_constructors_and_bound_check_use_literal_body(self):
        coefficients=(((Q(F(1,2),F(1,4)),),),)
        q,plan=plan_for(2)
        expected=reduce_constant(coefficients,q,plan,_original_coefficients)
        for name,original in (('F',F),('Q',Q)):
            with patch.object(producer,name,wraps=original) as called:
                self.assertEqual(reduce_constant(coefficients,q,plan),expected)
                self.assertGreater(called.call_count,0)
        with patch.object(exact,'bounded',wraps=exact.bounded) as checked:
            with patch.object(producer,'_product',wraps=producer._product) as original_product:
                self.assertEqual(reduce_constant(coefficients,q,plan),expected)
                self.assertGreater(checked.call_count,0)
                self.assertGreater(original_product.call_count,0)
        with patch.object(exact,'bounded',side_effect=exact.MatrixBudgetError('instrumented bound')):
            self.assertEqual(outcome(reduce_constant,coefficients,q,plan),
                             outcome(reduce_constant,coefficients,q,plan,_original_coefficients))

    def test_bound_hook_that_changes_integer_cap_retains_old_trailing_refusal(self):
        coefficients=(((ONE,),),)
        q,plan=plan_for(2)
        original_bound=exact.bounded
        def changed(value):
            result=original_bound(value)
            disk.MAX_BITS=-1
            return result
        outcomes=[]
        for function in (producer._quotient_coefficients,_original_coefficients):
            with patch.object(disk,'MAX_BITS',disk.MAX_BITS):
                with patch.object(exact,'bounded',side_effect=changed):
                    outcomes.append(outcome(function,coefficients,ZERO,3,(1,-1),q,plan))
        self.assertEqual(outcomes[0],outcomes[1])
        self.assertEqual(outcomes[0][0],'error')
        self.assertEqual(outcomes[0][2],'translated integer bit budget exhausted')

    def test_optional_admission_allocation_failure_uses_literal_reducer(self):
        coefficients=(((Q(F(1,3),F(1,5)),),),)
        q=((0,0),(0,0),(1,0))
        args=(coefficients,ZERO,1,(0,0),q)
        for limit in (32768,3):
            with patch.object(disk,'MAX_BITS',limit):
                expected=outcome(_original_coefficients,*args)
                with patch.object(producer,'_constant_identity_supported',side_effect=MemoryError):
                    with patch.object(producer,'_quotient_weights',wraps=producer._quotient_weights) as setup:
                        with patch.object(producer,'_product',wraps=producer._product) as checked:
                            self.assertEqual(outcome(producer._quotient_coefficients,*args),expected)
                            self.assertEqual(setup.call_count,1)
                            if limit==32768:self.assertGreater(checked.call_count,0)
                self.assertEqual(expected[0],'value' if limit==32768 else 'error')

    def test_public_proof_identity_signed_zeros_and_prepared_ownership(self):
        for n in (1,2,3,4):
            matrix=[[complex((i+1)/8,j/16) if i==j else complex(1/32,0)
                     for j in range(n)] for i in range(n)]
            for m in (1,2,4):
                values=(complex(-0.,-0.),.25,-.5j,.125+.25j)
                coefficients=[[[values[(i*m+j)%len(values)] for j in range(m)]
                               for i in range(m)]]
                prepared=prepare_quotient_matrix(matrix,0)
                with patch.object(producer,'_quotient_coefficients',_original_coefficients):
                    expected=bound_quotient_matrix_polynomial(matrix,coefficients)
                    self.assertEqual(expected,prepared.bound(coefficients))
                actual=bound_quotient_matrix_polynomial(matrix,coefficients)
                self.assertEqual(actual['status'],'certified')
                self.assertEqual(json.dumps(actual,sort_keys=True),json.dumps(expected,sort_keys=True))
                self.assertEqual(actual,prepared.bound(coefficients))
                self.assertTrue(verify_quotient_matrix_certificate(actual,matrix,coefficients))
                verifier=prepare_quotient_verifier(matrix,actual,0)
                self.assertTrue(verifier.verify(actual,coefficients))
                changed=copy.deepcopy(actual)
                changed['coefficients_hex'][0][0][0][0]='0x0.0p+0'
                self.assertFalse(verifier.verify(changed,coefficients))
                actual['matrix_hex'][0][0][0]='mutated'
                self.assertEqual(prepared.bound(coefficients),expected)


if __name__=='__main__':unittest.main()
