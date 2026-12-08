"""State-Space Worst-Case Peak Gain (WCPG) fixed-point certification and bit-true overflow/limit-cycle witnesses.

Implements exact rational WCPG bounds (`dexted-dsp/wcpg/v1`) across `df1`, `df2`, and `df2t`
biquad cascade realizations for `q15` and `q31` targets under `round` or `truncate` quantization,
proving inductive register non-overflow and worst-case feedback roundoff error bounds, plus
synthesizing concrete bit-true integer overflow and deadband limit-cycle witnesses on failure.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
from typing import Sequence

from dexted_dsp.certification.gate import CheckResult
from dexted_dsp.certification.headroom import (
    _natural_response_weights,
    _outward_float,
    _pole_radius_upper,
)
from dexted_dsp.certification.partitioned import MAX_PARTITIONED_SECTIONS, _validate_precision
from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, coerce_sos, finite_float
from dexted_dsp.io._wire import canonical_json_bytes
from dexted_dsp.io.envelope import parse_certificate_json

SCHEMA = 'dexted-dsp/wcpg/v1'
METHOD = 'state-space-superposition-wcpg'
SCOPE = (
    'fixed real LTI SOS realization (df1/df2/df2t); exact represented coefficients; '
    'inductive register non-overflow and worst-case linear quantizer-error bound from zero state'
)
_SUPPORTED_FORMATS = ('q15', 'q31')
_SUPPORTED_TOPOLOGIES = ('df1', 'df2', 'df2t')
_SUPPORTED_QUANT = ('round', 'truncate')
_WCPG_DYADIC_SHIFT = 80
_WCPG_DYADIC_DEN = 1 << _WCPG_DYADIC_SHIFT


@dataclass(frozen=True, slots=True)
class WcpgNodeBound:
    """Certified WCPG signal, roundoff-error, and total peak enclosure for one realization node."""
    stage: int
    node: str
    is_register: bool
    signal_wcpg_upper: float
    error_peak_upper: float
    error_peak_lsb: float
    total_peak_upper: float
    total_peak_db: float | None
    limit_linear: float | None
    overflow_free: bool
    required_guard_bits: int
    signal_wcpg_rational: str
    error_wcpg_sum_rational: str
    total_peak_rational: str

    def as_dict(self) -> dict:
        return {
            'stage': self.stage,
            'node': self.node,
            'is_register': self.is_register,
            'signal_wcpg_upper': self.signal_wcpg_upper,
            'error_peak_upper': self.error_peak_upper,
            'error_peak_lsb': self.error_peak_lsb,
            'total_peak_upper': self.total_peak_upper,
            'total_peak_db': self.total_peak_db,
            'limit_linear': self.limit_linear,
            'overflow_free': self.overflow_free,
            'required_guard_bits': self.required_guard_bits,
            'signal_wcpg_rational': self.signal_wcpg_rational,
            'error_wcpg_sum_rational': self.error_wcpg_sum_rational,
            'total_peak_rational': self.total_peak_rational,
        }


@dataclass(frozen=True, slots=True)
class FixedPointOverflowWitness:
    """Bit-true fixed-point input sequence triggering an actual hardware register overflow."""
    stage: int
    node: str
    sample_index: int
    raw_integer_value: int
    min_register_int: int
    max_register_int: int
    linear_value: float
    input_samples_int: tuple[int, ...]
    overflow_mode: str

    def as_dict(self) -> dict:
        return {
            'stage': self.stage,
            'node': self.node,
            'sample_index': self.sample_index,
            'raw_integer_value': self.raw_integer_value,
            'min_register_int': self.min_register_int,
            'max_register_int': self.max_register_int,
            'linear_value': self.linear_value,
            'input_samples_int': list(self.input_samples_int),
            'overflow_mode': self.overflow_mode,
        }


@dataclass(frozen=True, slots=True)
class LimitCycleWitness:
    """Bit-true zero-input granular deadband limit-cycle trajectory."""
    stage: int
    period: int
    peak_lsb: int
    peak_dbfs: float
    initial_state_int: tuple[int, int]
    cycle_outputs_int: tuple[int, ...]

    def as_dict(self) -> dict:
        return {
            'stage': self.stage,
            'period': self.period,
            'peak_lsb': self.peak_lsb,
            'peak_dbfs': self.peak_dbfs,
            'initial_state_int': list(self.initial_state_int),
            'cycle_outputs_int': list(self.cycle_outputs_int),
        }


@dataclass(frozen=True, slots=True)
class FixedPointWitnessReport:
    """Combined bit-true overflow and zero-input limit-cycle counterexample report."""
    format: str
    topology: str
    quantization: str
    overflow_mode: str
    post_shift: int
    overflow_witness: FixedPointOverflowWitness | None
    limit_cycle_witness: LimitCycleWitness | None

    def as_dict(self) -> dict:
        return {
            'format': self.format,
            'topology': self.topology,
            'quantization': self.quantization,
            'overflow_mode': self.overflow_mode,
            'post_shift': self.post_shift,
            'overflow_witness': None if self.overflow_witness is None else self.overflow_witness.as_dict(),
            'limit_cycle_witness': None if self.limit_cycle_witness is None else self.limit_cycle_witness.as_dict(),
        }


def _ceil_dyadic(value: Fraction, shift: int = _WCPG_DYADIC_SHIFT) -> Fraction:
    den = 1 << shift
    num = -(((-value.numerator) << shift) // value.denominator)
    return Fraction(num, den)


def _rational_str(q: Fraction) -> str:
    return f'{q.numerator}/{q.denominator}'


def _auto_post_shift(rows: tuple[Biquad, ...], frac_bits: int, post_shift: int | None) -> int:
    max_shift = 15 if frac_bits == 15 else 30
    if post_shift is not None:
        if type(post_shift) is not int or not 0 <= post_shift <= max_shift:
            raise ValueError(f'post_shift must be an integer in [0, {max_shift}]')
        return post_shift
    coefficients = tuple(Fraction(c) for row in rows for c in _cmsis_taps(row))
    lower = min(coefficients)
    upper = max(coefficients)
    for ps in range(max_shift + 1):
        ulp = Fraction(1 << ps, 1 << frac_bits)
        if -(1 << frac_bits) * ulp <= lower and upper <= ((1 << frac_bits) - 1) * ulp:
            return ps
    raise ValueError('coefficients exceed representable fixed-point post_shift range')


def _cmsis_taps(row: Biquad) -> tuple[float, float, float, float, float]:
    return (*row.b, -row.a[1], -row.a[2])


def _is_grid_aligned(rows: tuple[Biquad, ...], frac_bits: int, post_shift: int) -> bool:
    scale = Fraction(1 << frac_bits, 1 << post_shift)
    limit = 1 << frac_bits
    for r in rows:
        for c in _cmsis_taps(r):
            scaled = Fraction(*c.as_integer_ratio()) * scale
            if scaled.denominator != 1 or not (-limit <= scaled.numerator < limit):
                return False
    return True


def _homogeneous_tail_bound(u0: Fraction, u1: Fraction, a1: Fraction, weights: tuple[Fraction, Fraction]) -> Fraction:
    """Exact L1 upper bound on `sum_{m=0}^inf |u_m|` for `u_m + a1*u_{m-1} + a2*u_{m-2} = 0`."""
    if u0 == 0 and u1 == 0:
        return Fraction(0, 1)
    geom, div = weights
    return abs(u0) * geom + abs(u1 + (a1 * u0) / 2) * div


def _cascade_l1_upper_rational(
    section_tuples: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]],
    section_weights: list[tuple[Fraction, Fraction]],
    single_l1_cache: dict[tuple[Fraction, Fraction, Fraction, Fraction, Fraction], Fraction],
    prefix_samples: int,
) -> Fraction:
    """Compute exact rational upper bound on `||h||_1` of a rational SOS cascade."""
    if not section_tuples:
        return Fraction(1, 1)

    m = len(section_tuples)
    states = [(Fraction(0, 1), Fraction(0, 1)) for _ in range(m)]
    prefix = Fraction(0, 1)

    for n in range(prefix_samples):
        x = Fraction(1, 1) if n == 0 else Fraction(0, 1)
        for idx, (b0, b1, b2, a1, a2) in enumerate(section_tuples):
            s1, s2 = states[idx]
            y = b0 * x + s1
            states[idx] = (b1 * x - a1 * y + s2, b2 * x - a2 * y)
            x = y
        prefix += abs(x)
        if all(s1 == 0 and s2 == 0 for s1, s2 in states):
            return prefix

    tail = Fraction(0, 1)
    downstream = Fraction(1, 1)
    for idx in range(m - 1, -1, -1):
        b0, b1, b2, a1, a2 = section_tuples[idx]
        s1, s2 = states[idx]
        # Zero-input outputs of transposed stage idx at m=0 and m=1 are u0=s1, u1=s2 - a1*s1
        local_nat = _homogeneous_tail_bound(s1, s2 - a1 * s1, a1, section_weights[idx])
        tail += local_nat * downstream
        if idx > 0:
            sec_key = section_tuples[idx]
            sec_l1 = single_l1_cache.get(sec_key)
            if sec_l1 is None:
                sec_l1 = _cascade_l1_upper_rational([sec_key], [section_weights[idx]], {}, min(prefix_samples, 512))
                single_l1_cache[sec_key] = sec_l1
            downstream *= sec_l1

    return prefix + tail


def _wcpg_digest(
    rows: tuple[Biquad, ...],
    *,
    fmt: str,
    topology: str,
    quantization: str,
    post_shift: int,
    max_input: float,
    accumulator_guard_bits: int | None,
    precision: str,
) -> str:
    payload = {
        'model': 'fixed-real-lti-sos-wcpg',
        'precision': precision,
        'format': fmt,
        'topology': topology,
        'quantization': quantization,
        'post_shift': post_shift,
        'max_input_hex': max_input.hex(),
        'accumulator_guard_bits': accumulator_guard_bits,
        'sections_hex': [r.hex_coefficients() for r in rows],
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def certify_wcpg(
    sections,
    *,
    fmt: str = 'q31',
    topology: str = 'df1',
    quantization: str = 'round',
    post_shift: int | None = None,
    max_input: float = 1.0,
    accumulator_guard_bits: int | None = None,
    precision: str = 'float64',
    prefix_samples: int = 256,
) -> dict:
    """Produce a `dexted-dsp/wcpg/v1` fixed-point non-overflow and error-bound certificate."""
    fmt_norm = fmt.lower()
    topo_norm = topology.lower()
    quant_norm = quantization.lower()
    if fmt_norm not in _SUPPORTED_FORMATS:
        raise ValueError("fmt must be 'q15' or 'q31'")
    if topo_norm not in _SUPPORTED_TOPOLOGIES:
        raise ValueError("topology must be 'df1', 'df2', or 'df2t'")
    if quant_norm not in _SUPPORTED_QUANT:
        raise ValueError("quantization must be 'round' or 'truncate'")
    if type(prefix_samples) is not int or not 16 <= prefix_samples <= 4096:
        raise ValueError('prefix_samples must be an integer in [16, 4096]')
    u_bar_f = finite_float(max_input)
    if not 0.0 < u_bar_f <= 1.0:
        raise ValueError('max_input must lie in (0.0, 1.0]')
    if accumulator_guard_bits is not None and (
        type(accumulator_guard_bits) is not int or not 0 <= accumulator_guard_bits <= 64
    ):
        raise ValueError('accumulator_guard_bits must be an integer in [0, 64] or None')

    rows = validate_sections(sections)
    if len(rows) > MAX_PARTITIONED_SECTIONS:
        raise ValueError(f'at most {MAX_PARTITIONED_SECTIONS} sections are supported')
    _validate_precision(rows, precision)

    frac_bits = 15 if fmt_norm == 'q15' else 31
    ps = _auto_post_shift(rows, frac_bits, post_shift)
    sections_hex = [r.hex_coefficients() for r in rows]
    digest = _wcpg_digest(
        rows,
        fmt=fmt_norm,
        topology=topo_norm,
        quantization=quant_norm,
        post_shift=ps,
        max_input=u_bar_f,
        accumulator_guard_bits=accumulator_guard_bits,
        precision=precision,
    )

    ratios: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]] = []
    radii: list[Fraction] = []
    weights: list[tuple[Fraction, Fraction]] = []

    for idx, row in enumerate(rows):
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
        if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
            return {
                'schema': SCHEMA,
                'method': METHOD,
                'status': 'denominator_not_schur',
                'certified': False,
                'strict': True,
                'denominator_stable': False,
                'precision': precision,
                'format': fmt_norm,
                'fractional_bits': frac_bits,
                'topology': topo_norm,
                'quantization': quant_norm,
                'post_shift': ps,
                'max_input_hex': u_bar_f.hex(),
                'accumulator_guard_bits': accumulator_guard_bits,
                'section_count': len(rows),
                'failed_section': idx,
                'sections_hex': sections_hex,
                'input_digest': digest,
                'scope': SCOPE,
                'reason': f'section {idx} denominator fails strict Jury stability',
            }
        ratios.append((b0, b1, b2, a1, a2))
        r_up = _pole_radius_upper(a1, a2)
        radii.append(r_up)
        weights.append(_natural_response_weights(a1, a2, r_up))

    u_bar = Fraction(*u_bar_f.as_integer_ratio())
    eps = Fraction(1, 1 << (frac_bits + 1)) if quant_norm == 'round' else Fraction(1, 1 << frac_bits)
    reg_limit = Fraction((1 << frac_bits) - 1, 1 << frac_bits)
    acc_limit = (
        None
        if accumulator_guard_bits is None
        else reg_limit * (1 << accumulator_guard_bits)
    )
    ps_scale = Fraction(1, 1 << ps)

    single_cache: dict[tuple[Fraction, Fraction, Fraction, Fraction, Fraction], Fraction] = {}
    m = len(rows)
    node_bounds: list[WcpgNodeBound] = []

    def eval_path(casc: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]], w_list: list[tuple[Fraction, Fraction]]) -> Fraction:
        return _cascade_l1_upper_rational(casc, w_list, single_cache, prefix_samples)

    def make_node(stage_idx: int, name: str, is_reg: bool, sig_q: Fraction, err_sum_q: Fraction) -> WcpgNodeBound:
        sig_c = _ceil_dyadic(sig_q)
        err_c = _ceil_dyadic(err_sum_q)
        tot_c = _ceil_dyadic(sig_c * u_bar + err_c * eps)
        lim_q = reg_limit if is_reg else (acc_limit if acc_limit is not None else tot_c + 1)
        ok = tot_c < lim_q
        req_gb = 0
        if tot_c >= reg_limit:
            # Smallest integer g >= 1 such that tot_c < reg_limit * 2^g
            g = max(1, (tot_c.numerator // tot_c.denominator).bit_length())
            while tot_c >= reg_limit * (1 << g):
                g += 1
            while g > 1 and tot_c < reg_limit * (1 << (g - 1)):
                g -= 1
            req_gb = g
        tot_f = _outward_float(tot_c, upper=True)
        tot_db = 20.0 * math.log10(tot_f) if tot_f > 0.0 else None
        err_f = _outward_float(err_c * eps, upper=True)
        err_lsb = _outward_float(err_c * eps * (1 << frac_bits), upper=True)
        return WcpgNodeBound(
            stage=stage_idx + 1,
            node=name,
            is_register=is_reg,
            signal_wcpg_upper=_outward_float(sig_c, upper=True),
            error_peak_upper=err_f,
            error_peak_lsb=err_lsb,
            total_peak_upper=tot_f,
            total_peak_db=tot_db,
            limit_linear=float(lim_q) if (is_reg or acc_limit is not None) else None,
            overflow_free=ok,
            required_guard_bits=req_gb,
            signal_wcpg_rational=_rational_str(sig_c),
            error_wcpg_sum_rational=_rational_str(err_c),
            total_peak_rational=_rational_str(tot_c),
        )

    for t in range(m):
        b0_t, b1_t, b2_t, a1_t, a2_t = ratios[t]
        w_t = weights[t]

        if topo_norm == 'df1':
            # 1. Stage output y_t
            sig_y = eval_path(ratios[: t + 1], weights[: t + 1])
            err_y = Fraction(0, 1)
            for s in range(t + 1):
                rec_s = (Fraction(1), Fraction(0), Fraction(0), ratios[s][3], ratios[s][4])
                err_y += eval_path([rec_s, *ratios[s + 1 : t + 1]], [weights[s], *weights[s + 1 : t + 1]])
            node_bounds.append(make_node(t, 'output', True, sig_y, err_y))

            # 2. Pre-shift wide MAC accumulator sigma_t = 2^-ps * (y_t - e_t)
            sig_acc = sig_y * ps_scale
            err_acc = Fraction(0, 1)
            for s in range(t):
                rec_s = (Fraction(1), Fraction(0), Fraction(0), ratios[s][3], ratios[s][4])
                err_acc += eval_path([rec_s, *ratios[s + 1 : t + 1]], [weights[s], *weights[s + 1 : t + 1]]) * ps_scale
            self_acc = (Fraction(0), -a1_t * ps_scale, -a2_t * ps_scale, a1_t, a2_t)
            err_acc += eval_path([self_acc], [w_t])
            node_bounds.append(make_node(t, 'accumulator', False, sig_acc, err_acc))

        elif topo_norm == 'df2':
            rec_t = (Fraction(1), Fraction(0), Fraction(0), a1_t, a2_t)
            # 1. Internal recursive state w_t
            sig_w = eval_path([*ratios[:t], rec_t], [*weights[:t], w_t])
            err_w = Fraction(0, 1)
            for s in range(t + 1):
                if s == t:
                    err_w += eval_path([rec_t], [w_t])  # e_{w,t} -> w_t; e_{y,t} -> w_t is 0
                else:
                    # e_{w,s} -> w_t: H_s .. H_{t-1} * (1/A_t)
                    err_w += eval_path([*ratios[s:t], rec_t], [*weights[s:t], w_t])
                    # e_{y,s} -> w_t: H_{s+1} .. H_{t-1} * (1/A_t)
                    err_w += eval_path([*ratios[s + 1 : t], rec_t], [*weights[s + 1 : t], w_t])
            node_bounds.append(make_node(t, 'state_w', True, sig_w, err_w))

            # 2. Stage output y_t
            sig_y = eval_path(ratios[: t + 1], weights[: t + 1])
            err_y = Fraction(0, 1)
            for s in range(t + 1):
                # e_{w,s} -> y_t: H_s .. H_t
                err_y += eval_path(ratios[s : t + 1], weights[s : t + 1])
                # e_{y,s} -> y_t: 1 if s == t else H_{s+1} .. H_t
                if s == t:
                    err_y += Fraction(1, 1)
                else:
                    err_y += eval_path(ratios[s + 1 : t + 1], weights[s + 1 : t + 1])
            node_bounds.append(make_node(t, 'output', True, sig_y, err_y))

        else:  # df2t
            u_to_s1 = (Fraction(0), b1_t - b0_t * a1_t, b2_t - b0_t * a2_t, a1_t, a2_t)
            u_to_s2 = (Fraction(0), b2_t - a2_t * b0_t, b2_t * a1_t - a2_t * b1_t, a1_t, a2_t)

            def upstream_error_sources(s_idx: int) -> list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction]]:
                _, _, _, a1_s, a2_s = ratios[s_idx]
                return [
                    (Fraction(1), Fraction(0), Fraction(0), a1_s, a2_s),   # e_{y,s} -> y_s
                    (Fraction(0), Fraction(1), Fraction(0), a1_s, a2_s),   # e_{1,s} -> y_s
                    (Fraction(0), Fraction(0), Fraction(1), a1_s, a2_s),   # e_{2,s} -> y_s
                ]

            # 1. State s1_t
            sig_s1 = eval_path([*ratios[:t], u_to_s1], [*weights[:t], w_t])
            err_s1 = Fraction(0, 1)
            for s in range(t):
                for src in upstream_error_sources(s):
                    err_s1 += eval_path([src, *ratios[s + 1 : t], u_to_s1], [weights[s], *weights[s + 1 : t], w_t])
            err_s1 += eval_path([(Fraction(0), -a1_t, -a2_t, a1_t, a2_t)], [w_t])  # e_{y,t} -> s1_t
            err_s1 += eval_path([(Fraction(0), Fraction(1), Fraction(0), a1_t, a2_t)], [w_t])  # e_{1,t} -> s1_t
            err_s1 += eval_path([(Fraction(0), Fraction(0), Fraction(1), a1_t, a2_t)], [w_t])  # e_{2,t} -> s1_t
            node_bounds.append(make_node(t, 'state_s1', True, sig_s1, err_s1))

            # 2. State s2_t
            sig_s2 = eval_path([*ratios[:t], u_to_s2], [*weights[:t], w_t])
            err_s2 = Fraction(0, 1)
            for s in range(t):
                for src in upstream_error_sources(s):
                    err_s2 += eval_path([src, *ratios[s + 1 : t], u_to_s2], [weights[s], *weights[s + 1 : t], w_t])
            err_s2 += eval_path([(Fraction(0), -a2_t, Fraction(0), a1_t, a2_t)], [w_t])  # e_{y,t} -> s2_t
            err_s2 += eval_path([(Fraction(0), Fraction(0), -a2_t, a1_t, a2_t)], [w_t])  # e_{1,t} -> s2_t
            err_s2 += eval_path([(Fraction(0), Fraction(1), a1_t, a1_t, a2_t)], [w_t])   # e_{2,t} -> s2_t
            node_bounds.append(make_node(t, 'state_s2', True, sig_s2, err_s2))

            # 3. Output y_t
            sig_y = eval_path(ratios[: t + 1], weights[: t + 1])
            err_y = Fraction(0, 1)
            for s in range(t):
                for src in upstream_error_sources(s):
                    err_y += eval_path([src, *ratios[s + 1 : t + 1]], [weights[s], *weights[s + 1 : t + 1]])
            for src_t in upstream_error_sources(t):
                err_y += eval_path([src_t], [w_t])
            node_bounds.append(make_node(t, 'output', True, sig_y, err_y))

    checked_nodes = [
        nb for nb in node_bounds if (nb.is_register or accumulator_guard_bits is not None)
    ]
    failed_node = next((nb for nb in checked_nodes if not nb.overflow_free), None)
    max_reg_peak = max((nb.total_peak_upper for nb in node_bounds if nb.is_register), default=0.0)
    max_guard_bits = max((nb.required_guard_bits for nb in node_bounds), default=0)
    final_output_node = next(nb for nb in reversed(node_bounds) if nb.node == 'output')

    base_report = {
        'schema': SCHEMA,
        'method': METHOD,
        'strict': True,
        'denominator_stable': True,
        'precision': precision,
        'format': fmt_norm,
        'fractional_bits': frac_bits,
        'topology': topo_norm,
        'quantization': quant_norm,
        'post_shift': ps,
        'coefficients_grid_aligned': _is_grid_aligned(rows, frac_bits, ps),
        'max_input_hex': u_bar_f.hex(),
        'accumulator_guard_bits': accumulator_guard_bits,
        'prefix_samples': prefix_samples,
        'section_count': m,
        'pole_radii_rational': [_rational_str(r) for r in radii],
        'max_register_peak_upper': max_reg_peak,
        'max_required_guard_bits': max_guard_bits,
        'output_error_peak_upper': final_output_node.error_peak_upper,
        'output_error_peak_lsb': final_output_node.error_peak_lsb,
        'nodes': [nb.as_dict() for nb in node_bounds],
        'sections_hex': sections_hex,
        'input_digest': digest,
        'scope': SCOPE,
    }

    if failed_node is not None:
        return {
            **base_report,
            'status': 'condition_failed',
            'certified': False,
            'failed_stage': failed_node.stage - 1,
            'failed_node': failed_node.node,
            'reason': (
                f'stage {failed_node.stage} {failed_node.node} WCPG peak '
                f'{failed_node.total_peak_upper:.6g} >= limit {failed_node.limit_linear:.6g} '
                f'(requires {failed_node.required_guard_bits} guard bits)'
            ),
        }

    return {
        **base_report,
        'status': 'certified',
        'certified': True,
    }


def _quantize_int_val(raw_scaled: int, shift_right: int, quantization: str) -> int:
    if shift_right == 0:
        return raw_scaled
    if quantization == 'truncate':
        return raw_scaled >> shift_right
    half = 1 << (shift_right - 1)
    return (raw_scaled + half) >> shift_right


def _apply_overflow(val: int, min_int: int, max_int: int, mode: str) -> tuple[int, bool]:
    if min_int <= val <= max_int:
        return val, False
    if mode == 'saturate':
        return (min_int if val < min_int else max_int), True
    modulus = max_int - min_int + 1
    wrapped = ((val - min_int) % modulus) + min_int
    return wrapped, True


def _quantize_coeff_rows(rows: tuple[Biquad, ...], frac_bits: int, post_shift: int) -> list[tuple[int, int, int, int, int]]:
    mult = 1 << (frac_bits - post_shift)
    min_int = -(1 << frac_bits)
    max_int = (1 << frac_bits) - 1
    out: list[tuple[int, int, int, int, int]] = []
    for r in rows:
        q_vals = []
        for c in _cmsis_taps(r):
            v = round(Fraction(*c.as_integer_ratio()) * mult)
            v = max(min_int, min(max_int, v))
            q_vals.append(int(v))
        out.append((q_vals[0], q_vals[1], q_vals[2], -q_vals[3], -q_vals[4]))
    return out


def _simulate_bit_true_sequence(
    q_coeffs: list[tuple[int, int, int, int, int]],
    inputs_int: Sequence[int],
    *,
    frac_bits: int,
    post_shift: int,
    topology: str,
    quantization: str,
    overflow_mode: str,
    initial_states: list[tuple[int, ...]] | None = None,
) -> tuple[FixedPointOverflowWitness | None, list[int], list[tuple[int, ...]]]:
    min_int = -(1 << frac_bits)
    max_int = (1 << frac_bits) - 1
    shift_r = frac_bits - post_shift
    m = len(q_coeffs)

    if initial_states is not None:
        states = list(initial_states)
    elif topology == 'df1':
        states = [(0, 0, 0, 0) for _ in range(m)]
    else:
        states = [(0, 0) for _ in range(m)]

    outputs: list[int] = []

    for n_idx, u_in in enumerate(inputs_int):
        x = int(u_in)
        for s_idx, (qb0, qb1, qb2, qa1, qa2) in enumerate(q_coeffs):
            if topology == 'df1':
                x1, x2, y1, y2 = states[s_idx]
                acc = qb0 * x + qb1 * x1 + qb2 * x2 - qa1 * y1 - qa2 * y2
                y_raw = _quantize_int_val(acc, shift_r, quantization)
                y_reg, ov = _apply_overflow(y_raw, min_int, max_int, overflow_mode)
                if ov:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='output',
                            sample_index=n_idx,
                            raw_integer_value=y_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=y_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                states[s_idx] = (x, x1, y_reg, y1)
                x = y_reg

            elif topology == 'df2':
                w1, w2 = states[s_idx]
                w_acc = (x << shift_r) - qa1 * w1 - qa2 * w2
                w_raw = _quantize_int_val(w_acc, shift_r, quantization)
                w_reg, ov_w = _apply_overflow(w_raw, min_int, max_int, overflow_mode)
                if ov_w:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='state_w',
                            sample_index=n_idx,
                            raw_integer_value=w_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=w_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                y_acc = qb0 * w_reg + qb1 * w1 + qb2 * w2
                y_raw = _quantize_int_val(y_acc, shift_r, quantization)
                y_reg, ov_y = _apply_overflow(y_raw, min_int, max_int, overflow_mode)
                if ov_y:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='output',
                            sample_index=n_idx,
                            raw_integer_value=y_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=y_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                states[s_idx] = (w_reg, w1)
                x = y_reg

            else:  # df2t
                s1, s2 = states[s_idx]
                y_raw = _quantize_int_val(qb0 * x + (s1 << shift_r), shift_r, quantization)
                y_reg, ov_y = _apply_overflow(y_raw, min_int, max_int, overflow_mode)
                if ov_y:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='output',
                            sample_index=n_idx,
                            raw_integer_value=y_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=y_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                s1_raw = _quantize_int_val(qb1 * x - qa1 * y_reg + (s2 << shift_r), shift_r, quantization)
                s1_reg, ov_s1 = _apply_overflow(s1_raw, min_int, max_int, overflow_mode)
                if ov_s1:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='state_s1',
                            sample_index=n_idx,
                            raw_integer_value=s1_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=s1_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                s2_raw = _quantize_int_val(qb2 * x - qa2 * y_reg, shift_r, quantization)
                s2_reg, ov_s2 = _apply_overflow(s2_raw, min_int, max_int, overflow_mode)
                if ov_s2:
                    return (
                        FixedPointOverflowWitness(
                            stage=s_idx + 1,
                            node='state_s2',
                            sample_index=n_idx,
                            raw_integer_value=s2_raw,
                            min_register_int=min_int,
                            max_register_int=max_int,
                            linear_value=s2_raw / float(1 << frac_bits),
                            input_samples_int=tuple(int(v) for v in inputs_int[: n_idx + 1]),
                            overflow_mode=overflow_mode,
                        ),
                        outputs,
                        states,
                    )
                states[s_idx] = (s1_reg, s2_reg)
                x = y_reg
        outputs.append(x)

    return None, outputs, states


def _impulse_response_to_node(
    rows: tuple[Biquad, ...],
    topology: str,
    target_stage: int,
    target_node: str,
    horizon: int,
) -> list[float]:
    """Sample floating-point impulse response `u -> target_node` to construct matched-sign witnesses."""
    m = len(rows)
    states = [[0.0, 0.0, 0.0, 0.0] for _ in range(m)]
    ir: list[float] = []
    for n in range(horizon):
        x = 1.0 if n == 0 else 0.0
        captured = 0.0
        for k, r in enumerate(rows):
            b0, b1, b2 = r.b
            a1, a2 = r.a[1], r.a[2]
            st = states[k]
            if topology == 'df1':
                y = b0 * x + b1 * st[0] + b2 * st[1] - a1 * st[2] - a2 * st[3]
                st[1], st[0], st[3], st[2] = st[0], x, st[2], y
                if k == target_stage:
                    captured = y
                x = y
            elif topology == 'df2':
                w = x - a1 * st[0] - a2 * st[1]
                y = b0 * w + b1 * st[0] + b2 * st[1]
                st[1], st[0] = st[0], w
                if k == target_stage:
                    captured = w if target_node == 'state_w' else y
                x = y
            else:
                y = b0 * x + st[0]
                ns1 = b1 * x - a1 * y + st[1]
                ns2 = b2 * x - a2 * y
                if k == target_stage:
                    if target_node == 'state_s1':
                        captured = ns1
                    elif target_node == 'state_s2':
                        captured = ns2
                    else:
                        captured = y
                st[0], st[1] = ns1, ns2
                x = y
        ir.append(captured)
    return ir


def synthesize_fixed_point_witness(
    source,
    *,
    fmt: str = 'q15',
    topology: str = 'df1',
    quantization: str = 'round',
    overflow_mode: str = 'saturate',
    post_shift: int | None = None,
    max_input: float = 1.0,
    horizon: int = 256,
    precision: str = 'float64',
    sample_rate_hz: float | None = None,
    channel: int | None = None,
) -> FixedPointWitnessReport:
    """Search for concrete bit-true fixed-point overflow and zero-input deadband limit-cycle witnesses."""
    fmt_norm = fmt.lower()
    topo_norm = topology.lower()
    quant_norm = quantization.lower()
    ov_norm = overflow_mode.lower()
    if fmt_norm not in _SUPPORTED_FORMATS:
        raise ValueError("fmt must be 'q15' or 'q31'")
    if topo_norm not in _SUPPORTED_TOPOLOGIES:
        raise ValueError("topology must be 'df1', 'df2', or 'df2t'")
    if quant_norm not in _SUPPORTED_QUANT:
        raise ValueError("quantization must be 'round' or 'truncate'")
    if ov_norm not in ('saturate', 'wrap'):
        raise ValueError("overflow_mode must be 'saturate' or 'wrap'")
    if type(horizon) is not int or not 16 <= horizon <= 2048:
        raise ValueError('horizon must be an integer in [16, 2048]')
    u_bar_f = finite_float(max_input)
    if not 0.0 < u_bar_f <= 1.0:
        raise ValueError('max_input must lie in (0.0, 1.0]')

    if isinstance(source, (str, Path)):
        from dexted_dsp.io.formats import load_filter_file
        parsed = load_filter_file(
            Path(source), precision=precision, sample_rate_hz=sample_rate_hz, channel=channel
        )
        rows = parsed.sections
    else:
        rows = coerce_sos(source, precision=precision)

    frac_bits = 15 if fmt_norm == 'q15' else 31
    ps = _auto_post_shift(rows, frac_bits, post_shift)
    q_coeffs = _quantize_coeff_rows(rows, frac_bits, ps)

    pos_amp = min((1 << frac_bits) - 1, int(math.floor(u_bar_f * (1 << frac_bits))))
    neg_amp = -int(math.floor(u_bar_f * (1 << frac_bits)))

    candidate_nodes: list[tuple[int, str]] = []
    for k in range(len(rows)):
        if topo_norm == 'df1':
            candidate_nodes.append((k, 'output'))
        elif topo_norm == 'df2':
            candidate_nodes.append((k, 'state_w'))
            candidate_nodes.append((k, 'output'))
        else:
            candidate_nodes.append((k, 'state_s1'))
            candidate_nodes.append((k, 'state_s2'))
            candidate_nodes.append((k, 'output'))

    best_ov: FixedPointOverflowWitness | None = None
    for stg, nd in candidate_nodes:
        ir = _impulse_response_to_node(rows, topo_norm, stg, nd, horizon)
        # Polarity +1 (targets +max_int) and Polarity -1 (targets min_int)
        seq_pos = [pos_amp if ir[horizon - 1 - i] >= 0.0 else neg_amp for i in range(horizon)]
        seq_neg = [neg_amp if ir[horizon - 1 - i] >= 0.0 else pos_amp for i in range(horizon)]
        for seq in (seq_pos, seq_neg):
            ov, _, _ = _simulate_bit_true_sequence(
                q_coeffs,
                seq,
                frac_bits=frac_bits,
                post_shift=ps,
                topology=topo_norm,
                quantization=quant_norm,
                overflow_mode=ov_norm,
            )
            if ov is not None and (best_ov is None or ov.sample_index < best_ov.sample_index):
                best_ov = ov

    # Zero-input granular deadband limit-cycle search per section
    lc_witness: LimitCycleWitness | None = None
    zeros_seq = [0] * 192
    for s_idx, q_row in enumerate(q_coeffs):
        r = rows[s_idx]
        denom_gap = max(1.0 - abs(r.a[2]), 1e-6)
        max_seed = min(32, max(2, int(math.ceil(1.0 / denom_gap)) + 2))
        seeds = [1, -1, 2, -2, max_seed // 2, -(max_seed // 2), max_seed, -max_seed]
        seen_seeds: set[tuple[int, int]] = set()
        for v1 in seeds:
            for v2 in (v1, -v1, 0):
                if v1 == 0 and v2 == 0:
                    continue
                pair = (v1, v2)
                if pair in seen_seeds:
                    continue
                seen_seeds.add(pair)
                init_st = [(0, 0, v1, v2)] if topo_norm == 'df1' else [(v1, v2)]
                _, outs, _ = _simulate_bit_true_sequence(
                    [q_row],
                    zeros_seq,
                    frac_bits=frac_bits,
                    post_shift=ps,
                    topology=topo_norm,
                    quantization=quant_norm,
                    overflow_mode=ov_norm,
                    initial_states=init_st,
                )
                tail = outs[128:]
                if any(v != 0 for v in tail):
                    for period in range(1, 17):
                        block = tail[:period]
                        if all(tail[i] == block[i % period] for i in range(len(tail))):
                            peak_lsb = max(abs(v) for v in block)
                            if peak_lsb > 0 and (lc_witness is None or peak_lsb > lc_witness.peak_lsb):
                                lc_witness = LimitCycleWitness(
                                    stage=s_idx + 1,
                                    period=period,
                                    peak_lsb=peak_lsb,
                                    peak_dbfs=20.0 * math.log10(peak_lsb / float(1 << frac_bits)),
                                    initial_state_int=pair,
                                    cycle_outputs_int=tuple(block),
                                )
                            break

    return FixedPointWitnessReport(
        format=fmt_norm,
        topology=topo_norm,
        quantization=quant_norm,
        overflow_mode=ov_norm,
        post_shift=ps,
        overflow_witness=best_ov,
        limit_cycle_witness=lc_witness,
    )


def check_wcpg(
    source,
    *,
    fmt: str = 'q31',
    topology: str = 'df1',
    quantization: str = 'round',
    post_shift: int | None = None,
    max_input: float = 1.0,
    accumulator_guard_bits: int | None = None,
    precision: str = 'float64',
    prefix_samples: int = 256,
    sample_rate_hz: float | None = None,
    channel: int | None = None,
    normalize_a0: bool = False,
    max_proof_bytes: int = 4_194_304,
) -> CheckResult:
    """Certify and independently re-verify fixed-point WCPG non-overflow and error bounds."""
    from dexted_dsp.certification.verify_wcpg import verify_wcpg_certificate

    if type(max_proof_bytes) is not int or not 1 <= max_proof_bytes <= 4_194_304:
        raise ValueError('max_proof_bytes must be 1..4194304')
    if isinstance(source, (str, Path)):
        from dexted_dsp.io.formats import load_filter_file
        parsed = load_filter_file(
            Path(source), precision=precision, sample_rate_hz=sample_rate_hz, channel=channel
        )
        rows = parsed.sections
        effective_precision = parsed.precision
    else:
        rows = coerce_sos(source, precision=precision, normalize_a0=normalize_a0)
        effective_precision = precision

    fmt_norm = fmt.lower()
    topo_norm = topology.lower()
    quant_norm = quantization.lower()
    frac_bits = 15 if fmt_norm == 'q15' else 31
    ps = _auto_post_shift(rows, frac_bits, post_shift)
    u_bar_f = finite_float(max_input)

    digest = _wcpg_digest(
        rows,
        fmt=fmt_norm,
        topology=topo_norm,
        quantization=quant_norm,
        post_shift=ps,
        max_input=u_bar_f,
        accumulator_guard_bits=accumulator_guard_bits,
        precision=effective_precision,
    )

    result = certify_wcpg(
        rows,
        fmt=fmt_norm,
        topology=topo_norm,
        quantization=quant_norm,
        post_shift=ps,
        max_input=u_bar_f,
        accumulator_guard_bits=accumulator_guard_bits,
        precision=effective_precision,
        prefix_samples=prefix_samples,
    )
    if result['status'] != 'certified':
        return CheckResult(
            result['status'],
            'completed',
            'not_run',
            digest,
            result,
            result.get('reason', result['status']),
        )

    try:
        proof_bytes = canonical_json_bytes(result)
        if len(proof_bytes) > max_proof_bytes:
            return CheckResult('certified', 'resource_limited', 'not_run', digest, None, 'proof exceeds byte budget')
        parsed_cert = parse_certificate_json(proof_bytes, max_bytes=max_proof_bytes)
        valid = verify_wcpg_certificate(
            parsed_cert,
            rows,
            fmt=fmt_norm,
            topology=topo_norm,
            quantization=quant_norm,
            post_shift=ps,
            max_input=u_bar_f,
            accumulator_guard_bits=accumulator_guard_bits,
            precision=effective_precision,
        )
    except MemoryError:
        return CheckResult(
            'certified', 'resource_limited', 'not_run', digest, None, 'proof serialization/verification allocation failed'
        )
    except (ValueError, TypeError, ArithmeticError, RecursionError):
        return CheckResult(
            'certified', 'completed', 'invalid', digest, None, 'proof serialization or verification failed'
        )
    return CheckResult(
        'certified',
        'completed',
        'valid' if valid else 'invalid',
        digest,
        parsed_cert,
        'certified' if valid else 'proof verification failed',
    )
