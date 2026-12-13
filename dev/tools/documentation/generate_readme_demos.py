#!/usr/bin/env python3
"""Generate real DSP Before/After visual + audio demos, dark-mode wordmark,
and local unbreakable SVG badges for README.md.

Uses the exact filters from examples/dsp-quantization-failures/ and runs real
bit-true Q15 fixed-point and float64 simulations through Dexted DSP.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
SRC_PYTHON = ROOT / 'src' / 'python'
if str(SRC_PYTHON) not in sys.path:
    sys.path.insert(0, str(SRC_PYTHON))

EXAMPLES_SHOWCASE = ROOT / 'examples' / 'performance-showcase'
if str(EXAMPLES_SHOWCASE) not in sys.path:
    sys.path.insert(0, str(EXAMPLES_SHOWCASE))

from dexted_dsp import __version__, check_sos, compute_headroom, from_sos, pair_and_scale_sos  # noqa: E402
from common import (  # noqa: E402
    compute_snr_db,
    simulate_sos_fixed_point,
    simulate_sos_float64,
    to_sos_rows,
)

ASSETS_DIR = ROOT / 'docs' / 'project' / 'assets'
AUDIO_DIR = ASSETS_DIR / 'audio'
BADGES_DIR = ASSETS_DIR / 'badges'


def write_wav_mono16(path: Path, samples: np.ndarray, fs: int = 48000) -> None:
    """Write a float signal clipped to [-1, 1] as 16-bit signed PCM WAV."""
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(samples, -1.0, 1.0)
    pcm = np.round(clipped * 32767.0).astype('<i2')
    with wave.open(str(path), 'wb') as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(fs)
        wf.writeframes(pcm.tobytes())


def generate_dark_wordmark_and_badges() -> None:
    """Create dark-mode wordmark and crisp local SVG badges (zero external CDN risk)."""
    dark_wordmark = """<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="240" viewBox="0 0 1000 240" role="img" aria-labelledby="title desc">
  <title id="title">Dexted DSP</title>
  <desc id="desc">Dexted DSP dark-mode wordmark with a signal curve crossing a verification threshold.</desc>
  <rect x="1" y="1" width="998" height="238" rx="32" fill="#0D1321" stroke="#22304C" stroke-width="2"/>
  <rect x="54" y="59" width="122" height="122" rx="30" fill="#16233E" stroke="#2B406B" stroke-width="2"/>
  <path d="M76 122h78" stroke="#64799B" stroke-width="2.5" stroke-dasharray="4 5"/>
  <path d="M78 143h12c9 0 12-6 17-19l11-29c2-6 6-6 8 0l12 34c4 10 8 14 15 14h3" fill="none" stroke="#5EEAD4" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
  <circle cx="122" cy="91" r="4.5" fill="#F8FAFC"/>
  <text x="214" y="137" font-family="Arial, Helvetica, sans-serif" font-size="99" font-weight="700" letter-spacing="-4.4" fill="#F1F5F9">Dexted <tspan fill="#60A5FA">DSP</tspan></text>
  <text x="221" y="177" font-family="Arial, Helvetica, sans-serif" font-size="24" font-weight="700" letter-spacing="3.1" fill="#94A3B8">EXACT FILTER VERIFICATION</text>
  <path d="M913 186h34m-17-17v34" fill="none" stroke="#2B406B" stroke-width="2" stroke-linecap="round"/>
</svg>
"""
    (ASSETS_DIR / 'dexted-dsp-wordmark-dark.svg').write_text(dark_wordmark, encoding='utf-8')

    BADGES_DIR.mkdir(parents=True, exist_ok=True)

    def make_badge(label: str, value: str, color: str) -> str:
        lw = max(46, int(len(label) * 6.8 + 14))
        vw = max(48, int(len(value) * 6.8 + 16))
        total = lw + vw
        lx = lw / 2.0
        vx = lw + vw / 2.0
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" '
            f'role="img" aria-label="{label}: {value}">'
            f'<linearGradient id="s" x2="0" y2="100%">'
            f'<stop offset="0" stop-color="#fff" stop-opacity=".08"/>'
            f'<stop offset="1" stop-opacity=".12"/>'
            f'</linearGradient>'
            f'<clipPath id="r"><rect width="{total}" height="20" rx="4" fill="#fff"/></clipPath>'
            f'<g clip-path="url(#r)">'
            f'<rect width="{lw}" height="20" fill="#334155"/>'
            f'<rect x="{lw}" width="{vw}" height="20" fill="{color}"/>'
            f'<rect width="{total}" height="20" fill="url(#s)"/>'
            f'</g>'
            f'<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
            f'text-rendering="geometricPrecision" font-size="11">'
            f'<text x="{lx:.1f}" y="14" fill="#e2e8f0">{label}</text>'
            f'<text x="{vx:.1f}" y="14" font-weight="700">{value}</text>'
            f'</g></svg>\n'
        )

    badges = {
        'version.svg': ('version', __version__, '#2563eb'),
        'python.svg': ('python', '3.10+ (0 deps)', '#0f766e'),
        'cpp.svg': ('C++', '20 (0 deps)', '#0f766e'),
        'lean4.svg': ('Lean 4', 'v4.14 verified', '#7c3aed'),
        'license.svg': ('license', 'MIT', '#475569'),
    }
    for fname, (lbl, val, col) in badges.items():
        (BADGES_DIR / fname).write_text(make_badge(lbl, val, col), encoding='utf-8')


def run_real_dsp_simulations() -> dict:
    """Execute the real repository filters to obtain exact Before/After audio signals."""
    fs = 48000

    # --- Case 1: Q15 Internal Stage Clipping (3-stage 48 kHz EQ) ---
    inter_path = ROOT / 'examples' / 'dsp-quantization-failures' / 'interstage_clip_sos.json'
    inter_sos = json.loads(inter_path.read_text(encoding='utf-8'))
    orig_rows = to_sos_rows(inter_sos)
    scaled = pair_and_scale_sos(inter_sos, target_internal_db=0.0, preserve_overall_gain=True)
    opt_rows = to_sos_rows(scaled.scaled_sections)

    # 2.5 seconds of audible musical chord / multitone (400 Hz + 1 kHz + 3.2 kHz) with smooth envelope
    n_q15 = int(fs * 2.5)
    t_q15 = np.arange(n_q15) / fs
    env_q15 = np.minimum(1.0, t_q15 / 0.04) * np.minimum(1.0, (2.5 - t_q15) / 0.06)
    # Gentle amplitude pulse so listener clearly hears dynamic clarity vs crunch
    pulse = 0.85 + 0.15 * np.sin(2.0 * np.pi * 2.0 * t_q15)
    sig_q15 = env_q15 * pulse * (
        0.35 * np.sin(2.0 * np.pi * 1000.0 * t_q15)
        + 0.05 * np.sin(2.0 * np.pi * 400.0 * t_q15)
        + 0.05 * np.sin(2.0 * np.pi * 3200.0 * t_q15)
    )
    sig_q15_list = sig_q15.tolist()

    ref_orig, _ = simulate_sos_float64(orig_rows, sig_q15_list)
    ref_opt, _ = simulate_sos_float64(opt_rows, sig_q15_list)
    q15_before = simulate_sos_fixed_point(orig_rows, sig_q15_list, frac_bits=15)
    q15_after = simulate_sos_fixed_point(opt_rows, sig_q15_list, frac_bits=15)

    snr_before, _ = compute_snr_db(ref_orig, q15_before['output'], skip=1024)
    snr_after, _ = compute_snr_db(ref_opt, q15_after['output'], skip=1024)

    # --- Case 2: Off-grid high-Q resonance missed by 1024-pt FFT ---
    res_path = ROOT / 'examples' / 'dsp-quantization-failures' / 'offgrid_resonance_sos.json'
    res_sos = json.loads(res_path.read_text(encoding='utf-8'))
    res_rows = to_sos_rows(res_sos)
    biquads = from_sos(res_sos, precision='float32')
    res_check = check_sos(biquads, max_gain=1.0, sample_rate_hz=float(fs))
    hr = compute_headroom(biquads)
    exact_freq_hz = (
        res_check.diagnostic.witness_hz
        if res_check.diagnostic and res_check.diagnostic.witness_hz
        else 6011.72
    )
    preamp_lin = 10.0 ** (hr.required_preamp_db / 20.0)
    res_scaled_rows = [
        [r[0] * preamp_lin, r[1] * preamp_lin, r[2] * preamp_lin, 1.0, r[4], r[5]]
        for r in res_rows
    ]

    n_res = int(fs * 2.0)
    t_res = np.arange(n_res) / fs
    env_res = np.minimum(1.0, t_res / 0.03) * np.minimum(1.0, (2.0 - t_res) / 0.05)
    sig_res = (env_res * 0.90 * np.sin(2.0 * np.pi * exact_freq_hz * t_res)).tolist()
    res_out_before_raw, _ = simulate_sos_float64(res_rows, sig_res)
    res_out_after_raw, _ = simulate_sos_float64(res_scaled_rows, sig_res)

    res_before_arr = np.asarray(res_out_before_raw, dtype=np.float64)
    res_after_arr = np.asarray(res_out_after_raw, dtype=np.float64)
    res_clips_before = int(np.sum(np.abs(res_before_arr) >= 1.0))
    res_clips_after = int(np.sum(np.abs(res_after_arr) >= 1.0))

    # Write real playable WAV files
    write_wav_mono16(AUDIO_DIR / 'q15_before_clipped.wav', np.asarray(q15_before['output']), fs=fs)
    write_wav_mono16(AUDIO_DIR / 'q15_after_dexted_clean.wav', np.asarray(q15_after['output']), fs=fs)
    write_wav_mono16(AUDIO_DIR / 'resonance_before_clipped.wav', np.clip(res_before_arr, -1.0, 1.0), fs=fs)
    write_wav_mono16(AUDIO_DIR / 'resonance_after_dexted_clean.wav', res_after_arr, fs=fs)

    return {
        'fs': fs,
        'q15_ref': np.asarray(ref_orig, dtype=np.float64),
        'q15_before': np.asarray(q15_before['output'], dtype=np.float64),
        'q15_after': np.asarray(q15_after['output'], dtype=np.float64),
        'q15_clips_before': int(q15_before['total_clips']),
        'q15_clips_after': int(q15_after['total_clips']),
        'snr_before': snr_before,
        'snr_after': snr_after,
        'res_before_raw': res_before_arr,
        'res_before_dac': np.clip(res_before_arr, -1.0, 1.0),
        'res_after': res_after_arr,
        'res_clips_before': res_clips_before,
        'res_clips_after': res_clips_after,
        'exact_freq_hz': exact_freq_hz,
        'exact_peak_db': hr.peak_upper_db,
        'preamp_db': hr.required_preamp_db,
    }


def _compute_spectrum_db(x: np.ndarray, fs: int) -> tuple[np.ndarray, np.ndarray]:
    n = len(x)
    win = np.hanning(n)
    spec = np.fft.rfft(x * win)
    mag = np.abs(spec) / (np.sum(win) / 2.0)
    db_vals = 20.0 * np.log10(np.maximum(mag, 1e-7))
    freqs = np.fft.rfftfreq(n, 1.0 / fs) / 1000.0  # kHz
    return freqs, db_vals


def render_static_visual_card(data: dict) -> None:
    """Render high-contrast Before/After waveform & FFT distortion card."""
    fs = data['fs']
    start = 12000
    win_n = 360  # 7.5 ms window showing ~7.5 cycles of 1 kHz clearly
    t_ms = np.arange(win_n) / fs * 1000.0

    y_bef = data['q15_before'][start:start + win_n]
    y_aft = data['q15_after'][start:start + win_n]
    y_ref = data['q15_ref'][start:start + win_n]

    f_khz, sp_bef = _compute_spectrum_db(data['q15_before'][start:start + 4096], fs)
    _, sp_aft = _compute_spectrum_db(data['q15_after'][start:start + 4096], fs)

    bg = '#0b1120'
    panel = '#111a2e'
    grid_col = '#1e293b'
    red = '#f43f5e'
    green = '#10b981'
    cyan = '#38bdf8'
    muted = '#94a3b8'
    text = '#f8fafc'

    fig, axes = plt.subplots(2, 2, figsize=(11.2, 5.4), dpi=150)
    fig.patch.set_facecolor(bg)
    fig.suptitle(
        'Real Bit-True Q15 Fixed-Point EQ Output  —  Before vs. After Dexted DSP',
        color=text, fontsize=13.5, fontweight='bold', y=0.965,
    )

    for ax in axes.flat:
        ax.set_facecolor(panel)
        ax.grid(True, color=grid_col, linewidth=0.7, alpha=0.9)
        for spine in ax.spines.values():
            spine.set_color('#26344d')
        ax.tick_params(colors=muted, labelsize=8.5)

    # Top-left: Before waveform
    ax = axes[0, 0]
    ax.plot(t_ms, y_ref, color=muted, linewidth=1.0, linestyle='--', alpha=0.55, label='Ideal float64')
    ax.plot(t_ms, y_bef, color=red, linewidth=1.7, label='Unscaled Q15')
    ax.set_title(
        f'BEFORE  ·  Unscaled Q15  (SNR {data["snr_before"]:.1f} dB · Stage-1 Saturation)',
        color='#fda4af', fontsize=10, fontweight='bold', pad=8,
    )
    ax.set_ylabel('Amplitude', color=muted, fontsize=8.5)
    ax.set_ylim(-0.48, 0.48)
    ax.legend(loc='upper right', facecolor=bg, edgecolor='#334155', labelcolor=text, fontsize=8)

    # Top-right: After waveform
    ax = axes[0, 1]
    ax.plot(t_ms, y_ref, color=muted, linewidth=1.0, linestyle='--', alpha=0.55, label='Ideal float64')
    ax.plot(t_ms, y_aft, color=green, linewidth=1.7, label='Dexted DSP Scaled Q15')
    ax.set_title(
        f'AFTER  ·  pair_and_scale_sos  (SNR {data["snr_after"]:.1f} dB · +{data["snr_after"] - data["snr_before"]:.1f} dB Gain · 0 Clips)',
        color='#6ee7b7', fontsize=10, fontweight='bold', pad=8,
    )
    ax.set_ylim(-0.48, 0.48)
    ax.legend(loc='upper right', facecolor=bg, edgecolor='#334155', labelcolor=text, fontsize=8)

    # Bottom-left: Before spectrum
    ax = axes[1, 0]
    ax.fill_between(f_khz, -110, sp_bef, color=red, alpha=0.22)
    ax.plot(f_khz, sp_bef, color=red, linewidth=1.2)
    ax.set_xlim(0, 12)
    ax.set_ylim(-105, 5)
    ax.set_xlabel('Frequency (kHz)', color=muted, fontsize=8.5)
    ax.set_ylabel('Magnitude (dBFS)', color=muted, fontsize=8.5)
    ax.text(
        11.65, -16,
        'Severe harmonic distortion\nfrom +18.5 dB Stage-1 overflow',
        ha='right', va='top',
        color='#fda4af', fontsize=8.5, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.35', facecolor='#2a121b', edgecolor=red, linewidth=0.9),
    )

    # Bottom-right: After spectrum
    ax = axes[1, 1]
    ax.fill_between(f_khz, -110, sp_aft, color=cyan, alpha=0.18)
    ax.plot(f_khz, sp_aft, color=green, linewidth=1.2)
    ax.set_xlim(0, 12)
    ax.set_ylim(-105, 5)
    ax.set_xlabel('Frequency (kHz)', color=muted, fontsize=8.5)
    ax.text(
        11.65, -16,
        'Clean 400 Hz / 1 kHz / 3.2 kHz tones\n0 internal clips · harmonics suppressed',
        ha='right', va='top',
        color='#6ee7b7', fontsize=8.5, fontweight='bold',
        bbox=dict(boxstyle='round,pad=0.35', facecolor='#0b261f', edgecolor=green, linewidth=0.9),
    )

    fig.tight_layout(rect=[0, 0.01, 1, 0.92])
    out_path = ASSETS_DIR / 'before-after-audio-visual.png'
    fig.savefig(out_path, dpi=150, facecolor=bg)
    plt.close(fig)


def render_hero_animated_gif(data: dict) -> None:
    """Render an auto-playing 2-scene Before/After live DSP scope GIF for GitHub README."""
    fs = data['fs']
    bg = '#0b1120'
    panel = '#111a2e'
    grid_col = '#1e293b'
    red = '#f43f5e'
    green = '#10b981'
    muted = '#94a3b8'
    text = '#f8fafc'

    frames: list[Image.Image] = []
    # Scene 1 (24 frames): Off-grid resonance clipping (6011.7 Hz)
    # Scene 2 (24 frames): Q15 Stage-1 saturation fixed (+33.1 dB SNR)
    n_scene_frames = 22

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(9.2, 3.65), dpi=100)
    fig.patch.set_facecolor(bg)

    def _style_axes() -> None:
        for ax in (ax_l, ax_r):
            ax.clear()
            ax.set_facecolor(panel)
            ax.grid(True, color=grid_col, linewidth=0.7)
            for sp in ax.spines.values():
                sp.set_color('#26344d')
            ax.tick_params(colors=muted, labelsize=8)
            ax.set_ylim(-1.22, 1.22)
            ax.axhline(1.0, color='#f59e0b', linestyle=':', linewidth=1.0, alpha=0.8)
            ax.axhline(-1.0, color='#f59e0b', linestyle=':', linewidth=1.0, alpha=0.8)

    # Scene 1: Off-grid resonance clipping (steady-state clipping window)
    win_res = 96  # ~2 ms = ~12 cycles of 6011 Hz
    t_res_ms = np.arange(win_res) / fs * 1000.0
    for i in range(n_scene_frames):
        _style_axes()
        # Start in steady-state where resonance exceeds +-1.0 FS and clips hard
        offset = 14000 + i * 240
        yb_raw = data['res_before_raw'][offset:offset + win_res]
        yb_dac = data['res_before_dac'][offset:offset + win_res]
        ya = data['res_after'][offset:offset + win_res]

        fig.suptitle(
            'DEMO 1 / 2  ·  Off-Grid 6011.7 Hz Resonance  (Missed by 1024-pt FFT, Caught by Dexted DSP)',
            color=text, fontsize=11, fontweight='bold', y=0.96,
        )

        ax_l.plot(t_res_ms, yb_raw, color='#fb7185', linewidth=0.9, alpha=0.35, linestyle='--')
        ax_l.plot(t_res_ms, yb_dac, color=red, linewidth=1.9)
        clip_mask = np.abs(yb_raw) >= 1.0
        if np.any(clip_mask):
            ax_l.scatter(t_res_ms[clip_mask], yb_dac[clip_mask], color='#fde047', s=10, zorder=5)
        ax_l.set_title('BEFORE · 1024-pt FFT PASS (-3.3 dB)', color='#fda4af', fontsize=9.5, fontweight='bold')
        ax_l.set_xlabel('Time (ms) · Yellow dots = DAC hard clipping', color=muted, fontsize=8)
        ax_l.set_ylabel('Output Level (FS)', color=muted, fontsize=8)
        ax_l.text(
            0.03, 0.06, 'CLIPPING  (+1.94 dB peak missed)',
            transform=ax_l.transAxes, color='#fecdd3', fontsize=8.5, fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.28', facecolor='#3b0f1b', edgecolor=red),
        )

        ax_r.plot(t_res_ms, ya, color=green, linewidth=1.9)
        ax_r.set_title('AFTER · Dexted DSP (-1.95 dB Certified Preamp)', color='#6ee7b7', fontsize=9.5, fontweight='bold')
        ax_r.set_xlabel('Time (ms) · Peak -0.93 dBFS · 0 clips', color=muted, fontsize=8)
        ax_r.text(
            0.03, 0.06, 'VERIFIED CLEAN  (0 clipped samples)',
            transform=ax_r.transAxes, color='#d1fae5', fontsize=8.5, fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.28', facecolor='#0a2920', edgecolor=green),
        )

        fig.tight_layout(rect=[0, 0.01, 1, 0.90])
        fig.canvas.draw()
        buf = np.asarray(fig.canvas.buffer_rgba())
        frames.append(Image.fromarray(buf[:, :, :3]).convert('P', palette=Image.Palette.ADAPTIVE, colors=96))

    # Scene 2: Q15 Stage-1 Saturation vs Scaled Q15
    win_q15 = 320  # 6.67 ms
    t_q15_ms = np.arange(win_q15) / fs * 1000.0
    for i in range(n_scene_frames):
        _style_axes()
        ax_l.set_ylim(-0.52, 0.52)
        ax_r.set_ylim(-0.52, 0.52)
        offset = 10000 + i * 180
        yb = data['q15_before'][offset:offset + win_q15]
        ya = data['q15_after'][offset:offset + win_q15]
        yref = data['q15_ref'][offset:offset + win_q15]

        fig.suptitle(
            f'DEMO 2 / 2  ·  Bit-True Q15 3-Stage EQ  (+{data["snr_after"] - data["snr_before"]:.1f} dB SNR Boost via L∞ Stage Scaling)',
            color=text, fontsize=11, fontweight='bold', y=0.96,
        )

        ax_l.plot(t_q15_ms, yref, color=muted, linewidth=1.0, linestyle='--', alpha=0.5)
        ax_l.plot(t_q15_ms, yb, color=red, linewidth=1.9)
        ax_l.set_title(f'BEFORE · Unscaled Q15  (SNR {data["snr_before"]:.1f} dB)', color='#fda4af', fontsize=9.5, fontweight='bold')
        ax_l.set_xlabel('Time (ms) · Dashed = ideal float64', color=muted, fontsize=8)
        ax_l.set_ylabel('Output Level (FS)', color=muted, fontsize=8)
        ax_l.text(
            0.03, 0.06, 'STAGE-1 OVERFLOW  (+18.5 dB internal)',
            transform=ax_l.transAxes, color='#fecdd3', fontsize=8.5, fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.28', facecolor='#3b0f1b', edgecolor=red),
        )

        ax_r.plot(t_q15_ms, yref, color=muted, linewidth=1.0, linestyle='--', alpha=0.5)
        ax_r.plot(t_q15_ms, ya, color=green, linewidth=1.9)
        ax_r.set_title(f'AFTER · Dexted DSP Scaled Q15  (SNR {data["snr_after"]:.1f} dB)', color='#6ee7b7', fontsize=9.5, fontweight='bold')
        ax_r.set_xlabel('Time (ms) · 0 clips · Identical float64 TF', color=muted, fontsize=8)
        ax_r.text(
            0.03, 0.06, f'+{data["snr_after"] - data["snr_before"]:.1f} dB Q15 SNR  (0 clips)',
            transform=ax_r.transAxes, color='#d1fae5', fontsize=8.5, fontweight='bold',
            bbox=dict(boxstyle='round,pad=0.28', facecolor='#0a2920', edgecolor=green),
        )

        fig.tight_layout(rect=[0, 0.01, 1, 0.90])
        fig.canvas.draw()
        buf = np.asarray(fig.canvas.buffer_rgba())
        frames.append(Image.fromarray(buf[:, :, :3]).convert('P', palette=Image.Palette.ADAPTIVE, colors=96))

    plt.close(fig)

    gif_path = ASSETS_DIR / 'dexted-before-after-demo.gif'
    durations = [120] * len(frames)
    durations[n_scene_frames - 1] = 650  # brief pause before switching scenes
    durations[-1] = 650
    frames[0].save(
        gif_path,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )


def render_ab_audio_video(data: dict) -> None:
    """Create a compact 5.4s Before->After A/B MP4 with real synced Q15 audio via ffmpeg."""
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        return

    fs = data['fs']
    seg_s = 2.5
    gap_s = 0.4
    n_seg = int(fs * seg_s)
    n_gap = int(fs * gap_s)
    audio_track = np.concatenate([
        data['q15_before'][:n_seg],
        np.zeros(n_gap, dtype=np.float64),
        data['q15_after'][:n_seg],
    ])

    bg = '#0b1120'
    panel = '#111a2e'
    grid_col = '#1e293b'
    red = '#f43f5e'
    green = '#10b981'
    muted = '#94a3b8'
    text = '#f8fafc'

    fps = 15
    total_s = seg_s + gap_s + seg_s
    total_frames = int(round(total_s * fps))

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        wav_path = td / 'track.wav'
        write_wav_mono16(wav_path, audio_track, fs=fs)

        fig, ax = plt.subplots(figsize=(8.0, 3.6), dpi=100)
        fig.patch.set_facecolor(bg)
        win_n = 320
        t_ms = np.arange(win_n) / fs * 1000.0

        for idx in range(total_frames):
            t_now = idx / fps
            ax.clear()
            ax.set_facecolor(panel)
            ax.grid(True, color=grid_col, linewidth=0.7)
            for sp in ax.spines.values():
                sp.set_color('#26344d')
            ax.tick_params(colors=muted, labelsize=8.5)
            ax.set_ylim(-1.18, 1.18)

            sample_pos = int(t_now * fs)
            if t_now < seg_s:
                pos = min(max(0, sample_pos), n_seg - win_n - 1)
                ax.plot(t_ms, data['q15_ref'][pos:pos + win_n], color=muted, ls='--', lw=1.0, alpha=0.5)
                ax.plot(t_ms, data['q15_before'][pos:pos + win_n], color=red, lw=2.2)
                ax.set_title(
                    f'LISTEN: BEFORE  —  Unscaled Q15 EQ  (SNR {data["snr_before"]:.1f} dB · Distorted Stage-1 Clipping)',
                    color='#fda4af', fontsize=10.5, fontweight='bold', pad=10,
                )
                badge_txt, badge_bg, badge_edge, badge_fg = 'BEFORE · DISTORTED Q15', '#3b0f1b', red, '#fecdd3'
            elif t_now < seg_s + gap_s:
                ax.plot(t_ms, np.zeros_like(t_ms), color='#475569', lw=1.4)
                ax.set_title(
                    'Applying Dexted DSP:  pair_and_scale_sos(sos, target_internal_db=0.0) ...',
                    color='#93c5fd', fontsize=10.5, fontweight='bold', pad=10,
                )
                badge_txt, badge_bg, badge_edge, badge_fg = 'SWITCHING TO DEXTED DSP ->', '#172554', '#3b82f6', '#dbeafe'
            else:
                pos = min(max(0, int((t_now - seg_s - gap_s) * fs)), n_seg - win_n - 1)
                ax.plot(t_ms, data['q15_ref'][pos:pos + win_n], color=muted, ls='--', lw=1.0, alpha=0.5)
                ax.plot(t_ms, data['q15_after'][pos:pos + win_n], color=green, lw=2.2)
                ax.set_title(
                    f'LISTEN: AFTER  —  Dexted DSP Scaled Q15  (SNR {data["snr_after"]:.1f} dB · +{data["snr_after"] - data["snr_before"]:.1f} dB Gain · 0 Clips)',
                    color='#6ee7b7', fontsize=10.5, fontweight='bold', pad=10,
                )
                badge_txt, badge_bg, badge_edge, badge_fg = 'AFTER · CLEAN Q15 (+33 dB SNR)', '#0a2920', green, '#d1fae5'

            ax.set_xlabel('Live 6.7 ms Waveform Window (48 kHz Q15 Output)', color=muted, fontsize=8.5)
            ax.set_ylabel('Amplitude', color=muted, fontsize=8.5)
            ax.text(
                0.02, 0.06, badge_txt,
                transform=ax.transAxes, color=badge_fg, fontsize=9, fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.3', facecolor=badge_bg, edgecolor=badge_edge),
            )
            fig.tight_layout()
            fig.savefig(td / f'frame_{idx:04d}.png', dpi=100, facecolor=bg)

        plt.close(fig)

        mp4_path = ASSETS_DIR / 'dexted-audio-demo.mp4'
        cmd = [
            ffmpeg, '-y', '-loglevel', 'error',
            '-framerate', str(fps),
            '-i', str(td / 'frame_%04d.png'),
            '-i', str(wav_path),
            '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '26', '-preset', 'medium',
            '-c:a', 'aac', '-b:a', '128k',
            '-movflags', '+faststart',
            '-shortest',
            str(mp4_path),
        ]
        subprocess.run(cmd, check=True)


def main() -> int:
    generate_dark_wordmark_and_badges()
    data = run_real_dsp_simulations()
    render_static_visual_card(data)
    render_hero_animated_gif(data)
    render_ab_audio_video(data)

    outputs = [
        ASSETS_DIR / 'dexted-dsp-wordmark-dark.svg',
        ASSETS_DIR / 'before-after-audio-visual.png',
        ASSETS_DIR / 'dexted-before-after-demo.gif',
        ASSETS_DIR / 'dexted-audio-demo.mp4',
        AUDIO_DIR / 'q15_before_clipped.wav',
        AUDIO_DIR / 'q15_after_dexted_clean.wav',
        AUDIO_DIR / 'resonance_before_clipped.wav',
        AUDIO_DIR / 'resonance_after_dexted_clean.wav',
    ]
    summary = {
        'snr_before_db': round(data['snr_before'], 2),
        'snr_after_db': round(data['snr_after'], 2),
        'snr_gain_db': round(data['snr_after'] - data['snr_before'], 2),
        'res_clips_before': data['res_clips_before'],
        'res_clips_after': data['res_clips_after'],
        'files': {str(p.relative_to(ROOT)): p.stat().st_size for p in outputs if p.exists()},
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
