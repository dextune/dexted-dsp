"""Small exact research comparisons kept outside the production certificate path."""
from __future__ import annotations

from fractions import Fraction as F
import json
import math
import random
from timeit import repeat

import numpy as np
from scipy.fft import fft

from dexted_dsp import Biquad, bibo_l1_bound, check_biquad


def exact_dft4(samples):
    a, b, c, d = map(F, samples)
    return ((a+b+c+d, F(0)), (a-c, d-b), (a-b+c-d, F(0)), (a-c, b-d))


def elapsed_us(call):
    return round(min(repeat(call, number=1000, repeat=5)) * 1000, 3)


def compare_dft():
    samples = (2**54, 1, 1, -2**54)
    exact = exact_dft4(samples)
    values = np.array(samples, dtype=np.float64)
    approximate = fft(values)
    bin_error = [str(abs(F(float(v.real)) - real) + abs(F(float(v.imag)) - imag))
                 for v, (real, imag) in zip(approximate, exact, strict=True)]
    assert any(F(error) > 0 for error in bin_error)

    # A real stable section with a gain peak between the four DFT bins.
    reference = Biquad.from_coefficients([0.125, 0, 0, -1.25, 0.5])
    num = exact_dft4((*reference.b, 0))
    den = exact_dft4((*reference.a, 0))
    squares = [(nr*nr+ni*ni)/(dr*dr+di*di) for (nr, ni), (dr, di) in zip(num, den)]
    cap = F(33, 64)
    assert max(squares) < cap*cap
    exact_vertex_gain_squared = F(2, 7)
    verdict = check_biquad(reference, max_gain=float(cap))
    assert exact_vertex_gain_squared > cap*cap and verdict.math_status == 'gain_limit_not_met'
    print(json.dumps(dict(test='exact-dft', exact_bins=[[str(v) for v in row] for row in exact],
                          scipy_bin_l1_error=bin_error, exact_dft4_us=elapsed_us(lambda: exact_dft4(samples)),
                          scipy_fft4_us=elapsed_us(lambda: fft(values)),
                          exact_grid_peak_squared=str(max(squares)), whole_band_cap=str(cap), exact_vertex_gain_squared=str(exact_vertex_gain_squared))))


def compare_crouzeix():
    constant_upper = F(241421356237309505, 10**17)
    assert (constant_upper - 1) ** 2 >= 2
    # W(A) is a disk centered at r with radius t/2 for A = [[r,t],[0,r]].
    r, t = F(3, 4), F(3, 4)
    matrix = np.array([[float(r), float(t)], [0.0, float(r)]])
    results = []
    for k in (1, 4, 16, 32):
        a = r**k
        b = k * r**(k-1) * t
        direct = (math.sqrt(float(b*b + 4*a*a)) + float(b)) / 2
        numerical = float(np.linalg.norm(np.linalg.matrix_power(matrix, k), ord=2))
        assert math.isclose(direct, numerical, rel_tol=1e-12)
        upper = constant_upper * (r+t/2)**k
        results.append(dict(k=k, direct_norm=direct, numpy_norm=numerical,
                            established_upper=str(upper), bound_to_norm=float(upper)/direct))
    k = 32
    print(json.dumps(dict(test='crouzeix-palencia', results=results,
                          rational_disk_bound_us=elapsed_us(lambda: constant_upper * (r+t/2)**k),
                          numpy_direct_us=elapsed_us(lambda: np.linalg.norm(np.linalg.matrix_power(matrix, k), ord=2)))))


def compare_bibo():
    radius = F(63, 64)
    section = Biquad.from_coefficients([1, 0, 0, -2*radius, radius*radius])
    exact = 1 / (1 - radius)**4
    h = [math.comb(n+3, 3) * radius**n for n in range(64)]
    legacy = float(sum(h)) + (float(max(h[-32:])) * float(radius) / (1 - float(radius))) * 1.05
    result = bibo_l1_bound([section, section], max_samples=64)
    assert legacy < exact <= F(result.l1_upper)
    print(json.dumps(dict(test='repeated-poles', terms=64, legacy_upper=legacy, exact_l1=str(exact),
                          rigorous_lower=result.l1_lower, rigorous_upper=result.l1_upper)))


def compare_fraction_oracle():
    rng = random.Random(10301203)
    largest_width = 0.0
    for _ in range(48):
        cascade = []
        filter_input = [F(1)] + [F(0)] * 95
        for _ in range(rng.randint(1, 5)):
            taps = [F(rng.randint(-8, 8), 16) for _ in range(3)]
            a1, a2 = F(rng.randint(-8, 8), 16), F(rng.randint(-6, 6), 16)
            cascade.append(Biquad.from_coefficients([*taps, a1, a2]))
            x = [F(0), F(0), *filter_input]
            y = [F(0), F(0)]
            for i in range(2, len(x)):
                y.append(sum(taps[j]*x[i-j] for j in range(3)) - a1*y[-1] - a2*y[-2])
            filter_input = y[2:]
        result = bibo_l1_bound(cascade, max_samples=48)
        reference_prefix = sum(map(abs, filter_input[:result.samples_evaluated]))
        assert F(result.l1_lower) <= reference_prefix <= F(math.nextafter(result.l1_lower, math.inf))
        assert sum(map(abs, filter_input)) <= F(result.l1_upper)
        largest_width = max(largest_width, result.l1_upper - result.l1_lower)
    print(json.dumps(dict(test='fraction-direct-form-i', cases=48, reference_samples=96,
                          max_enclosure_width=largest_width)))


if __name__ == '__main__':
    compare_bibo()
    compare_crouzeix()
    compare_dft()
    compare_fraction_oracle()
