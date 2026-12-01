"""Legacy proof canonical types, exact cover accounting and digit policy."""
import copy
import json
import math
import sys
import unittest

from dexted_dsp import Biquad,certify,certify_cascade,verify_biquad,verify_cascade
from dexted_dsp.biquad import _decimal_witness
from dexted_dsp.envelope import verify_serialized_certificate


class LegacyProofHardeningTests(unittest.TestCase):
    def test_strict_biquad_wire_types(self):
        row=Biquad.from_coefficients([.25,0.,0.,-.5,0.])
        report=certify(row).as_dict()
        self.assertTrue(verify_biquad(report,row))
        bad=copy.deepcopy(report);bad['denominator_stable']=1
        self.assertFalse(verify_biquad(bad,row))
        bad=copy.deepcopy(report);bad['witness']['interior_required']=int(report['witness']['interior_required'])
        self.assertFalse(verify_biquad(bad,row))
        bad=copy.deepcopy(report);bad['witness']['extra']=0
        self.assertFalse(verify_biquad(bad,row))
        self.assertTrue(verify_serialized_certificate(json.dumps(report).encode(),row))

    def test_exact_v1_cover_metadata(self):
        row=Biquad.from_coefficients([.25,0.,0.,-.5,0.])
        p=certify_cascade([row,row])
        self.assertTrue(verify_cascade(p,[row,row]))
        self.assertEqual(p['nodes'],2*len(p['cover'])-1)
        for key,value in [('nodes',p['nodes']+1),('max_depth',p['max_depth']+1),('nodes',True)]:
            bad=copy.deepcopy(p);bad[key]=value
            self.assertFalse(verify_cascade(bad,[row,row]))
        # Legacy v1 covers are still order-independent.
        p['cover'].reverse()
        self.assertTrue(verify_cascade(p,[row,row]))

    @unittest.skipUnless(hasattr(sys,'set_int_max_str_digits'),'CPython digit policy')
    def test_extreme_biquad_does_not_change_process_digit_limit(self):
        old=sys.get_int_max_str_digits()
        tiny=math.ulp(0.)
        row=Biquad.from_coefficients([tiny,0.,-tiny,0.,0.])
        gamma=float.fromhex('0x1.fffffffffffffp+1023')
        try:
            sys.set_int_max_str_digits(0)
            expected=certify(row,gamma).as_dict()
            self.assertTrue(any(len(x)>640 for x in expected['witness']['polynomial_c0_c1_c2']))
            reference=str((1<<15000)+123456789)
            sys.set_int_max_str_digits(640)
            actual=certify(row,gamma).as_dict()
            self.assertEqual(actual,expected)
            self.assertTrue(verify_biquad(actual,row,gamma))
            self.assertEqual(_decimal_witness((1<<15000)+123456789),reference)
            self.assertEqual(_decimal_witness(-((1<<15000)+123456789)),'-'+reference)
            self.assertEqual(sys.get_int_max_str_digits(),640)
            with self.assertRaises(ValueError):_decimal_witness(1<<16384)
        finally:
            sys.set_int_max_str_digits(old)
