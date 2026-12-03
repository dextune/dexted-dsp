"""Compare an exact numerical-range enclosure with a direct norm for public SOS."""
import argparse
from fractions import Fraction
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from dexted_dsp import parse_autoeq_txt
from deployment_replacement import AUTOEQ_REV, preset_bytes, sha256

CONSTANT_UPPER = Fraction(241421356237309505, 10**17)


def zero_input_matrix(sections):
    """Build the transposed direct-form II cascade matrix one state column at a time."""
    coefficients = [tuple(map(Fraction, row.coefficients)) for row in sections]
    dimension = 2 * len(coefficients)
    columns = []
    for column in range(dimension):
        signal = Fraction(0)
        state = [Fraction(int(i == column)) for i in range(dimension)]
        next_state = []
        for i, (b0, b1, b2, a1, a2) in enumerate(coefficients):
            u, v = state[2*i:2*i + 2]
            output = b0 * signal + u
            next_state.extend((b1 * signal - a1 * output + v, b2 * signal - a2 * output))
            signal = output
        columns.append(next_state)
    return tuple(zip(*columns, strict=True))


def radius_squared(matrix):
    # Gershgorin radii about zero for the Hermitian and skew-Hermitian parts.
    symmetric = max(sum(abs(x + y) for x, y in zip(row, col)) for row, col in zip(matrix, zip(*matrix)))
    skew = max(sum(abs(x - y) for x, y in zip(row, col)) for row, col in zip(matrix, zip(*matrix)))
    return (symmetric**2 + skew**2) / 4


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--autoeq', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    assert (CONSTANT_UPPER - 1)**2 >= 2
    measurements = []
    for name in ('Sennheiser HD 560S', 'Sennheiser HD 599', 'Audio-Technica ATH-M50x'):
        path, data = preset_bytes(args.autoeq, 'over-ear', name)
        sections = parse_autoeq_txt(data.decode(), sample_rate_hz=48000).sections
        exact = zero_input_matrix(sections)
        binary64 = np.array(exact, dtype=float)
        for exponent in (1, 8, 32):
            # Squared inequality avoids any rounding in the Crouzeix upper value.
            started = perf_counter_ns()
            upper_square = CONSTANT_UPPER**2 * radius_squared(exact)**exponent
            bound_ns = perf_counter_ns() - started
            started = perf_counter_ns()
            reference = float(np.linalg.norm(np.linalg.matrix_power(binary64, exponent), ord=2))
            direct_ns = perf_counter_ns() - started
            upper_approx = float(upper_square)**0.5
            assert reference <= upper_approx
            measurements.append({'preset': path, 'preset_sha256': sha256(data).hexdigest(),
                                 'sections': len(sections), 'exponent': exponent, 'enclosure_squared_hex': [hex(upper_square.numerator), hex(upper_square.denominator)],
                                 'bound_approx': upper_approx, 'direct_binary64_norm': reference,
                                 'bound_to_estimate': upper_approx/reference, 'bound_proves_contraction': upper_square < 1,
                                 'bound_ns': bound_ns, 'direct_ns': direct_ns})
    with args.output.open('x') as stream:
        json.dump({'autoeq_revision': AUTOEQ_REV, 'measurements': measurements}, stream, indent=2)
        stream.write('\n')
    print(f'{len(measurements)} numerical-range bounds compared with direct binary64 norms')


if __name__ == '__main__':
    main()
