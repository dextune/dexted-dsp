"""External release selection must distinguish valid artifacts under the same policy."""
import json
import unittest
from fractions import Fraction

from dexted_dsp import CmsisDeploymentPolicy, export_cmsis_c_header, verify_cmsis_deployment


class CmsisReleaseBindingTests(unittest.TestCase):
    def test_expected_digest_selects_one_valid_artifact(self):
        for fmt in ('q15', 'q31'):
            with self.subTest(fmt=fmt):
                policy = CmsisDeploymentPolicy(f'cmsis-v1.16.2-df1-{fmt}-scalar',
                                               max_input=Fraction(1, 2), post_shift=0)
                a = export_cmsis_c_header([(.25, 0., 0., 0., 0.)], fmt=fmt, deployment_policy=policy)
                b = export_cmsis_c_header([(.125, 0., 0., 0., 0.)], fmt=fmt, deployment_policy=policy)
                self.assertTrue(a.deployment_approved and b.deployment_approved)
                digest = json.loads(a.deployment_bundle)['digests']['coefficients']
                self.assertTrue(verify_cmsis_deployment(a.deployment_bundle, policy,
                                                        header=a.header_text.encode('ascii'),
                                                        expected_coefficients_sha256=digest).deployment_approved)
                self.assertTrue(verify_cmsis_deployment(b.deployment_bundle, policy).deployment_approved)
                self.assertFalse(verify_cmsis_deployment(b.deployment_bundle, policy,
                                                         expected_coefficients_sha256=digest).deployment_approved)
                for malformed in (digest.upper(), '0' * 63, '', 12):
                    self.assertFalse(verify_cmsis_deployment(a.deployment_bundle, policy,
                                                             expected_coefficients_sha256=malformed).deployment_approved)


if __name__ == '__main__':
    unittest.main()
