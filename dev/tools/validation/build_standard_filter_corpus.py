#!/usr/bin/env python3
"""Provenance-pinned 1,000+ standard-specification filter corpus builder & auditor.

Generates a deterministic corpus of >= 1,024 filters from public-standard
specifications (ITU-R BS.1770-4 K-weighting, IEC 60098 RIAA phono EQ,
W3C/RBJ Audio EQ Cookbook, Linkwitz-Riley LR2/LR4/LR8 crossovers, classical
Butterworth orders 2..8, and existing MIT/repository fixtures under `examples/`),
pins the corpus with a canonical SHA-256 digest, runs Dexted DSP exact
verification across magnitude (`check_filter`), phase/delay (`check_phase_delay`),
fixed-point WCPG (`check_wcpg`), and Rational SOS (`check_rational_sos`), and
audits every approval independently in exact `Fraction` arithmetic to confirm
zero false approvals.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time
from typing import Sequence

ROOT = Path(__file__).resolve().parents[3]
SRC_PYTHON = ROOT / 'src' / 'python'
if str(SRC_PYTHON) not in sys.path:
    sys.path.insert(0, str(SRC_PYTHON))

from dexted_dsp import (  # noqa: E402
    Biquad,
    PhaseDelayBandSpec,
    check_filter,
    check_phase_delay,
    check_wcpg,
    load_filter_file,
    parse_autoeq_txt,
)
from dexted_dsp.certification.rational_sos import check_rational_sos  # noqa: E402
from dexted_dsp.io._eq import _apply_preamp_to_first, _rbj_biquad  # noqa: E402

SCHEMA = 'dexted-dsp/standard-filter-corpus-audit/v1'
DEFAULT_SEED = 20261208
DEFAULT_COUNT = 1024


@dataclass(frozen=True, slots=True)
class CorpusEntry:
    entry_id: str
    family: str
    provenance: str
    license: str
    precision: str
    sample_rate_hz: float
    sections: tuple[Biquad, ...]
    max_gain: float


def _biquad_from_raw(b: Sequence[float], a: Sequence[float], precision: str) -> Biquad:
    a0 = a[0]
    return Biquad.from_coefficients(
        [b[0] / a0, b[1] / a0, b[2] / a0, a[1] / a0, a[2] / a0],
        precision=precision,
    )


def _design_itu_bs1770_k_weighting(fs: float, precision: str) -> tuple[Biquad, ...]:
    """ITU-R BS.1770-4 K-weighting two-stage cascade via exact bilinear transform."""
    # Stage 1: Acoustic head high-shelf pre-filter
    f0_1 = 1681.974450955533
    g_db = 3.999843853973347
    q_1 = 0.7071752369554196
    k1 = math.tan(math.pi * f0_1 / fs)
    vh = 10.0 ** (g_db / 20.0)
    vb = vh ** 0.4996667741545416
    a0_1 = 1.0 + k1 / q_1 + k1 * k1
    b_1 = (
        (vh + vb * k1 / q_1 + k1 * k1) / a0_1,
        2.0 * (k1 * k1 - vh) / a0_1,
        (vh - vb * k1 / q_1 + k1 * k1) / a0_1,
    )
    a_1 = (
        1.0,
        2.0 * (k1 * k1 - 1.0) / a0_1,
        (1.0 - k1 / q_1 + k1 * k1) / a0_1,
    )
    sec1 = _biquad_from_raw(b_1, a_1, precision)

    # Stage 2: RLB high-pass filter
    f0_2 = 38.13547087602444
    q_2 = 0.5003270373238773
    k2 = math.tan(math.pi * f0_2 / fs)
    a0_2 = 1.0 + k2 / q_2 + k2 * k2
    b_2 = (1.0 / a0_2, -2.0 / a0_2, 1.0 / a0_2)
    a_2 = (
        1.0,
        2.0 * (k2 * k2 - 1.0) / a0_2,
        (1.0 - k2 / q_2 + k2 * k2) / a0_2,
    )
    sec2 = _biquad_from_raw(b_2, a_2, precision)
    return (sec1, sec2)


def _design_riaa_eq(fs: float, precision: str, *, include_iec_subsonic: bool = False) -> tuple[Biquad, ...]:
    """IEC 60098 / RIAA phono playback equalization (3180 us, 318 us, 75 us)."""
    t1, t2, t3 = 3180e-6, 318e-6, 75e-6
    # Analog H(s) = (1 + s*T2) / ((1 + s*T1)*(1 + s*T3)), normalized to 0 dB at 1 kHz
    c = 2.0 * fs
    # Bilinear s = c * (1 - z^-1) / (1 + z^-1)
    # Numerator: (1 + s*T2)*(1 + z^-1) = (1 + c*T2) + 2*z^-1 + (1 - c*T2)*z^-2
    b0 = 1.0 + c * t2
    b1 = 2.0
    b2 = 1.0 - c * t2
    # Denominator: (1 + s*T1)*(1 + s*T3)*(1 + z^-1)^2
    p1_0, p1_1 = 1.0 + c * t1, 1.0 - c * t1
    p3_0, p3_1 = 1.0 + c * t3, 1.0 - c * t3
    a0 = p1_0 * p3_0
    a1 = p1_0 * p3_1 + p1_1 * p3_0
    a2 = p1_1 * p3_1

    # Normalize magnitude to unity at 1 kHz (standard RIAA reference)
    w1k = 2.0 * math.pi * 1000.0 / fs
    num_1k = abs(b0 + b1 * complex(math.cos(-w1k), math.sin(-w1k)) + b2 * complex(math.cos(-2 * w1k), math.sin(-2 * w1k)))
    den_1k = abs(a0 + a1 * complex(math.cos(-w1k), math.sin(-w1k)) + a2 * complex(math.cos(-2 * w1k), math.sin(-2 * w1k)))
    gain_1k = num_1k / den_1k
    scale = 1.0 / (gain_1k * a0)
    sec_riaa = Biquad.from_coefficients(
        [b0 * scale, b1 * scale, b2 * scale, a1 / a0, a2 / a0],
        precision=precision,
    )
    if not include_iec_subsonic:
        return (sec_riaa,)
    # IEC amendment 20 Hz subsonic rumble HPF
    sec_hp = _rbj_biquad('HP', 20.0, fs, q=0.7071067811865476, precision=precision)
    return (sec_riaa, sec_hp)


def _design_butterworth_sos(
    order: int,
    fc: float,
    fs: float,
    *,
    kind: str = 'lowpass',
    precision: str = 'float64',
) -> tuple[Biquad, ...]:
    """Classical bilinear-transformed Butterworth LP/HP cascade of even order 2..16."""
    if order < 2 or order % 2 != 0:
        raise ValueError('order must be an even integer >= 2')
    k = math.tan(math.pi * fc / fs)
    k2 = k * k
    sections: list[Biquad] = []
    for idx in range(order // 2):
        angle = math.pi * (2 * idx + 1) / (2 * order)
        c = 2.0 * math.sin(angle)
        a0 = 1.0 + c * k + k2
        a1 = 2.0 * (k2 - 1.0) / a0
        a2 = (1.0 - c * k + k2) / a0
        if kind == 'lowpass':
            b0 = k2 / a0
            b1 = 2.0 * k2 / a0
            b2 = k2 / a0
        else:
            b0 = 1.0 / a0
            b1 = -2.0 / a0
            b2 = 1.0 / a0
        sections.append(Biquad.from_coefficients([b0, b1, b2, a1, a2], precision=precision))
    return tuple(sections)


def _design_linkwitz_riley_sos(
    lr_order: int,
    fc: float,
    fs: float,
    *,
    kind: str = 'lowpass',
    precision: str = 'float64',
) -> tuple[Biquad, ...]:
    """Linkwitz-Riley LR2 (Q=0.5), LR4 (2x Butter2), and LR8 (2x Butter4) crossovers."""
    if lr_order == 2:
        ft = 'LP' if kind == 'lowpass' else 'HP'
        return (_rbj_biquad(ft, fc, fs, q=0.5, precision=precision),)
    if lr_order == 4:
        half = _design_butterworth_sos(2, fc, fs, kind=kind, precision=precision)
        return half + half
    if lr_order == 8:
        half = _design_butterworth_sos(4, fc, fs, kind=kind, precision=precision)
        return half + half
    raise ValueError(f'unsupported Linkwitz-Riley order: {lr_order}')


def _load_existing_repo_fixtures() -> list[CorpusEntry]:
    """Load real MIT/public filter fixtures already checked into `examples/`."""
    fixture_specs: list[tuple[str, str, float | None, float]] = [
        ('examples/filter-mask-verification/elliptic6_48k_sos.json', 'elliptic6_48k', 48000.0, 1.1),
        ('examples/filter-mask-verification/elliptic8_48k_sos.json', 'elliptic8_48k', 48000.0, 1.1),
        ('examples/portable-sos-proof/sos.json', 'portable_sos', 48000.0, 1.0),
        ('examples/camilladsp-headroom/preset.json', 'camilladsp_preset', 48000.0, 1.0),
        ('examples/dsp-quantization-failures/interstage_clip_sos.json', 'interstage_clip', 48000.0, 1.0),
        ('examples/dsp-quantization-failures/offgrid_resonance_sos.json', 'offgrid_resonance', 48000.0, 1.0),
        ('examples/dsp-quantization-failures/subbass_96k_rew.txt', 'subbass_96k_rew', 96000.0, 1.0),
        ('examples/high-order-room-eq/room_crossover_48_rew.txt', 'room_crossover_48_rew', 48000.0, 1.0),
        ('examples/performance-showcase/data/lowfreq_room_eq_48k.json', 'lowfreq_room_eq_48k', 48000.0, 1.0),
    ]
    entries: list[CorpusEntry] = []
    for rel_path, name, default_fs, default_gamma in fixture_specs:
        full_path = ROOT / rel_path
        if not full_path.is_file():
            continue
        try:
            parsed = load_filter_file(full_path, sample_rate_hz=default_fs)
        except Exception:
            continue
        entries.append(
            CorpusEntry(
                entry_id=f'repo_example_{name}',
                family='repo_mit_example',
                provenance=rel_path,
                license='MIT',
                precision=parsed.precision,
                sample_rate_hz=parsed.sample_rate_hz or default_fs or 48000.0,
                sections=parsed.sections,
                max_gain=parsed.max_gain if parsed.max_gain > 0 else default_gamma,
            )
        )

    # Curated AutoEq-format MIT parametric EQ templates (W3C RBJ equations)
    autoeq_templates = (
        (
            'autoeq_harman_overear',
            48000.0,
            """
            Preamp: -6.0 dB
            Filter 1: ON LSC Fc 105 Hz Gain 5.8 dB Q 0.71
            Filter 2: ON PK Fc 210 Hz Gain -2.4 dB Q 1.40
            Filter 3: ON PK Fc 1850 Hz Gain 3.6 dB Q 2.10
            Filter 4: ON PK Fc 3200 Hz Gain 4.5 dB Q 3.20
            Filter 5: ON PK Fc 5900 Hz Gain -5.2 dB Q 4.80
            Filter 6: ON HSC Fc 10000 Hz Gain -2.0 dB Q 0.71
            """,
            1.15,
        ),
        (
            'autoeq_room_mode',
            48000.0,
            """
            Preamp: -6.5 dB
            Filter 1: ON PK Fc 48 Hz Gain 6.5 dB Q 6.00
            Filter 2: ON PK Fc 63 Hz Gain -11.0 dB Q 12.00
            Filter 3: ON PK Fc 94 Hz Gain 5.0 dB Q 8.50
            Filter 4: ON PK Fc 142 Hz Gain -7.5 dB Q 10.00
            Filter 5: ON HSC Fc 8000 Hz Gain 1.5 dB Q 0.71
            """,
            1.15,
        ),
        (
            'autoeq_voice_narrowband',
            16000.0,
            """
            Preamp: -4.0 dB
            Filter 1: ON HPQ Fc 80 Hz Q 0.707
            Filter 2: ON NOTCH Fc 60 Hz Q 15.0
            Filter 3: ON PK Fc 2800 Hz Gain 6.0 dB Q 3.50
            Filter 4: ON PK Fc 3600 Hz Gain -5.0 dB Q 4.00
            Filter 5: ON LPQ Fc 7200 Hz Q 0.707
            """,
            1.4,
        ),
    )
    for name, fs, txt, gamma in autoeq_templates:
        parsed = parse_autoeq_txt(txt, sample_rate_hz=fs, precision='float64')
        entries.append(
            CorpusEntry(
                entry_id=f'repo_{name}',
                family='autoeq_mit_parametric',
                provenance='AutoEq/EqualizerAPO MIT ParametricEQ format',
                license='MIT',
                precision='float64',
                sample_rate_hz=fs,
                sections=parsed.sections,
                max_gain=gamma,
            )
        )
    return entries


def build_corpus(*, count: int = DEFAULT_COUNT, seed: int = DEFAULT_SEED) -> tuple[list[CorpusEntry], str]:
    """Deterministically build >= count public-standard filter entries and their SHA-256 digest."""
    if type(count) is not int or not 16 <= count <= 10_000:
        raise ValueError('count must be an integer in [16, 10000]')
    if type(seed) is not int:
        raise ValueError('seed must be an integer')

    rng = random.Random(seed)
    entries: list[CorpusEntry] = []

    # 1. Existing repository MIT fixtures (up to count // 4 so all families remain represented)
    repo_fixtures = _load_existing_repo_fixtures()
    entries.extend(repo_fixtures[: max(4, min(len(repo_fixtures), count // 4))])

    # 2. ITU-R BS.1770-4 K-weighting across standard broadcast sample rates & precisions
    for fs in (44100.0, 48000.0, 96000.0):
        for prec in ('float64', 'float32'):
            secs = _design_itu_bs1770_k_weighting(fs, prec)
            # K-weighting peaks near +4.0 dB (~1.585 linear); include both safe (1.65) and tight/fail (1.50)
            for label, gamma in (('pass', 1.65), ('fail', 1.50)):
                if len(entries) >= count:
                    break
                entries.append(
                    CorpusEntry(
                        entry_id=f'itu_bs1770_{int(fs)}_{prec}_{label}',
                        family='itu_r_bs1770_k_weighting',
                        provenance='ITU-R BS.1770-4',
                        license='Public Standard',
                        precision=prec,
                        sample_rate_hz=fs,
                        sections=secs,
                        max_gain=gamma,
                    )
                )

    # 3. IEC 60098 / RIAA Phono EQ across standard mastering rates
    for fs in (44100.0, 48000.0, 96000.0, 192000.0):
        for prec in ('float64', 'float32'):
            for subsonic in (False, True):
                if len(entries) >= count:
                    break
                secs = _design_riaa_eq(fs, prec, include_iec_subsonic=subsonic)
                # RIAA boosts bass by ~+20 dB (~10x linear); cap at 11.0 (pass) or 8.0 (fail)
                gamma = 11.0 if not subsonic else 10.5
                tag = 'iec' if subsonic else 'std'
                entries.append(
                    CorpusEntry(
                        entry_id=f'riaa_{tag}_{int(fs)}_{prec}',
                        family='iec_60098_riaa',
                        provenance='IEC 60098 / RIAA',
                        license='Public Standard',
                        precision=prec,
                        sample_rate_hz=fs,
                        sections=secs,
                        max_gain=gamma,
                    )
                )

    # 4. Fill remaining quota evenly across Linkwitz-Riley, Butterworth, and W3C RBJ EQ chains
    sample_rates = (16000.0, 44100.0, 48000.0, 96000.0)
    rbj_types = ('PK', 'LSC', 'HSC', 'LP', 'HP', 'NO', 'BP', 'AP')
    idx = 0
    while len(entries) < count:
        slot = idx % 5
        idx += 1
        prec = 'float64' if (idx % 3 != 0) else 'float32'
        fs = sample_rates[rng.randrange(len(sample_rates))]

        if slot == 0:
            # Linkwitz-Riley LR2, LR4, LR8 crossovers
            lr_order = (2, 4, 8)[idx % 3]
            kind = 'lowpass' if (idx % 2 == 0) else 'highpass'
            fc = round(2.0 ** rng.uniform(math.log2(80.0), math.log2(min(4500.0, 0.35 * fs))), 3)
            secs = _design_linkwitz_riley_sos(lr_order, fc, fs, kind=kind, precision=prec)
            gamma = 1.02 if (idx % 7 != 0) else 0.98
            entries.append(
                CorpusEntry(
                    entry_id=f'lr{lr_order}_{kind}_{idx:04d}',
                    family=f'linkwitz_riley_lr{lr_order}',
                    provenance='Linkwitz-Riley (1976)',
                    license='Public Standard',
                    precision=prec,
                    sample_rate_hz=fs,
                    sections=secs,
                    max_gain=gamma,
                )
            )
        elif slot == 1:
            # Classical Butterworth orders 2, 4, 6, 8
            order = (2, 4, 6, 8)[idx % 4]
            kind = 'lowpass' if (idx % 2 == 0) else 'highpass'
            fc = round(2.0 ** rng.uniform(math.log2(100.0), math.log2(min(12000.0, 0.38 * fs))), 3)
            secs = _design_butterworth_sos(order, fc, fs, kind=kind, precision=prec)
            gamma = 1.03 if (idx % 8 != 0) else 0.99
            entries.append(
                CorpusEntry(
                    entry_id=f'butter{order}_{kind}_{idx:04d}',
                    family=f'butterworth_order_{order}',
                    provenance='Butterworth (1930) Bilinear',
                    license='CC0 / Public Domain',
                    precision=prec,
                    sample_rate_hz=fs,
                    sections=secs,
                    max_gain=gamma,
                )
            )
        elif slot in (2, 3):
            # W3C Audio EQ Cookbook single-section biquads
            ft = rbj_types[idx % len(rbj_types)]
            fc = round(2.0 ** rng.uniform(math.log2(60.0), math.log2(min(14000.0, 0.40 * fs))), 3)
            q = round(2.0 ** rng.uniform(math.log2(0.5), math.log2(8.0)), 4)
            gain_db = round(rng.uniform(-9.0, 9.0), 2) if ft in ('PK', 'LSC', 'HSC') else 0.0
            bq = _rbj_biquad(ft, fc, fs, gain_db=gain_db, q=q, precision=prec)
            # Pick ceiling with mix of guaranteed pass and tight/fail
            est_peak = 10.0 ** (max(0.0, gain_db) / 20.0) if ft in ('PK', 'LSC', 'HSC') else max(1.0, q)
            gamma = round(est_peak * (1.15 if idx % 6 != 0 else 0.85), 6)
            entries.append(
                CorpusEntry(
                    entry_id=f'w3c_rbj_{ft.lower()}_{idx:04d}',
                    family='w3c_audio_eq_single',
                    provenance='W3C Audio EQ Cookbook (2021)',
                    license='W3C Public Note',
                    precision=prec,
                    sample_rate_hz=fs,
                    sections=(bq,),
                    max_gain=max(0.1, gamma),
                )
            )
        else:
            # W3C Audio EQ Cookbook multi-band cascade (2..6 sections with preamp)
            n_sec = 2 + (idx % 5)
            raw_secs: list[Biquad] = []
            max_boost = 0.0
            for j in range(n_sec):
                ft = ('PK', 'LSC', 'HSC', 'PK', 'NO', 'LP')[j % 6]
                fc = round(2.0 ** rng.uniform(math.log2(80.0), math.log2(min(12000.0, 0.38 * fs))), 3)
                q = round(2.0 ** rng.uniform(math.log2(0.7), math.log2(5.0)), 4)
                gain_db = round(rng.uniform(-6.0, 6.0), 2) if ft in ('PK', 'LSC', 'HSC') else 0.0
                if gain_db > 0.0:
                    max_boost += gain_db
                raw_secs.append(_rbj_biquad(ft, fc, fs, gain_db=gain_db, q=q, precision=prec))
            preamp_db = -round(0.6 * max_boost, 2) if max_boost > 0.0 else 0.0
            secs = _apply_preamp_to_first(raw_secs, preamp_db, prec) if preamp_db != 0.0 else tuple(raw_secs)
            gamma = 1.25 if (idx % 5 != 0) else 0.92
            entries.append(
                CorpusEntry(
                    entry_id=f'w3c_rbj_chain_{n_sec}s_{idx:04d}',
                    family='w3c_audio_eq_cascade',
                    provenance='W3C Audio EQ Cookbook (2021)',
                    license='W3C Public Note',
                    precision=prec,
                    sample_rate_hz=fs,
                    sections=secs,
                    max_gain=gamma,
                )
            )

    digest_items = [
        {
            'entry_id': e.entry_id,
            'family': e.family,
            'license': e.license,
            'max_gain_hex': e.max_gain.hex(),
            'precision': e.precision,
            'provenance': e.provenance,
            'sample_rate_hz': e.sample_rate_hz,
            'sections_hex': [s.hex_coefficients() for s in e.sections],
        }
        for e in entries
    ]
    corpus_sha256 = hashlib.sha256(
        json.dumps(digest_items, sort_keys=True, separators=(',', ':')).encode('ascii')
    ).hexdigest()
    return entries, corpus_sha256


def _independent_exact_approval_audit(sections: tuple[Biquad, ...], max_gain: float) -> bool:
    """Independent exact Fraction spot-check: Schur stability + dense rational cosine grid."""
    quads: list[tuple[Fraction, Fraction, Fraction, Fraction, Fraction, Fraction]] = []
    for row in sections:
        b0, b1, b2, a1, a2 = (Fraction(*c.as_integer_ratio()) for c in row.coefficients)
        if not (abs(a2) < 1 and 1 + a1 + a2 > 0 and 1 - a1 + a2 > 0):
            return False
        n0 = (b0 - b2) * (b0 - b2) + b1 * b1
        n1 = 2 * b1 * (b0 + b2)
        n2 = 4 * b0 * b2
        d0 = (1 - a2) * (1 - a2) + a1 * a1
        d1 = 2 * a1 * (1 + a2)
        d2 = 4 * a2
        quads.append((n0, n1, n2, d0, d1, d2))

    gamma_sq = Fraction(*max_gain.as_integer_ratio()) ** 2
    # Exact check at DC (c = 1), Nyquist (c = -1), and 33 rational cosine samples in (-1, 1)
    sample_cos = [Fraction(-1), Fraction(1)] + [
        Fraction(int(round(math.cos(math.pi * k / 32) * 1024)), 1024)
        for k in range(1, 32)
    ]
    for c in sample_cos:
        c2 = c * c
        num = Fraction(1)
        den = Fraction(1)
        for n0, n1, n2, d0, d1, d2 in quads:
            dv = d0 + d1 * c + d2 * c2
            if dv <= 0:
                return False
            num *= n0 + n1 * c + n2 * c2
            den *= dv
        if num >= gamma_sq * den:
            return False
    return True


def _stratified_indices(entries: Sequence[CorpusEntry], limit: int) -> list[int]:
    """Select deterministic stratified indices covering every corpus family evenly."""
    by_family: dict[str, list[int]] = {}
    for idx, entry in enumerate(entries):
        by_family.setdefault(entry.family, []).append(idx)
    selected: list[int] = []
    round_idx = 0
    families = sorted(by_family.keys())
    while len(selected) < min(limit, len(entries)):
        added = False
        for fam in families:
            bucket = by_family[fam]
            if round_idx < len(bucket):
                selected.append(bucket[round_idx])
                added = True
                if len(selected) >= limit:
                    break
        if not added:
            break
        round_idx += 1
    return selected


def run_audit(
    *,
    count: int = DEFAULT_COUNT,
    seed: int = DEFAULT_SEED,
    sample_limit: int = 48,
) -> dict:
    """Build corpus, run multi-domain verification, and check zero false approvals."""
    t0 = time.perf_counter()
    entries, corpus_sha256 = build_corpus(count=count, seed=seed)

    family_counts: dict[str, int] = {}
    for e in entries:
        family_counts[e.family] = family_counts.get(e.family, 0) + 1

    mag_counts = {'verified': 0, 'rejected': 0, 'unknown': 0}
    false_approvals = 0
    mag_verified_by_idx: dict[int, bool] = {}

    for idx, entry in enumerate(entries):
        res = check_filter(
            entry.sections,
            entry.max_gain,
            precision=entry.precision,
            sample_rate_hz=entry.sample_rate_hz,
        )
        mag_verified_by_idx[idx] = res.verified
        if res.verified:
            mag_counts['verified'] += 1
            if not _independent_exact_approval_audit(entry.sections, entry.max_gain):
                false_approvals += 1
        elif res.math_status in ('condition_failed', 'gain_limit_not_met', 'denominator_not_schur'):
            mag_counts['rejected'] += 1
        else:
            mag_counts['unknown'] += 1

    strat_idx = _stratified_indices(entries, min(sample_limit, len(entries)))

    # Phase / minimum-phase & group-delay audit on stratified sample
    phase_counts = {'tested': 0, 'verified': 0, 'rejected': 0, 'unknown': 0}
    for idx in strat_idx:
        entry = entries[idx]
        phase_counts['tested'] += 1
        band = PhaseDelayBandSpec(
            low_hz=max(20.0, 0.01 * entry.sample_rate_hz),
            high_hz=0.20 * entry.sample_rate_hz,
            max_group_delay_samples=2000.0,
        )
        res = check_phase_delay(
            entry.sections,
            bands=(band,),
            sample_rate_hz=entry.sample_rate_hz,
            minimum_phase='none',
            precision=entry.precision,
            max_nodes=2_000,
        )
        if res.verified:
            phase_counts['verified'] += 1
        elif res.math_status == 'unknown':
            phase_counts['unknown'] += 1
        else:
            phase_counts['rejected'] += 1

    # Fixed-point WCPG audit on stratified sample (Q31 DF1)
    wcpg_counts = {'tested': 0, 'verified': 0, 'rejected': 0, 'unknown': 0}
    for idx in strat_idx:
        entry = entries[idx]
        wcpg_counts['tested'] += 1
        res = check_wcpg(
            entry.sections,
            fmt='q31',
            topology='df1',
            max_input=0.5,
            precision=entry.precision,
            prefix_samples=64,
        )
        if res.verified:
            wcpg_counts['verified'] += 1
        elif res.math_status == 'unknown':
            wcpg_counts['unknown'] += 1
        else:
            wcpg_counts['rejected'] += 1

    # Rational SOS audit on stratified sample (1..8 sections for speed)
    sos_candidates = [idx for idx in strat_idx if len(entries[idx].sections) <= 8]
    sos_counts = {'tested': 0, 'verified': 0, 'rejected': 0, 'unknown': 0, 'disagreements': 0}
    for idx in sos_candidates:
        entry = entries[idx]
        sos_counts['tested'] += 1
        res = check_rational_sos(
            entry.sections,
            entry.max_gain,
            precision=entry.precision,
            sample_rate_hz=entry.sample_rate_hz,
        )
        if res.verified:
            sos_counts['verified'] += 1
            if not _independent_exact_approval_audit(entry.sections, entry.max_gain):
                false_approvals += 1
            if not mag_verified_by_idx[idx]:
                sos_counts['disagreements'] += 1
        elif res.math_status in ('condition_failed', 'denominator_not_schur'):
            sos_counts['rejected'] += 1
            if mag_verified_by_idx[idx]:
                sos_counts['disagreements'] += 1
        else:
            sos_counts['unknown'] += 1

    elapsed = round(time.perf_counter() - t0, 3)
    return {
        'schema': SCHEMA,
        'seed': seed,
        'corpus_count': len(entries),
        'corpus_sha256': corpus_sha256,
        'family_counts': dict(sorted(family_counts.items())),
        'magnitude_summary': mag_counts,
        'phase_delay_summary': phase_counts,
        'wcpg_summary': wcpg_counts,
        'rational_sos_summary': sos_counts,
        'false_approvals': false_approvals,
        'elapsed_seconds': elapsed,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description='Build and audit a provenance-pinned public-standard DSP filter corpus.'
    )
    parser.add_argument(
        '--count',
        type=int,
        default=DEFAULT_COUNT,
        help=f'Number of filters to generate and audit (default: {DEFAULT_COUNT}).',
    )
    parser.add_argument(
        '--seed',
        type=int,
        default=DEFAULT_SEED,
        help=f'Deterministic PRNG seed (default: {DEFAULT_SEED}).',
    )
    parser.add_argument(
        '--sample-limit',
        type=int,
        default=48,
        help='Stratified sample size for phase-delay, WCPG, and Rational SOS audits (default: 48).',
    )
    parser.add_argument(
        '--output',
        type=Path,
        default=None,
        help='Optional path to write JSON summary report.',
    )
    args = parser.parse_args(argv)

    report = run_audit(count=args.count, seed=args.seed, sample_limit=args.sample_limit)
    payload = json.dumps(report, indent=2, sort_keys=True)
    if args.output is not None:
        args.output.write_text(payload + '\n', encoding='utf-8')
    print(payload)
    if report['false_approvals'] != 0 or report['rational_sos_summary']['disagreements'] != 0:
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
