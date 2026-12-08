"""Independent serialized-proof verifier for `dexted-dsp/wcpg/v1` certificates.

Shares zero producer logic with `dexted_dsp.certification.wcpg`. Independently
executes explicit time-domain state-space difference equations for `df1`, `df2`,
and `df2t` over `Fraction`, verifies Schur pole-radius enclosures, bounds natural
state decay tails, and confirms strict register non-overflow inequalities.
"""
from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import re

from dexted_dsp.filters.model import Biquad, coerce_sos

_EXPECTED_SCHEMA = 'dexted-dsp/wcpg/v1'
_MAX_SECTIONS = 64
_RATIONAL_RE = re.compile(r'^-?[0-9]{1,160}/[1-9][0-9]{0,160}$')
_VERIFIER_WCPG_SHIFT = 112
_VERIFIER_WCPG_DEN = 1 << _VERIFIER_WCPG_SHIFT


def _parse_rational(token) -> Fraction | None:
    if type(token) is not str or not _RATIONAL_RE.fullmatch(token):
        return None
    num_s, den_s = token.split('/', 1)
    return Fraction(int(num_s), int(den_s))


def _ceil_dyadic_112(val: Fraction) -> Fraction:
    return Fraction(-(((-val.numerator) << _VERIFIER_WCPG_SHIFT) // val.denominator), _VERIFIER_WCPG_DEN)


def _modal_weights(a1: Fraction, a2: Fraction, radius: Fraction) -> tuple[Fraction, Fraction]:
    geom = Fraction(1, 1) / (1 - radius)
    div = geom * geom
    disc = abs(a1 * a1 - 4 * a2)
    if disc > 0:
        exp = (disc.numerator.bit_length() - disc.denominator.bit_length() - 1) // 2
        gap_lo = Fraction(2, 1) ** exp
        div = min(div, (2 * radius * geom) / gap_lo)
    return geom, div


def _homog_l1_tail(y0: Fraction, y1: Fraction, a1: Fraction, weights: tuple[Fraction, Fraction]) -> Fraction:
    if y0 == 0 and y1 == 0:
        return Fraction(0, 1)
    geom, div = weights
    return abs(y0) * geom + abs(y1 + (a1 * y0) / 2) * div


def _single_section_l1_independent(
    coeffs: tuple[Fraction, Fraction, Fraction, Fraction, Fraction],
    weights: tuple[Fraction, Fraction],
    samples: int,
) -> Fraction:
    b0, b1, b2, a1, a2 = coeffs
    x1 = Fraction(0, 1)
    x2 = Fraction(0, 1)
    y1 = Fraction(0, 1)
    y2 = Fraction(0, 1)
    acc = Fraction(0, 1)
    for n in range(samples):
        u = Fraction(1, 1) if n == 0 else Fraction(0, 1)
        y = b0 * u + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
        acc += abs(y)
        x2, x1 = x1, u
        y2, y1 = y1, y
        if x1 == 0 and x2 == 0 and y1 == 0 and y2 == 0:
            return acc
    # Zero-input next two outputs from DF1 registers (x1, x2, y1, y2)
    nat0 = b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
    nat1 = b2 * x1 - a1 * nat0 - a2 * y1
    return acc + _homog_l1_tail(nat0, nat1, a1, weights)


def _simulate_realization_impulse(
    ratios: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]],
    weights: list[tuple[Fraction, Fraction]],
    sec_l1: list[Fraction],
    rec_l1: list[Fraction],
    *,
    topology: str,
    post_shift: int,
    prefix_samples: int,
    source_kind: str,
    source_stage: int,
) -> dict[tuple[int, str], Fraction]:
    """Independently simulate one unit impulse (`u` or stage error `e`) via explicit difference equations."""
    m = len(ratios)
    ps_scale = Fraction(1, 1 << post_shift)

    if topology == 'df1':
        df1_st = [(Fraction(0), Fraction(0), Fraction(0), Fraction(0)) for _ in range(m)]
        prefixes: dict[tuple[int, str], Fraction] = {}
        for k in range(m):
            prefixes[(k, 'output')] = Fraction(0)
            prefixes[(k, 'accumulator')] = Fraction(0)

        for n in range(prefix_samples):
            x = Fraction(1) if (n == 0 and source_kind == 'u') else Fraction(0)
            for k, (b0, b1, b2, a1, a2) in enumerate(ratios):
                x1, x2, y1, y2 = df1_st[k]
                e_k = Fraction(1) if (n == 0 and source_kind == 'e' and source_stage == k) else Fraction(0)
                pre_y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
                y = pre_y + e_k
                prefixes[(k, 'output')] += abs(y)
                prefixes[(k, 'accumulator')] += abs(pre_y * ps_scale)
                df1_st[k] = (x, x1, y, y1)
                x = y

        # Compute zero-input natural output L1 bounds from stored DF1 states (x1, x2, y1, y2)
        local_nat_y: list[Fraction] = []
        for k, (_, b1, b2, a1, a2) in enumerate(ratios):
            x1, x2, y1, y2 = df1_st[k]
            nat0 = b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            nat1 = b2 * x1 - a1 * nat0 - a2 * y1
            local_nat_y.append(_homog_l1_tail(nat0, nat1, a1, weights[k]))

        totals: dict[tuple[int, str], Fraction] = {}
        for t in range(m):
            tail_y = Fraction(0)
            down = Fraction(1)
            for j in range(t, -1, -1):
                tail_y += local_nat_y[j] * down
                if j > 0:
                    down *= sec_l1[j]
            totals[(t, 'output')] = prefixes[(t, 'output')] + tail_y
            totals[(t, 'accumulator')] = prefixes[(t, 'accumulator')] + tail_y * ps_scale
        return totals

    if topology == 'df2':
        df2_st = [(Fraction(0), Fraction(0)) for _ in range(m)]
        prefixes = {}
        for k in range(m):
            prefixes[(k, 'state_w')] = Fraction(0)
            prefixes[(k, 'output')] = Fraction(0)

        for n in range(prefix_samples):
            x = Fraction(1) if (n == 0 and source_kind == 'u') else Fraction(0)
            for k, (b0, b1, b2, a1, a2) in enumerate(ratios):
                w1, w2 = df2_st[k]
                ew = Fraction(1) if (n == 0 and source_kind == 'ew' and source_stage == k) else Fraction(0)
                ey = Fraction(1) if (n == 0 and source_kind == 'ey' and source_stage == k) else Fraction(0)
                w = x - a1 * w1 - a2 * w2 + ew
                y = b0 * w + b1 * w1 + b2 * w2 + ey
                prefixes[(k, 'state_w')] += abs(w)
                prefixes[(k, 'output')] += abs(y)
                df2_st[k] = (w, w1)
                x = y

        local_nat_w: list[Fraction] = []
        local_nat_y: list[Fraction] = []
        for k, (b0, b1, b2, a1, a2) in enumerate(ratios):
            w1, w2 = df2_st[k]
            w_nat0 = -a1 * w1 - a2 * w2
            w_nat1 = -a1 * w_nat0 - a2 * w1
            local_nat_w.append(_homog_l1_tail(w_nat0, w_nat1, a1, weights[k]))
            y_nat0 = b0 * w_nat0 + b1 * w1 + b2 * w2
            y_nat1 = b0 * w_nat1 + b1 * w_nat0 + b2 * w1
            local_nat_y.append(_homog_l1_tail(y_nat0, y_nat1, a1, weights[k]))

        totals = {}
        for t in range(m):
            # Tail at output y_t
            tail_y = Fraction(0)
            down_y = Fraction(1)
            for j in range(t, -1, -1):
                tail_y += local_nat_y[j] * down_y
                if j > 0:
                    down_y *= sec_l1[j]
            totals[(t, 'output')] = prefixes[(t, 'output')] + tail_y

            # Tail at state w_t: stage t contributes local_nat_w[t]; upstream j < t traverses H_{j+1}..H_{t-1}*(1/A_t)
            tail_w = local_nat_w[t]
            if t > 0:
                down_w = rec_l1[t]
                for j in range(t - 1, -1, -1):
                    tail_w += local_nat_y[j] * down_w
                    if j > 0:
                        down_w *= sec_l1[j]
            totals[(t, 'state_w')] = prefixes[(t, 'state_w')] + tail_w
        return totals

    # df2t
    df2t_st = [(Fraction(0), Fraction(0)) for _ in range(m)]
    prefixes = {}
    for k in range(m):
        prefixes[(k, 'state_s1')] = Fraction(0)
        prefixes[(k, 'state_s2')] = Fraction(0)
        prefixes[(k, 'output')] = Fraction(0)

    # Note: s1[n], s2[n] at n=0 start at 0; updates produce s1[n+1], s2[n+1]
    for n in range(prefix_samples):
        x = Fraction(1) if (n == 0 and source_kind == 'u') else Fraction(0)
        for k, (b0, b1, b2, a1, a2) in enumerate(ratios):
            s1, s2 = df2t_st[k]
            ey = Fraction(1) if (n == 0 and source_kind == 'ey' and source_stage == k) else Fraction(0)
            e1 = Fraction(1) if (n == 0 and source_kind == 'e1' and source_stage == k) else Fraction(0)
            e2 = Fraction(1) if (n == 0 and source_kind == 'e2' and source_stage == k) else Fraction(0)
            y = b0 * x + s1 + ey
            prefixes[(k, 'state_s1')] += abs(s1)
            prefixes[(k, 'state_s2')] += abs(s2)
            prefixes[(k, 'output')] += abs(y)
            ns1 = b1 * x - a1 * y + s2 + e1
            ns2 = b2 * x - a2 * y + e2
            df2t_st[k] = (ns1, ns2)
            x = y

    local_nat_y = []
    local_nat_s1 = []
    local_nat_s2 = []
    u_to_s1_l1: list[Fraction] = []
    u_to_s2_l1: list[Fraction] = []
    sub_samples = min(prefix_samples, 512)
    for k, (b0, b1, b2, a1, a2) in enumerate(ratios):
        s1, s2 = df2t_st[k]
        # With x=0, e=0 for n >= K:
        # y[K] = s1, s1[K+1] = -a1*s1 + s2, s2[K+1] = -a2*s1
        # y[K+1] = s1[K+1] = -a1*s1 + s2, s2[K+2] = -a2*(-a1*s1 + s2)
        y0 = s1
        y1 = s2 - a1 * s1
        local_nat_y.append(_homog_l1_tail(y0, y1, a1, weights[k]))
        local_nat_s1.append(_homog_l1_tail(y0, y1, a1, weights[k]))
        s2_0 = s2
        s2_1 = -a2 * s1
        # Note s2[K] = s2, s2[K+1] = -a2*s1, s2[K+2] = -a2*(s2 - a1*s1) = -a1*(-a2*s1) - a2*s2!
        # Check: s2_2 + a1*s2_1 + a2*s2_0 = (-a2*s2 + a1*a2*s1) + a1*(-a2*s1) + a2*s2 = 0!
        local_nat_s2.append(_homog_l1_tail(s2_0, s2_1, a1, weights[k]))
        u_to_s1_l1.append(
            _single_section_l1_independent(
                (Fraction(0), b1 - b0 * a1, b2 - b0 * a2, a1, a2), weights[k], sub_samples
            )
        )
        u_to_s2_l1.append(
            _single_section_l1_independent(
                (Fraction(0), b2 - a2 * b0, b2 * a1 - a2 * b1, a1, a2), weights[k], sub_samples
            )
        )

    totals = {}
    for t in range(m):
        tail_y = Fraction(0)
        down_y = Fraction(1)
        for j in range(t, -1, -1):
            tail_y += local_nat_y[j] * down_y
            if j > 0:
                down_y *= sec_l1[j]
        totals[(t, 'output')] = prefixes[(t, 'output')] + tail_y

        tail_s1 = local_nat_s1[t]
        if t > 0:
            down_s1 = u_to_s1_l1[t]
            for j in range(t - 1, -1, -1):
                tail_s1 += local_nat_y[j] * down_s1
                if j > 0:
                    down_s1 *= sec_l1[j]
        totals[(t, 'state_s1')] = prefixes[(t, 'state_s1')] + tail_s1

        tail_s2 = local_nat_s2[t]
        if t > 0:
            down_s2 = u_to_s2_l1[t]
            for j in range(t - 1, -1, -1):
                tail_s2 += local_nat_y[j] * down_s2
                if j > 0:
                    down_s2 *= sec_l1[j]
        totals[(t, 'state_s2')] = prefixes[(t, 'state_s2')] + tail_s2

    return totals


def verify_wcpg_certificate(
    certificate: dict,
    sections,
    *,
    fmt: str = 'q31',
    topology: str = 'df1',
    quantization: str = 'round',
    post_shift: int | None = None,
    max_input: float = 1.0,
    accumulator_guard_bits: int | None = None,
    precision: str = 'float64',
) -> bool:
    """Independently verify a `dexted-dsp/wcpg/v1` PASS certificate."""
    try:
        if not isinstance(certificate, dict) or certificate.get('schema') != _EXPECTED_SCHEMA:
            return False
        if (
            certificate.get('status') != 'certified'
            or certificate.get('certified') is not True
            or certificate.get('strict') is not True
            or certificate.get('denominator_stable') is not True
        ):
            return False

        fmt_norm = fmt.lower()
        topo_norm = topology.lower()
        quant_norm = quantization.lower()
        if fmt_norm not in ('q15', 'q31') or certificate.get('format') != fmt_norm:
            return False
        frac_bits = 15 if fmt_norm == 'q15' else 31
        if certificate.get('fractional_bits') != frac_bits:
            return False
        if topo_norm not in ('df1', 'df2', 'df2t') or certificate.get('topology') != topo_norm:
            return False
        if quant_norm not in ('round', 'truncate') or certificate.get('quantization') != quant_norm:
            return False
        if precision not in ('float32', 'float64') or certificate.get('precision') != precision:
            return False

        if isinstance(max_input, bool) or not isinstance(max_input, (int, float)):
            return False
        u_bar_f = float(max_input)
        if not math.isfinite(u_bar_f) or not 0.0 < u_bar_f <= 1.0:
            return False
        if certificate.get('max_input_hex') != u_bar_f.hex():
            return False

        if accumulator_guard_bits is not None and (
            type(accumulator_guard_bits) is not int or not 0 <= accumulator_guard_bits <= 64
        ):
            return False
        if certificate.get('accumulator_guard_bits') != accumulator_guard_bits:
            return False

        rows = coerce_sos(sections, precision=precision)
        m = len(rows)
        if not 1 <= m <= _MAX_SECTIONS or certificate.get('section_count') != m:
            return False
        if precision == 'float32':
            for r in rows:
                if Biquad.from_coefficients(r.coefficients, precision='float32').hex_coefficients() != r.hex_coefficients():
                    return False
        expected_sections_hex = [r.hex_coefficients() for r in rows]
        if certificate.get('sections_hex') != expected_sections_hex:
            return False

        max_shift = 15 if frac_bits == 15 else 30
        if post_shift is None:
            cert_ps = certificate.get('post_shift')
            if type(cert_ps) is not int or not 0 <= cert_ps <= max_shift:
                return False
            # Verify automatic post_shift matches minimal feasible shift
            max_coeff = max(abs(Fraction(*c.as_integer_ratio())) for r in rows for c in r.coefficients)
            reg_limit = Fraction((1 << frac_bits) - 1, 1 << frac_bits)
            expected_ps = None
            for cand in range(max_shift + 1):
                if max_coeff <= reg_limit * (1 << cand):
                    expected_ps = cand
                    break
            if expected_ps is None or cert_ps != expected_ps:
                return False
            ps = cert_ps
        else:
            if type(post_shift) is not int or not 0 <= post_shift <= max_shift:
                return False
            if certificate.get('post_shift') != post_shift:
                return False
            ps = post_shift

        prefix_samples = certificate.get('prefix_samples')
        if type(prefix_samples) is not int or not 16 <= prefix_samples <= 4096:
            return False

        digest_payload = {
            'model': 'fixed-real-lti-sos-wcpg',
            'precision': precision,
            'format': fmt_norm,
            'topology': topo_norm,
            'quantization': quant_norm,
            'post_shift': ps,
            'max_input_hex': u_bar_f.hex(),
            'accumulator_guard_bits': accumulator_guard_bits,
            'sections_hex': expected_sections_hex,
        }
        expected_digest = hashlib.sha256(
            json.dumps(digest_payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
        ).hexdigest()
        if certificate.get('input_digest') != expected_digest:
            return False

        raw_radii = certificate.get('pole_radii_rational')
        if not isinstance(raw_radii, list) or len(raw_radii) != m:
            return False

        ratios: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]] = []
        weights: list[tuple[Fraction, Fraction]] = []
        sec_l1: list[Fraction] = []
        rec_l1: list[Fraction] = []
        sub_samples = min(prefix_samples, 512)

        for k, (row, r_tok) in enumerate(zip(rows, raw_radii)):
            b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
            if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
                return False
            rad = _parse_rational(r_tok)
            if rad is None or not (0 <= rad < 1):
                return False
            if a1 == 0 and a2 == 0:
                if rad < 0:
                    return False
            else:
                # Verify strict scaled Schur disk containment: rad^2 > |a2| and rad^2 + a2 > |a1| * rad
                if not (rad * rad > abs(a2) and rad * rad + a2 > abs(a1) * rad):
                    return False
            w_pair = _modal_weights(a1, a2, rad)
            ratios.append((b0, b1, b2, a1, a2))
            weights.append(w_pair)
            sec_l1.append(_single_section_l1_independent((b0, b1, b2, a1, a2), w_pair, sub_samples))
            rec_l1.append(_single_section_l1_independent((Fraction(1), Fraction(0), Fraction(0), a1, a2), w_pair, sub_samples))

        # Independently simulate u and all realization error impulses
        sig_bounds = _simulate_realization_impulse(
            ratios,
            weights,
            sec_l1,
            rec_l1,
            topology=topo_norm,
            post_shift=ps,
            prefix_samples=prefix_samples,
            source_kind='u',
            source_stage=-1,
        )
        err_bounds: dict[tuple[int, str], Fraction] = {key: Fraction(0) for key in sig_bounds}
        err_kinds = (
            ('e',) if topo_norm == 'df1' else (('ew', 'ey') if topo_norm == 'df2' else ('ey', 'e1', 'e2'))
        )
        for s_idx in range(m):
            for ek in err_kinds:
                e_res = _simulate_realization_impulse(
                    ratios,
                    weights,
                    sec_l1,
                    rec_l1,
                    topology=topo_norm,
                    post_shift=ps,
                    prefix_samples=prefix_samples,
                    source_kind=ek,
                    source_stage=s_idx,
                )
                for key, val in e_res.items():
                    err_bounds[key] += val

        expected_order: list[tuple[int, str, bool]] = []
        for k in range(m):
            if topo_norm == 'df1':
                expected_order.append((k, 'output', True))
                expected_order.append((k, 'accumulator', False))
            elif topo_norm == 'df2':
                expected_order.append((k, 'state_w', True))
                expected_order.append((k, 'output', True))
            else:
                expected_order.append((k, 'state_s1', True))
                expected_order.append((k, 'state_s2', True))
                expected_order.append((k, 'output', True))

        cert_nodes = certificate.get('nodes')
        if not isinstance(cert_nodes, list) or len(cert_nodes) != len(expected_order):
            return False

        u_bar = Fraction(*u_bar_f.as_integer_ratio())
        eps = Fraction(1, 1 << (frac_bits + 1)) if quant_norm == 'round' else Fraction(1, 1 << frac_bits)
        reg_limit = Fraction((1 << frac_bits) - 1, 1 << frac_bits)
        acc_limit = None if accumulator_guard_bits is None else reg_limit * (1 << accumulator_guard_bits)

        for (k, node_name, is_reg), c_node in zip(expected_order, cert_nodes):
            if not isinstance(c_node, dict):
                return False
            if (
                c_node.get('stage') != k + 1
                or c_node.get('node') != node_name
                or c_node.get('is_register') is not is_reg
                or c_node.get('overflow_free') is not True
            ):
                return False

            claim_sig = _parse_rational(c_node.get('signal_wcpg_rational'))
            claim_err = _parse_rational(c_node.get('error_wcpg_sum_rational'))
            claim_tot = _parse_rational(c_node.get('total_peak_rational'))
            if claim_sig is None or claim_err is None or claim_tot is None:
                return False

            recomp_sig = _ceil_dyadic_112(sig_bounds[(k, node_name)])
            recomp_err = _ceil_dyadic_112(err_bounds[(k, node_name)])
            recomp_tot = _ceil_dyadic_112(recomp_sig * u_bar + recomp_err * eps)

            # Producer claims (rounded outward at 2^-80) must majorize consumer's 2^-112 bounds
            # AND also satisfy claim_tot >= claim_sig * u_bar + claim_err * eps!
            if claim_sig < recomp_sig or claim_err < recomp_err or claim_tot < recomp_tot:
                return False
            if claim_tot < claim_sig * u_bar + claim_err * eps:
                return False

            if is_reg:
                if claim_tot >= reg_limit:
                    return False
            elif acc_limit is not None:
                if claim_tot >= acc_limit:
                    return False

        return True
    except (TypeError, ValueError, KeyError, ArithmeticError, OverflowError):
        return False
