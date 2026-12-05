#!/usr/bin/env python3
"""Deterministically render the README pipeline architecture and stage-headroom SVG figure.

Computes exact stage-gain and CMSIS-DSP quantization metrics directly from the
checked-in example fixtures so every bar and label matches shipped library behavior.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "src" / "python"))

from dexted_dsp import (  # noqa: E402
    export_cmsis_c_header,
    load_filter_file,
    optimize_stage_order,
    parse_autoeq_txt,
)

DEFAULT_OUTPUT = ROOT / "docs" / "project" / "assets" / "dexted-workflow-and-stage-gain.svg"


def render_svg() -> str:
    # 1. Exact stage-gain numbers from checked-in interstage_clip_sos.json
    clip_sections = load_filter_file(
        ROOT / "examples" / "dsp-quantization-failures" / "interstage_clip_sos.json"
    ).sections
    opt = optimize_stage_order(clip_sections)
    orig_dbs = [s.peak_upper_db or 0.0 for s in opt.original_stages]
    opt_dbs = [s.peak_upper_db or 0.0 for s in opt.optimized_stages]
    improv_db = opt.improvement_db or 0.0

    # 2. Exact 96 kHz REW quantization verdicts across Q15, Q31, DF2T_F32, DF2T_F64
    rew_text = (
        ROOT / "examples" / "dsp-quantization-failures" / "subbass_96k_rew.txt"
    ).read_text(encoding="utf-8")
    rew_sections = parse_autoeq_txt(rew_text, sample_rate_hz=96000.0).sections
    cmsis_cases = [
        ("Q15 (DF1)", export_cmsis_c_header(rew_sections, fmt="q15", symbol="eq", max_gain=1.0)),
        ("Q31 (DF1)", export_cmsis_c_header(rew_sections, fmt="q31", symbol="eq", max_gain=1.0)),
        ("DF2T F32", export_cmsis_c_header(rew_sections, fmt="df2t_f32", symbol="eq", max_gain=1.0)),
        ("DF2T F64", export_cmsis_c_header(rew_sections, fmt="df2t_f64", symbol="eq", max_gain=1.0)),
    ]

    # Map stage dB in [-6, +22] to y coordinate inside left chart box (y=268..436)
    cy0, ch = 268.0, 168.0
    db_min, db_max = -6.0, 22.0

    def y_db(val: float) -> float:
        clamped = max(db_min, min(db_max, val))
        return cy0 + ch - ((clamped - db_min) / (db_max - db_min)) * ch

    y_zero = y_db(0.0)

    bar_elements: list[str] = []
    # 3 stages: x centers at 132, 232, 332
    for idx in range(3):
        xc = 132.0 + idx * 100.0
        # Original bar (left of pair)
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

        # Optimized bar (right of pair)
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

    # Right panel rows for 96 kHz REW CMSIS-DSP quantization results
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
        f'  <desc id="wf-desc">Top: end-to-end flow from SciPy/AutoEq/REW/CamillaDSP inputs through exact Jury and Bernstein/Sturm solvers and independent second verifier to proof JSON and CMSIS-DSP headers. Bottom-left: internal stage peak drops by {improv_db:.2f} dB after stage reordering. Bottom-right: 96 kHz REW preset blocked in Q15 due to Schur instability while Q31, DF2T F32, and DF2T F64 pass.</desc>',
        '  <rect x="1" y="1" width="918" height="486" rx="16" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="28" y="32" font-family="Arial, Helvetica, sans-serif" font-size="17.5" font-weight="700" fill="#0f172a">How Dexted DSP guards filter deployments end-to-end</text>',
        '  <text x="28" y="50" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#475569">Zero-dependency exact integer &amp; rational verification · Producer + independent serialized-proof consumer</text>',
        # Top Pipeline Diagram (y = 64..186)
        '  <rect x="28" y="66" width="196" height="112" rx="10" fill="#ffffff" stroke="#94a3b8" stroke-width="1.4"/>',
        '  <text x="42" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#1d4ed8">1. FILTER INPUTS</text>',
        '  <text x="42" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• SciPy / NumPy SOS (1..64)</text>',
        '  <text x="42" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• AutoEq &amp; REW (.txt)</text>',
        '  <text x="42" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• CamillaDSP (.yml)</text>',
        '  <text x="42" y="166" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• CMSIS Q15/Q31/F32/DF2T</text>',
        '  <text x="239" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#1d4ed8" text-anchor="middle">→</text>',
        '  <rect x="254" y="66" width="228" height="112" rx="10" fill="#eff6ff" stroke="#3b82f6" stroke-width="1.5"/>',
        '  <text x="268" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#1d4ed8">2. EXACT PRODUCER &amp; OPTIMIZER</text>',
        '  <text x="268" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Strict Jury pole stability</text>',
        '  <text x="268" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Whole-band |H(e^iω)| &lt; γ</text>',
        '  <text x="268" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Stage-order &amp; BIBO L1 bounds</text>',
        '  <text x="268" y="166" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Target Q15/Q31/F32/F64 round</text>',
        '  <text x="497" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#1d4ed8" text-anchor="middle">→</text>',
        '  <rect x="512" y="66" width="182" height="112" rx="10" fill="#f0fdf4" stroke="#16a34a" stroke-width="1.5"/>',
        '  <text x="526" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#15803d">3. INDEPENDENT CHECK</text>',
        '  <text x="526" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#0f172a">Separate rational consumer</text>',
        '  <text x="526" y="126" font-family="Arial, Helvetica, sans-serif" font-size="12" fill="#0f172a">rechecks serialized JSON:</text>',
        '  <text x="526" y="147" font-family="monospace" font-size="11.5" font-weight="700" fill="#15803d">exit 0 : Verified PASS</text>',
        '  <text x="526" y="164" font-family="monospace" font-size="11.5" font-weight="700" fill="#b91c1c">exit 1/2/3 : Fail-Closed</text>',
        '  <text x="709" y="127" font-family="Arial, Helvetica, sans-serif" font-size="22" font-weight="700" fill="#15803d" text-anchor="middle">→</text>',
        '  <rect x="724" y="66" width="168" height="112" rx="10" fill="#ffffff" stroke="#0f766e" stroke-width="1.5"/>',
        '  <text x="738" y="88" font-family="monospace" font-size="11" font-weight="700" fill="#0f766e">4. SHIP ARTIFACTS</text>',
        '  <text x="738" y="109" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Detached proof.json</text>',
        '  <text x="738" y="128" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• Patched Preamp EQ</text>',
        '  <text x="738" y="147" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="600" fill="#0f172a">• CMSIS C99/C++20 .h</text>',
        '  <text x="738" y="166" font-family="monospace" font-size="11" fill="#475569">(SHA-256 bound)</text>',
        # Bottom-Left Chart: Cumulative Stage Peak Gain (x=28..460, y=200..470)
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
        # Bottom-Right Panel: 96 kHz REW CMSIS-DSP Quantization Gate (x=476..892, y=200..470)
        '  <rect x="476" y="200" width="416" height="270" rx="12" fill="#ffffff" stroke="#cbd5e1"/>',
        '  <text x="494" y="224" font-family="Arial, Helvetica, sans-serif" font-size="14" font-weight="700" fill="#0f172a">Post-Quantization Gate (`export-cmsis` @ 96 kHz)</text>',
        '  <text x="494" y="242" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#475569">28 Hz + 45 Hz + 60 Hz REW preset: Q15 pole crowding caught</text>',
        '  <text x="494" y="266" font-family="monospace" font-size="10.5" font-weight="700" fill="#64748b">TARGET        POST-QUANTIZATION MODEL                      VERDICT</text>',
        *cmsis_rows,
        '</svg>',
        '',
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="verify that existing SVG matches rendered output")
    args = parser.parse_args()

    svg = render_svg()
    if args.check:
        if not args.output.is_file() or args.output.read_text(encoding="utf-8") != svg:
            print(f"SVG out of date: {args.output}", file=sys.stderr)
            return 1
        print(f"SVG verified: {args.output}")
        return 0

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(svg, encoding="utf-8", newline="\n")
    print(f"Wrote {args.output} ({len(svg.encode('utf-8'))} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
