#!/usr/bin/env python3
"""Compile, link, and execute Dexted DSP exported C headers directly against the
official ARM-software/CMSIS-DSP C library (v1.16.2, Apache-2.0).

Verifies all five exported CMSIS-DSP formats (`q15`, `q31`, `f32`, `df2t_f32`, `df2t_f64`)
using the real upstream Arm biquad C kernels (`arm_biquad_cascade_df1_*` and
`arm_biquad_cascade_df2T_*`) with zero runtime dependencies in Dexted DSP itself.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
SRC_PYTHON = ROOT / 'src' / 'python'
if str(SRC_PYTHON) not in sys.path:
    sys.path.insert(0, str(SRC_PYTHON))

from dexted_dsp import (  # noqa: E402
    Biquad,
    analyze_fixed_point,
    coerce_sos,
    export_cmsis_c_header,
    load_filter_file,
    pair_and_scale_sos,
)

CMSIS_DSP_TAG = 'v1.16.2'
CMSIS_DSP_COMMIT = 'd5717e454fec0337bef114a21f1d2d01d74f2701'
CMSIS_DSP_REPO = 'https://github.com/ARM-software/CMSIS-DSP.git'

CMSIS_BIQUAD_SOURCES = (
    'Source/FilteringFunctions/arm_biquad_cascade_df1_init_q15.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df1_q15.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df1_init_q31.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df1_q31.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df1_init_f32.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df1_f32.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df2T_init_f32.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df2T_f32.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df2T_init_f64.c',
    'Source/FilteringFunctions/arm_biquad_cascade_df2T_f64.c',
)


def _ensure_official_cmsis_dsp(target_dir: Path) -> Path:
    """Sparse-clone pinned ARM-software/CMSIS-DSP v1.16.2 and verify exact commit SHA."""
    if not (target_dir / 'Include' / 'arm_math.h').is_file():
        if target_dir.exists():
            shutil.rmtree(target_dir)
        subprocess.run(
            [
                'git', 'clone', '--depth', '1', '--filter=blob:none', '--sparse',
                '--branch', CMSIS_DSP_TAG, CMSIS_DSP_REPO, str(target_dir),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        sparse_paths = ['/Include/', '/PrivateInclude/', '/LICENSE'] + [
            f'/{src}' for src in CMSIS_BIQUAD_SOURCES
        ]
        subprocess.run(
            ['git', '-C', str(target_dir), 'sparse-checkout', 'set', '--no-cone', *sparse_paths],
            check=True,
            capture_output=True,
            text=True,
        )

    head = subprocess.run(
        ['git', '-C', str(target_dir), 'rev-parse', 'HEAD'],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if head != CMSIS_DSP_COMMIT:
        raise RuntimeError(
            f'CMSIS-DSP commit mismatch: expected {CMSIS_DSP_COMMIT} ({CMSIS_DSP_TAG}), got {head}'
        )
    return target_dir


def _simulate_reference_f64(sections: list[Biquad], signal: list[float]) -> list[float]:
    cur = list(signal)
    for sec in sections:
        b0, b1, b2 = sec.b
        _, a1, a2 = sec.a
        x1 = x2 = y1 = y2 = 0.0
        nxt: list[float] = []
        for x in cur:
            y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1 = x1, x
            y2, y1 = y1, y
            nxt.append(y)
        cur = nxt
    return cur


def _format_c_double_array(name: str, values: list[float]) -> str:
    body = ',\n    '.join(
        ', '.join(f'{v:.17g}' for v in values[i:i + 8])
        for i in range(0, len(values), 8)
    )
    return f'static const double {name}[{len(values)}] = {{\n    {body}\n}};\n'


def run_verification(cmsis_dir: Path) -> dict:
    cmsis_root = _ensure_official_cmsis_dsp(cmsis_dir.resolve())

    # 1. Load real repository filters
    inter_path = ROOT / 'examples' / 'dsp-quantization-failures' / 'interstage_clip_sos.json'
    inter_sos = json.loads(inter_path.read_text(encoding='utf-8'))
    inter_orig_sections = list(coerce_sos(inter_sos))
    scaled_res = pair_and_scale_sos(inter_sos, target_internal_db=0.0, preserve_overall_gain=True)
    inter_scaled_sections = list(scaled_res.scaled_sections)

    room_path = ROOT / 'examples' / 'performance-showcase' / 'data' / 'lowfreq_room_eq_48k.json'
    room_payload = json.loads(room_path.read_text(encoding='utf-8'))
    room_sections = list(coerce_sos(room_payload['sections']))

    subbass_path = ROOT / 'examples' / 'dsp-quantization-failures' / 'subbass_96k_rew.txt'
    subbass_parsed = load_filter_file(subbass_path, sample_rate_hz=96000.0)
    subbass_sections = list(subbass_parsed.sections)

    allpass_wcpg = [Biquad.from_coefficients((-0.54, 0.9, 0.0, -0.6, 0.0))]

    # 2. Export real CMSIS-DSP headers using Dexted DSP
    hdr_q31_unscaled = export_cmsis_c_header(
        inter_orig_sections, fmt='q31', symbol='eq_unscaled_q31', verification_level='transfer_only',
        max_gain=100.0, optimize_stages=False,
    )
    hdr_q31_scaled = export_cmsis_c_header(
        inter_scaled_sections, fmt='q31', symbol='eq_scaled_q31', verification_level='transfer_only',
        max_gain=1.0, optimize_stages=False,
    )
    hdr_q15_unscaled = export_cmsis_c_header(
        inter_orig_sections, fmt='q15', symbol='eq_unscaled_q15', verification_level='transfer_only',
        max_gain=100.0, optimize_stages=False,
    )
    hdr_q15_scaled = export_cmsis_c_header(
        inter_scaled_sections, fmt='q15', symbol='eq_scaled_q15', verification_level='transfer_only',
        max_gain=1.0, optimize_stages=False,
    )
    hdr_room_q15 = export_cmsis_c_header(
        room_sections, fmt='q15', symbol='room_q15', verification_level='transfer_only',
        max_gain=2.5, optimize_stages=False,
    )
    hdr_room_q31 = export_cmsis_c_header(
        room_sections, fmt='q31', symbol='room_q31', verification_level='transfer_only',
        max_gain=2.5, optimize_stages=False,
    )
    hdr_wcpg_q15 = export_cmsis_c_header(
        allpass_wcpg, fmt='q15', symbol='wcpg_ap_q15',
        max_gain=1.0, optimize_stages=False,
        verify_wcpg=True, wcpg_max_input=0.4,
    )
    hdr_df1_f32 = export_cmsis_c_header(
        subbass_sections, fmt='f32', symbol='sub_df1_f32',
        max_gain=2.0, optimize_stages=False,
    )
    hdr_df2t_f32 = export_cmsis_c_header(
        subbass_sections, fmt='df2t_f32', symbol='sub_df2t_f32',
        max_gain=2.0, optimize_stages=False,
    )
    hdr_df2t_f64 = export_cmsis_c_header(
        subbass_sections, fmt='df2t_f64', symbol='sub_df2t_f64',
        max_gain=2.0, optimize_stages=False,
    )

    for label, res in (
        ('eq_unscaled_q31', hdr_q31_unscaled),
        ('eq_scaled_q31', hdr_q31_scaled),
        ('eq_unscaled_q15', hdr_q15_unscaled),
        ('eq_scaled_q15', hdr_q15_scaled),
        ('room_q15', hdr_room_q15),
        ('room_q31', hdr_room_q31),
        ('wcpg_ap_q15', hdr_wcpg_q15),
        ('sub_df1_f32', hdr_df1_f32),
        ('sub_df2t_f32', hdr_df2t_f32),
        ('sub_df2t_f64', hdr_df2t_f64),
    ):
        if not res.verified:
            raise RuntimeError(f'Header export failed verification for {label}: {res.verification_status}')
    assert hdr_wcpg_q15.wcpg_verified is True

    # Analytical Parseval L2 predictions on the exact quantized coefficients
    fp_room_q15 = analyze_fixed_point(hdr_room_q15.quantized_sections, fmt='q15')
    fp_room_q31 = analyze_fixed_point(hdr_room_q31.quantized_sections, fmt='q31')

    # Reference float64 signals (4096 samples)
    n_samples = 4096
    fs_48 = 48000.0
    sig_eq = [
        0.35 * math.sin(2.0 * math.pi * 1000.0 * n / fs_48)
        + 0.05 * math.sin(2.0 * math.pi * 400.0 * n / fs_48)
        + 0.05 * math.sin(2.0 * math.pi * 3200.0 * n / fs_48)
        for n in range(n_samples)
    ]
    ref_eq_f64 = _simulate_reference_f64(inter_scaled_sections, sig_eq)
    ref_eq_q15_tf = _simulate_reference_f64(list(hdr_q15_scaled.quantized_sections), sig_eq)

    rng = random.Random(2026)
    sig_room = [
        0.10 * math.sin(2.0 * math.pi * 440.0 * n / fs_48) + rng.uniform(-0.02, 0.02)
        for n in range(n_samples)
    ]
    ref_room_q15 = _simulate_reference_f64(list(hdr_room_q15.quantized_sections), sig_room)
    ref_room_q31 = _simulate_reference_f64(list(hdr_room_q31.quantized_sections), sig_room)

    fs_96 = 96000.0
    sig_sub = [
        0.40 * math.sin(2.0 * math.pi * 65.0 * n / fs_96)
        + 0.25 * math.sin(2.0 * math.pi * 1200.0 * n / fs_96)
        for n in range(n_samples)
    ]
    ref_sub_f32 = _simulate_reference_f64(list(hdr_df1_f32.quantized_sections), sig_sub)
    ref_sub_f64 = _simulate_reference_f64(list(hdr_df2t_f64.quantized_sections), sig_sub)

    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        gen_inc = td / 'generated'
        gen_inc.mkdir()

        for fname, hdr in (
            ('eq_unscaled_q31.h', hdr_q31_unscaled),
            ('eq_scaled_q31.h', hdr_q31_scaled),
            ('eq_unscaled_q15.h', hdr_q15_unscaled),
            ('eq_scaled_q15.h', hdr_q15_scaled),
            ('room_q15.h', hdr_room_q15),
            ('room_q31.h', hdr_room_q31),
            ('wcpg_ap_q15.h', hdr_wcpg_q15),
            ('sub_df1_f32.h', hdr_df1_f32),
            ('sub_df2t_f32.h', hdr_df2t_f32),
            ('sub_df2t_f64.h', hdr_df2t_f64),
        ):
            (gen_inc / fname).write_text(hdr.header_text, encoding='utf-8')

        refs_h = [
            '#ifndef DEXTED_REFS_H',
            '#define DEXTED_REFS_H',
            f'#define N_SAMPLES {n_samples}',
            _format_c_double_array('SIG_EQ', sig_eq),
            _format_c_double_array('REF_EQ_F64', ref_eq_f64),
            _format_c_double_array('REF_EQ_Q15_TF', ref_eq_q15_tf),
            _format_c_double_array('SIG_ROOM', sig_room),
            _format_c_double_array('REF_ROOM_Q15', ref_room_q15),
            _format_c_double_array('REF_ROOM_Q31', ref_room_q31),
            _format_c_double_array('SIG_SUB', sig_sub),
            _format_c_double_array('REF_SUB_F32', ref_sub_f32),
            _format_c_double_array('REF_SUB_F64', ref_sub_f64),
            '#endif',
        ]
        (gen_inc / 'refs.h').write_text('\n'.join(refs_h), encoding='utf-8')

        main_c = r'''
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "arm_math.h"
#include "eq_unscaled_q31.h"
#include "eq_scaled_q31.h"
#include "eq_unscaled_q15.h"
#include "eq_scaled_q15.h"
#include "room_q15.h"
#include "room_q31.h"
#include "wcpg_ap_q15.h"
#include "sub_df1_f32.h"
#include "sub_df2t_f32.h"
#include "sub_df2t_f64.h"
#include "refs.h"

#if !defined(EQ_SCALED_Q15_VERIFIED) || !defined(EQ_SCALED_Q31_VERIFIED) || !defined(WCPG_AP_Q15_WCPG_VERIFIED)
#error "Expected Dexted DSP verification macros missing!"
#endif

static q15_t double_to_q15(double x) {
    long long v = llround(x * 32768.0);
    if (v > 32767) v = 32767;
    if (v < -32768) v = -32768;
    return (q15_t)v;
}

static q31_t double_to_q31(double x) {
    double scaled = x * 2147483648.0;
    if (scaled >= 2147483647.0) return INT32_MAX;
    if (scaled <= -2147483648.0) return INT32_MIN;
    return (q31_t)llround(scaled);
}

static void compute_metrics(
    const double *ref,
    const double *actual,
    int n,
    int skip,
    double *snr_db_out,
    double *raw_err_dbfs_out,
    double *ac_err_dbfs_out,
    double *dc_bias_out
) {
    double sig_pow = 0.0;
    double err_pow = 0.0;
    double mean_err = 0.0;
    int count = n - skip;
    for (int i = skip; i < n; ++i) {
        double e = actual[i] - ref[i];
        mean_err += e;
        sig_pow += ref[i] * ref[i];
        err_pow += e * e;
    }
    mean_err /= (double)count;
    double ac_pow = 0.0;
    for (int i = skip; i < n; ++i) {
        double ac = (actual[i] - ref[i]) - mean_err;
        ac_pow += ac * ac;
    }
    double rms_raw = sqrt(err_pow / (double)count);
    double rms_ac = sqrt(ac_pow / (double)count);
    *raw_err_dbfs_out = (rms_raw > 1e-18) ? 20.0 * log10(rms_raw) : -360.0;
    *ac_err_dbfs_out = (rms_ac > 1e-18) ? 20.0 * log10(rms_ac) : -360.0;
    *snr_db_out = (err_pow > 1e-30) ? 10.0 * log10(sig_pow / err_pow) : 300.0;
    *dc_bias_out = mean_err;
}

int main(void) {
    /* 1a. Official arm_biquad_cascade_df1_q31: Unscaled vs Scaled 3-stage EQ */
    q31_t eq_in_q31[N_SAMPLES], eq_u31_out[N_SAMPLES], eq_s31_out[N_SAMPLES];
    for (int i = 0; i < N_SAMPLES; ++i) eq_in_q31[i] = double_to_q31(SIG_EQ[i]);

    arm_biquad_casd_df1_inst_q31 inst_u31;
    q31_t state_u31[EQ_UNSCALED_Q31_STATE_LEN];
    memset(state_u31, 0, sizeof(state_u31));
    arm_biquad_cascade_df1_init_q31(
        &inst_u31, EQ_UNSCALED_Q31_NUM_STAGES, eq_unscaled_q31_coeffs, state_u31, (int8_t)EQ_UNSCALED_Q31_POST_SHIFT
    );
    arm_biquad_cascade_df1_q31(&inst_u31, eq_in_q31, eq_u31_out, N_SAMPLES);

    arm_biquad_casd_df1_inst_q31 inst_s31;
    q31_t state_s31[EQ_SCALED_Q31_STATE_LEN];
    memset(state_s31, 0, sizeof(state_s31));
    arm_biquad_cascade_df1_init_q31(
        &inst_s31, EQ_SCALED_Q31_NUM_STAGES, eq_scaled_q31_coeffs, state_s31, (int8_t)EQ_SCALED_Q31_POST_SHIFT
    );
    arm_biquad_cascade_df1_q31(&inst_s31, eq_in_q31, eq_s31_out, N_SAMPLES);

    double eq_u31_f[N_SAMPLES], eq_s31_f[N_SAMPLES];
    int eq_s31_clips = 0;
    for (int i = 0; i < N_SAMPLES; ++i) {
        eq_u31_f[i] = (double)eq_u31_out[i] / 2147483648.0;
        eq_s31_f[i] = (double)eq_s31_out[i] / 2147483648.0;
        if (eq_s31_out[i] == INT32_MAX || eq_s31_out[i] == INT32_MIN) eq_s31_clips++;
    }
    double snr_u31, raw_u31, ac_u31, dc_u31;
    double snr_s31, raw_s31, ac_s31, dc_s31;
    compute_metrics(REF_EQ_F64, eq_u31_f, N_SAMPLES, 256, &snr_u31, &raw_u31, &ac_u31, &dc_u31);
    compute_metrics(REF_EQ_F64, eq_s31_f, N_SAMPLES, 256, &snr_s31, &raw_s31, &ac_s31, &dc_s31);

    /* 1b. Official arm_biquad_cascade_df1_q15: Unscaled vs Scaled 3-stage EQ */
    q15_t eq_in_q15[N_SAMPLES], eq_u15_out[N_SAMPLES], eq_s15_out[N_SAMPLES];
    for (int i = 0; i < N_SAMPLES; ++i) eq_in_q15[i] = double_to_q15(SIG_EQ[i]);

    arm_biquad_casd_df1_inst_q15 inst_u15;
    q15_t state_u15[EQ_UNSCALED_Q15_STATE_LEN];
    memset(state_u15, 0, sizeof(state_u15));
    arm_biquad_cascade_df1_init_q15(
        &inst_u15, EQ_UNSCALED_Q15_NUM_STAGES, eq_unscaled_q15_coeffs, state_u15, (int8_t)EQ_UNSCALED_Q15_POST_SHIFT
    );
    arm_biquad_cascade_df1_q15(&inst_u15, eq_in_q15, eq_u15_out, N_SAMPLES);

    arm_biquad_casd_df1_inst_q15 inst_s15;
    q15_t state_s15[EQ_SCALED_Q15_STATE_LEN];
    memset(state_s15, 0, sizeof(state_s15));
    arm_biquad_cascade_df1_init_q15(
        &inst_s15, EQ_SCALED_Q15_NUM_STAGES, eq_scaled_q15_coeffs, state_s15, (int8_t)EQ_SCALED_Q15_POST_SHIFT
    );
    arm_biquad_cascade_df1_q15(&inst_s15, eq_in_q15, eq_s15_out, N_SAMPLES);

    double eq_u15_f[N_SAMPLES], eq_s15_f[N_SAMPLES];
    int eq_s15_clips = 0;
    for (int i = 0; i < N_SAMPLES; ++i) {
        eq_u15_f[i] = (double)eq_u15_out[i] / 32768.0;
        eq_s15_f[i] = (double)eq_s15_out[i] / 32768.0;
        if (eq_s15_out[i] == 32767 || eq_s15_out[i] == -32768) eq_s15_clips++;
    }
    double snr_u15, raw_u15, ac_u15, dc_u15;
    double snr_s15_qtf, raw_s15_qtf, ac_s15_qtf, dc_s15_qtf;
    compute_metrics(REF_EQ_F64, eq_u15_f, N_SAMPLES, 256, &snr_u15, &raw_u15, &ac_u15, &dc_u15);
    compute_metrics(REF_EQ_Q15_TF, eq_s15_f, N_SAMPLES, 256, &snr_s15_qtf, &raw_s15_qtf, &ac_s15_qtf, &dc_s15_qtf);
    double sig_pow_q15 = 0.0;
    for (int i = 256; i < N_SAMPLES; ++i) sig_pow_q15 += REF_EQ_Q15_TF[i] * REF_EQ_Q15_TF[i];
    double rms_sig_q15_dbfs = 10.0 * log10(sig_pow_q15 / (double)(N_SAMPLES - 256));
    double snr_s15_ac = rms_sig_q15_dbfs - ac_s15_qtf;

    /* 2. Official arm_biquad_cascade_df1_q15 & q31 noise floor on lowfreq_room_eq_48k */
    q15_t room_in_q15[N_SAMPLES], room_out_q15[N_SAMPLES];
    q31_t room_in_q31[N_SAMPLES], room_out_q31[N_SAMPLES];
    for (int i = 0; i < N_SAMPLES; ++i) {
        room_in_q15[i] = double_to_q15(SIG_ROOM[i]);
        room_in_q31[i] = double_to_q31(SIG_ROOM[i]);
    }
    arm_biquad_casd_df1_inst_q15 inst_rq15;
    q15_t state_rq15[ROOM_Q15_STATE_LEN];
    memset(state_rq15, 0, sizeof(state_rq15));
    arm_biquad_cascade_df1_init_q15(
        &inst_rq15, ROOM_Q15_NUM_STAGES, room_q15_coeffs, state_rq15, (int8_t)ROOM_Q15_POST_SHIFT
    );
    arm_biquad_cascade_df1_q15(&inst_rq15, room_in_q15, room_out_q15, N_SAMPLES);

    arm_biquad_casd_df1_inst_q31 inst_rq31;
    q31_t state_rq31[ROOM_Q31_STATE_LEN];
    memset(state_rq31, 0, sizeof(state_rq31));
    arm_biquad_cascade_df1_init_q31(
        &inst_rq31, ROOM_Q31_NUM_STAGES, room_q31_coeffs, state_rq31, (int8_t)ROOM_Q31_POST_SHIFT
    );
    arm_biquad_cascade_df1_q31(&inst_rq31, room_in_q31, room_out_q31, N_SAMPLES);

    double rq15_f[N_SAMPLES], rq31_f[N_SAMPLES];
    int rq15_clips = 0, rq31_clips = 0;
    for (int i = 0; i < N_SAMPLES; ++i) {
        rq15_f[i] = (double)room_out_q15[i] / 32768.0;
        rq31_f[i] = (double)room_out_q31[i] / 2147483648.0;
        if (room_out_q15[i] == 32767 || room_out_q15[i] == -32768) rq15_clips++;
        if (room_out_q31[i] == INT32_MAX || room_out_q31[i] == INT32_MIN) rq31_clips++;
    }
    double r_snr15, r_raw15, r_ac15, r_dc15;
    double r_snr31, r_raw31, r_ac31, r_dc31;
    compute_metrics(REF_ROOM_Q15, rq15_f, N_SAMPLES, 512, &r_snr15, &r_raw15, &r_ac15, &r_dc15);
    compute_metrics(REF_ROOM_Q31, rq31_f, N_SAMPLES, 512, &r_snr31, &r_raw31, &r_ac31, &r_dc31);

    /* 3. Official arm_biquad_cascade_df1_q15 on WCPG-certified header (worst-case |u| <= 0.4) */
    q15_t wcpg_in[8192], wcpg_out[8192];
    q15_t amp = double_to_q15(0.4);
    for (int i = 0; i < 8192; ++i) {
        wcpg_in[i] = ((i % 7 == 0) || (i % 2 == 0 && i > 4096)) ? amp : (q15_t)(-amp);
    }
    arm_biquad_casd_df1_inst_q15 inst_wcpg;
    q15_t state_wcpg[WCPG_AP_Q15_STATE_LEN];
    memset(state_wcpg, 0, sizeof(state_wcpg));
    arm_biquad_cascade_df1_init_q15(
        &inst_wcpg, WCPG_AP_Q15_NUM_STAGES, wcpg_ap_q15_coeffs, state_wcpg, (int8_t)WCPG_AP_Q15_POST_SHIFT
    );
    arm_biquad_cascade_df1_q15(&inst_wcpg, wcpg_in, wcpg_out, 8192);
    int wcpg_clips = 0;
    int wcpg_peak_int = 0;
    for (int i = 0; i < 8192; ++i) {
        int a = wcpg_out[i] < 0 ? -(int)wcpg_out[i] : (int)wcpg_out[i];
        if (a > wcpg_peak_int) wcpg_peak_int = a;
        if (wcpg_out[i] == 32767 || wcpg_out[i] == -32768) wcpg_clips++;
    }

    /* 4. Official arm_biquad_cascade_df1_f32, df2T_f32, df2T_f64 on 96 kHz sub-bass */
    float32_t sub_in_f32[N_SAMPLES], out_df1_f32[N_SAMPLES], out_df2t_f32[N_SAMPLES];
    float64_t sub_in_f64[N_SAMPLES], out_df2t_f64[N_SAMPLES];
    for (int i = 0; i < N_SAMPLES; ++i) {
        sub_in_f32[i] = (float32_t)SIG_SUB[i];
        sub_in_f64[i] = (float64_t)SIG_SUB[i];
    }

    arm_biquad_casd_df1_inst_f32 inst_df1_f32;
    float32_t state_df1_f32[SUB_DF1_F32_STATE_LEN];
    memset(state_df1_f32, 0, sizeof(state_df1_f32));
    arm_biquad_cascade_df1_init_f32(&inst_df1_f32, SUB_DF1_F32_NUM_STAGES, sub_df1_f32_coeffs, state_df1_f32);
    arm_biquad_cascade_df1_f32(&inst_df1_f32, sub_in_f32, out_df1_f32, N_SAMPLES);

    arm_biquad_cascade_df2T_instance_f32 inst_df2t_f32;
    float32_t state_df2t_f32[SUB_DF2T_F32_STATE_LEN];
    memset(state_df2t_f32, 0, sizeof(state_df2t_f32));
    arm_biquad_cascade_df2T_init_f32(&inst_df2t_f32, SUB_DF2T_F32_NUM_STAGES, sub_df2t_f32_coeffs, state_df2t_f32);
    arm_biquad_cascade_df2T_f32(&inst_df2t_f32, sub_in_f32, out_df2t_f32, N_SAMPLES);

    arm_biquad_cascade_df2T_instance_f64 inst_df2t_f64;
    float64_t state_df2t_f64[SUB_DF2T_F64_STATE_LEN];
    memset(state_df2t_f64, 0, sizeof(state_df2t_f64));
    arm_biquad_cascade_df2T_init_f64(&inst_df2t_f64, SUB_DF2T_F64_NUM_STAGES, sub_df2t_f64_coeffs, state_df2t_f64);
    arm_biquad_cascade_df2T_f64(&inst_df2t_f64, sub_in_f64, out_df2t_f64, N_SAMPLES);

    double max_err_df1_f32 = 0.0, max_err_df2t_f32 = 0.0, max_err_df2t_f64 = 0.0;
    for (int i = 0; i < N_SAMPLES; ++i) {
        double e1 = fabs((double)out_df1_f32[i] - REF_SUB_F32[i]);
        double e2 = fabs((double)out_df2t_f32[i] - REF_SUB_F32[i]);
        double e3 = fabs((double)out_df2t_f64[i] - REF_SUB_F64[i]);
        if (e1 > max_err_df1_f32) max_err_df1_f32 = e1;
        if (e2 > max_err_df2t_f32) max_err_df2t_f32 = e2;
        if (e3 > max_err_df2t_f64) max_err_df2t_f64 = e3;
    }

    printf("{\n");
    printf("  \"eq_q31_unscaled_snr_db\": %.4f,\n", snr_u31);
    printf("  \"eq_q31_scaled_snr_db\": %.4f,\n", snr_s31);
    printf("  \"eq_q31_snr_gain_db\": %.4f,\n", snr_s31 - snr_u31);
    printf("  \"eq_q31_scaled_clips\": %d,\n", eq_s31_clips);
    printf("  \"eq_q15_unscaled_snr_db\": %.4f,\n", snr_u15);
    printf("  \"eq_q15_scaled_raw_snr_db\": %.4f,\n", snr_s15_qtf);
    printf("  \"eq_q15_scaled_ac_snr_db\": %.4f,\n", snr_s15_ac);
    printf("  \"eq_q15_scaled_dc_bias\": %.6f,\n", dc_s15_qtf);
    printf("  \"eq_q15_scaled_clips\": %d,\n", eq_s15_clips);
    printf("  \"room_q15_ac_noise_dbfs\": %.4f,\n", r_ac15);
    printf("  \"room_q15_raw_noise_dbfs\": %.4f,\n", r_raw15);
    printf("  \"room_q31_ac_noise_dbfs\": %.4f,\n", r_ac31);
    printf("  \"room_q31_raw_noise_dbfs\": %.4f,\n", r_raw31);
    printf("  \"room_q15_clips\": %d,\n", rq15_clips);
    printf("  \"room_q31_clips\": %d,\n", rq31_clips);
    printf("  \"wcpg_q15_clips\": %d,\n", wcpg_clips);
    printf("  \"wcpg_q15_peak_linear\": %.6f,\n", (double)wcpg_peak_int / 32768.0);
    printf("  \"sub_df1_f32_max_err\": %.12e,\n", max_err_df1_f32);
    printf("  \"sub_df2t_f32_max_err\": %.12e,\n", max_err_df2t_f32);
    printf("  \"sub_df2t_f64_max_err\": %.12e\n", max_err_df2t_f64);
    printf("}\n");
    return 0;
}
'''
        (td / 'main.c').write_text(main_c, encoding='utf-8')

        cmsis_srcs = '\n    '.join(
            f'"{(cmsis_root / rel).as_posix()}"' for rel in CMSIS_BIQUAD_SOURCES
        )
        cmakelists = f'''cmake_minimum_required(VERSION 3.16)
project(dexted_official_cmsis_verify C)
set(CMAKE_C_STANDARD 11)
add_executable(verify_cmsis
    main.c
    {cmsis_srcs}
)
# CMSIS-DSP's upstream portable host intrinsics are selected explicitly.
if(NOT MSVC)
    target_compile_definitions(verify_cmsis PRIVATE __GNUC_PYTHON__)
endif()
target_include_directories(verify_cmsis PRIVATE
    "{gen_inc.as_posix()}"
    "{(cmsis_root / "Include").as_posix()}"
    "{(cmsis_root / "PrivateInclude").as_posix()}"
)
if(UNIX AND NOT APPLE)
    target_link_libraries(verify_cmsis PRIVATE m)
endif()
'''
        (td / 'CMakeLists.txt').write_text(cmakelists, encoding='utf-8')

        build_dir = td / 'build'
        if shutil.which('cmake'):
            subprocess.run(
                ['cmake', '-S', str(td), '-B', str(build_dir), '-DCMAKE_BUILD_TYPE=Release'],
                check=True,
                capture_output=True,
                text=True,
            )
            subprocess.run(
                ['cmake', '--build', str(build_dir), '--config', 'Release'],
                check=True,
                capture_output=True,
                text=True,
            )

        else:
            build_dir.mkdir()
            subprocess.run([
                'cc', '-std=c11', '-O3', '-D__GNUC_PYTHON__',
                '-I', gen_inc, '-I', cmsis_root/'Include', '-I', cmsis_root/'PrivateInclude',
                td/'main.c', *(cmsis_root/rel for rel in CMSIS_BIQUAD_SOURCES),
                '-o', build_dir/'verify_cmsis', '-lm',
            ], check=True)

        exe_candidates = [
            build_dir / 'Release' / 'verify_cmsis.exe',
            build_dir / 'verify_cmsis.exe',
            build_dir / 'verify_cmsis',
        ]
        exe = next((p for p in exe_candidates if p.is_file()), None)
        if exe is None:
            raise RuntimeError('Compiled official CMSIS-DSP test binary not found')

        run_out = subprocess.run([str(exe)], check=True, capture_output=True, text=True)
        measured = json.loads(run_out.stdout)

    # 3. Assert strict mathematical & real Arm CMSIS-DSP kernel invariants
    assert measured['eq_q31_snr_gain_db'] > 80.0, f'Expected >80 dB Q31 SNR boost, got {measured}'
    assert measured['eq_q31_scaled_clips'] == 0
    assert measured['eq_q15_scaled_clips'] == 0
    assert measured['eq_q15_scaled_raw_snr_db'] > measured['eq_q15_unscaled_snr_db'] + 8.0
    assert measured['eq_q15_scaled_ac_snr_db'] > 25.0, f'Expected >25 dB Q15 AC SNR, got {measured}'
    assert measured['room_q15_clips'] == 0 and measured['room_q31_clips'] == 0
    assert measured['wcpg_q15_clips'] == 0, f'WCPG-certified Q15 clipped: {measured}'
    assert measured['wcpg_q15_peak_linear'] <= hdr_wcpg_q15.wcpg_max_register_peak + 1e-4
    assert measured['room_q31_ac_noise_dbfs'] < -130.0
    assert measured['room_q31_raw_noise_dbfs'] < -110.0
    q15_ac_diff = abs(measured['room_q15_ac_noise_dbfs'] - fp_room_q15.rounding_noise_dbfs)
    q31_ac_diff = abs(measured['room_q31_ac_noise_dbfs'] - fp_room_q31.rounding_noise_dbfs)
    assert q15_ac_diff <= 6.0, f'Q15 AC noise vs Parseval L2 mismatch: {q15_ac_diff:.2f} dB'
    assert q31_ac_diff <= 6.0, f'Q31 AC noise vs Parseval L2 mismatch: {q31_ac_diff:.2f} dB'
    assert measured['sub_df1_f32_max_err'] < 1e-3
    assert measured['sub_df2t_f32_max_err'] < 1e-3
    assert measured['sub_df2t_f64_max_err'] < 1e-11

    return {
        'schema': 'dexted-dsp/official-cmsis-dsp-audit/v1',
        'status': 'passed',
        'upstream_repo': CMSIS_DSP_REPO,
        'upstream_tag': CMSIS_DSP_TAG,
        'upstream_commit': CMSIS_DSP_COMMIT,
        'upstream_license': 'Apache-2.0',
        'kernels_linked': list(CMSIS_BIQUAD_SOURCES),
        'measured': measured,
        'parseval_l2_predictions': {
            'room_q15_predicted_dbfs': round(fp_room_q15.rounding_noise_dbfs, 4),
            'room_q15_ac_diff_db': round(q15_ac_diff, 4),
            'room_q31_predicted_dbfs': round(fp_room_q31.rounding_noise_dbfs, 4),
            'room_q31_ac_diff_db': round(q31_ac_diff, 4),
        },
        'wcpg_bound_linear': round(hdr_wcpg_q15.wcpg_max_register_peak, 6),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Verify Dexted DSP C headers against official Arm CMSIS-DSP.')
    parser.add_argument(
        '--cmsis-dir',
        type=Path,
        default=Path(tempfile.gettempdir()) / f'cmsis-dsp-{CMSIS_DSP_TAG}',
        help='Directory containing or caching ARM-software/CMSIS-DSP sparse checkout.',
    )
    args = parser.parse_args(argv)
    report = run_verification(args.cmsis_dir)
    print(json.dumps(report, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
