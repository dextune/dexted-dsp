"""Experimental mathematical engines; not part of the stable DSP API."""

from .matrix import certify_numerical_range, bound_matrix_polynomial, bound_transient
from .matrix_verify import (verify_numerical_range, verify_matrix_certificate,
                            verify_transient)

from .matrix_tail import certify_decay_tail
from .matrix_tail_verify import verify_decay_tail

__all__ = ['certify_numerical_range', 'bound_matrix_polynomial', 'bound_transient',
           'verify_numerical_range', 'verify_matrix_certificate', 'verify_transient',
           'certify_decay_tail', 'verify_decay_tail']
