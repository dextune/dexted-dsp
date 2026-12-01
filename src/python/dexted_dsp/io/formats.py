"""Zero-dependency parsers for practical DSP filter formats.

Supported formats:
- SciPy 6-column SOS arrays: [b0, b1, b2, a0, a1, a2]
- AutoEq / Equalizer APO ParametricEQ.txt (Preamp + PK/LSC/HSC/LP/HP filters)
- CamillaDSP YAML filter definitions (Biquad Free/Peaking/Lowshelf/Highshelf/Lowpass/Highpass + Gain)
- CMSIS-DSP fixed-point Q15 / Q31 coefficients with postShift
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
from typing import Iterable, Sequence

from dexted_dsp.filters.model import Biquad, finite_float, positive_gamma


@dataclass(frozen=True, slots=True)
class ParsedFilterInput:
    """Normalized filter cascade parsed from an external DSP format."""
    format: str
    sections: tuple[Biquad, ...]
    precision: str
    sample_rate_hz: float | None
    preamp_db: float | None = None
    max_gain: float = 1.0


def _rbj_biquad(
    filter_type: str,
    fc: float,
    fs: float,
    *,
    gain_db: float = 0.0,
    q: float = 0.7071067811865476,
    precision: str = 'float64',
) -> Biquad:
    """Compute RBJ Audio EQ Cookbook biquad coefficients normalized by a0."""
    fc = positive_gamma(fc)
    fs = positive_gamma(fs)
    q = positive_gamma(q)
    gain_db = finite_float(gain_db)
    if fc >= 0.5 * fs:
        raise ValueError(f'center frequency {fc} Hz must be below Nyquist ({0.5 * fs} Hz)')

    w0 = 2.0 * math.pi * fc / fs
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)
    alpha = sin_w0 / (2.0 * q)
    a_amp = 10.0 ** (gain_db / 40.0)

    ft = filter_type.upper()
    if ft in ('PK', 'PEAKING'):
        b0 = 1.0 + alpha * a_amp
        b1 = -2.0 * cos_w0
        b2 = 1.0 - alpha * a_amp
        a0 = 1.0 + alpha / a_amp
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha / a_amp
    elif ft in ('LSC', 'LS', 'LOWSHELF'):
        sqrt_a = math.sqrt(a_amp)
        two_sqrt_a_alpha = 2.0 * sqrt_a * alpha
        b0 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha)
        b1 = 2.0 * a_amp * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha)
        a0 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha
        a1 = -2.0 * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha
    elif ft in ('HSC', 'HS', 'HIGHSHELF'):
        sqrt_a = math.sqrt(a_amp)
        two_sqrt_a_alpha = 2.0 * sqrt_a * alpha
        b0 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha)
        b1 = -2.0 * a_amp * ((a_amp - 1.0) + (a_amp + 1.0) * cos_w0)
        b2 = a_amp * ((a_amp + 1.0) + (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha)
        a0 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 + two_sqrt_a_alpha
        a1 = 2.0 * ((a_amp - 1.0) - (a_amp + 1.0) * cos_w0)
        a2 = (a_amp + 1.0) - (a_amp - 1.0) * cos_w0 - two_sqrt_a_alpha
    elif ft in ('LP', 'LPQ', 'LOWPASS'):
        b0 = (1.0 - cos_w0) / 2.0
        b1 = 1.0 - cos_w0
        b2 = (1.0 - cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft in ('HP', 'HPQ', 'HIGHPASS'):
        b0 = (1.0 + cos_w0) / 2.0
        b1 = -(1.0 + cos_w0)
        b2 = (1.0 + cos_w0) / 2.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    elif ft == 'NOTCH':
        b0 = 1.0
        b1 = -2.0 * cos_w0
        b2 = 1.0
        a0 = 1.0 + alpha
        a1 = -2.0 * cos_w0
        a2 = 1.0 - alpha
    else:
        raise ValueError(f'unsupported biquad filter type: {filter_type}')

    return Biquad.from_coefficients(
        [b0 / a0, b1 / a0, b2 / a0, a1 / a0, a2 / a0],
        precision=precision,
    )


def _apply_preamp_to_first(sections: list[Biquad], preamp_db: float, precision: str) -> tuple[Biquad, ...]:
    """Fold a scalar preamp gain (in dB) into the numerator of the first section."""
    scale = 10.0 ** (preamp_db / 20.0)
    first = sections[0]
    scaled = Biquad.from_coefficients(
        [first.b[0] * scale, first.b[1] * scale, first.b[2] * scale, first.a[1], first.a[2]],
        precision=precision,
    )
    return (scaled, *sections[1:])


def from_cmsis_q(
    sections_q: Iterable[Sequence[int]],
    *,
    fmt: str = 'q31',
    post_shift: int = 0,
    negate_feedback: bool = True,
) -> tuple[Biquad, ...]:
    """Convert CMSIS-DSP fixed-point Q15 or Q31 biquad coefficients to exact Biquads.

    CMSIS-DSP stores each section as 5 integers [b0, b1, b2, a1, a2] scaled by
    2^-(frac_bits - post_shift). By default CMSIS-DSP uses positive feedback signs
    (y[n] = b0*x[n] + ... + a1*y[n-1] + a2*y[n-2]), so `negate_feedback=True`
    converts them to standard transfer-function denominator form (1 + a1*z^-1 + a2*z^-2).
    """
    if fmt not in ('q15', 'q31'):
        raise ValueError("fmt must be 'q15' or 'q31'")
    if type(post_shift) is not int or not -16 <= post_shift <= 16:
        raise ValueError('post_shift must be an integer in -16..16')
    frac_bits = 15 if fmt == 'q15' else 31
    scale = math.ldexp(1.0, post_shift - frac_bits)
    out: list[Biquad] = []
    for row in sections_q:
        vals = list(row)
        if len(vals) != 5 or any(type(v) is not int for v in vals):
            raise ValueError('each CMSIS-DSP section must contain 5 integers [b0, b1, b2, a1, a2]')
        b0, b1, b2, a1, a2 = (v * scale for v in vals)
        if negate_feedback:
            a1, a2 = -a1, -a2
        out.append(Biquad.from_coefficients([b0, b1, b2, a1, a2], precision='float64'))
    if not out:
        raise ValueError('at least one CMSIS-DSP section is required')
    return tuple(out)


_PREAMP_RE = re.compile(r'^\s*Preamp\s*:\s*([+-]?\d+(?:\.\d+)?)\s*dB', re.IGNORECASE)
_FILTER_RE = re.compile(
    r'^\s*Filter\s+\d+\s*:\s*(ON|OFF)\s+(PK|LSC|LS|HSC|HS|LP|LPQ|HP|HPQ|NOTCH)\s+'
    r'Fc\s+([+-]?\d+(?:\.\d+)?)\s*Hz'
    r'(?:\s+Gain\s+([+-]?\d+(?:\.\d+)?)\s*dB)?'
    r'(?:\s+Q\s+([+-]?\d+(?:\.\d+)?))?',
    re.IGNORECASE,
)


def parse_autoeq_txt(
    text: str,
    *,
    sample_rate_hz: float = 48000.0,
    precision: str = 'float64',
    apply_preamp: bool = True,
) -> ParsedFilterInput:
    """Parse Equalizer APO / AutoEq ParametricEQ.txt into exact Biquad sections."""
    fs = positive_gamma(sample_rate_hz)
    preamp_db: float | None = None
    sections: list[Biquad] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith('#'):
            continue
        m_pre = _PREAMP_RE.match(stripped)
        if m_pre:
            preamp_db = float(m_pre.group(1))
            continue
        m_flt = _FILTER_RE.match(stripped)
        if m_flt:
            state, ftype, fc_s, gain_s, q_s = m_flt.groups()
            if state.upper() != 'ON':
                continue
            fc = float(fc_s)
            gain_db = float(gain_s) if gain_s is not None else 0.0
            q = float(q_s) if q_s is not None else 0.7071067811865476
            sections.append(_rbj_biquad(ftype, fc, fs, gain_db=gain_db, q=q, precision=precision))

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
        if not replaced and _PREAMP_RE.match(line.strip()):
            out.append(preamp_line)
            replaced = True
        else:
            out.append(line)
    if not replaced:
        out.insert(0, preamp_line)
    return '\n'.join(out) + ('\n' if text.endswith('\n') or out else '')


def parse_camilladsp_yaml(
    text: str,
    *,
    sample_rate_hz: float = 48000.0,
    precision: str = 'float64',
    apply_preamp: bool = True,
) -> ParsedFilterInput:
    """Zero-dependency parser for CamillaDSP YAML `filters:` blocks.

    Supports `type: Biquad` (Free, Peaking, Lowshelf, Highshelf, Lowpass, Highpass, Notch)
    and `type: Gain` (folded into preamp when `apply_preamp=True`).
    """
    fs = positive_gamma(sample_rate_hz)
    lines = text.splitlines()
    in_filters = False
    filters_indent = -1
    current_name: str | None = None
    current_indent = -1
    in_params = False
    params_indent = -1

    parsed_filters: list[dict] = []
    cur: dict | None = None

    for raw in lines:
        stripped = raw.split('#', 1)[0].rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(' '))
        content = stripped.strip()

        if not in_filters:
            if content == 'filters:' or content.startswith('filters:'):
                in_filters = True
                filters_indent = indent
            continue

        if indent <= filters_indent:
            break

        if ':' not in content:
            continue
        key, _, val = content.partition(':')
        key = key.strip()
        val = val.strip().strip('"').strip("'")

        if current_name is None or indent <= current_indent:
            if cur is not None:
                parsed_filters.append(cur)
            current_name = key
            current_indent = indent
            in_params = False
            params_indent = -1
            cur = {'name': key, 'type': None, 'parameters': {}}
            continue

        assert cur is not None
        if key == 'parameters' and not val:
            in_params = True
            params_indent = indent
            continue

        if in_params and indent > params_indent:
            cur['parameters'][key] = val
        else:
            in_params = False
            cur[key] = val

    if cur is not None:
        parsed_filters.append(cur)

    preamp_db = 0.0
    has_preamp = False
    sections: list[Biquad] = []

    for flt in parsed_filters:
        ftype = (flt.get('type') or '').strip()
        params = flt.get('parameters', {})
        if ftype == 'Gain':
            if 'gain' in params:
                preamp_db += float(params['gain'])
                has_preamp = True
            continue
        if ftype != 'Biquad':
            continue
        btype = (params.get('type') or '').strip()
        if btype == 'Free':
            a0 = float(params.get('a0', '1.0'))
            b0 = float(params['b0']) / a0
            b1 = float(params['b1']) / a0
            b2 = float(params['b2']) / a0
            a1 = float(params['a1']) / a0
            a2 = float(params['a2']) / a0
            sections.append(Biquad.from_coefficients([b0, b1, b2, a1, a2], precision=precision))
        elif btype in ('Peaking', 'Lowshelf', 'Highshelf', 'Lowpass', 'Highpass', 'Notch'):
            fc = float(params['freq'])
            gain_db = float(params.get('gain', '0.0'))
            q = float(params.get('q', '0.7071067811865476'))
            sections.append(_rbj_biquad(btype, fc, fs, gain_db=gain_db, q=q, precision=precision))

    if not sections:
        raise ValueError('no supported CamillaDSP Biquad filters found')
    final_sections = (
        _apply_preamp_to_first(sections, preamp_db, precision)
        if apply_preamp and has_preamp and preamp_db != 0.0
        else tuple(sections)
    )
    return ParsedFilterInput(
        format='camilladsp',
        sections=final_sections,
        precision=precision,
        sample_rate_hz=fs,
        preamp_db=preamp_db if has_preamp else None,
        max_gain=1.0,
    )


def patch_camilladsp_preamp(text: str, preamp_db: float) -> str:
    """Update the first `type: Gain` filter in CamillaDSP YAML or insert a `dexted_preamp` filter."""
    val = finite_float(preamp_db)
    lines = text.splitlines()
    in_filters = False
    filters_indent = -1
    filters_line_idx = -1
    child_indent: int | None = None
    in_gain_filter = False
    gain_filter_indent = -1

    for idx, raw in enumerate(lines):
        stripped = raw.split('#', 1)[0].rstrip()
        if not stripped.strip():
            continue
        indent = len(stripped) - len(stripped.lstrip(' '))
        content = stripped.strip()

        if not in_filters:
            if content == 'filters:' or content.startswith('filters:'):
                in_filters = True
                filters_indent = indent
                filters_line_idx = idx
            continue

        if indent <= filters_indent:
            break

        if child_indent is None and indent > filters_indent:
            child_indent = indent

        if ':' not in content:
            continue
        key, _, v = content.partition(':')
        key = key.strip()
        v = v.strip().strip('"').strip("'")

        if indent == child_indent:
            in_gain_filter = False
            gain_filter_indent = indent
            continue

        if key == 'type' and v == 'Gain':
            in_gain_filter = True
            continue

        if in_gain_filter and key == 'gain' and indent > gain_filter_indent:
            prefix = raw[:len(raw) - len(raw.lstrip(' '))]
            lines[idx] = f'{prefix}gain: {val:.2f}'
            return '\n'.join(lines) + ('\n' if text.endswith('\n') else '')

    if filters_line_idx < 0:
        raise ValueError('no `filters:` block found in CamillaDSP YAML')

    pad1 = ' ' * (filters_indent + 2)
    pad2 = ' ' * (filters_indent + 4)
    pad3 = ' ' * (filters_indent + 6)
    block = [
        f'{pad1}dexted_preamp:',
        f'{pad2}type: Gain',
        f'{pad2}parameters:',
        f'{pad3}gain: {val:.2f}',
    ]
    out = lines[:filters_line_idx + 1] + block + lines[filters_line_idx + 1:]
    return '\n'.join(out) + ('\n' if text.endswith('\n') or out else '')


def load_filter_file(
    path: Path,
    *,
    fmt: str = 'auto',
    sample_rate_hz: float | None = None,
    precision: str = 'float64',
    apply_preamp: bool = True,
) -> ParsedFilterInput:
    """Load a filter file in Dexted JSON, SciPy 6-col JSON, AutoEq .txt, or CamillaDSP .yml."""
    raw_bytes = path.read_bytes()
    suffix = path.suffix.lower()
    chosen = fmt
    if chosen == 'auto':
        if suffix in ('.yml', '.yaml'):
            chosen = 'camilladsp'
        elif suffix == '.txt':
            chosen = 'autoeq'
        else:
            chosen = 'json'

    if chosen == 'autoeq':
        return parse_autoeq_txt(
            raw_bytes.decode('utf-8'),
            sample_rate_hz=48000.0 if sample_rate_hz is None else sample_rate_hz,
            precision=precision,
            apply_preamp=apply_preamp,
        )
    if chosen == 'camilladsp':
        return parse_camilladsp_yaml(
            raw_bytes.decode('utf-8'),
            sample_rate_hz=48000.0 if sample_rate_hz is None else sample_rate_hz,
            precision=precision,
            apply_preamp=apply_preamp,
        )
    if chosen == 'json':
        # Support standard Dexted JSON (5-col or 6-col) as well as raw SciPy SOS JSON arrays
        obj = json.loads(raw_bytes.decode('utf-8'))
        if isinstance(obj, list):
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
            if not rows:
                raise ValueError('SOS array must be nonempty')
            return ParsedFilterInput(
                format='scipy-sos-json',
                sections=tuple(rows),
                precision=precision,
                sample_rate_hz=sample_rate_hz,
                max_gain=1.0,
            )
        from dexted_dsp.io.request import parse_filter_request
        req = parse_filter_request(raw_bytes)
        return ParsedFilterInput(
            format='dexted-json',
            sections=req.sections,
            precision=req.precision,
            sample_rate_hz=req.sample_rate_hz if sample_rate_hz is None else sample_rate_hz,
            max_gain=req.max_gain,
        )
    raise ValueError(f'unsupported format: {fmt}')
