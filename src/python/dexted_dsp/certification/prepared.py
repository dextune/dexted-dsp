"""Immutable, exact SOS products for threshold reuse and section updates.

Only a common positive content is removed from each numerator/denominator
pair. Independent primitive normalizations would change the transfer gain.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction as F
from hashlib import sha256
import json

from dexted_dsp.filters.biquad import integer_coefficients
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, positive_gamma
from dexted_dsp.certification._exact_poly import (MAX_INTEGER_BITS, WorkBudget, joint_primitive,
                          multiply, primitive, bit_limit)


@dataclass(frozen=True, slots=True)
class PreparationStats:
    nodes_built: int
    coefficient_products: int
    peak_integer_bits: int
    content_reductions: int


@dataclass(frozen=True, slots=True)
class _ProductNode:
    start: int
    stop: int
    numerator: tuple[int, ...]
    denominator: tuple[int, ...]
    squared_gain_upper: F | None
    left: _ProductNode | None = None
    right: _ProductNode | None = None


def _square(x, y, z, budget):
    delta = budget.add(x, -z)
    return (budget.add(budget.product(delta, delta), budget.product(y, y)),
            budget.product(2, budget.product(y, budget.add(x, z))),
            budget.product(4, budget.product(x, z)))


def _quadratic_range(p, budget):
    c, b, a = tuple(p)+(0,)*(3-len(p))
    values = [F(budget.add(budget.add(a, -b), c)),
              F(budget.add(budget.add(a, b), c))]
    twice_a = budget.product(2, a)
    if a and abs(b) < abs(twice_a):
        numerator = budget.add(budget.product(4, budget.product(a, c)), -budget.product(b, b))
        values.append(F(numerator, budget.product(4, a)))
    return min(values), max(values)


def _fraction_product(a, b, budget):
    result = F(budget.product(a.numerator, b.numerator),
               budget.product(a.denominator, b.denominator))
    budget.check(result.numerator)
    budget.check(result.denominator)
    return result


def _factor_upper(numerator, denominator, budget):
    _, high = _quadratic_range(numerator, budget)
    low, _ = _quadratic_range(denominator, budget)
    if low <= 0:
        return None
    return _fraction_product(high, F(low.denominator, low.numerator), budget)


def _leaf(section, index, budget):
    (b0, b1, b2, a1, a2), scale = integer_coefficients(section.coefficients)
    for value in (b0, b1, b2, a1, a2, scale):
        budget.check(value)
    n, d, reduced = joint_primitive(_square(b0, b1, b2, budget),
                                   _square(scale, a1, a2, budget), budget)
    upper = _factor_upper(n, d, budget)
    return _ProductNode(index, index+1, n, d, upper), int(reduced)


def _join(left, right, budget):
    n, d, reduced = joint_primitive(
        multiply(left.numerator, right.numerator, budget),
        multiply(left.denominator, right.denominator, budget), budget)
    upper = (_fraction_product(left.squared_gain_upper, right.squared_gain_upper, budget)
             if left.squared_gain_upper is not None and right.squared_gain_upper is not None else None)
    return _ProductNode(left.start, right.stop, n, d, upper, left, right), int(reduced)


def factorized_upper(rows, *, max_integer_bits=MAX_INTEGER_BITS):
    """Whole-interval product bound, without expanding the cascade polynomial."""
    budget = WorkBudget(max_integer_bits)
    upper = F(1)
    for index, section in enumerate(rows):
        node, _ = _leaf(section, index, budget)
        if node.squared_gain_upper is None:
            return None, budget
        upper = _fraction_product(upper, node.squared_gain_upper, budget)
    return upper, budget


def _factorized_upper_with_leaves(rows, *, max_integer_bits=MAX_INTEGER_BITS):
    """Retain call-local leaves for the hybrid path's possible fallback.

    The sequential bound and its budget are the same as ``factorized_upper``.
    Each receipt records only the leaf work, excluding the sequential bound
    products. These charges are replayed into the fallback's fresh budget.
    This is internal state, never an input supplied by a certificate caller.
    """
    # Public validation accepts Biquad subclasses. They may override accessors
    # with caller-controlled state; retain the original evaluation sequence.
    if any(type(section) is not Biquad for section in rows):
        upper, budget = factorized_upper(rows, max_integer_bits=max_integer_bits)
        return upper, budget, None
    budget = WorkBudget(max_integer_bits)
    upper, leaves, seen = F(1), [], {}
    for index, section in enumerate(rows):
        # Exact wire identity keeps signed zeros distinct. This bounded,
        # call-local cache contains only leaves checked under this bit cap.
        key = tuple(section.hex_coefficients())
        receipt = seen.get(key)
        if receipt is None:
            steps, products, peak = budget.steps, budget.products, budget.peak_bits
            budget.peak_bits = 0
            try:
                node, reductions = _leaf(section, index, budget)
                leaf_peak = budget.peak_bits
            finally:
                budget.peak_bits = max(peak, budget.peak_bits)
            receipt = (node, reductions, budget.steps-steps,
                       budget.products-products, leaf_peak)
            seen[key] = receipt
        else:
            previous, reductions, steps, products, peak = receipt
            # Replay arithmetic work before using the value; duplicates must
            # not bypass the original total-work refusal boundary.
            budget.charge(steps)
            budget.products += products
            budget.peak_bits = max(budget.peak_bits, peak)
            node = _ProductNode(index, index+1, previous.numerator,
                                previous.denominator, previous.squared_gain_upper)
            receipt = (node, reductions, steps, products, peak)
        leaves.append(receipt)
        if node.squared_gain_upper is None:
            return None, budget, tuple(leaves)
        upper = _fraction_product(upper, node.squared_gain_upper, budget)
    return upper, budget, tuple(leaves)


def _build(rows, start, stop, budget, leaves=()):
    if stop-start == 1:
        if start < len(leaves):
            node, reductions, steps, products, peak = leaves[start]
            # The leaf was evaluated under the same bit cap in this call.
            # Replay its exact work so caching cannot bypass the build cap.
            budget.charge(steps)
            budget.products += products
            budget.peak_bits = max(budget.peak_bits, peak)
            return node, 1, reductions
        node, reductions = _leaf(rows[start], start, budget)
        return node, 1, reductions
    middle = (start+stop)//2
    left, ln, lr = _build(rows, start, middle, budget, leaves)
    right, rn, rr = _build(rows, middle, stop, budget, leaves)
    node, reduced = _join(left, right, budget)
    return node, 1+ln+rn, lr+rr+reduced


def _gap_from_leaves(rows, gamma, leaves, *, max_integer_bits=MAX_INTEGER_BITS):
    """Build the usual balanced product from trusted leaves, then its gap.

    The two budgets reproduce ``prepare_cascade(...).gap_polynomial(...)``.
    Rows and precision have already been validated by the hybrid entry point;
    no new unchecked public prepared-object constructor is introduced.
    """
    root, _, _ = _build(rows, 0, len(rows), WorkBudget(max_integer_bits), leaves)
    return _gap(root.numerator, root.denominator, gamma, WorkBudget(max_integer_bits))


def _replace(node, index, section, budget):
    if node.stop-node.start == 1:
        replacement, reductions = _leaf(section, index, budget)
        return replacement, 1, reductions
    left, right = node.left, node.right
    if index < left.stop:
        left, count, reductions = _replace(left, index, section, budget)
    else:
        right, count, reductions = _replace(right, index, section, budget)
    replacement, reduced = _join(left, right, budget)
    return replacement, count+1, reductions+reduced


def _jury(section):
    (_, _, _, a1, a2), scale = integer_coefficients(section.coefficients)
    return (scale-abs(a2), scale+a1+a2, scale-a1+a2)


def _validate_precision(rows, precision):
    if precision not in ('float32', 'float64'):
        raise ValueError('precision must be float32 or float64')
    if precision == 'float32':
        for section in rows:
            rounded = Biquad.from_coefficients(section.coefficients, precision='float32')
            if rounded.hex_coefficients() != section.hex_coefficients():
                raise ValueError('prepare_cascade requires already deployed float32 values')


def input_digest(rows, precision):
    content = {'precision': precision,
               'sections_hex': [row.hex_coefficients() for row in rows],
               'model': 'fixed-real-lti-sos'}
    return sha256(json.dumps(content, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _gap(numerator, denominator, gamma, budget):
    """Preserve the pair's relative scale and return a positive primitive gap."""
    gn, gd = gamma.as_integer_ratio()
    gn, gd = budget.product(gn, gn), budget.product(gd, gd)
    size = max(len(numerator), len(denominator))
    p = [budget.add(budget.product(gn, denominator[i] if i < len(denominator) else 0),
                    -budget.product(gd, numerator[i] if i < len(numerator) else 0))
         for i in range(size)]
    return primitive(p, budget)


@dataclass(frozen=True, slots=True, init=False)
class PreparedCascade:
    """Owning immutable values; no process-global or implicit mutable cache.

    The tree is balanced by section count. A one-section change rebuilds
    O(log m) nodes, not O(log m) arithmetic operations. Products at those
    nodes still have degree and coefficient-dependent cost.
    """
    sections: tuple[Biquad, ...]
    precision: str
    input_digest: str
    jury: tuple[tuple[int, int, int], ...]
    stats: PreparationStats
    max_integer_bits: int
    _tree: _ProductNode

    def __init__(self, sections, *, precision='float64', max_integer_bits=MAX_INTEGER_BITS):
        rows = validate_sections(sections)
        _validate_precision(rows, precision)
        budget = WorkBudget(max_integer_bits)
        root, count, reductions = _build(rows, 0, len(rows), budget)
        self._set(rows, precision, root, budget, count, reductions)

    def _set(self, rows, precision, root, budget, count, reductions):
        values = {'sections': rows, 'precision': precision,
                  'input_digest': input_digest(rows, precision),
                  'jury': tuple(_jury(section) for section in rows),
                  'stats': PreparationStats(count, budget.products, budget.peak_bits, reductions),
                  'max_integer_bits': budget.max_bits, '_tree': root}
        for key, value in values.items():
            object.__setattr__(self, key, value)

    @property
    def numerator(self):
        return self._tree.numerator

    @property
    def denominator(self):
        return self._tree.denominator

    @property
    def denominator_stable(self):
        return all(value > 0 for row in self.jury for value in row)

    @property
    def squared_gain_upper(self):
        """A sufficient whole-interval factor bound; None if not available."""
        return self._tree.squared_gain_upper

    def gap_polynomial(self, max_gain=1.0, *, max_integer_bits=None):
        """A primitive integer positive multiple of gamma^2 D - N."""
        gamma = positive_gamma(max_gain)
        bits = self.max_integer_bits if max_integer_bits is None else bit_limit(max_integer_bits)
        budget = WorkBudget(bits)
        return _gap(self.numerator, self.denominator, gamma, budget)

    def with_section(self, index, section):
        """Return a new prepared value, sharing only unchanged product nodes."""
        if type(index) is not int or not 0 <= index < len(self.sections):
            raise ValueError('section index out of range')
        if not isinstance(section, Biquad):
            raise TypeError('replacement must be a Biquad')
        _validate_precision((section,), self.precision)
        if section.hex_coefficients() == self.sections[index].hex_coefficients():
            return self
        budget = WorkBudget(self.max_integer_bits)
        root, count, reductions = _replace(self._tree, index, section, budget)
        rows = self.sections[:index]+(section,)+self.sections[index+1:]
        result = object.__new__(type(self))
        result._set(rows, self.precision, root, budget, count, reductions)
        return result


def prepare_cascade(sections, *, precision='float64', max_integer_bits=MAX_INTEGER_BITS):
    return PreparedCascade(sections, precision=precision, max_integer_bits=max_integer_bits)
