#!/usr/bin/env python3
"""Deterministically render the hidden-peak vs sampled-grid SVG figure.

Uses exact represented binary32 coefficients from `dexted_dsp.io.demo.hidden_peak_demo`
and standard-library math only, so the asset can be regenerated or byte-checked offline.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT / "src" / "python") not in sys.path:
    sys.path.insert(0, str(ROOT / "src" / "python"))

from dexted_dsp.io.demo import hidden_peak_demo  # noqa: E402
from dexted_dsp.filters.model import Biquad  # noqa: E402

DEFAULT_OUTPUT = ROOT / "docs" / "project" / "assets" / "hidden-peak-vs-grid.svg"


def _mag(biquad: Biquad, omega: float) -> float:
    b0, b1, b2 = biquad.b
    _, a1, a2 = biquad.a
    c1, s1 = math.cos(omega), -math.sin(omega)
    c2, s2 = math.cos(2.0 * omega), -math.sin(2.0 * omega)
    nr = b0 + b1 * c1 + b2 * c2
    ni = b1 * s1 + b2 * s2
    dr = 1.0 + a1 * c1 + a2 * c2
    di = a1 * s1 + a2 * s2
    return math.hypot(nr, ni) / math.hypot(dr, di)


def render_svg() -> str:
    demo = hidden_peak_demo(grid_size=1024)
    alpha = 2.0 ** -14
    flt = Biquad.from_coefficients([alpha, 0.0, -alpha, 0.0, 1.0 - alpha], precision="float32")

    # Zoom window around omega = pi/2: [pi/2 - 0.008, pi/2 + 0.008] radians
    center = 0.5 * math.pi
    half_span = 0.0065
    w_min = center - half_span
    w_max = center + half_span

    # Plot box geometry inside 920 x 340 viewBox
    px0, py0, pw, ph = 84.0, 68.0, 500.0, 212.0
    y_max = 2.2

    def x_of(w: float) -> float:
        return px0 + (w - w_min) / (w_max - w_min) * pw

    def y_of(g: float) -> float:
        clamped = max(0.0, min(y_max, g))
        return py0 + ph - (clamped / y_max) * ph

    # Dense exact curve for visual rendering around the resonance
    curve_pts: list[str] = []
    n_dense = 480
    for i in range(n_dense + 1):
        u = (i / n_dense) * 2.0 - 1.0
        # Concentrate points near center so the narrow peak is faithfully drawn
        warped = math.copysign(abs(u) ** 2.2, u)
        w = center + warped * half_span
        g = _mag(flt, w)
        curve_pts.append(f"{x_of(w):.2f},{y_of(g):.2f}")

    # Actual 1,024-point inclusive grid samples falling inside [w_min, w_max]
    grid_n = 1024
    grid_circles: list[str] = []
    grid_poly: list[str] = []
    for j in range(grid_n):
        w = math.pi * j / (grid_n - 1)
        if w_min <= w <= w_max:
            g = _mag(flt, w)
            gx, gy = x_of(w), y_of(g)
            grid_poly.append(f"{gx:.2f},{gy:.2f}")
            grid_circles.append(
                f'  <circle cx="{gx:.2f}" cy="{gy:.2f}" r="4.5" fill="#0f766e" stroke="#ffffff" stroke-width="1.5"/>'
            )

    y_cap = y_of(1.0)
    y_peak = y_of(2.0)
    y_zero = y_of(0.0)
    x_center = x_of(center)
    sampled_peak = demo["grid"]["estimated_max_gain"]

    lines = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="340" viewBox="0 0 920 340" role="img" aria-labelledby="hp-title hp-desc">',
        '  <title id="hp-title">Sampled frequency grid versus exact whole-band IIR verification</title>',
        f'  <desc id="hp-desc">Zoom around omega = pi/2 for the binary32 hidden-peak biquad. A 1,024-point uniform grid reports a maximum gain of {sampled_peak:.5f} below the 1.0 ceiling, whereas the true continuous-frequency gain reaches 2.00000 and Dexted DSP rejects it.</desc>',
        '  <rect x="1" y="1" width="918" height="338" rx="16" fill="#f8fafc" stroke="#cbd5e1"/>',
        '  <text x="28" y="34" font-family="Arial, Helvetica, sans-serif" font-size="18" font-weight="700" fill="#0f172a">Why sampled frequency grids miss high-Q IIR peaks (zoom around ω = π/2)</text>',
        '  <text x="28" y="53" font-family="Arial, Helvetica, sans-serif" font-size="12.5" fill="#475569">Constructed binary32 biquad from `python -m dexted_dsp demo hidden-peak` · strict linear ceiling γ = 1.0</text>',
        f'  <rect x="{px0:.0f}" y="{py0:.0f}" width="{pw:.0f}" height="{ph:.0f}" rx="8" fill="#ffffff" stroke="#cbd5e1"/>',
        f'  <line x1="{px0:.0f}" y1="{y_of(1.5):.2f}" x2="{px0 + pw:.0f}" y2="{y_of(1.5):.2f}" stroke="#f1f5f9" stroke-width="1"/>',
        f'  <line x1="{px0:.0f}" y1="{y_of(0.5):.2f}" x2="{px0 + pw:.0f}" y2="{y_of(0.5):.2f}" stroke="#f1f5f9" stroke-width="1"/>',
        f'  <line x1="{x_center:.2f}" y1="{py0:.0f}" x2="{x_center:.2f}" y2="{y_zero:.2f}" stroke="#fee2e2" stroke-width="1.5"/>',
        f'  <line x1="{px0:.0f}" y1="{y_cap:.2f}" x2="{px0 + pw:.0f}" y2="{y_cap:.2f}" stroke="#dc2626" stroke-width="1.6" stroke-dasharray="6,4"/>',
        f'  <text x="{px0 + 8:.0f}" y="{y_cap - 6:.2f}" font-family="Arial, Helvetica, sans-serif" font-size="11.5" font-weight="700" fill="#dc2626">Strict gain ceiling γ = 1.00 (0.00 dB)</text>',
        f'  <polyline fill="none" stroke="#1d4ed8" stroke-width="2.4" stroke-linejoin="round" points="{" ".join(curve_pts)}"/>',
        f'  <polyline fill="none" stroke="#0f766e" stroke-width="1.5" stroke-dasharray="3,3" points="{" ".join(grid_poly)}"/>',
        *grid_circles,
        f'  <circle cx="{x_center:.2f}" cy="{y_peak:.2f}" r="5" fill="#dc2626" stroke="#ffffff" stroke-width="1.5"/>',
        f'  <text x="{x_center + 10:.2f}" y="{y_peak + 4:.2f}" font-family="Arial, Helvetica, sans-serif" font-size="12" font-weight="700" fill="#b91c1c">True peak = 2.00 (+6.02 dB)</text>',
        f'  <text x="{px0 - 8:.0f}" y="{y_of(2.0) + 4:.2f}" font-family="monospace" font-size="11" fill="#475569" text-anchor="end">2.0</text>',
        f'  <text x="{px0 - 8:.0f}" y="{y_cap + 4:.2f}" font-family="monospace" font-size="11" fill="#dc2626" text-anchor="end">1.0</text>',
        f'  <text x="{px0 - 8:.0f}" y="{y_zero + 4:.2f}" font-family="monospace" font-size="11" fill="#475569" text-anchor="end">0.0</text>',
        f'  <text x="{px0:.0f}" y="{y_zero + 20:.2f}" font-family="monospace" font-size="11" fill="#475569" text-anchor="start">π/2 − 0.0065 rad</text>',
        f'  <text x="{x_center:.2f}" y="{y_zero + 20:.2f}" font-family="monospace" font-size="11" font-weight="700" fill="#0f172a" text-anchor="middle">ω = π/2 (12 kHz @ 48 kHz)</text>',
        f'  <text x="{px0 + pw:.0f}" y="{y_zero + 20:.2f}" font-family="monospace" font-size="11" fill="#475569" text-anchor="end">π/2 + 0.0065 rad</text>',
        '  <text x="28" y="324" font-family="Arial, Helvetica, sans-serif" font-size="11.5" fill="#64748b">Blue curve: continuous |H(e^iω)| of represented binary32 coefficients · Teal dots: adjacent 1,024-point grid bins (j = 510..513)</text>',
        '  <rect x="606" y="68" width="286" height="98" rx="10" fill="#f0fdf4" stroke="#86efac"/>',
        '  <text x="622" y="92" font-family="monospace" font-size="11.5" font-weight="700" fill="#0f766e">1,024-POINT SAMPLED GRID</text>',
        f'  <text x="622" y="116" font-family="Arial, Helvetica, sans-serif" font-size="20" font-weight="700" fill="#0f172a">Peak = {sampled_peak:.5f}</text>',
        '  <text x="622" y="137" font-family="Arial, Helvetica, sans-serif" font-size="12.5" fill="#334155">Straddles ω = π/2 between bins 511 &amp; 512.</text>',
        '  <text x="622" y="155" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="700" fill="#b45309">Result: FALSE PASS (&lt; 1.0)</text>',
        '  <rect x="606" y="182" width="286" height="98" rx="10" fill="#fef2f2" stroke="#fca5a5"/>',
        '  <text x="622" y="206" font-family="monospace" font-size="11.5" font-weight="700" fill="#b91c1c">DEXTED DSP EXACT CHECK</text>',
        '  <text x="622" y="230" font-family="Arial, Helvetica, sans-serif" font-size="20" font-weight="700" fill="#0f172a">Peak = 2.00000</text>',
        '  <text x="622" y="251" font-family="Arial, Helvetica, sans-serif" font-size="12.5" fill="#334155">Exact polynomial decision on [−1, 1].</text>',
        '  <text x="622" y="269" font-family="Arial, Helvetica, sans-serif" font-size="12.5" font-weight="700" fill="#b91c1c">Result: REJECTED (exit 1)</text>',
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
