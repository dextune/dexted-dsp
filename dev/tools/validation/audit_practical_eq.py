"""Reproducible practical EQ, quantization, and inter-stage overflow audit suite.

Evaluates realistic audio/embedded IIR/SOS workflows (AutoEq-style headphone EQ,
room-mode correction, smart-speaker bass/subsonic chains, narrowband telecom EQ,
and CMSIS-DSP Q15/Q31 fixed-point exports) to measure:
  1. 1,024-point uniform grid underestimation vs. Dexted DSP exact H-infinity bounds
  2. float64 -> float32 and Q15 quantization drift / instability
  3. Hidden inter-stage overflow (--check-stages) when overall output looks safe
  4. Internal headroom recovery via optimize_stage_order()
  5. Frequency-domain H-infinity vs. time-domain BIBO L1 transient overshoot
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import sys
from typing import Sequence

from dexted_dsp import (
    Biquad,
    bibo_l1_bound,
    compute_headroom,
    from_cmsis_q,
    optimize_stage_order,
    parse_autoeq_txt,
)


@dataclass(frozen=True)
class AuditCase:
    name: str
    domain: str
    sample_rate_hz: float
    autoeq_txt: str
    q15_post_shift: int = 1


CASES: tuple[AuditCase, ...] = (
    AuditCase(
        name='Harman Over-Ear Headphone EQ (6-band)',
        domain='Consumer Audio / AutoEq',
        sample_rate_hz=48000.0,
        autoeq_txt="""
Preamp: -6.0 dB
Filter 1: ON LSC Fc 105 Hz Gain 5.8 dB Q 0.71
Filter 2: ON PK Fc 210 Hz Gain -2.4 dB Q 1.40
Filter 3: ON PK Fc 1850 Hz Gain 3.6 dB Q 2.10
Filter 4: ON PK Fc 3200 Hz Gain 4.5 dB Q 3.20
Filter 5: ON PK Fc 5900 Hz Gain -5.2 dB Q 4.80
Filter 6: ON HSC Fc 10000 Hz Gain -2.0 dB Q 0.71
""",
    ),
    AuditCase(
        name='Studio Room-Mode Correction (High-Q Bass + Notch)',
        domain='Room EQ / CamillaDSP / miniDSP',
        sample_rate_hz=48000.0,
        autoeq_txt="""
Preamp: -6.5 dB
Filter 1: ON PK Fc 48 Hz Gain 6.5 dB Q 6.00
Filter 2: ON PK Fc 63 Hz Gain -11.0 dB Q 12.00
Filter 3: ON PK Fc 94 Hz Gain 5.0 dB Q 8.50
Filter 4: ON PK Fc 142 Hz Gain -7.5 dB Q 10.00
Filter 5: ON HSC Fc 8000 Hz Gain 1.5 dB Q 0.71
""",
    ),
    AuditCase(
        name='Smart Speaker Bass Boost + Subsonic Protection',
        domain='Embedded Audio / ARM Cortex-M',
        sample_rate_hz=48000.0,
        autoeq_txt="""
Filter 1: ON LSC Fc 110 Hz Gain 9.0 dB Q 0.85
Filter 2: ON PK Fc 75 Hz Gain 4.5 dB Q 2.20
Filter 3: ON HPQ Fc 42 Hz Q 0.707
Filter 4: ON PK Fc 82 Hz Gain -8.5 dB Q 2.00
Filter 5: ON PK Fc 2400 Hz Gain -4.0 dB Q 1.80
""",
    ),
    AuditCase(
        name='Telecom / Voice Narrowband Hum + Presence EQ',
        domain='WebRTC / VoIP / Hearing Aid',
        sample_rate_hz=16000.0,
        autoeq_txt="""
Preamp: -4.0 dB
Filter 1: ON HPQ Fc 80 Hz Q 0.707
Filter 2: ON NOTCH Fc 60 Hz Q 15.0
Filter 3: ON PK Fc 2800 Hz Gain 6.0 dB Q 3.50
Filter 4: ON PK Fc 3600 Hz Gain -5.0 dB Q 4.00
Filter 5: ON LPQ Fc 7200 Hz Q 0.707
""",
    ),
    AuditCase(
        name='Boost-First Unordered Mastering Cascade',
        domain='Fixed-Point DSP / Inter-Stage Risk',
        sample_rate_hz=48000.0,
        autoeq_txt="""
Filter 1: ON PK Fc 120 Hz Gain 10.0 dB Q 2.50
Filter 2: ON PK Fc 125 Hz Gain 4.0 dB Q 4.00
Filter 3: ON PK Fc 122 Hz Gain -13.5 dB Q 2.60
Filter 4: ON LSC Fc 80 Hz Gain -3.0 dB Q 0.71
""",
    ),
)


def _grid_peak_db(sections: Sequence[Biquad], n_points: int = 1024) -> float:
    """Evaluate linear magnitude on an inclusive uniform grid [0, pi] and return max dB."""
    max_sq = 0.0
    step = math.pi / (n_points - 1)
    for i in range(n_points):
        w = i * step
        c1 = math.cos(w)
        c2 = math.cos(2.0 * w)
        mag_sq = 1.0
        for s in sections:
            b0, b1, b2 = s.b
            a1, a2 = s.a[1], s.a[2]
            num = b0 * b0 + b1 * b1 + b2 * b2 + 2.0 * (b0 * b1 + b1 * b2) * c1 + 2.0 * b0 * b2 * c2
            den = 1.0 + a1 * a1 + a2 * a2 + 2.0 * (a1 + a1 * a2) * c1 + 2.0 * a2 * c2
            mag_sq *= num / max(den, 1e-30)
        if mag_sq > max_sq:
            max_sq = mag_sq
    return 10.0 * math.log10(max(max_sq, 1e-30))


def _quantize_to_cmsis_q15(sections: Sequence[Biquad], post_shift: int = 1) -> tuple[Biquad, ...]:
    """Quantize float64 biquad sections into CMSIS-DSP Q15 (int16) with postShift."""
    scale = float(1 << (15 - post_shift))
    rows_q: list[list[int]] = []
    for s in sections:
        # CMSIS-DSP uses positive feedback signs: a1_cmsis = -a1, a2_cmsis = -a2
        vals = [s.b[0], s.b[1], s.b[2], -s.a[1], -s.a[2]]
        q_row = [max(-32768, min(32767, int(round(v * scale)))) for v in vals]
        rows_q.append(q_row)
    return from_cmsis_q(rows_q, fmt='q15', post_shift=post_shift, negate_feedback=True)


def run_audit() -> list[dict]:
    results: list[dict] = []
    for case in CASES:
        p64 = parse_autoeq_txt(case.autoeq_txt, sample_rate_hz=case.sample_rate_hz, precision='float64', apply_preamp=True)
        p32 = parse_autoeq_txt(case.autoeq_txt, sample_rate_hz=case.sample_rate_hz, precision='float32', apply_preamp=True)

        rep64 = compute_headroom(p64.sections, target_db=0.0, peak_bits=12, check_stages=True, include_bibo_l1=True)
        rep32 = compute_headroom(p32.sections, target_db=0.0, peak_bits=12, check_stages=True, include_bibo_l1=False)
        grid64_db = _grid_peak_db(p64.sections, n_points=1024)

        opt = optimize_stage_order(p64.sections, peak_bits=10)

        # Quantize to CMSIS-DSP Q15 and check stability / peak drift
        q15_sections = _quantize_to_cmsis_q15(p64.sections, post_shift=case.q15_post_shift)
        q15_status = 'bounded'
        q15_peak_db: float | None = None
        try:
            q15_rep = compute_headroom(q15_sections, target_db=0.0, peak_bits=10, check_stages=False, include_bibo_l1=False)
            q15_status = q15_rep.peak_bounds.status
            q15_peak_db = q15_rep.peak_upper_db
            # Also check pole radius for instability
            _ = bibo_l1_bound(q15_sections)
        except ValueError:
            q15_status = 'unstable_after_q15'
            q15_peak_db = None

        max_stage_db = max(
            (s.peak_upper_db for s in rep64.stages if s.peak_upper_db is not None),
            default=None,
        )
        results.append({
            'name': case.name,
            'domain': case.domain,
            'sample_rate_hz': case.sample_rate_hz,
            'sections': len(p64.sections),
            'grid_1024_db': round(grid64_db, 4),
            'exact_f64_db': None if rep64.peak_upper_db is None else round(rep64.peak_upper_db, 4),
            'grid_underestimate_db': (
                None if rep64.peak_upper_db is None else round(rep64.peak_upper_db - grid64_db, 4)
            ),
            'exact_f32_db': None if rep32.peak_upper_db is None else round(rep32.peak_upper_db, 4),
            'f32_drift_db': (
                None
                if rep64.peak_upper_db is None or rep32.peak_upper_db is None
                else round(rep32.peak_upper_db - rep64.peak_upper_db, 5)
            ),
            'q15_status': q15_status,
            'q15_peak_db': None if q15_peak_db is None else round(q15_peak_db, 4),
            'required_preamp_db': rep64.required_preamp_db,
            'max_internal_stage_db': None if max_stage_db is None else round(max_stage_db, 4),
            'optimized_internal_stage_db': (
                None if opt.optimized_max_internal_db is None else round(opt.optimized_max_internal_db, 4)
            ),
            'stage_improvement_db': None if opt.improvement_db is None else round(opt.improvement_db, 4),
            'original_order': list(opt.original_order),
            'optimized_order': list(opt.optimized_order),
            'bibo_l1_db': None if rep64.bibo_l1 is None else round(rep64.bibo_l1.l1_upper_db, 4),
        })
    return results


def main() -> int:
    rows = run_audit()
    print(json.dumps(rows, indent=2, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
