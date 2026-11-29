"""Independent checks for the optional SLICOT comparator (pinned dependencies)."""
import math
import unittest

import numpy as np
from scipy import signal

from numerical_compare import grid_peak, local_peak, numerical_verdict, peak_slicot, prep_slicot


class ComparatorTests(unittest.TestCase):
    def test_sectionwise_realization_and_slicot_on_four_sections(self):
        """A standard, independently generated eighth-order DC-pass filter."""
        sos = signal.butter(8, 0.23, output="sos")
        system, diag = prep_slicot(sos)
        self.assertEqual(system.nstates, 8)
        self.assertLess(diag["max_complex_response_delta"], 1e-10)
        peak, freq = peak_slicot(system)
        self.assertAlmostEqual(peak, 1.0, places=9)
        self.assertGreaterEqual(freq, 0.)
        self.assertLessEqual(freq, math.pi)

    def test_off_grid_peak_refinement(self):
        b, a = signal.iirpeak(.4901, 10000)
        rows = np.r_[b, a].reshape(1, 6)
        coarse, _ = grid_peak(rows, np.linspace(0., np.pi, 1024))
        dense, _ = grid_peak(rows, np.linspace(0., np.pi, 65537))
        fine, frequency, search = local_peak(rows, np.linspace(0., np.pi, 65537))
        self.assertLess(coarse, dense)
        self.assertGreaterEqual(fine, dense)
        self.assertAlmostEqual(fine, 1.0, places=8)
        self.assertAlmostEqual(frequency, .4901 * math.pi, places=6)
        self.assertGreaterEqual(search["refinements_succeeded"], 1)

    def test_numerical_uncertainty_is_not_a_pass(self):
        self.assertEqual(numerical_verdict(1.0, 1.0), "borderline")
        self.assertEqual(numerical_verdict(1.0 - 2e-10, 1.0), "borderline")
        self.assertEqual(numerical_verdict(1.0 - 2e-9, 1.0), "pass")
        self.assertEqual(numerical_verdict(1.0 + 2e-9, 1.0), "reject")
        self.assertEqual(numerical_verdict(float("inf"), 1.0), "unavailable")


if __name__ == "__main__":
    unittest.main()
