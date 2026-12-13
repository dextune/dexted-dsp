"""Parsers for practical DSP filter formats.

Supported formats:
- SciPy 6-column SOS arrays: [b0, b1, b2, a0, a1, a2]
- AutoEq / Equalizer APO / Room EQ Wizard (REW) ParametricEQ.txt
- CamillaDSP YAML filter definitions (Biquad Free/Peaking/Lowshelf/Highshelf/Lowpass/Highpass + Gain)
- CMSIS-DSP fixed-point Q15 / Q31 and floating-point F32 / DF2T F32 / DF2T F64 coefficients
"""
from __future__ import annotations

import math
from pathlib import Path
import re
from typing import Iterable, Sequence

from dexted_dsp.filters.model import Biquad, finite_float, positive_gamma
from dexted_dsp.io._eq import ParsedFilterInput, _apply_preamp_to_first, _rbj_biquad
from dexted_dsp.io.camilladsp import parse_camilladsp_yaml, patch_camilladsp_preamp
from dexted_dsp.io.envelope import parse_json_document, read_bounded_file


def from_cmsis_q(
    sections_q: Iterable[Sequence[int]],
    *,
    fmt: str = 'q31',
    post_shift: int = 0,
    negate_feedback: bool = True,
) -> tuple[Biquad, ...]:
    """Convert CMSIS-DSP fixed-point Q15 or Q31 biquad coefficients to exact Biquads.

    Q31 uses [b0, b1, b2, a1, a2]. Q15 inserts a zero after b0. Legacy
    unpadded Q15 rows are also accepted. Integers are scaled by
    2^-(frac_bits - post_shift). By default CMSIS-DSP uses positive feedback signs
    (y[n] = b0*x[n] + ... + a1*y[n-1] + a2*y[n-2]), so `negate_feedback=True`
    converts them to standard transfer-function denominator form (1 + a1*z^-1 + a2*z^-2).
    """
    if fmt not in ('q15', 'q31'):
        raise ValueError("fmt must be 'q15' or 'q31'")
    if type(post_shift) is not int or not -16 <= post_shift <= (30 if fmt == 'q31' else 16):
        raise ValueError('post_shift is outside the supported decoding range')
    frac_bits = 15 if fmt == 'q15' else 31
    scale = math.ldexp(1.0, post_shift - frac_bits)
    out: list[Biquad] = []
    for row in sections_q:
        vals = list(row)
        if any(type(v) is not int or not -(1 << frac_bits) <= v < (1 << frac_bits) for v in vals):
            raise ValueError(f'each CMSIS-DSP coefficient must be a signed {frac_bits + 1}-bit integer')
        if fmt == 'q15' and len(vals) == 6 and vals[1] == 0:
            del vals[1]
        if len(vals) != 5:
            raise ValueError('invalid CMSIS-DSP row layout or nonzero Q15 padding')
        b0, b1, b2, a1, a2 = (v * scale for v in vals)
        if negate_feedback:
            a1, a2 = -a1, -a2
        out.append(Biquad.from_coefficients([b0, b1, b2, a1, a2], precision='float64'))
    if not out:
        raise ValueError('at least one CMSIS-DSP section is required')
    return tuple(out)


def from_cmsis_float(
    sections_f: Iterable[Sequence[float]],
    *,
    fmt: str = 'f32',
    negate_feedback: bool = True,
) -> tuple[Biquad, ...]:
    """Convert CMSIS-DSP floating-point (DF1 F32 or DF2T F32/F64) rows to exact Biquads.

    Both Direct Form I (`f32`) and Direct Form II Transposed (`df2t_f32`, `df2t_f64`)
    store five coefficients per stage `[b0, b1, b2, a1, a2]` with positive feedback
    signs (`-a1_std`, `-a2_std`). Values are rounded to the target IEEE-754 precision.
    """
    if fmt not in ('f32', 'df2t_f32', 'df2t_f64'):
        raise ValueError("fmt must be 'f32', 'df2t_f32', or 'df2t_f64'")
    precision = 'float64' if fmt == 'df2t_f64' else 'float32'
    out: list[Biquad] = []
    for row in sections_f:
        vals = [finite_float(v) for v in row]
        if len(vals) != 5:
            raise ValueError('each CMSIS-DSP floating-point stage requires 5 coefficients')
        b0, b1, b2, a1, a2 = vals
        if negate_feedback:
            a1, a2 = -a1, -a2
        out.append(Biquad.from_coefficients([b0, b1, b2, a1, a2], precision=precision))
    if not out:
        raise ValueError('at least one CMSIS-DSP section is required')
    return tuple(out)


_NUMBER = r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
_FC_NUMBER = r'[+]?(?:(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?'
_PREAMP_RE = re.compile(rf'Preamp\s*:\s*({_NUMBER})\s*dB', re.IGNORECASE)
_REW_METADATA_RE = re.compile(
    r'(?:Filter\s+Settings\s+file|Room\s+EQ\s+V[0-9A-Za-z._-]+|Dated\s*:.*|Notes\s*:.*|Equalis(?:er|zer)\s*:.*)',
    re.IGNORECASE,
)
_DISABLED_FILTER_RE = re.compile(
    r'Filter(?:\s+[0-9]+)?\s*:\s*(?:OFF(?:\s+.*)?|ON\s+None)',
    re.IGNORECASE,
)
_FILTER_RE = re.compile(
    rf'Filter(?:\s+[0-9]+)?\s*:\s*ON\s+'
    rf'(PK|PEQ|LSC|LS|HSC|HS|LP|LPQ|HP|HPQ|NO|NOTCH|AP|ALLPASS|BP|BANDPASS)\s+'
    rf'Fc\s+({_FC_NUMBER})\s*Hz'
    rf'(?:\s+Gain\s+({_NUMBER})\s*dB)?'
    rf'(?:\s+Q\s+({_NUMBER}))?',
    re.IGNORECASE,
)


def parse_autoeq_txt(
    text: str,
    *,
    sample_rate_hz: float = 48000.0,
    precision: str = 'float64',
    apply_preamp: bool = True,
) -> ParsedFilterInput:
    """Parse Equalizer APO / AutoEq / REW ParametricEQ.txt into exact Biquad sections."""
    fs = positive_gamma(sample_rate_hz)
    preamp_db: float | None = None
    sections: list[Biquad] = []

    for line_number, line in enumerate(text.splitlines(), 1):
        stripped = line.partition('#')[0].strip()
        if not stripped or _DISABLED_FILTER_RE.fullmatch(stripped) or _REW_METADATA_RE.fullmatch(stripped):
            continue
        m_pre = _PREAMP_RE.fullmatch(stripped)
        if m_pre:
            if preamp_db is not None:
                raise ValueError('multiple AutoEq Preamp commands are unsupported')
            preamp_db = finite_float(float(m_pre.group(1)))
            continue
        m_flt = _FILTER_RE.fullmatch(stripped)
        if not m_flt:
            raise ValueError(f'unsupported or malformed AutoEq command on line {line_number}')
        ftype, fc_s, gain_s, q_s = m_flt.groups()
        ftype = ftype.upper()
        gain_filter = ftype in ('PK', 'PEQ', 'LSC', 'LS', 'HSC', 'HS')
        requires_q = ftype in ('PK', 'PEQ', 'LPQ', 'HPQ', 'AP', 'ALLPASS', 'BP', 'BANDPASS')
        if gain_filter != (gain_s is not None) or (
            (requires_q and q_s is None)
            or (ftype in ('LP', 'HP') and q_s is not None)
        ):
            raise ValueError(f'unsupported AutoEq filter parameters on line {line_number}')
        fc_val = float(fc_s.replace(',', ''))
        sections.append(_rbj_biquad(
            ftype, fc_val, fs, gain_db=float(gain_s) if gain_filter else 0.0,
            q=float(q_s) if q_s is not None else math.sqrt(0.5), precision=precision,
        ))

    if not sections:
        raise ValueError('no active Equalizer APO / AutoEq filters found')
    final_sections = (
        _apply_preamp_to_first(sections, preamp_db, precision)
        if apply_preamp and preamp_db is not None and preamp_db != 0.0
        else tuple(sections)
    )
    return ParsedFilterInput(
        format='autoeq',
        sections=final_sections,
        precision=precision,
        sample_rate_hz=fs,
        preamp_db=preamp_db,
        max_gain=1.0,
    )


def patch_autoeq_preamp(text: str, preamp_db: float) -> str:
    """Return AutoEq / Equalizer APO text with `Preamp: <val> dB` updated or inserted."""
    val = finite_float(preamp_db)
    preamp_line = f'Preamp: {val:.2f} dB'
    lines = text.splitlines()
    replaced = False
    out: list[str] = []
    for line in lines:
        if not replaced and _PREAMP_RE.fullmatch(line.partition('#')[0].strip()):
            out.append(preamp_line)
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.insert(0, preamp_line)
    return '\n'.join(out) + ('\n' if text.endswith('\n') or out else '')


def load_filter_file(
    path: Path,
    *,
    fmt: str = 'auto',
    sample_rate_hz: float | None = None,
    precision: str = 'float64',
    apply_preamp: bool = True,
    channel: int | None = None,
) -> ParsedFilterInput:
    """Load a filter file in Dexted JSON, SciPy 6-col JSON, AutoEq .txt, or CamillaDSP .yml."""
    raw_bytes = read_bounded_file(path)
    suffix = path.suffix.lower()
    chosen = fmt
    if chosen == 'auto':
        if suffix in ('.yml', '.yaml'):
            chosen = 'camilladsp'
        elif suffix == '.txt':
            chosen = 'autoeq'
        else:
            chosen = 'json'

    if channel is not None and chosen != 'camilladsp':
        raise ValueError('channel selection requires a CamillaDSP pipeline')
    if chosen == 'autoeq':
        return parse_autoeq_txt(
            raw_bytes.decode('utf-8'),
            sample_rate_hz=48000.0 if sample_rate_hz is None else sample_rate_hz,
            precision=precision,
            apply_preamp=apply_preamp,
        )
    if chosen == 'camilladsp':
        return parse_camilladsp_yaml(
            raw_bytes.decode('utf-8'), sample_rate_hz=sample_rate_hz,
            precision=precision, apply_preamp=apply_preamp, channel=channel,
        )
    if chosen == 'json':
        # Support standard Dexted JSON (5-col or 6-col) as well as raw SciPy SOS JSON arrays
        if raw_bytes.lstrip().startswith(b'['):
            obj = parse_json_document(raw_bytes)
        else:
            obj = None
        if isinstance(obj, list):
            if not 1 <= len(obj) <= 64:
                raise ValueError('one to 64 sections are required')
            rows = []
            for row in obj:
                if not isinstance(row, list) or len(row) not in (5, 6):
                    raise ValueError('each JSON SOS row must have 5 or 6 numeric coefficients')
                if len(row) == 6:
                    a0 = finite_float(row[3])
                    if a0 == 0.0:
                        raise ValueError('a0 cannot be zero')
                    vals = [finite_float(row[0]) / a0, finite_float(row[1]) / a0,
                            finite_float(row[2]) / a0, finite_float(row[4]) / a0,
                            finite_float(row[5]) / a0]
                else:
                    vals = row
                rows.append(Biquad.from_coefficients(vals, precision=precision))
            return ParsedFilterInput(
                format='scipy-sos-json',
                sections=tuple(rows),
                precision=precision,
                sample_rate_hz=None if sample_rate_hz is None else positive_gamma(sample_rate_hz),
                max_gain=1.0,
            )
        from dexted_dsp.io.request import parse_filter_request
        req = parse_filter_request(raw_bytes)
        if (req.sample_rate_hz is not None and sample_rate_hz is not None
                and positive_gamma(sample_rate_hz) != req.sample_rate_hz):
            raise ValueError('sample rate conflicts with the canonical JSON request')
        return ParsedFilterInput(
            format='dexted-json',
            sections=req.sections,
            precision=req.precision,
            sample_rate_hz=req.sample_rate_hz if sample_rate_hz is None else positive_gamma(sample_rate_hz),
            max_gain=req.max_gain, kind=req.kind, gain_declared=req.gain_declared,
        )
    raise ValueError(f'unsupported format: {fmt}')
