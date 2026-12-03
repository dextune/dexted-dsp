"""Static, channel-preserving CamillaDSP filter pipelines."""
from __future__ import annotations

import math
import re

from dexted_dsp.filters.model import Biquad, finite_float, positive_gamma
from dexted_dsp.io._eq import ParsedFilterInput, _rbj_biquad


def _read_yaml(text):
    try:
        import yaml
    except ImportError as exc:
        raise ValueError("CamillaDSP YAML requires the dexted-dsp[camilladsp] extra") from exc

    class Loader(yaml.SafeLoader):
        # CamillaDSP uses YAML 1.2 boolean spellings.
        yaml_implicit_resolvers = {
            key: [(tag, rule) for tag, rule in entries if tag not in
                  ('tag:yaml.org,2002:bool', 'tag:yaml.org,2002:timestamp', 'tag:yaml.org,2002:int')]
            for key, entries in yaml.SafeLoader.yaml_implicit_resolvers.items()
        }

        def compose_node(self, parent, index):
            if self.check_event(yaml.AliasEvent):
                raise ValueError('YAML aliases are unsupported')
            return super().compose_node(parent, index)

        def construct_mapping(self, node, deep=False):
            mapping = {}
            for key_node, value_node in node.value:
                key = self.construct_object(key_node, deep=deep)
                if not isinstance(key, str) or key in mapping:
                    raise ValueError('CamillaDSP keys must be unique strings')
                mapping[key] = self.construct_object(value_node, deep=deep)
            return mapping

    Loader.add_implicit_resolver('tag:yaml.org,2002:bool', re.compile(r'^(?:true|false)$', re.I), 'tTfF')
    Loader.add_implicit_resolver('tag:yaml.org,2002:int', re.compile(r'^[+-]?(?:[0-9]+|0x[0-9a-fA-F]+|0b[01]+)$'), '-+0123456789')
    Loader.add_constructor('tag:yaml.org,2002:int', lambda loader, node: _yaml_int(loader.construct_scalar(node)))
    Loader.add_implicit_resolver('tag:yaml.org,2002:float',
                                 re.compile(r'^[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)[eE][+-]?[0-9]+$'),
                                 '-+0123456789.')
    try:
        config = yaml.load(text, Loader=Loader)
    except yaml.YAMLError as exc:
        raise ValueError('invalid CamillaDSP YAML') from exc
    return yaml, _mapping(config, 'configuration')


def _yaml_int(value):
    unsigned = value.lstrip('+-')
    return int(value, 0 if unsigned.startswith(('0x', '0b')) else 10)


def _mapping(value, label, fields=None):
    if not isinstance(value, dict) or (fields is not None and value.keys() - fields):
        raise ValueError(f'invalid or unsupported CamillaDSP {label}')
    return value


def _bool_field(mapping, key):
    value = mapping.get(key)
    if value is not None and type(value) is not bool:
        raise ValueError(f'CamillaDSP {key} must be a boolean')
    return bool(value)


def _pipeline(config, sample_rate_hz):
    filters = _mapping(config.get('filters', {}), 'filters')
    if config.keys() <= {'filters'}:
        # Standalone filter definitions have declaration order and no device routing.
        return filters, positive_gamma(48000 if sample_rate_hz is None else sample_rate_hz), [tuple(filters)], True

    _mapping(config, 'configuration', {'devices', 'filters', 'mixers', 'processors', 'pipeline', 'title', 'description'})
    devices = _mapping(config.get('devices'), 'devices')
    configured_rate = devices.get('samplerate')
    if type(configured_rate) is not int or configured_rate <= 0:
        raise ValueError('CamillaDSP devices.samplerate must be a positive integer')
    if sample_rate_hz is not None and positive_gamma(sample_rate_hz) != configured_rate:
        raise ValueError('sample rate override conflicts with CamillaDSP devices.samplerate')
    chunksize = devices.get('chunksize')
    if type(chunksize) is not int or chunksize <= 0:
        raise ValueError('CamillaDSP devices.chunksize must be a positive integer')
    capture = _mapping(devices.get('capture'), 'capture device')
    playback = _mapping(devices.get('playback'), 'playback device')
    capture_type, playback_type = capture.get('type'), playback.get('type')
    if not isinstance(capture_type, str) or not isinstance(playback_type, str):
        raise ValueError('CamillaDSP capture and playback require explicit device types')
    if (capture_type == 'WavFile' or devices.get('resampler') is not None
            or devices.get('capture_samplerate') not in (None, configured_rate)
            or _bool_field(devices, 'enable_rate_adjust')):
        raise ValueError('CamillaDSP capture-rate overrides and resampling are unsupported')
    count = capture.get('channels')
    if type(count) is not int or not 1 <= count <= 256 or type(playback.get('channels')) is not int or playback['channels'] != count:
        raise ValueError('CamillaDSP requires matching capture and playback channel counts in 1..256')

    channels = [[] for _ in range(count)]
    steps = config.get('pipeline')
    if not isinstance(steps, list):
        raise ValueError('CamillaDSP pipeline must be a list')
    for step in steps:
        step = _mapping(step, 'pipeline step')
        kind = step.get('type')
        if kind not in ('Filter', 'Mixer', 'Processor'):
            raise ValueError('unknown CamillaDSP pipeline step')
        if _bool_field(step, 'bypassed'):
            continue
        if kind != 'Filter':
            raise ValueError(f'active CamillaDSP {kind} steps are unsupported')
        _mapping(step, 'Filter step', {'type', 'names', 'channels', 'bypassed', 'description'})
        selected = step.get('channels')
        selected = list(range(count)) if selected is None else selected
        if (not isinstance(selected, list) or
                any(type(ch) is not int or not 0 <= ch < count for ch in selected) or
                len(selected) != len(set(selected))):
            raise ValueError('invalid CamillaDSP Filter channel list')
        names = step.get('names')
        if not isinstance(names, list) or any(not isinstance(name, str) or name not in filters for name in names):
            raise ValueError('CamillaDSP Filter names must reference defined filters')
        for ch in selected:
            channels[ch].extend(names)
    return filters, float(configured_rate), [tuple(path) for path in channels], False


def _section(flt, fs, precision, apply_gain, *, fragment):
    flt = _mapping(flt, 'filter', {'type', 'parameters', 'description'})
    params = _mapping(flt.get('parameters'), 'filter parameters')
    if flt.get('type') == 'Gain':
        _mapping(params, 'Gain parameters', {'gain', 'scale', 'inverted', 'mute'})
        gain = finite_float(params.get('gain'))
        scale = params.get('scale')
        if scale is None or scale == 'dB':
            if not -150 <= gain <= 150:
                raise ValueError('CamillaDSP dB Gain is outside -150..150')
            factor = 10 ** (gain / 20)
            gain_db = gain
        elif scale == 'linear' and -10 <= gain <= 10:
            factor = gain
            gain_db = 20 * math.log10(abs(gain)) if gain else None
        else:
            raise ValueError('invalid CamillaDSP Gain scale or range')
        if _bool_field(params, 'inverted'):
            factor = -factor
        if _bool_field(params, 'mute'):
            factor = 0.0
        stage = Biquad.from_coefficients([factor, 0, 0, 0, 0], precision=precision) if apply_gain else None
        return stage, gain_db if factor else -math.inf
    if flt.get('type') != 'Biquad':
        raise ValueError('unsupported CamillaDSP filter type')
    kind = params.get('type')
    if kind == 'Free':
        fields = ('b0', 'b1', 'b2', 'a1', 'a2')
        _mapping(params, 'Free parameters', set(fields) | ({'type', 'a0'} if fragment else {'type'}))
        a0 = finite_float(params.get('a0', 1))
        if a0 == 0:
            raise ValueError('Free filter a0 cannot be zero')
        return Biquad.from_coefficients([finite_float(params.get(key)) / a0 for key in fields], precision=precision), None
    if kind not in ('Peaking', 'Lowshelf', 'Highshelf', 'Lowpass', 'Highpass', 'Notch'):
        raise ValueError('unsupported CamillaDSP biquad type')
    needs_gain = kind in ('Peaking', 'Lowshelf', 'Highshelf')
    _mapping(params, f'{kind} parameters', {'type', 'freq', 'q'} | ({'gain'} if needs_gain else set()))
    return _rbj_biquad(kind, params.get('freq'), fs, gain_db=params.get('gain') if needs_gain else 0,
                       q=params.get('q'), precision=precision), None


def parse_camilladsp_yaml(text: str, *, sample_rate_hz: float | None = None,
                          precision: str = 'float64', apply_preamp: bool = True,
                          channel: int | None = None) -> ParsedFilterInput:
    """Read one channel, or all channels when they have identical filter pipelines."""
    _, config = _read_yaml(text)
    filters, fs, paths, fragment = _pipeline(config, sample_rate_hz)
    if channel is None:
        if any(path != paths[0] for path in paths):
            raise ValueError('CamillaDSP channels have different pipelines; select a channel explicitly')
        path = paths[0]
    else:
        if fragment or type(channel) is not int or not 0 <= channel < len(paths):
            raise ValueError('channel selection requires a valid CamillaDSP pipeline channel')
        path = paths[channel]

    stages = []
    gains = []
    for name in path:
        stage, gain = _section(filters[name], fs, precision, apply_preamp, fragment=fragment)
        if stage is not None:
            stages.append(stage)
        if gain is not None:
            gains.append(gain)
    if not stages:
        stages.append(Biquad.from_coefficients([1, 0, 0, 0, 0], precision=precision))
    return ParsedFilterInput('camilladsp', tuple(stages), precision, fs,
                             math.fsum(gains) if gains and -math.inf not in gains else None, channel=channel)


def patch_camilladsp_preamp(text: str, preamp_db: float) -> str:
    """Insert an additional global dB gain as the first executable pipeline stage."""
    yaml, config = _read_yaml(text)
    _, _, _, fragment = _pipeline(config, None)
    if fragment:
        raise ValueError('CamillaDSP deployment requires a complete pipeline and device configuration')
    val = finite_float(preamp_db)
    if not -150 <= val <= 150:
        raise ValueError('CamillaDSP dB Gain is outside -150..150')
    filters = config.setdefault('filters', {})
    name = 'dexted_preamp'
    while name in filters:
        name += '_'
    filters[name] = {'type': 'Gain', 'parameters': {'gain': float(f'{val:.2f}')}}
    config['pipeline'].insert(0, {'type': 'Filter', 'names': [name]})
    return yaml.safe_dump(config, sort_keys=False)
