"""Certified small-matrix example; not a general DSP/runtime safety certificate."""
import json

from dexted_dsp.experimental.matrix import bound_matrix_polynomial, bound_transient
from dexted_dsp.experimental.matrix_verify import verify_matrix_certificate, verify_transient


def main():
    matrix = [[.5, .9], [0., .5]]
    coefficients = [[[0.]], [[1.]]]
    proof = bound_matrix_polynomial(matrix, coefficients)
    transient = bound_transient(matrix, 64)
    if not verify_matrix_certificate(proof, matrix, coefficients):
        raise RuntimeError('matrix-polynomial proof did not verify')
    if not verify_transient(transient, matrix, 64):
        raise RuntimeError('transient proof did not verify')
    print(json.dumps({'matrix_polynomial': proof, 'transient': transient}, indent=2))


if __name__ == '__main__':
    main()
