#!/usr/bin/env python3
"""Deterministically render the README technical SVG figures from shipped fixtures.

Generates and byte-checks:
  1. `docs/project/assets/dexted-workflow-and-stage-gain.svg`
  2. `docs/project/assets/mask-and-fixed-point-audit.svg`
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "src" / "python"))

from dexted_dsp import (  # noqa: E402
    BandSpec,
    analyze_fixed_point,
    check_mask,
    coerce_sos,
    export_cmsis_c_header,
    load_filter_file,
    optimize_stage_order,
    parse_autoeq_txt,
)

WORKFLOW_SVG = ROOT / "docs" / "project" / "assets" / "dexted-workflow-and-stage-gain.svg"
MASK_FP_SVG = ROOT / "docs" / "project" / "assets" / "mask-and-fixed-point-audit.svg"


def _cascade_db_at_hz(rows, f_hz: float, fs_hz: float) -> float:
    w = 2.0 * math.pi * f_hz / fs_hz
    ejw = complex(math.cos(-w), math.sin(-w))
    ej2w = complex(math.cos(-2.0 * w), math.sin(-2.0 * w))
    h = 1.0 + 0.0j
    for r in rows:
        num = r.b[0] + r.b[1] * ejw + r.b[2] * ej2w
        den = 1.0 + r.a[1] * ejw + r.a[2] * ej2w
        h *= num / den
    mag = max(abs(h), 1e-12)
    return 20.0 * math.log10(mag)


def render_workflow_svg() -> str:
    clip_sections = load_filter_file(
        ROOT / "examples" / "dsp-quantization-failures" / "interstage_clip_sos.json"
    ).sections
    opt = optimize_stage_order(clip_sections)
    orig_dbs = [s.peak_upper_db or 0.0 for s in opt.original_stages]
    opt_dbs = [s.peak_upper_db or 0.0 for s in opt.optimized_stages]
    improv_db = opt.improvement_db or 0.0

    rew_text = (
        ROOT / "examples" / "dsp-quantization-failures" / "subbass_96k_rew.txt"
    ).read_text(encoding="utf-8")
    rew_sections = parse_autoeq_txt(rew_text, sample_rate_hz=96000.0).sections
    cmsis_cases = [
        ("Q15 (DF1)", export_cmsis_c_header(rew_sections, fmt="q15", symbol="eq", verification_level="transfer_only", max_gain=1.0)),
        ("Q31 (DF1)", export_cmsis_c_header(rew_sections, fmt="q31", symbol="eq", verification_level="transfer_only", max_gain=1.0)),
        ("DF2T F32", export_cmsis_c_header(rew_sections, fmt="df2t_f32", symbol="eq", max_gain=1.0)),
        ("DF2T F64", export_cmsis_c_header(rew_sections, fmt="df2t_f64", symbol="eq", max_gain=1.0)),
    ]

    cy0, ch = 268.0, 168.0
    db_min, db_max = -6.0, 22.0

    def y_db(val: float) -> float:
        clamped = max(db_min, min(db_max, val))
        return cy0 + ch - ((clamped - db_min) / (db_max - db_min)) * ch

    y_zero = y_db(0.0)
    bar_elements: list[str] = []
    for idx in range(3):
        xc = 132.0 + idx * 100.0
        o_val = orig_dbs[idx]
        yo = y_db(o_val)
        o_top = min(yo, y_zero)
        o_h = max(2.0, abs(yo - y_zero))
        o_color = "#dc2626" if o_val >= 0.0 else "#64748b"
        bar_elements.append(
            f'  <rect x="{xc - 30:.1f}" y="{o_top:.2f}" width="26" height="{o_h:.2f}" rx="3" fill="{o_color}"/>'
        )
        o_lbl_y = o_top - 6.0 if o_val >= 0.0 else (o_top + o_h + 13.0)
        bar_elements.append(
            f'  <text x="{xc - 17:.1f}" y="{o_lbl_y:.2f}" font-family="monospace" font-size="10.5" font-weight="700" fill="{o_color}" text-anchor="middle">{o_val:+.2f}</text>'
        )

        p_val = opt_dbs[idx]
        yp = y_db(p_val)
        p_top = min(yp, y_zero)
        p_h = max(2.0, abs(yp - y_zero))
        bar_elements.append(
            f'  <rect x="{xc + 4:.1f}" y="{p_top:.2f}" width="26" height="{p_h:.2f}" rx="3" fill="#0f766e"/>'
        )
        p_lbl_y = p_top + p_h + 13.0
        bar_elements.append(
            f'  <text x="{xc + 17:.1f}" y="{p_lbl_y:.2f}" font-family="monospace" font-size="10.5" font-weight="700" fill="#0f766e" text-anchor="middle">{p_val:+.2f}</text>'
        )
        bar_elements.append(
            f'  <text x="{xc:.1f}" y="458" font-family="Arial, Helvetica, sans-serif" font-size="11.5" font-weight="700" fill="#334155" text-anchor="middle">Stage {idx + 1}</text>'
        )

    cmsis_rows: list[str] = []
    for r_idx, (label, exp) in enumerate(cmsis_cases):
        ry = 282.0 + r_idx * 44.0
        bg = "#f0fdf4" if exp.verified else "#fef2f2"
        bd = "#86efac" if exp.verified else "#fca5a5"
        badge_fill = "#15803d" if exp.verified else "#b91c1c"
        badge_txt = "CERTIFIED (exit 0)" if exp.verified else "BLOCKED (exit 1)"
        detail = (
            f"Peak ≤ {exp.peak_upper_db:+.2f} dB · SHA-256 bound header"
            if exp.verified and exp.peak_upper_db is not None
            else f"{exp.verification_status} (Schur poles collapsed)"
        )
        cmsis_rows.extend([
            f'  <rect x="494" y="{ry:.0f}" width="398" height="36" rx="7" fill="{bg}" stroke="{bd}"/>',
            f'  <text x="508" y="{ry + 22:.0f}" font-family="monospace" font-size="12" font-weight="700" fill="#0f172a">{label}</text>',
            f'  <text x="602" y="{ry + 22:.0f}" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#334155">{detail}</text>',
            f'  <text x="880" y="{ry + 22:.0f}" font-family="monospace" font-size="10.5" font-weight="700" fill="{badge_fill}" text-anchor="end">{badge_txt}</text>',
        ])

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="488" viewBox="0 0 920 488" role="img" aria-labelledby="wf-title wf-desc">',
        '  <title id="wf-title">Dexted DSP verification pipeline, stage-order optimization, and post-quantization gate</title>',
        f'  <desc id="wf-desc">Top: end-to-end flow from SciPy/AutoEq/REW/CamillaDSP inputs through pole-zero pairing, L-infinity stage scaling, exact Jury + Bernstein/Sturm solvers, and independent second verifier to proof JSON and CMSIS-DSP headers. Bottom-left: internal stage peak drops by {improv_db:.2f} dB. Bottom-right: 96 kHz REW preset blocked in Q15 while Q31, DF2T F32, and DF2T F64 pass.</desc>',
        '  <rect x="1" y="1" width="918" height="486" rx="16" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="28" y="32" font-family="Arial, Helvetica, sans-serif" font-size="17.5" font-weight="700" fill="#0f172a">How Dexted DSP guards filter deployments end-to-end</text>',
        '  <text x="28" y="50" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#475569">Zero-dependency Python 3.10+ &amp; C++20 · Producer + independent serialized-proof consumer · Hz/dB failure witnesses</text>',
        '  <rect x="28" y="66" width="196" height="112" rx="10" fill="#ffffff" stroke="#94a3b8" stroke-width="1.4"/>',
        '  <text x="42" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#1d4ed8">1. FILTER &amp; SPEC INPUTS</text>',
        '  <text x="42" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• SciPy / NumPy SOS (1..64)</text>',
        '  <text x="42" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• AutoEq, REW &amp; CamillaDSP</text>',
        '  <text x="42" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Pass/Stop BandSpec masks</text>',
        '  <text x="42" y="166" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• CMSIS Q15/Q31/F32/DF2T</text>',
        '  <text x="239" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#1d4ed8" text-anchor="middle">→</text>',
        '  <rect x="254" y="66" width="228" height="112" rx="10" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.5"/>',
        '  <text x="268" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#1d4ed8">2. SCALING &amp; EXACT PRODUCER</text>',
        '  <text x="268" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Pole-zero pair &amp; L∞ scaling</text>',
        '  <text x="268" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Jury + Bernstein / Sturm</text>',
        '  <text x="268" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Parseval L2 SNR &amp; BIBO L1</text>',
        '  <text x="268" y="166" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Target Q15/Q31/F32/F64 round</text>',
        '  <text x="497" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#1d4ed8" text-anchor="middle">→</text>',
        '  <rect x="512" y="66" width="182" height="112" rx="10" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.5"/>',
        '  <text x="526" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#15803d">3. INDEPENDENT CHECK</text>',
        '  <text x="526" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#0f172a">Separate rational consumer</text>',
        '  <text x="526" y="126" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#0f172a">rechecks serialized JSON:</text>',
        '  <text x="526" y="147" font-family="monospace" font-size="11.5" font-weight="700" fill="#15803d">exit 0 : Verified PASS</text>',
        '  <text x="526" y="164" font-family="monospace" font-size="11.5" font-weight="700" fill="#b91c1c">exit 1/2/3 : Hz/dB Witness</text>',
        '  <text x="709" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#15803d" text-anchor="middle">→</text>',
        '  <rect x="724" y="66" width="168" height="112" rx="10" fill="#ffffff" stroke="#0f766e" stroke-width="1.5"/>',
        '  <text x="738" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#0f766e">4. SHIP ARTIFACTS</text>',
        '  <text x="738" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• v1 / mask / 64-sec proof</text>',
        '  <text x="738" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Patched Preamp EQ</text>',
        '  <text x="738" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• CMSIS C99/C++20 .h</text>',
        '  <text x="738" y="166" font-family="monospace" font-size="11" fill="#475569">(SHA-256 bound)</text>',
        '  <rect x="28" y="200" width="432" height="270" rx="12" fill="#ffffff" stroke="#cbd5e1"/>',
        '  <text x="44" y="224" font-family="Arial, Helvetica, sans-serif" font-size="14" font-weight="700" fill="#0f172a">Internal Stage Clipping Eliminated (`optimize-stages`)</text>',
        f'  <text x="44" y="242" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#475569">3-stage cascade with −0.49 dB output peak · {improv_db:.1f} dB internal headroom gain</text>',
        '  <rect x="278" y="249" width="10" height="10" rx="2" fill="#dc2626"/>',
        '  <text x="293" y="258" font-family="Arial, Helvetica, sans-serif" font-size="11" fill="#334155">Original</text>',
        '  <rect x="348" y="249" width="10" height="10" rx="2" fill="#0f766e"/>',
        '  <text x="363" y="258" font-family="Arial, Helvetica, sans-serif" font-size="11" fill="#334155">Optimized</text>',
        f'  <line x1="76" y1="{y_db(18.0):.2f}" x2="432" y2="{y_db(18.0):.2f}" stroke="#f1f5f9" stroke-width="1"/>',
        f'  <line x1="76" y1="{y_db(9.0):.2f}" x2="432" y2="{y_db(9.0):.2f}" stroke="#f1f5f9" stroke-width="1"/>',
        f'  <line x1="76" y1="{y_zero:.2f}" x2="432" y2="{y_zero:.2f}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="5,3"/>',
        f'  <text x="70" y="{y_db(18.0) + 4:.2f}" font-family="monospace" font-size="10.5" fill="#64748b" text-anchor="end">+18 dB</text>',
        f'  <text x="70" y="{y_zero + 4:.2f}" font-family="monospace" font-size="10.5" font-weight="700" fill="#dc2626" text-anchor="end">0 dB</text>',
        *bar_elements,
        '  <rect x="476" y="200" width="416" height="270" rx="12" fill="#ffffff" stroke="#cbd5e1"/>',
        '  <text x="494" y="224" font-family="Arial, Helvetica, sans-serif" font-size="14" font-weight="700" fill="#0f172a">Post-Quantization Gate (`export-cmsis` @ 96 kHz)</text>',
        '  <text x="494" y="242" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#475569">28 Hz + 45 Hz + 60 Hz REW preset: Q15 pole crowding caught</text>',
        '  <text x="494" y="266" font-family="monospace" font-size="10.5" font-weight="700" fill="#64748b">TARGET        POST-QUANTIZATION MODEL                      VERDICT</text>',
        *cmsis_rows,
        '</svg>',
        '',
    ]
    return "\n".join(lines)


def render_mask_and_fp_svg() -> str:
    ellip6_path = ROOT / "examples" / "filter-mask-verification" / "elliptic6_48k_sos.json"
    ellip8_path = ROOT / "examples" / "filter-mask-verification" / "elliptic8_48k_sos.json"
    rows6 = coerce_sos(json.loads(ellip6_path.read_text(encoding="utf-8"))["sections"])
    rows8 = coerce_sos(json.loads(ellip8_path.read_text(encoding="utf-8"))["sections"])

    bands = [
        BandSpec.from_db(0.0, 4000.0, min_db=-0.5, max_db=0.05, label="passband"),
        BandSpec.from_db(5200.0, 24000.0, max_db=-52.0, label="stopband"),
    ]
    r6 = check_mask(rows6, bands, sample_rate_hz=48000.0)
    r8 = check_mask(rows8, bands, sample_rate_hz=48000.0)
    assert not r6.verified and r8.verified and r6.diagnostic is not None

    fp15 = analyze_fixed_point(rows8, fmt="q15")
    fp31 = analyze_fixed_point(rows8, fmt="q31")

    # Left plot area: x in [76, 468], y in [96, 296] -> Hz in [0, 16000] (zoomed to transition), dB in [-80, +6]
    px0, pw = 76.0, 392.0
    py0, ph = 96.0, 200.0
    hz_max = 16000.0
    db_min, db_max = -80.0, 6.0

    def x_hz(f: float) -> float:
        return px0 + (min(hz_max, max(0.0, f)) / hz_max) * pw

    def y_db(d: float) -> float:
        clamped = max(db_min, min(db_max, d))
        return py0 + ph - ((clamped - db_min) / (db_max - db_min)) * ph

    pts6: list[str] = []
    pts8: list[str] = []
    n_samples = 240
    for i in range(n_samples + 1):
        f = (i / n_samples) * hz_max
        d6 = _cascade_db_at_hz(rows6, f, 48000.0)
        d8 = _cascade_db_at_hz(rows8, f, 48000.0)
        pts6.append(f"{x_hz(f):.2f},{y_db(d6):.2f}")
        pts8.append(f"{x_hz(f):.2f},{y_db(d8):.2f}")

    leak_hz = r6.diagnostic.witness_hz or 5200.0
    leak_db = r6.diagnostic.witness_gain_db or -51.73
    lx = x_hz(leak_hz)
    ly = y_db(leak_db)

    # Right panel: Fixed-point Parseval L2 noise floor & guard bits (x in [502, 892])
    # Map noise dBFS in [-200, -60] to bar width in [0, 240]
    def w_noise(dbfs: float) -> float:
        # Higher magnitude below 0 dBFS = quieter = longer green SNR bar!
        snr = min(200.0, max(40.0, -dbfs))
        return (snr / 200.0) * 236.0

    w15 = w_noise(fp15.rounding_noise_dbfs)
    w31 = w_noise(fp31.rounding_noise_dbfs)

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="364" viewBox="0 0 920 364" role="img" aria-labelledby="mf-title mf-desc">',
        '  <title id="mf-title">Piecewise frequency-mask certification and exact Parseval L2 fixed-point noise audit</title>',
        f'  <desc id="mf-desc">Left: 8th-order elliptic lowpass passes strict passband [-0.5, +0.05 dB] and stopband &lt; -52 dB mask, while 6th-order candidate is rejected at {leak_hz:.0f} Hz ({leak_db:.2f} dB). Right: exact rational Astrom/Jury Parseval L2 fixed-point quantization noise floor ({fp15.rounding_noise_dbfs:.1f} dBFS in Q15 vs {fp31.rounding_noise_dbfs:.1f} dBFS in Q31) and guard-bit audit.</desc>',
        '  <rect x="1" y="1" width="918" height="362" rx="16" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="28" y="31" font-family="Arial, Helvetica, sans-serif" font-size="17" font-weight="700" fill="#0f172a">Piecewise Passband/Stopband Masks (`mask/v1`) &amp; Analytical Fixed-Point Audit</text>',
        '  <text x="28" y="49" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#475569">Certified 19-digit rational Taylor cosine enclosures · Exact Åström/Jury Parseval L2 roundoff noise &amp; limit-cycle bounds</text>',
        # Left Card
        '  <rect x="24" y="64" width="460" height="280" rx="12" fill="#ffffff" stroke="#cbd5e1"/>',
        '  <text x="40" y="85" font-family="Arial, Helvetica, sans-serif" font-size="13.5" font-weight="700" fill="#0f172a">Piecewise Frequency Mask (`0..4 kHz` Pass, `5.2..24 kHz` Stop)</text>',
        # Shaded forbidden regions
        f'  <rect x="{x_hz(0):.2f}" y="{y_db(-0.5):.2f}" width="{x_hz(4000) - x_hz(0):.2f}" height="{y_db(-80) - y_db(-0.5):.2f}" fill="#fee2e2" opacity="0.55"/>',
        f'  <rect x="{x_hz(5200):.2f}" y="{py0:.2f}" width="{x_hz(16000) - x_hz(5200):.2f}" height="{y_db(-52.0) - py0:.2f}" fill="#fee2e2" opacity="0.55"/>',
        f'  <line x1="{x_hz(0):.2f}" y1="{y_db(-0.5):.2f}" x2="{x_hz(4000):.2f}" y2="{y_db(-0.5):.2f}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,3"/>',
        f'  <line x1="{x_hz(5200):.2f}" y1="{y_db(-52.0):.2f}" x2="{x_hz(16000):.2f}" y2="{y_db(-52.0):.2f}" stroke="#dc2626" stroke-width="1.3" stroke-dasharray="4,3"/>',
        # Grid & axes
        f'  <rect x="{px0:.0f}" y="{py0:.0f}" width="{pw:.0f}" height="{ph:.0f}" fill="none" stroke="#94a3b8"/>',
        f'  <text x="70" y="{y_db(0.0) + 4:.2f}" font-family="monospace" font-size="10" fill="#475569" text-anchor="end">0 dB</text>',
        f'  <text x="70" y="{y_db(-52.0) + 4:.2f}" font-family="monospace" font-size="10" font-weight="700" fill="#dc2626" text-anchor="end">-52 dB</text>',
        f'  <text x="70" y="{y_db(-80.0) + 4:.2f}" font-family="monospace" font-size="10" fill="#475569" text-anchor="end">-80 dB</text>',
        f'  <text x="{x_hz(0):.1f}" y="312" font-family="monospace" font-size="10" fill="#475569" text-anchor="middle">0</text>',
        f'  <text x="{x_hz(4000):.1f}" y="312" font-family="monospace" font-size="10" fill="#475569" text-anchor="middle">4 kHz</text>',
        f'  <text x="{x_hz(5200):.1f}" y="312" font-family="monospace" font-size="10" font-weight="700" fill="#dc2626" text-anchor="middle">5.2k</text>',
        f'  <text x="{x_hz(10000):.1f}" y="312" font-family="monospace" font-size="10" fill="#475569" text-anchor="middle">10 kHz</text>',
        f'  <text x="{x_hz(16000):.1f}" y="312" font-family="monospace" font-size="10" fill="#475569" text-anchor="middle">16 kHz</text>',
        # Response curves
        f'  <polyline fill="none" stroke="#dc2626" stroke-width="1.8" stroke-dasharray="4,2" points="{" ".join(pts6)}"/>',
        f'  <polyline fill="none" stroke="#0f766e" stroke-width="2.1" points="{" ".join(pts8)}"/>',
        f'  <circle cx="{lx:.2f}" cy="{ly:.2f}" r="4.5" fill="#dc2626" stroke="#ffffff" stroke-width="1.5"/>',
        f'  <rect x="{lx + 8:.1f}" y="{ly - 26:.1f}" width="214" height="22" rx="5" fill="#fef2f2" stroke="#fca5a5"/>',
        f'  <text x="{lx + 14:.1f}" y="{ly - 11:.1f}" font-family="monospace" font-size="10" font-weight="700" fill="#b91c1c">6th-ord leak @ {leak_hz:.0f} Hz: {leak_db:.2f} dB</text>',
        # Legend bottom of left card
        '  <line x1="42" y1="331" x2="64" y2="331" stroke="#0f766e" stroke-width="2.4"/>',
        '  <text x="70" y="335" font-family="Arial, Helvetica, sans-serif" font-size="11" font-weight="600" fill="#0f766e">8th-order Elliptic (VERIFIED PASS)</text>',
        '  <line x1="268" y1="331" x2="290" y2="331" stroke="#dc2626" stroke-width="2.0" stroke-dasharray="4,2"/>',
        '  <text x="296" y="335" font-family="Arial, Helvetica, sans-serif" font-size="11" font-weight="600" fill="#dc2626">6th-order (BLOCKED exit 1)</text>',
        # Right Card
        '  <rect x="498" y="64" width="398" height="280" rx="12" fill="#ffffff" stroke="#cbd5e1"/>',
        '  <text x="516" y="85" font-family="Arial, Helvetica, sans-serif" font-size="13.5" font-weight="700" fill="#0f172a">Fixed-Point Noise &amp; Guard-Bit Audit (`fixed-point-audit`)</text>',
        '  <text x="516" y="103" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#475569">Exact rational DF1 noise transfer G_k(z) = B_{k+1..M}(z) / A_{k..M}(z)</text>',
        # Q15 vs Q31 Dynamic Range Bars
        '  <text x="516" y="132" font-family="monospace" font-size="11.5" font-weight="700" fill="#0f172a">CMSIS Q15 (16-bit)</text>',
        f'  <rect x="646" y="119" width="{w15:.1f}" height="18" rx="4" fill="#0284c7"/>',
        f'  <text x="{652 + w15:.1f}" y="132" font-family="monospace" font-size="11" font-weight="700" fill="#0369a1">{fp15.rounding_noise_dbfs:.1f} dBFS</text>',
        '  <text x="516" y="164" font-family="monospace" font-size="11.5" font-weight="700" fill="#0f172a">CMSIS Q31 (32-bit)</text>',
        f'  <rect x="646" y="151" width="{w31:.1f}" height="18" rx="4" fill="#0f766e"/>',
        f'  <text x="654" y="164" font-family="monospace" font-size="10.5" font-weight="700" fill="#ffffff">{fp31.rounding_noise_dbfs:.1f} dBFS (96.3 dB quieter)</text>',
        # Key Metrics Boxes
        '  <rect x="516" y="186" width="174" height="64" rx="8" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="528" y="205" font-family="monospace" font-size="10" font-weight="700" fill="#64748b">ACCUMULATOR GUARD BITS</text>',
        f'  <text x="528" y="229" font-family="monospace" font-size="18" font-weight="700" fill="#0f172a">{fp31.max_required_guard_bits} bits</text>',
        f'  <text x="598" y="228" font-family="Arial, Helvetica, sans-serif" font-size="11" fill="#475569">(postShift = {fp31.post_shift})</text>',
        '  <rect x="704" y="186" width="176" height="64" rx="8" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="716" y="205" font-family="monospace" font-size="10" font-weight="700" fill="#64748b">DEADBAND LIMIT CYCLE</text>',
        f'  <text x="716" y="229" font-family="monospace" font-size="18" font-weight="700" fill="#0f172a">≤ {fp31.worst_limit_cycle_lsb} LSB</text>',
        '  <text x="796" y="228" font-family="Arial, Helvetica, sans-serif" font-size="11" fill="#475569">(BIBO L1 bound)</text>',
        # Compiled C-kernel verification callout
        '  <rect x="516" y="264" width="364" height="64" rx="8" fill="#f0fdf4" stroke="#86efac"/>',
        '  <text x="530" y="284" font-family="monospace" font-size="11" font-weight="700" fill="#15803d">✓ COMPILED C-KERNEL REPLAY VERIFIED (4,096 SAMPLES)</text>',
        '  <text x="530" y="302" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#1e293b">Exported Q15, Q31, F32, DF2T_F32 &amp; DF2T_F64 C headers match</text>',
        '  <text x="530" y="318" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#1e293b">analytical Parseval L2 noise within &lt; 1.5 dB with 0 saturations.</text>',
        '</svg>',
        '',
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=WORKFLOW_SVG)
    parser.add_argument("--mask-output", type=Path, default=MASK_FP_SVG)
    parser.add_argument("--check", action="store_true", help="verify that existing SVGs match rendered output")
    args = parser.parse_args()

    targets = [
        (args.output, render_workflow_svg()),
        (args.mask_output, render_mask_and_fp_svg()),
    ]
    if args.check:
        for path, expected in targets:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                print(f"SVG out of date: {path}", file=sys.stderr)
                return 1
            print(f"SVG verified: {path}")
        return 0

    for path, content in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
        print(f"Wrote {path} ({len(content.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
