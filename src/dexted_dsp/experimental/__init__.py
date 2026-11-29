"""Experimental mathematical engines; not part of the stable DSP API."""

from .matrix import certify_numerical_range, bound_matrix_polynomial, bound_transient
from .matrix_verify import (verify_numerical_range, verify_matrix_certificate,
                            verify_transient)

from .matrix_tail import certify_decay_tail
from .matrix_tail_verify import verify_decay_tail
from .matrix_centered import bound_centered_matrix_polynomial
from .matrix_centered_verify import verify_centered_matrix_certificate
from .matrix_disk import bound_disk_matrix_polynomial
from .matrix_disk_verify import verify_disk_matrix_certificate
from .matrix_quotient import bound_quotient_matrix_polynomial, prepare_quotient_matrix
from .matrix_quotient_verify import verify_quotient_matrix_certificate, prepare_quotient_verifier

__all__ = ['certify_numerical_range', 'bound_matrix_polynomial', 'bound_transient',
           'verify_numerical_range', 'verify_matrix_certificate', 'verify_transient',
           'certify_decay_tail', 'verify_decay_tail',
           'bound_centered_matrix_polynomial', 'verify_centered_matrix_certificate',
           'bound_disk_matrix_polynomial', 'verify_disk_matrix_certificate',
           'bound_quotient_matrix_polynomial', 'verify_quotient_matrix_certificate',
           'prepare_quotient_matrix', 'prepare_quotient_verifier']
