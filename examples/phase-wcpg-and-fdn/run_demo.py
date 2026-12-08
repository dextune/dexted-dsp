#!/usr/bin/env python3
"""Runnable showcase: minimum-phase, group-delay ripple, interval Sturm mask,
state-space WCPG (DF1 vs DF2 + bit-true Q15 witness), and WCPG-gated CMSIS export.

Run from the repository root:
    PYTHONPATH=src/python python examples/phase-wcpg-and-fdn/run_demo.py
"""
from __future__ import annotations

import math
from pathlib import Path
import sys
import time

# Allow running directly from a source checkout without installing first.
_SRC = Path(__file__).resolve().parents[2] / 'src' / 'python'
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from dexted_dsp import (
    BandSpec,
    Biquad,
    PhaseDelayBandSpec,
    check_fdn,
    check_mask,
    check_minimum_phase,
    check_phase_delay,
    check_rational_sos,
    check_tv_svf_box,
    check_wcpg,
    export_cmsis_c_header,
    synthesize_fixed_point_witness,
)


def demo_1_minimum_phase_and_group_delay() -> None:
    print('=== 1. Minimum-Phase & Additive Group-Delay Certification ===')
    fs = 48_000.0

    # 2nd-order Butterworth lowpass (fc = 4 kHz, fs = 48 kHz) has a double zero at z = -1 (Nyquist).
    butter_lp = [
        Biquad.from_coefficients((
            0.04953299635725993,
            0.09906599271451986,
            0.04953299635725993,
            -1.3072850288491234,
            0.5054170142781631,
        ))
    ]
    mp_weak = check_minimum_phase(butter_lp, mode='weak')
    mp_strict = check_minimum_phase(butter_lp, mode='strict')
    assert mp_weak.passed and not mp_strict.passed
    print(f'Butterworth LP: weak min-phase={mp_weak.passed}, strict min-phase={mp_strict.passed} ({mp_strict.failure_kind})')

    # Strict minimum-phase peaking/shelf section (zeros strictly inside |z| < 1).
    strict_mp = [Biquad.from_coefficients((1.0, -0.5, 0.06, -0.6, 0.25))]
    mp_ok = check_minimum_phase(strict_mp, mode='strict')
    assert mp_ok.passed
    print(f'Strict MP section: strict min-phase={mp_ok.passed}')

    # Certify passband group-delay bounds + ripple (phase linearity) on [0, 3000 Hz].
    passband_gd = PhaseDelayBandSpec(
        low_hz=0.0,
        high_hz=3000.0,
        min_group_delay_samples=1.0,
        max_group_delay_samples=6.0,
        max_group_delay_ripple_samples=2.0,
        label='passband_gd',
    )
    gd_pass = check_phase_delay(butter_lp, [passband_gd], sample_rate_hz=fs, minimum_phase='weak')
    assert gd_pass.verified
    band_cert = gd_pass.proof['bands'][0]
    print(
        f'Passband group-delay PASS: schema={gd_pass.proof["schema"]}, '
        f'cover_leaves={len(band_cert["cover"])}, nodes={band_cert["nodes"]}'
    )

    # Catch in-band transmission zero at Nyquist (z = -1 -> 24 kHz).
    nyquist_band = PhaseDelayBandSpec(
        low_hz=0.0,
        high_hz=24_000.0,
        min_group_delay_samples=0.0,
        max_group_delay_samples=10.0,
        label='full_band_with_zero',
    )
    gd_zero = check_phase_delay(butter_lp, [nyquist_band], sample_rate_hz=fs)
    assert not gd_zero.verified and gd_zero.math_status == 'condition_failed'
    print(f'In-band transmission zero caught: status={gd_zero.math_status}, reason={gd_zero.reason}\n')


def demo_2_tight_mask_interval_sturm() -> None:
    print('=== 2. Tight Non-Dyadic Peak Mask via Exact Interval Sturm Fallback ===')
    fs = 48_000.0
    # H(z) = 0.25 / (1 - 0.8 z^-1 + 0.64 z^-2):
    # Exact peak lies at non-dyadic c* = 41/80 = 0.5125 (~7862 Hz), with exact |H(c*)| = sqrt(625 / 972).
    resonator = [Biquad.from_coefficients((0.25, 0.0, 0.0, -0.8, 0.64))]
    exact_peak = math.sqrt(625.0 / 972.0)
    tight_cap = exact_peak + 1e-11  # Tighter than dyadic subdivision reaches in 16 nodes!

    band = BandSpec(low_hz=4000.0, high_hz=12000.0, max_gain=tight_cap, label='resonant_peak_band')
    mask_res = check_mask(resonator, [band], sample_rate_hz=fs, max_nodes=16)
    assert mask_res.verified
    band_proof = mask_res.proof['bands'][0]
    assert band_proof.get('proof_kind') == 'sturm'
    print(
        f'Tight cap ({tight_cap:.13f} vs peak {exact_peak:.13f}) CERTIFIED: '
        f'proof_kind={band_proof["proof_kind"]}, roots_open_interval='
        f'{band_proof["sturm"]["max_gain"]["roots_open_interval"]}\n'
    )


def demo_3_wcpg_df1_vs_df2_and_witness() -> None:
    print('=== 3. State-Space WCPG: DF1 Pass vs DF2 Internal Overflow + Q15 Witness ===')
    # Resonant lowpass: modest output gain (< 0.85), but uncompensated DF2 state 1/A(z) has large L1 norm!
    resonant_lp = [Biquad.from_coefficients((0.04, 0.08, 0.04, -1.5, 0.75))]

    wcpg_df1 = check_wcpg(resonant_lp, fmt='q15', topology='df1', max_input=0.5)
    wcpg_df2 = check_wcpg(resonant_lp, fmt='q15', topology='df2', max_input=0.5)
    assert wcpg_df1.verified
    assert not wcpg_df2.verified and wcpg_df2.math_status == 'condition_failed'

    print(
        f'DF1 (Q15, |u|<=0.5): verified={wcpg_df1.verified}, '
        f'max_reg_peak={wcpg_df1.proof["max_register_peak_upper"]:.4f}, '
        f'output_err={wcpg_df1.proof["output_error_peak_lsb"]:.2f} LSB'
    )
    print(
        f'DF2 (Q15, |u|<=0.5): verified={wcpg_df2.verified}, '
        f'max_reg_peak={wcpg_df2.proof["max_register_peak_upper"]:.4f} '
        f'(failed_node={wcpg_df2.proof["failed_node"]})'
    )

    witness = synthesize_fixed_point_witness(resonant_lp, fmt='q15', topology='df2', max_input=0.5)
    assert witness.overflow_witness is not None
    ov = witness.overflow_witness
    print(
        f'Bit-true Q15 DF2 overflow witness: node={ov.node} stage={ov.stage} '
        f'at sample {ov.sample_index} (raw_int={ov.raw_integer_value} > {ov.max_register_int}, '
        f'linear={ov.linear_value:.4f}, prefix_len={len(ov.input_samples_int)})\n'
    )


def demo_4_cmsis_wcpg_gate() -> None:
    print('=== 4. WCPG-Gated CMSIS-DSP C Header Export ===')
    # Scaled 1st-order allpass: |H(e^jw)| == 0.9 < 1.0 everywhere, yet ||h||_1 == 1.98 > 1.0!
    allpass_09 = [Biquad.from_coefficients((-0.54, 0.9, 0.0, -0.6, 0.0))]

    transfer_only = export_cmsis_c_header(allpass_09, fmt='q15', symbol='ap_demo', max_gain=1.0, verify_wcpg=False)
    blocked = export_cmsis_c_header(
        allpass_09, fmt='q15', symbol='ap_demo', max_gain=1.0, verify_wcpg=True, wcpg_max_input=1.0
    )
    certified = export_cmsis_c_header(
        allpass_09, fmt='q15', symbol='ap_demo', max_gain=1.0, verify_wcpg=True, wcpg_max_input=0.4
    )

    assert transfer_only.verified
    assert not blocked.verified and blocked.header_text == '' and blocked.verification_status == 'wcpg_overflow_risk'
    assert certified.verified and certified.wcpg_verified and '#define AP_DEMO_WCPG_VERIFIED (1)' in certified.header_text

    print(f'Transfer-only Q15 export: verified={transfer_only.verified}')
    print(
        f'WCPG-gated (|u|<=1.0):    verified={blocked.verified}, '
        f'status={blocked.verification_status}, peak={blocked.wcpg_max_register_peak:.4f}'
    )
    print(
        f'WCPG-gated (|u|<=0.4):    verified={certified.verified}, '
        f'peak={certified.wcpg_max_register_peak:.4f}, '
        f'output_err={certified.wcpg_output_error_lsb:.2f} LSB'
    )
    print('Emitted macro confirmed:  #define AP_DEMO_WCPG_VERIFIED (1)\n')


def demo_5_fdn_tv_svf_and_rational_sos() -> None:
    print('=== 5. FDN Small-Gain, Time-Varying TPT-SVF Box, and Rational SOS ===')
    # 4x4 orthogonal Hadamard FDN (exact binary entries +-0.5) with contractive damping filters
    hadamard = [
        [0.5, 0.5, 0.5, 0.5],
        [0.5, -0.5, 0.5, -0.5],
        [0.5, 0.5, -0.5, -0.5],
        [0.5, -0.5, -0.5, 0.5],
    ]
    damping = [[Biquad.from_coefficients((0.25, 0.0, 0.0, -0.5, 0.0))] for _ in range(4)]
    fdn_res = check_fdn(hadamard, damping)
    assert fdn_res.verified
    print(f'4x4 Hadamard FDN PASS: schema={fdn_res.proof["schema"]}, channels={len(fdn_res.proof["channels"])}')

    # Time-varying TPT-SVF arbitrary switching over parameter box g in [0.1, 0.4], k in [0.5, 1.5]
    svf_res = check_tv_svf_box(g_min=0.1, g_max=0.4, k_min=0.5, k_max=1.5, contraction=0.99)
    assert svf_res.verified
    print(f'TV-SVF parameter-box PASS: schema={svf_res.proof["schema"]}, cover_leaves={len(svf_res.proof["cover"])}')

    # Chebyshev LDL^T Rational Sum-of-Squares positivity certificate
    sos_filter = [Biquad.from_coefficients((0.25, 0.0, 0.0, -0.5, 0.0))]
    rsos_res = check_rational_sos(sos_filter, max_gain=1.0)
    assert rsos_res.verified
    print(f'Rational SOS PASS: schema={rsos_res.proof["schema"]}, degree={rsos_res.proof["degree"]}')


def main() -> int:
    t0 = time.perf_counter()
    demo_1_minimum_phase_and_group_delay()
    demo_2_tight_mask_interval_sturm()
    demo_3_wcpg_df1_vs_df2_and_witness()
    demo_4_cmsis_wcpg_gate()
    demo_5_fdn_tv_svf_and_rational_sos()
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    print(f'\nAll 5 showcases completed cleanly in {elapsed_ms:.1f} ms.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
