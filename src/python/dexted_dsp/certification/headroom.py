"""Certified headroom calculation, inter-stage peak checks, and BIBO L1 bounds."""
from __future__ import annotations

from dataclasses import dataclass
import itertools
import math
from typing import Sequence

from dexted_dsp.filters.cascade import validate_sections
from dexted_dsp.filters.model import Biquad, finite_float
from dexted_dsp.filters.peak import GainBounds, bound_sos_peak_gain


@dataclass(frozen=True, slots=True)
class StageGainBound:
    """Cumulative peak gain enclosure through section `stage` (1-indexed)."""
    stage: int
    bounds: GainBounds
    peak_upper_db: float | None

    def as_dict(self) -> dict:
        return {
            'stage': self.stage,
            'peak_upper_linear': self.bounds.upper_bound,
            'peak_lower_linear': self.bounds.lower_bound,
            'peak_upper_db': self.peak_upper_db,
            'status': self.bounds.status,
        }


@dataclass(frozen=True, slots=True)
class BiboL1Bound:
    """Conservative time-domain impulse-response L1 norm bound (worst-case transient peak)."""
    l1_lower: float
    l1_upper: float
    l1_upper_db: float
    samples_evaluated: int
    max_pole_radius: float

    def as_dict(self) -> dict:
        return {
            'l1_lower': self.l1_lower,
            'l1_upper': self.l1_upper,
            'l1_upper_db': self.l1_upper_db,
            'samples_evaluated': self.samples_evaluated,
            'max_pole_radius': self.max_pole_radius,
            'scope': 'time-domain worst-case BIBO peak gain (transient/step overshoot bound)',
        }


@dataclass(frozen=True, slots=True)
class HeadroomReport:
    """Actionable headroom recommendation backed by exact H-infinity gain enclosures."""
    sections_count: int
    target_db: float
    peak_bounds: GainBounds
    peak_upper_db: float | None
    peak_lower_db: float | None
    required_preamp_db: float | None
    passes_without_preamp: bool
    stages: tuple[StageGainBound, ...] = ()
    bibo_l1: BiboL1Bound | None = None

    def as_dict(self) -> dict:
        out = {
            'sections_count': self.sections_count,
            'target_db': self.target_db,
            'peak_lower_linear': self.peak_bounds.lower_bound,
            'peak_upper_linear': self.peak_bounds.upper_bound,
            'peak_lower_db': self.peak_lower_db,
            'peak_upper_db': self.peak_upper_db,
            'required_preamp_db': self.required_preamp_db,
            'passes_without_preamp': self.passes_without_preamp,
            'bounds_status': self.peak_bounds.status,
            'lower_ratio': self.peak_bounds.lower_ratio,
            'upper_ratio': self.peak_bounds.upper_ratio,
        }
        if self.stages:
            out['stages'] = [s.as_dict() for s in self.stages]
            worst_stage = max(
                self.stages,
                key=lambda s: -math.inf if s.peak_upper_db is None else s.peak_upper_db,
            )
            out['max_internal_stage'] = worst_stage.stage
            out['max_internal_stage_db'] = worst_stage.peak_upper_db
        if self.bibo_l1 is not None:
            out['bibo_l1'] = self.bibo_l1.as_dict()
        return out


def _linear_to_db(val: float | None, *, upper: bool) -> float | None:
    if val is None or val <= 0.0:
        return None
    db = 20.0 * math.log10(val)
    return math.nextafter(db, float('inf') if upper else float('-inf'))


def _section_pole_radius(section: Biquad) -> float:
    a1, a2 = section.a[1], section.a[2]
    disc = a1 * a1 - 4.0 * a2
    if disc < 0.0:
        return math.sqrt(max(0.0, a2))
    sqrt_d = math.sqrt(disc)
    r1 = abs(-a1 + sqrt_d) * 0.5
    r2 = abs(-a1 - sqrt_d) * 0.5
    return max(r1, r2)


def bibo_l1_bound(sections: Sequence[Biquad], *, max_samples: int = 8192) -> BiboL1Bound:
    """Compute a conservative upper bound on the time-domain BIBO L1 norm sum(|h[n]|).

    Evaluates the exact impulse response for `max_samples` steps and bounds the
    remaining tail via a conservative geometric envelope from the slowest pole radius.
    """
    rows = validate_sections(sections)
    radii = [_section_pole_radius(s) for s in rows]
    max_r = max(radii)
    if max_r >= 1.0:
        raise ValueError('filter is unstable (pole radius >= 1); BIBO L1 norm is infinite')

    # Direct Form II Transposed impulse response
    z1 = [0.0] * len(rows)
    z2 = [0.0] * len(rows)
    l1_sum = 0.0
    tail_window = 0.0
    n_eval = max(64, int(max_samples))
    window_start = n_eval - 32

    for n in range(n_eval):
        x = 1.0 if n == 0 else 0.0
        for idx, s in enumerate(rows):
            y = s.b[0] * x + z1[idx]
            z1[idx] = s.b[1] * x - s.a[1] * y + z2[idx]
            z2[idx] = s.b[2] * x - s.a[2] * y
            x = y
        ax = abs(x)
        l1_sum += ax
        if n >= window_start:
            tail_window = max(tail_window, ax)

    # Conservative geometric tail bound using max_r
    tail_bound = (tail_window * max_r / (1.0 - max_r)) * 1.05 if max_r > 0.0 else 0.0
    l1_upper = l1_sum + tail_bound
    l1_upper_db = 20.0 * math.log10(max(l1_upper, 1e-30))
    return BiboL1Bound(
        l1_lower=l1_sum,
        l1_upper=l1_upper,
        l1_upper_db=l1_upper_db,
        samples_evaluated=n_eval,
        max_pole_radius=max_r,
    )


def compute_headroom(
    sections: Sequence[Biquad],
    *,
    target_db: float = 0.0,
    peak_bits: int = 12,
    check_stages: bool = False,
    include_bibo_l1: bool = False,
    max_depth: int = 48,
    max_nodes: int = 20000,
) -> HeadroomReport:
    """Compute certified worst-case peak gain and exact safe preamp attenuation in dB."""
    rows = validate_sections(sections)
    target = finite_float(target_db)
    bounds = bound_sos_peak_gain(rows, precision_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes)
    if bounds is None:
        raise ValueError('filter cascade is unstable or unbounded; finite headroom does not exist')
    peak_upper_db = _linear_to_db(bounds.upper_bound, upper=True)
    peak_lower_db = _linear_to_db(bounds.lower_bound, upper=False)

    if peak_upper_db is None:
        required_preamp_db = None
        passes = False
    else:
        excess = peak_upper_db - target
        if excess <= 0.0:
            required_preamp_db = 0.0
            passes = True
        else:
            # Round down conservatively to 0.01 dB step so applying preamp stays safely below target
            required_preamp_db = -math.ceil(excess * 100.0) / 100.0
            passes = False

    stages_list: list[StageGainBound] = []
    if check_stages:
        for k in range(1, len(rows) + 1):
            st_bounds = bound_sos_peak_gain(rows[:k], precision_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes)
            if st_bounds is None:
                raise ValueError(f'prefix cascade through stage {k} is unstable or unbounded')
            stages_list.append(
                StageGainBound(
                    stage=k,
                    bounds=st_bounds,
                    peak_upper_db=_linear_to_db(st_bounds.upper_bound, upper=True),
                )
            )

    l1 = bibo_l1_bound(rows) if include_bibo_l1 else None
    return HeadroomReport(
        sections_count=len(rows),
        target_db=target,
        peak_bounds=bounds,
        peak_upper_db=peak_upper_db,
        peak_lower_db=peak_lower_db,
        required_preamp_db=required_preamp_db,
        passes_without_preamp=passes,
        stages=tuple(stages_list),
        bibo_l1=l1,
    )


@dataclass(frozen=True, slots=True)
class StageOrderResult:
    """Exact-verified SOS section reordering result minimizing internal stage peaks."""
    original_order: tuple[int, ...]
    optimized_order: tuple[int, ...]
    optimized_sections: tuple[Biquad, ...]
    original_stages: tuple[StageGainBound, ...]
    optimized_stages: tuple[StageGainBound, ...]
    original_max_internal_db: float | None
    optimized_max_internal_db: float | None
    improvement_db: float | None
    search_method: str
    candidates_evaluated: int

    def as_dict(self) -> dict:
        return {
            'original_order': list(self.original_order),
            'optimized_order': list(self.optimized_order),
            'original_max_internal_db': self.original_max_internal_db,
            'optimized_max_internal_db': self.optimized_max_internal_db,
            'improvement_db': self.improvement_db,
            'search_method': self.search_method,
            'candidates_evaluated': self.candidates_evaluated,
            'original_stages': [s.as_dict() for s in self.original_stages],
            'optimized_stages': [s.as_dict() for s in self.optimized_stages],
            'optimized_sos': [
                [s.b[0], s.b[1], s.b[2], 1.0, s.a[1], s.a[2]]
                for s in self.optimized_sections
            ],
        }


def _section_mag_sq_grid(section: Biquad, grid_points: int = 128) -> tuple[float, ...]:
    """Fast magnitude-squared estimate on a uniform frequency grid for candidate screening only."""
    b0, b1, b2 = section.b
    a1, a2 = section.a[1], section.a[2]
    vals: list[float] = []
    step = math.pi / (grid_points - 1)
    for i in range(grid_points):
        w = i * step
        c1 = math.cos(w)
        c2 = math.cos(2.0 * w)
        num = b0 * b0 + b1 * b1 + b2 * b2 + 2.0 * (b0 * b1 + b1 * b2) * c1 + 2.0 * b0 * b2 * c2
        den = 1.0 + a1 * a1 + a2 * a2 + 2.0 * (a1 + a1 * a2) * c1 + 2.0 * a2 * c2
        vals.append(num / max(den, 1e-30))
    return tuple(vals)


def _screen_order_peak_sq(order: tuple[int, ...], grids: list[tuple[float, ...]]) -> tuple[float, float]:
    """Return (max_stage_peak_sq, sum_stage_peak_sq) for screening candidate orders."""
    n_pts = len(grids[0])
    cum = [1.0] * n_pts
    worst = 0.0
    total = 0.0
    for idx in order:
        g = grids[idx]
        stage_max = 0.0
        for p in range(n_pts):
            v = cum[p] * g[p]
            cum[p] = v
            if v > stage_max:
                stage_max = v
        if stage_max > worst:
            worst = stage_max
        total += stage_max
    return worst, total


def _evaluate_exact_stages(
    sections: Sequence[Biquad],
    *,
    peak_bits: int,
    max_depth: int,
    max_nodes: int,
) -> tuple[tuple[StageGainBound, ...], float | None]:
    stages: list[StageGainBound] = []
    worst_db: float | None = -math.inf
    for k in range(1, len(sections) + 1):
        st = bound_sos_peak_gain(sections[:k], precision_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes)
        if st is None:
            raise ValueError(f'prefix cascade through stage {k} is unstable or unbounded')
        db = _linear_to_db(st.upper_bound, upper=True)
        stages.append(StageGainBound(stage=k, bounds=st, peak_upper_db=db))
        if db is None:
            worst_db = None
        elif worst_db is not None and db > worst_db:
            worst_db = db
    if worst_db == -math.inf:
        worst_db = None
    return tuple(stages), worst_db


def optimize_stage_order(
    sections: Sequence[Biquad],
    *,
    peak_bits: int = 10,
    max_depth: int = 48,
    max_nodes: int = 20000,
    top_candidates: int = 6,
    beam_width: int = 8,
) -> StageOrderResult:
    """Find an SOS section ordering that minimizes worst-case intermediate stage peak gain.

    Uses fast frequency-grid screening to shortlist candidate permutations and verifies
    every shortlisted ordering with Dexted DSP's exact H-infinity bounder so the
    reported stage peaks and improvement are mathematically certified.
    """
    rows = validate_sections(sections)
    n = len(rows)
    original_order = tuple(range(n))
    orig_stages, orig_worst = _evaluate_exact_stages(
        rows, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
    )
    if n <= 1:
        return StageOrderResult(
            original_order=original_order,
            optimized_order=original_order,
            optimized_sections=tuple(rows),
            original_stages=orig_stages,
            optimized_stages=orig_stages,
            original_max_internal_db=orig_worst,
            optimized_max_internal_db=orig_worst,
            improvement_db=0.0 if orig_worst is not None else None,
            search_method='trivial',
            candidates_evaluated=1,
        )

    grids = [_section_mag_sq_grid(s) for s in rows]
    candidate_orders: list[tuple[int, ...]] = []
    if n <= 6:
        search_method = 'exhaustive-screen-exact-verify'
        scored = [
            (_screen_order_peak_sq(perm, grids), perm)
            for perm in itertools.permutations(range(n))
        ]
        scored.sort(key=lambda item: item[0])
        candidate_orders = [perm for _, perm in scored[:max(1, top_candidates)]]
    else:
        search_method = 'beam-screen-exact-verify'
        n_pts = len(grids[0])
        # Beam state: (worst_so_far, total_so_far, order_tuple, cum_grid_list)
        beam: list[tuple[float, float, tuple[int, ...], list[float]]] = [
            (0.0, 0.0, (), [1.0] * n_pts)
        ]
        for _ in range(n):
            next_beam: list[tuple[float, float, tuple[int, ...], list[float]]] = []
            for worst_prev, total_prev, prefix, cum_prev in beam:
                used = set(prefix)
                for idx in range(n):
                    if idx in used:
                        continue
                    g = grids[idx]
                    cum_new = [cum_prev[p] * g[p] for p in range(n_pts)]
                    stage_max = max(cum_new)
                    next_beam.append((
                        max(worst_prev, stage_max),
                        total_prev + stage_max,
                        prefix + (idx,),
                        cum_new,
                    ))
            next_beam.sort(key=lambda item: (item[0], item[1]))
            beam = next_beam[:max(1, beam_width)]
        candidate_orders = [item[2] for item in beam[:max(1, top_candidates)]]

    best_order = original_order
    best_stages = orig_stages
    best_worst = orig_worst
    evaluated = 1
    seen = {original_order}

    for order in candidate_orders:
        if order in seen:
            continue
        seen.add(order)
        ordered_rows = tuple(rows[i] for i in order)
        st, worst = _evaluate_exact_stages(
            ordered_rows, peak_bits=peak_bits, max_depth=max_depth, max_nodes=max_nodes
        )
        evaluated += 1
        if worst is not None and (best_worst is None or worst < best_worst - 1e-9):
            best_order = order
            best_stages = st
            best_worst = worst

    improvement = (
        max(0.0, orig_worst - best_worst)
        if orig_worst is not None and best_worst is not None
        else None
    )
    return StageOrderResult(
        original_order=original_order,
        optimized_order=best_order,
        optimized_sections=tuple(rows[i] for i in best_order),
        original_stages=orig_stages,
        optimized_stages=best_stages,
        original_max_internal_db=orig_worst,
        optimized_max_internal_db=best_worst,
        improvement_db=improvement,
        search_method=search_method,
        candidates_evaluated=evaluated,
    )
