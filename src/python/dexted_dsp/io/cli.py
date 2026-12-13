"""File-only offline checks, certified headroom analysis, inspection, and deterministic demos."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile
from dexted_dsp import Biquad, certify, certify_cascade, verify_biquad, verify_cascade, __version__
from dexted_dsp.io.envelope import (MAX_INPUT_BYTES, MAX_PROOF_BYTES, read_bounded_file,
                       parse_json_object, parse_certificate_json)
from dexted_dsp.io.request import parse_filter_request
from dexted_dsp.filters.model import positive_gamma


def load_json(path, *, max_bytes=MAX_INPUT_BYTES):
    """Compatibility helper using the shared bounded, duplicate-safe parser."""
    return parse_json_object(read_bounded_file(path, max_bytes=max_bytes), max_bytes=max_bytes)


def load_filter(path):
    request = parse_filter_request(read_bounded_file(path))
    return request.kind, request.sections, request.max_gain


def _same_file(left: Path, right: Path) -> bool:
    if left.resolve() == right.resolve():
        return True
    try:
        return left.samefile(right)
    except FileNotFoundError:
        return False


def _write_deployment_file(path: Path, content: str, *, recheck=None) -> None:
    """Publish complete verified text with a same-directory atomic replacement."""
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if recheck is not None and not recheck(temporary):
            raise ValueError('staged deployment bytes failed independent verification')
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _request_gain(parsed, supplied):
    gain = parsed.max_gain if supplied is None else positive_gamma(supplied)
    if parsed.gain_declared and gain > parsed.max_gain:
        raise ValueError('cannot relax the gain declared in the canonical JSON request')
    return gain


def _export_cmsis_command(args):
    from fractions import Fraction
    import re
    from dexted_dsp.io.cmsis import export_cmsis_c_header
    from dexted_dsp.io.cmsis_manifest import MAX_DEPLOYMENT_BYTES, verify_cmsis_deployment
    from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy
    from dexted_dsp.io.formats import load_filter_file

    output = args.manifest or args.output
    if output is not None and any(_same_file(output, source) for source in (args.input, args.policy) if source):
        raise ValueError('output must not overwrite input or trusted policy')
    policy = CmsisDeploymentPolicy.from_bytes(read_bounded_file(args.policy)) if args.policy else None
    if policy is not None and any(value is not None for value in (
        args.sample_rate, args.wcpg_max_input, args.symbol, args.max_gain,
        args.post_shift, args.wcpg_acc_guard_bits,
    )):
        raise ValueError('supply either --policy or individual policy parameters')
    input_cap = args.wcpg_max_input
    if input_cap is not None and (len(input_cap) > 160 or not re.fullmatch(
        r'(?:[0-9]+/[1-9][0-9]*|(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?)', input_cap
    )):
        raise ValueError('invalid exact input amplitude cap')

    parsed = load_filter_file(
        args.input, fmt=args.format, sample_rate_hz=policy.sample_rate_hz if policy else args.sample_rate,
        precision='float64', apply_preamp=True, channel=args.channel,
    )
    if policy is not None and parsed.sample_rate_hz is not None and parsed.sample_rate_hz != policy.sample_rate_hz:
        raise ValueError('filter sample rate differs from the supplied policy')
    if policy and parsed.gain_declared and parsed.max_gain != policy.max_gain:
        raise ValueError('filter gain differs from the supplied policy')
    gain = _request_gain(parsed, args.max_gain)
    result = export_cmsis_c_header(
        parsed.sections, fmt=args.fmt or (policy.profile.fmt if policy else 'q31'),
        symbol='dexted_eq' if args.symbol is None else args.symbol,
        post_shift=args.post_shift, max_gain=1.0 if policy else gain, optimize_stages=not args.no_optimize_stages,
        stage_strategy=args.stage_order, expected_coefficients_sha256=args.expected_coefficients_sha256,
        scale_stage_gains=args.scale_gains, apply_safe_preamp=args.safe_preamp, engine=args.engine,
        verify_wcpg=args.verify_wcpg, wcpg_max_input=Fraction(input_cap) if input_cap is not None else 1,
        wcpg_quantization=args.wcpg_quantization, wcpg_accumulator_guard_bits=args.wcpg_acc_guard_bits,
        verification_level=args.verification_level, hardware_profile=args.hardware_profile,
        sample_rate_hz=48000.0 if policy else (parsed.sample_rate_hz or 48000.0), deployment_policy=policy,
        diagnostics=args.diagnostics,
    )
    payload = result.as_dict()
    payload.update(input_format=parsed.format, sample_rate_hz=parsed.sample_rate_hz)
    if args.manifest is not None and result.verification_level.value != 'hardware_safe':
        raise ValueError('a deployment manifest requires hardware_safe export')
    if result.verified:
        if args.manifest is not None:
            def recheck(path):
                snapshot = read_bounded_file(path, max_bytes=MAX_DEPLOYMENT_BYTES)
                return verify_cmsis_deployment(snapshot, result.deployment_policy).deployment_approved
            _write_deployment_file(args.manifest, result.deployment_bundle.decode('ascii'), recheck=recheck)
            payload['manifest_path'] = str(args.manifest)
        elif args.output is not None:
            _write_deployment_file(args.output, result.header_text)
            payload['header_path'] = str(args.output)
        else:
            payload['header_text'] = result.header_text
            if result.deployment_bundle is not None:
                payload['deployment_bundle'] = json.loads(result.deployment_bundle)
    print(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False))
    if result.verified:
        return 0
    if result.verification_status in ('unknown', 'resource_limited'):
        return 3
    return 2 if result.verification_status == 'verification_failed' else 1


def _verify_cmsis_command(args):
    from dexted_dsp.io.cmsis_manifest import MAX_DEPLOYMENT_BYTES, MAX_HEADER_BYTES, verify_cmsis_deployment
    from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy

    if args.output is not None and any(
        _same_file(args.output, source) for source in (args.manifest, args.policy, args.header) if source
    ):
        raise ValueError('output must not overwrite the bundle, policy, or checked header')
    policy = CmsisDeploymentPolicy.from_bytes(read_bounded_file(args.policy))
    snapshot = read_bounded_file(args.manifest, max_bytes=MAX_DEPLOYMENT_BYTES)
    header = read_bounded_file(args.header, max_bytes=MAX_HEADER_BYTES) if args.header else None
    result = verify_cmsis_deployment(snapshot, policy, header=header,
                                     expected_coefficients_sha256=args.expected_coefficients_sha256)
    if result.deployment_approved and args.output is not None:
        _write_deployment_file(args.output, result.header.decode('ascii'))
    print(json.dumps({'status': result.status, 'deployment_approved': result.deployment_approved}))
    if result.deployment_approved:
        return 0
    if result.status == 'resource_limited':
        return 3
    return 1 if result.status in ('register_bound_exceeded', 'accumulator_bound_exceeded') else 2


def _parse_band_cli_token(token: str):
    from dexted_dsp.certification.mask import BandSpec
    parts = token.split(':')
    if len(parts) not in (4, 5):
        raise ValueError("expected --band 'low_hz:high_hz:[min_db]:[max_db][:label]'")
    low_hz = float(parts[0])
    high_hz = float(parts[1])
    min_db = None if parts[2] == '' else float(parts[2])
    max_db = None if parts[3] == '' else float(parts[3])
    label = parts[4] if len(parts) == 5 and parts[4] != '' else None
    return BandSpec.from_db(low_hz, high_hz, min_db=min_db, max_db=max_db, label=label)


def _load_cli_bands(mask_path: Path | None, band_tokens: list[str] | None):
    from dexted_dsp.certification.mask import BandSpec
    bands = []
    if mask_path is not None:
        doc = parse_json_object(read_bounded_file(mask_path, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
        raw_bands = doc.get('bands')
        if not isinstance(raw_bands, list) or not raw_bands:
            raise ValueError("mask JSON must contain a non-empty 'bands' list")
        bands.extend(BandSpec.from_dict(item) for item in raw_bands)
    if band_tokens:
        bands.extend(_parse_band_cli_token(tok) for tok in band_tokens)
    if not bands:
        raise ValueError('supply --mask <mask.json> and/or one or more --band low_hz:high_hz:[min_db]:[max_db] specs')
    return tuple(bands)


def _parse_delay_band_cli_token(token: str):
    from dexted_dsp.certification.phase_delay import PhaseDelayBandSpec
    parts = token.split(':')
    if len(parts) not in (5, 6):
        raise ValueError(
            "expected --delay-band 'low_hz:high_hz:[min_samples]:[max_samples]:[max_ripple_samples][:label]'"
        )
    low_hz = float(parts[0])
    high_hz = float(parts[1])
    min_gd = None if parts[2] == '' else float(parts[2])
    max_gd = None if parts[3] == '' else float(parts[3])
    max_rip = None if parts[4] == '' else float(parts[4])
    label = parts[5] if len(parts) == 6 and parts[5] != '' else None
    return PhaseDelayBandSpec(
        low_hz=low_hz,
        high_hz=high_hz,
        min_group_delay_samples=min_gd,
        max_group_delay_samples=max_gd,
        max_group_delay_ripple_samples=max_rip,
        label=label,
    )


def _load_cli_phase_delay_specs(
    mask_path: Path | None,
    delay_band_tokens: list[str] | None,
    cli_min_phase: str | None,
):
    from dexted_dsp.certification.phase_delay import PhaseDelayBandSpec
    bands = []
    min_phase = cli_min_phase
    if mask_path is not None:
        doc = parse_json_object(read_bounded_file(mask_path, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
        raw_bands = doc.get('bands')
        if raw_bands is not None:
            if not isinstance(raw_bands, list):
                raise ValueError("phase-delay JSON 'bands' must be a list")
            bands.extend(PhaseDelayBandSpec.from_dict(item) for item in raw_bands)
        if min_phase is None and isinstance(doc.get('minimum_phase'), str):
            min_phase = doc['minimum_phase']
    if delay_band_tokens:
        bands.extend(_parse_delay_band_cli_token(tok) for tok in delay_band_tokens)
    effective_mp = 'none' if min_phase is None else min_phase
    if not bands and effective_mp == 'none':
        raise ValueError(
            'supply --minimum-phase {weak,strict}, --mask <phase_delay.json>, and/or one or more --delay-band specs'
        )
    return tuple(bands), effective_mp


def _add_filter_options(parser):
    parser.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto',
                        help='input format (auto detects .yml/.yaml, .txt, and JSON/SciPy SOS)')
    parser.add_argument('--sample-rate', type=float, help='processing sample rate in Hz')
    parser.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    parser.add_argument('--precision', choices=['float32', 'float64'],
                        help='precision for imported formats (default float64; requests carry precision)')
    parser.add_argument('--max-gain', type=float, help='strict linear gain cap supplied by the caller')


def _load_cli_input(args):
    from dexted_dsp.io.formats import load_filter_file
    parsed = load_filter_file(args.input, fmt=args.format, sample_rate_hz=args.sample_rate,
                              precision=args.precision or 'float64', channel=args.channel)
    if args.precision is not None and parsed.format == 'dexted-json' and args.precision != parsed.precision:
        raise ValueError('precision conflicts with the canonical request; import the original coefficients to round again')
    if args.command == 'verify' and args.max_gain is not None:
        # A detached check may intentionally challenge a different threshold.
        gamma = positive_gamma(args.max_gain)
    else:
        gamma = _request_gain(parsed, args.max_gain)
    return parsed, gamma


def _prepare_request(args):
    if args.output is not None and _same_file(args.output, args.input):
        raise ValueError('output must not overwrite input')
    parsed, gamma = _load_cli_input(args)
    request = {'type': parsed.kind, 'precision': parsed.precision, 'max_gain': gamma}
    if parsed.sample_rate_hz is not None:
        request['sample_rate_hz'] = parsed.sample_rate_hz
    if parsed.kind == 'biquad':
        request['coefficients'] = parsed.sections[0].coefficients
    else:
        request['sections'] = [section.coefficients for section in parsed.sections]
    text = json.dumps(request, indent=2, allow_nan=False) + '\n'
    if args.output is not None:
        _write_deployment_file(args.output, text)
    print(text, end='')
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', action='version', version=__version__)
    subs = parser.add_subparsers(dest='command', required=True)

    check = subs.add_parser('check', help='check filter file; exit 0 only for independently verified PASS')
    check.add_argument('input', type=Path)
    _add_filter_options(check)
    check.add_argument('--output', type=Path)
    check.add_argument('--max-depth', type=int, default=48)
    check.add_argument('--max-nodes', type=int, default=20000)
    check.add_argument('--engine', choices=['auto', 'legacy', 'hybrid', 'partitioned'], default='auto',
                       help='auto uses v1 for 1..32 sections and partitioned for 33..64 (default auto)')
    check.add_argument('--isolated', action='store_true', help='produce and independently verify in a supervised child')
    check.add_argument('--timeout', type=float, help='whole isolated-request deadline in seconds (default 5)')
    check.add_argument('--address-space-mib', type=int,
                       help='Linux worker address-space cap in MiB (default 256); 0 explicitly disables it')

    headroom = subs.add_parser('headroom', help='compute exact worst-case peak gain and safe preamp attenuation in dB')
    headroom.add_argument('input', type=Path)
    headroom.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    headroom.add_argument('--sample-rate', type=float, help='sample rate in Hz (default 48000 for parametric formats)')
    headroom.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    headroom.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    headroom.add_argument('--target-db', type=float, default=0.0, help='target peak ceiling in dB (default 0.0)')
    headroom.add_argument('--peak-bits', type=int, default=12, help='bisection refinement bits (default 12)')
    headroom.add_argument('--check-stages', action='store_true', help='check cumulative peak gain after every section')
    headroom.add_argument('--bibo-l1', action='store_true', help='include time-domain BIBO L1 impulse-response norm bound')
    headroom.add_argument('--no-preamp', action='store_true', help='ignore preamp lines in AutoEq/CamillaDSP inputs')
    headroom.add_argument('--apply', action='store_true', help='patch certified safe Preamp into AutoEq .txt or CamillaDSP .yml file')
    headroom.add_argument('--apply-output', type=Path, help='write patched AutoEq/CamillaDSP file to a new path (implies --apply)')
    headroom.add_argument('--output', type=Path, help='write JSON headroom report to file')

    opt_stages = subs.add_parser('optimize-stages', help='reorder, pair poles/zeros, or L-infinity scale SOS stages')
    opt_stages.add_argument('input', type=Path)
    opt_stages.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    opt_stages.add_argument('--sample-rate', type=float, help='sample rate in Hz (default 48000 for parametric formats)')
    opt_stages.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    opt_stages.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    opt_stages.add_argument('--peak-bits', type=int, default=10, help='bisection refinement bits (default 10)')
    opt_stages.add_argument('--pair-poles-zeros', action='store_true', help='apply Jackson/Oppenheim pole-zero proximity pairing')
    opt_stages.add_argument('--scale-gains', action='store_true', help='apply inter-stage L-infinity dynamic-range scaling')
    opt_stages.add_argument('--target-internal-db', type=float, default=0.0, help='target internal stage peak in dB when scaling (default 0.0)')
    opt_stages.add_argument('--no-preamp', action='store_true', help='ignore preamp lines in AutoEq/CamillaDSP inputs')
    opt_stages.add_argument('--output', type=Path, help='write JSON optimization report to file')

    fp_audit = subs.add_parser('fixed-point-audit', help='audit Q15/Q31 Parseval L2 quantization noise, guard bits, and limit cycles')
    fp_audit.add_argument('input', type=Path)
    fp_audit.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    fp_audit.add_argument('--sample-rate', type=float, help='sample rate in Hz (default 48000 for parametric formats)')
    fp_audit.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    fp_audit.add_argument('--fmt', choices=['q15', 'q31'], default='q31', help='fixed-point format (default q31)')
    fp_audit.add_argument('--post-shift', type=int, help='postShift (Q15 0..15, Q31 0..30)')
    fp_audit.add_argument('--quantization', choices=['round', 'truncate'], default='truncate')
    fp_audit.add_argument('--no-preamp', action='store_true', help='ignore preamp lines in AutoEq/CamillaDSP inputs')
    fp_audit.add_argument('--output', type=Path, help='write JSON fixed-point audit report to file')

    exp_cmsis = subs.add_parser('export-cmsis', help='quantize, mathematically verify, and export a CMSIS-DSP C header (.h)')
    exp_cmsis.add_argument('input', type=Path)
    exp_cmsis.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    exp_cmsis.add_argument('--sample-rate', type=float, help='sample rate in Hz (default 48000 for parametric formats)')
    exp_cmsis.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    exp_cmsis.add_argument(
        '--fmt',
        choices=['q15', 'q31', 'f32', 'df2t_f32', 'df2t_f64'],
        help='target CMSIS-DSP format (default q31 or the trusted policy format)',
    )
    exp_cmsis.add_argument('--symbol', help='C identifier prefix for generated arrays and macros')
    exp_cmsis.add_argument('--post-shift', type=int, help='override automatic CMSIS-DSP postShift (for q15/q31)')
    exp_cmsis.add_argument('--max-gain', type=float, help='tighten the input gain cap (default: request or 1.0)')
    order = exp_cmsis.add_mutually_exclusive_group()
    order.add_argument('--no-optimize-stages', action='store_true', help='preserve input order')
    order.add_argument('--stage-order', choices=['auto', 'input', 'radius', 'peak'], default='auto')
    exp_cmsis.add_argument('--expected-coefficients-sha256', help='pin represented taps and preserve input order')
    exp_cmsis.add_argument('--diagnostics', action='store_true',
                           help='also compute descriptive exact peak and per-stage headroom estimates')
    exp_cmsis.add_argument('--scale-gains', action='store_true', help='balance intermediate stage gains to 0 dB via L-infinity scaling')
    exp_cmsis.add_argument('--safe-preamp', action='store_true', help='fold certified preamp attenuation before quantization')
    exp_cmsis.add_argument('--engine', choices=['auto', 'legacy', 'partitioned'], default='auto',
                           help='post-quantization verifier (auto uses v1 up to 32 sections, partitioned up to 64)')
    exp_cmsis.add_argument('--verify-wcpg', action='store_true', default=None,
                           help='compatibility alias for --verification-level hardware_safe')
    exp_cmsis.add_argument('--verification-level', choices=['hardware_safe', 'transfer_only'])
    exp_cmsis.add_argument('--hardware-profile', help='pinned scalar CMSIS-DSP profile ID')
    exp_cmsis.add_argument('--policy', type=Path, help='trusted CMSIS deployment policy JSON')
    exp_cmsis.add_argument('--wcpg-max-input',
                           help='exact input amplitude cap in (0, 1], such as 0.5 or 1/2 (default 1)')
    exp_cmsis.add_argument('--wcpg-quantization', choices=['truncate'], default='truncate')
    exp_cmsis.add_argument('--wcpg-acc-guard-bits', type=int, help='optionally tighten the hardware accumulator cap')
    destination = exp_cmsis.add_mutually_exclusive_group()
    destination.add_argument('--output', type=Path, help='write the generated header')
    destination.add_argument('--manifest', type=Path,
                             help='atomically publish one deployment bundle containing proofs and header')

    verify_deployment = subs.add_parser('verify-deployment', help='recheck a CMSIS bundle under trusted policy')
    verify_deployment.add_argument('manifest', type=Path)
    verify_deployment.add_argument('--policy', type=Path, required=True)
    verify_deployment.add_argument('--header', type=Path, help='compare every byte of a detached header')
    verify_deployment.add_argument('--expected-coefficients-sha256',
                                   help='require the independently approved represented-coefficient SHA-256')
    verify_deployment.add_argument('--output', type=Path, help='extract the independently verified header')

    quality = subs.add_parser('measure-quality', help='measure scalar DF1 response, SNR and silent tail')
    quality.add_argument('manifest', type=Path)
    quality.add_argument('--reference', type=Path, required=True)
    quality.add_argument('--policy', type=Path, required=True)
    quality.add_argument('--expected-coefficients-sha256')
    quality.add_argument('--channel', type=int)
    quality.add_argument('--samples', type=int, help='samples per phase, default one second')
    quality.add_argument('--points', type=int, default=8192)
    quality.add_argument('--max-response-error-db', type=float)
    quality.add_argument('--min-snr-db', type=float)
    quality.add_argument('--max-silence-dbfs', type=float)

    verify = subs.add_parser('verify', help='recheck a PASS certificate against original input')
    verify.add_argument('input', type=Path)
    verify.add_argument('certificate', type=Path)
    _add_filter_options(verify)
    verify.add_argument('--mask', type=Path, help='JSON mask file when verifying mask/v1 or phase-delay/v1')
    verify.add_argument('--band', action='append', help="inline dB band 'low_hz:high_hz:[min_db]:[max_db][:label]'")
    verify.add_argument(
        '--delay-band',
        action='append',
        help="inline group-delay band 'low_hz:high_hz:[min_samples]:[max_samples]:[max_ripple_samples][:label]'",
    )
    verify.add_argument('--minimum-phase', choices=['none', 'weak', 'strict'], help='minimum-phase mode for phase-delay/v1')
    verify.add_argument('--fmt', choices=['q15', 'q31'], default='q31', help='fixed-point format for wcpg/v1')
    verify.add_argument('--topology', choices=['df1', 'df2', 'df2t'], default='df1', help='realization topology for wcpg/v1')
    verify.add_argument('--quantization', choices=['round', 'truncate'], default='round', help='quantizer mode for wcpg/v1')
    verify.add_argument('--post-shift', type=int, help='explicit postShift for wcpg/v1')
    verify.add_argument('--max-input', type=float, default=1.0, help='input amplitude bound for wcpg/v1 (default 1.0)')
    verify.add_argument('--acc-guard-bits', type=int, help='accumulator guard-bit cap for wcpg/v1')

    check_mask_p = subs.add_parser('check-mask', help='certify passband ripple and stopband attenuation across Hz bands')
    check_mask_p.add_argument('input', type=Path)
    check_mask_p.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    check_mask_p.add_argument('--sample-rate', type=float, help='processing sample rate in Hz')
    check_mask_p.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    check_mask_p.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    check_mask_p.add_argument('--mask', type=Path, help='JSON mask file containing {"bands": [...]}')
    check_mask_p.add_argument('--band', action='append', help="repeatable dB band 'low_hz:high_hz:[min_db]:[max_db][:label]'")
    check_mask_p.add_argument('--max-depth', type=int, default=48)
    check_mask_p.add_argument('--max-nodes', type=int, default=40000)
    check_mask_p.add_argument('--max-sturm-steps', type=int, default=100000)
    check_mask_p.add_argument('--output', type=Path, help='write mask certificate or rejection JSON to file')

    check_pd = subs.add_parser('check-phase-delay', help='certify minimum-phase and/or piecewise group-delay bounds')
    check_pd.add_argument('input', type=Path)
    check_pd.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    check_pd.add_argument('--sample-rate', type=float, help='processing sample rate in Hz')
    check_pd.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    check_pd.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    check_pd.add_argument('--minimum-phase', choices=['none', 'weak', 'strict'], help='minimum-phase numerator requirement')
    check_pd.add_argument('--mask', type=Path, help='JSON phase-delay specification file')
    check_pd.add_argument(
        '--delay-band',
        action='append',
        help="repeatable group-delay band 'low_hz:high_hz:[min_samples]:[max_samples]:[max_ripple_samples][:label]'",
    )
    check_pd.add_argument('--max-depth', type=int, default=48)
    check_pd.add_argument('--max-nodes', type=int, default=40000)
    check_pd.add_argument('--output', type=Path, help='write phase-delay certificate or rejection JSON to file')

    check_wcpg_p = subs.add_parser(
        'check-wcpg',
        help='certify multi-topology fixed-point WCPG non-overflow & error bounds (with optional overflow witness)',
    )
    check_wcpg_p.add_argument('input', type=Path)
    check_wcpg_p.add_argument('--format', choices=['auto', 'json', 'autoeq', 'camilladsp'], default='auto')
    check_wcpg_p.add_argument('--sample-rate', type=float, help='processing sample rate in Hz')
    check_wcpg_p.add_argument('--channel', type=int, help='select a zero-based CamillaDSP pipeline channel')
    check_wcpg_p.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    check_wcpg_p.add_argument('--fmt', choices=['q15', 'q31'], default='q31', help='fixed-point format (default q31)')
    check_wcpg_p.add_argument('--topology', choices=['df1', 'df2', 'df2t'], default='df1', help='biquad realization topology')
    check_wcpg_p.add_argument('--quantization', choices=['round', 'truncate'], default='round', help='post-MAC quantizer mode')
    check_wcpg_p.add_argument('--post-shift', type=int, help='override automatic postShift')
    check_wcpg_p.add_argument('--max-input', type=float, default=1.0, help='input peak bound in (0, 1] (default 1.0)')
    check_wcpg_p.add_argument('--acc-guard-bits', type=int, help='optional accumulator guard-bit limit')
    check_wcpg_p.add_argument('--prefix-samples', type=int, default=256, help='exact impulse prefix samples (default 256)')
    check_wcpg_p.add_argument('--witness', action='store_true', help='synthesize bit-true overflow and limit-cycle witnesses')
    check_wcpg_p.add_argument('--overflow-mode', choices=['saturate', 'wrap'], default='saturate')
    check_wcpg_p.add_argument('--output', type=Path, help='write WCPG certificate or rejection JSON to file')

    check_rsos = subs.add_parser(
        'check-rational-sos',
        help='certify whole-band gain cap via a compact Chebyshev LDL* Rational Sum-of-Squares identity (1..16 sections)',
    )
    check_rsos.add_argument('input', type=Path)
    _add_filter_options(check_rsos)
    check_rsos.add_argument('--output', type=Path, help='write rational-sos/v1 certificate or rejection JSON to file')

    check_fdn_p = subs.add_parser(
        'check-fdn',
        help='certify delay-independent BIBO stability of an N-channel Feedback Delay Network JSON spec',
    )
    check_fdn_p.add_argument('input', type=Path, help='JSON file containing {"mixing_matrix": [[...]], "absorption_channels": [...]}')
    check_fdn_p.add_argument('--precision', choices=['float32', 'float64'], default='float64')
    check_fdn_p.add_argument('--max-depth', type=int, default=48)
    check_fdn_p.add_argument('--max-nodes', type=int, default=20000)
    check_fdn_p.add_argument('--output', type=Path, help='write fdn/v1 certificate or rejection JSON to file')

    check_svf = subs.add_parser(
        'check-tv-svf',
        help='certify time-varying TPT-SVF stability over a modulation trajectory or continuous (g, k) parameter box',
    )
    check_svf.add_argument('input', type=Path, help='JSON file specifying mode="trajectory" or mode="parameter_box"')
    check_svf.add_argument('--output', type=Path, help='write tv-svf/v1 certificate or rejection JSON to file')

    prepare = subs.add_parser('prepare', help='freeze normalized coefficients and policy as a portable JSON request')
    prepare.add_argument('input', type=Path)
    prepare.add_argument('--output', type=Path)
    _add_filter_options(prepare)

    inspect = subs.add_parser('inspect', help='inspect deployed filters; produce gain bounds and proof JSON')
    inspect.add_argument('input', type=Path)
    inspect.add_argument('--output', type=Path, help='save JSON proof envelope')
    inspect.add_argument('--report', type=Path, help='save Markdown inspection report')
    inspect.add_argument('--peak-bits', type=int, default=8)
    inspect.add_argument('--region-bits', type=int, default=24, help='exact biquad peak cosine-location isolation bits')
    inspect.add_argument('--max-depth', type=int, default=48)
    inspect.add_argument('--max-nodes', type=int, default=20000)

    demo = subs.add_parser('demo', help='run a deterministic proof-versus-grid demonstration')
    demo.add_argument('name', choices=['hidden-peak'])
    demo.add_argument('--grid', type=int, default=1024)

    artifact_check = subs.add_parser('artifact-check', help='verify coefficient bytes against external policy and proof')
    artifact_check.add_argument('input', type=Path)
    artifact_check.add_argument('--proof', type=Path, required=True)
    artifact_check.add_argument('--policy', type=Path, required=True)
    artifact_check.add_argument('--expected-sha256', required=True, help='coefficient digest from the caller workflow')
    artifact_check.add_argument('--output', type=Path, help='atomically publish a new verified bundle (supported POSIX only)')

    artifact_verify = subs.add_parser('artifact-verify', help='reverify a bundle against external coefficient and policy pins')
    artifact_verify.add_argument('input', type=Path)
    artifact_verify.add_argument('--policy', type=Path, required=True)
    artifact_verify.add_argument('--expected-sha256', required=True)

    args = parser.parse_args(argv)
    try:
        if args.command == 'prepare':
            return _prepare_request(args)

        if args.command == 'headroom':
            from dexted_dsp.io.formats import (
                load_filter_file, parse_autoeq_txt, parse_camilladsp_yaml,
                patch_autoeq_preamp, patch_camilladsp_preamp,
            )
            from dexted_dsp.certification.gate import check_sos
            from dexted_dsp.certification.headroom import compute_headroom
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            do_apply = bool(args.apply or args.apply_output is not None)
            if do_apply and (args.channel is not None or args.no_preamp):
                raise ValueError('--apply requires the complete active pipeline and all channels')
            apply_existing = not args.no_preamp
            if do_apply:
                apply_existing = not (
                    args.format == 'autoeq' or (args.format == 'auto' and args.input.suffix.lower() == '.txt')
                )
            parsed = load_filter_file(
                args.input, fmt=args.format, sample_rate_hz=args.sample_rate,
                precision=args.precision, apply_preamp=apply_existing, channel=args.channel,
            )
            rep = compute_headroom(
                parsed.sections, target_db=args.target_db, peak_bits=args.peak_bits,
                check_stages=args.check_stages, include_bibo_l1=args.bibo_l1,
            )
            payload = rep.as_dict()
            payload.update(format=parsed.format, precision=parsed.precision,
                           sample_rate_hz=parsed.sample_rate_hz, channel=parsed.channel)
            if do_apply:
                formats = {
                    'autoeq': (parse_autoeq_txt, patch_autoeq_preamp),
                    'camilladsp': (parse_camilladsp_yaml, patch_camilladsp_preamp),
                }
                if parsed.format not in formats:
                    raise ValueError('--apply supports AutoEq .txt and CamillaDSP .yml/.yaml files only')
                if rep.required_preamp_db is None and rep.peak_bounds.upper_bound != 0.0:
                    raise ValueError('cannot apply preamp when peak gain bound is undecided')
                dest = args.apply_output if args.apply_output is not None else args.input
                if args.output is not None and _same_file(dest, args.output):
                    raise ValueError('deployment and report paths must differ')
                raw_text = read_bounded_file(args.input).decode('utf-8')
                reparse, patch = formats[parsed.format]
                cap = 10.0 ** (args.target_db / 20.0)
                attenuation = rep.required_preamp_db or 0.0
                for candidate in (attenuation, attenuation - 0.01):
                    patched_text = patch(raw_text, candidate)
                    final = reparse(patched_text, sample_rate_hz=parsed.sample_rate_hz, precision=parsed.precision)
                    verification = check_sos(final.sections, max_gain=cap)
                    if verification.verified:
                        break
                else:
                    print(json.dumps({'status': 'verification_failed', 'math_status': verification.math_status}))
                    if verification.math_status == 'unknown' or verification.execution_status == 'resource_limited':
                        return 3
                    return 2 if verification.math_status == 'certified' else 1
                payload.update(applied_preamp_db=candidate, applied_path=str(dest), verified=True,
                               model_scope='exact arithmetic on imported coefficients')
                _write_deployment_file(dest, patched_text)
            text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            return 0 if rep.peak_bounds.status == 'bounded' else 3

        if args.command == 'measure-quality':
            from dexted_dsp.io.cmsis_manifest import MAX_DEPLOYMENT_BYTES
            from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy
            from dexted_dsp.io.formats import load_filter_file
            from dexted_dsp.runtime.quality import measure_cmsis_quality

            policy = CmsisDeploymentPolicy.from_bytes(read_bounded_file(args.policy))
            reference = load_filter_file(args.reference, sample_rate_hz=policy.sample_rate_hz,
                                         channel=args.channel, apply_preamp=True)
            if reference.gain_declared and reference.max_gain != policy.max_gain:
                raise ValueError('reference gain differs from the supplied policy')
            report = measure_cmsis_quality(
                read_bounded_file(args.manifest, max_bytes=MAX_DEPLOYMENT_BYTES), policy, reference.sections,
                expected_coefficients_sha256=args.expected_coefficients_sha256, samples=args.samples,
                points=args.points, max_response_error_db=args.max_response_error_db,
                min_snr_db=args.min_snr_db, max_silence_dbfs=args.max_silence_dbfs,
            )
            print(json.dumps(report, indent=2, allow_nan=False))
            return 1 if report['quality_passed'] is False else 0

        if args.command == 'verify-deployment':
            return _verify_cmsis_command(args)

        if args.command == 'export-cmsis':
            return _export_cmsis_command(args)

        if args.command == 'optimize-stages':
            from dexted_dsp.io.formats import load_filter_file
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            parsed = load_filter_file(
                args.input,
                fmt=args.format,
                sample_rate_hz=args.sample_rate,
                precision=args.precision,
                apply_preamp=not args.no_preamp, channel=args.channel,
            )
            if args.pair_poles_zeros or args.scale_gains:
                from dexted_dsp.certification.scaling import balance_cascade_gains, pair_and_scale_sos
                if args.pair_poles_zeros:
                    res_s = pair_and_scale_sos(
                        parsed.sections,
                        target_internal_db=args.target_internal_db,
                        precision=parsed.precision,
                        peak_bits=args.peak_bits,
                    )
                else:
                    from dexted_dsp.certification.headroom import optimize_stage_order
                    ordered = optimize_stage_order(parsed.sections, peak_bits=args.peak_bits)
                    res_s = balance_cascade_gains(
                        ordered.optimized_sections,
                        target_internal_db=args.target_internal_db,
                        precision=parsed.precision,
                        peak_bits=args.peak_bits,
                    )
                payload = res_s.as_dict()
                ok_stage = res_s.scaled_max_internal_db is not None
            else:
                from dexted_dsp.certification.headroom import optimize_stage_order
                opt = optimize_stage_order(parsed.sections, peak_bits=args.peak_bits)
                payload = opt.as_dict()
                ok_stage = opt.optimized_max_internal_db is not None
            payload['format'] = parsed.format
            payload['precision'] = parsed.precision
            payload['sample_rate_hz'] = parsed.sample_rate_hz
            text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            return 0 if ok_stage else 3

        if args.command == 'fixed-point-audit':
            from dexted_dsp.certification.scaling import analyze_fixed_point
            from dexted_dsp.io.formats import load_filter_file
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            parsed = load_filter_file(
                args.input,
                fmt=args.format,
                sample_rate_hz=args.sample_rate,
                precision='float64',
                apply_preamp=not args.no_preamp,
                channel=args.channel,
            )
            rep_fp = analyze_fixed_point(parsed.sections, fmt=args.fmt, post_shift=args.post_shift,
                                         quantization=args.quantization)
            payload = rep_fp.as_dict()
            payload['input_format'] = parsed.format
            payload['sample_rate_hz'] = parsed.sample_rate_hz
            text = json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            return 0

        if args.command in ('artifact-check', 'artifact-verify'):
            from dexted_dsp.io.artifact import (ArtifactPolicy, MAX_POLICY_BYTES, MAX_ARTIFACT_PROOF_BYTES,
                                   approve_artifact_file, read_artifact_bundle,
                                   publish_artifact_bundle)
            policy = ArtifactPolicy.from_bytes(read_bounded_file(args.policy, max_bytes=MAX_POLICY_BYTES))
            if args.command == 'artifact-check':
                proof = read_bounded_file(args.proof, max_bytes=MAX_ARTIFACT_PROOF_BYTES)
                result = approve_artifact_file(args.input, proof, policy,
                                               expected_artifact_sha256=args.expected_sha256)
            else:
                result = read_artifact_bundle(args.input, policy,
                                              expected_artifact_sha256=args.expected_sha256)
            summary = {'status': result.status, 'reason': result.reason,
                       'artifact_release_allowed': result.artifact_release_allowed,
                       'deployment_allowed': False}
            if result.artifact_release_allowed:
                summary.update(artifact_sha256=result.artifact.artifact_sha256,
                               policy_sha256=result.artifact.policy_sha256,
                               proof_sha256=result.artifact.proof_sha256)
            if args.command == 'artifact-check' and args.output is not None and result.artifact_release_allowed:
                publication = publish_artifact_bundle(args.output, result.artifact.bundle_bytes, policy,
                                                      expected_artifact_sha256=args.expected_sha256)
                summary.update(publication_status=publication.status, published=publication.published)
                print(json.dumps(summary, indent=2, allow_nan=False))
                return 0 if publication.published else 2
            print(json.dumps(summary, indent=2, allow_nan=False))
            if result.artifact_release_allowed:
                return 0
            return 2 if result.status in ('invalid_policy', 'io_error', 'verification_error') else 1

        if args.command == 'demo':
            from dexted_dsp.io.demo import hidden_peak_demo
            result = hidden_peak_demo(grid_size=args.grid)
            print(json.dumps(result, indent=2, allow_nan=False))
            return 0 if result['contradiction'] else 1

        if args.command == 'check-mask':
            from dexted_dsp.certification.mask import check_mask
            from dexted_dsp.io.formats import load_filter_file
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            bands = _load_cli_bands(args.mask, args.band)
            parsed = load_filter_file(
                args.input, fmt=args.format, sample_rate_hz=args.sample_rate,
                precision=args.precision, channel=args.channel,
            )
            fs = args.sample_rate if args.sample_rate is not None else parsed.sample_rate_hz
            if fs is None:
                raise ValueError('--sample-rate is required when input does not specify sample_rate_hz')
            res = check_mask(
                parsed.sections, bands, sample_rate_hz=fs, precision=parsed.precision,
                max_depth=args.max_depth, max_nodes=args.max_nodes,
                max_sturm_steps=args.max_sturm_steps,
            )
            if res.math_status == 'certified' and not res.verified:
                report = {'status': 'verification_failed', 'math_status': res.math_status,
                          'certified': False, 'proof_status': res.proof_status, 'reason': res.reason}
            else:
                report = dict(res.proof) if isinstance(res.proof, dict) else {
                    'status': res.math_status, 'reason': res.reason,
                    'certified': False, 'proof_status': res.proof_status,
                }
                if not res.verified and res.diagnostic is not None:
                    report['diagnostic'] = res.diagnostic.as_dict()
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res.verified:
                return 0
            if res.math_status == 'unknown' or res.execution_status == 'resource_limited':
                return 3
            return 2 if res.math_status == 'certified' else 1

        if args.command == 'check-phase-delay':
            from dexted_dsp.certification.phase_delay import check_phase_delay
            from dexted_dsp.io.formats import load_filter_file
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            pd_bands, min_phase = _load_cli_phase_delay_specs(args.mask, args.delay_band, args.minimum_phase)
            parsed = load_filter_file(
                args.input, fmt=args.format, sample_rate_hz=args.sample_rate,
                precision=args.precision, channel=args.channel,
            )
            fs = args.sample_rate if args.sample_rate is not None else parsed.sample_rate_hz
            if pd_bands and fs is None:
                raise ValueError('--sample-rate is required when certifying group-delay frequency bands')
            res_pd = check_phase_delay(
                parsed.sections,
                pd_bands,
                sample_rate_hz=fs,
                minimum_phase=min_phase,
                precision=parsed.precision,
                max_depth=args.max_depth,
                max_nodes=args.max_nodes,
            )
            if res_pd.math_status == 'certified' and not res_pd.verified:
                report = {'status': 'verification_failed', 'math_status': res_pd.math_status,
                          'certified': False, 'proof_status': res_pd.proof_status, 'reason': res_pd.reason}
            else:
                report = dict(res_pd.proof) if isinstance(res_pd.proof, dict) else {
                    'status': res_pd.math_status, 'reason': res_pd.reason,
                    'certified': False, 'proof_status': res_pd.proof_status,
                }
                if not res_pd.verified and res_pd.diagnostic is not None:
                    report['diagnostic'] = res_pd.diagnostic.as_dict()
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res_pd.verified:
                return 0
            if res_pd.math_status == 'unknown' or res_pd.execution_status == 'resource_limited':
                return 3
            return 2 if res_pd.math_status == 'certified' else 1

        if args.command == 'check-wcpg':
            from dexted_dsp.certification.wcpg import check_wcpg, synthesize_fixed_point_witness
            from dexted_dsp.io.formats import load_filter_file
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            parsed = load_filter_file(
                args.input, fmt=args.format, sample_rate_hz=args.sample_rate,
                precision=args.precision, channel=args.channel,
            )
            res_w = check_wcpg(
                parsed.sections,
                fmt=args.fmt,
                topology=args.topology,
                quantization=args.quantization,
                post_shift=args.post_shift,
                max_input=args.max_input,
                accumulator_guard_bits=args.acc_guard_bits,
                precision=parsed.precision,
                prefix_samples=args.prefix_samples,
            )
            if res_w.math_status == 'certified' and not res_w.verified:
                report = {'status': 'verification_failed', 'math_status': res_w.math_status,
                          'certified': False, 'proof_status': res_w.proof_status, 'reason': res_w.reason}
            else:
                report = dict(res_w.proof) if isinstance(res_w.proof, dict) else {
                    'status': res_w.math_status, 'reason': res_w.reason,
                    'certified': False, 'proof_status': res_w.proof_status,
                }
                if (args.witness or not res_w.verified) and res_w.math_status != 'denominator_not_schur':
                    wit = synthesize_fixed_point_witness(
                        parsed.sections,
                        fmt=args.fmt,
                        topology=args.topology,
                        quantization=args.quantization,
                        overflow_mode=args.overflow_mode,
                        post_shift=args.post_shift,
                        max_input=args.max_input,
                        precision=parsed.precision,
                    )
                    if args.witness or wit.overflow_witness is not None or wit.limit_cycle_witness is not None:
                        report['witness_report'] = wit.as_dict()
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res_w.verified:
                return 0
            if res_w.math_status == 'unknown' or res_w.execution_status == 'resource_limited':
                return 3
            return 2 if res_w.math_status == 'certified' else 1

        if args.command == 'check-rational-sos':
            from dexted_dsp.certification.rational_sos import check_rational_sos
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            parsed, gamma = _load_cli_input(args)
            res_rs = check_rational_sos(parsed.sections, gamma, precision=parsed.precision)
            if res_rs.math_status == 'certified' and not res_rs.verified:
                report = {'status': 'verification_failed', 'math_status': res_rs.math_status,
                          'certified': False, 'proof_status': res_rs.proof_status, 'reason': res_rs.reason}
            else:
                report = dict(res_rs.proof) if isinstance(res_rs.proof, dict) else {
                    'status': res_rs.math_status, 'reason': res_rs.reason,
                    'certified': False, 'proof_status': res_rs.proof_status,
                }
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res_rs.verified:
                return 0
            if res_rs.math_status == 'unknown' or res_rs.execution_status == 'resource_limited':
                return 3
            return 2 if res_rs.math_status == 'certified' else 1

        if args.command == 'check-fdn':
            from dexted_dsp.certification.fdn import check_fdn
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            doc = parse_json_object(read_bounded_file(args.input, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
            if 'mixing_matrix' not in doc or 'absorption_channels' not in doc:
                raise ValueError("FDN JSON requires 'mixing_matrix' and 'absorption_channels'")
            prec = doc.get('precision', args.precision)
            res_fdn = check_fdn(
                doc['mixing_matrix'],
                doc['absorption_channels'],
                precision=prec,
                max_depth=args.max_depth,
                max_nodes=args.max_nodes,
            )
            if res_fdn.math_status == 'certified' and not res_fdn.verified:
                report = {'status': 'verification_failed', 'math_status': res_fdn.math_status,
                          'certified': False, 'proof_status': res_fdn.proof_status, 'reason': res_fdn.reason}
            else:
                report = dict(res_fdn.proof) if isinstance(res_fdn.proof, dict) else {
                    'status': res_fdn.math_status, 'reason': res_fdn.reason,
                    'certified': False, 'proof_status': res_fdn.proof_status,
                }
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res_fdn.verified:
                return 0
            if res_fdn.math_status == 'unknown' or res_fdn.execution_status == 'resource_limited':
                return 3
            return 2 if res_fdn.math_status == 'certified' else 1

        if args.command == 'check-tv-svf':
            from dexted_dsp.certification.tv_svf import check_tv_svf_box, check_tv_svf_trajectory
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            doc = parse_json_object(read_bounded_file(args.input, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
            mode = doc.get('mode')
            if mode == 'trajectory':
                res_svf = check_tv_svf_trajectory(
                    doc['trajectory'],
                    horizon=doc.get('horizon', 2),
                    max_contraction=doc.get('max_contraction', 0.999999),
                    input_kind=doc.get('input_kind', 'auto'),
                )
            elif mode == 'parameter_box':
                res_svf = check_tv_svf_box(
                    doc['g_min'],
                    doc['g_max'],
                    doc['k_min'],
                    doc['k_max'],
                    contraction=doc.get('contraction', 0.9999),
                    max_depth=doc.get('max_depth', 10),
                    max_nodes=doc.get('max_nodes', 4096),
                )
            else:
                raise ValueError("TV-SVF JSON requires mode='trajectory' or mode='parameter_box'")
            if res_svf.math_status == 'certified' and not res_svf.verified:
                report = {'status': 'verification_failed', 'math_status': res_svf.math_status,
                          'certified': False, 'proof_status': res_svf.proof_status, 'reason': res_svf.reason}
            else:
                report = dict(res_svf.proof) if isinstance(res_svf.proof, dict) else {
                    'status': res_svf.math_status, 'reason': res_svf.reason,
                    'certified': False, 'proof_status': res_svf.proof_status,
                }
            text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output is not None:
                args.output.write_text(text, encoding='utf-8')
            print(text, end='')
            if res_svf.verified:
                return 0
            if res_svf.math_status == 'unknown' or res_svf.execution_status == 'resource_limited':
                return 3
            return 2 if res_svf.math_status == 'certified' else 1

        if args.command == 'check' and args.isolated:
            if args.format not in ('auto', 'json') or any(
                value is not None for value in (args.channel, args.precision, args.sample_rate, args.max_gain)
            ):
                raise ValueError('isolated checks use policy from a canonical JSON request; use prepare first')
            from dexted_dsp.runtime.worker import WorkerLimits, run_isolated
            if args.output is not None and _same_file(args.output, args.input):
                raise ValueError('output must not overwrite input')
            address_mib = 256 if args.address_space_mib is None else args.address_space_mib
            iso_engine = args.engine
            if iso_engine == 'auto':
                req_preview = parse_filter_request(read_bounded_file(args.input))
                iso_engine = 'legacy' if len(req_preview.sections) <= 32 else 'partitioned'
            policy = WorkerLimits(wall_seconds=5.0 if args.timeout is None else args.timeout,
                                  address_space_bytes=None if address_mib == 0 else address_mib * 1024 * 1024,
                                  max_depth=args.max_depth, max_nodes=args.max_nodes, engine=iso_engine)
            result = run_isolated(read_bounded_file(args.input), policy)
            if args.output is not None and result.decision is not None and result.decision.proof is not None:
                args.output.write_text(json.dumps(result.decision.proof, indent=2, allow_nan=False) + '\n', encoding='utf-8')
            print(json.dumps(result.as_dict(), indent=2, allow_nan=False))
            if result.verified:
                return 0
            if result.execution_status in ('timeout', 'resource_limited') or result.math_status == 'unknown':
                return 3 if result.execution_status != 'internal_error' else 2
            if result.execution_status == 'completed' and result.math_status != 'certified':
                return 1
            return 2

        if args.command == 'check' and (args.timeout is not None or args.address_space_mib is not None):
            raise ValueError('--timeout and --address-space-mib require --isolated')

        if args.command == 'inspect':
            request = parse_filter_request(read_bounded_file(args.input))
            kind, rows, gamma = request.kind, request.sections, request.max_gain
            precision, sample_rate = request.precision, request.sample_rate_hz
        elif args.command == 'verify':
            certificate = parse_certificate_json(read_bounded_file(args.certificate, max_bytes=MAX_PROOF_BYTES))
            schema = certificate.get('schema')
            if schema == 'dexted-dsp/fdn/v1':
                from dexted_dsp.certification.verify_fdn import verify_fdn_certificate
                doc = parse_json_object(read_bounded_file(args.input, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
                ok = verify_fdn_certificate(
                    certificate,
                    doc['mixing_matrix'],
                    doc['absorption_channels'],
                    precision=args.precision or doc.get('precision', 'float64'),
                )
                print(json.dumps({'verified': ok}))
                return 0 if ok else 1
            if schema == 'dexted-dsp/tv-svf/v1':
                from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate
                doc = parse_json_object(read_bounded_file(args.input, max_bytes=MAX_INPUT_BYTES), max_bytes=MAX_INPUT_BYTES)
                if doc.get('mode') == 'trajectory':
                    ok = verify_tv_svf_certificate(
                        certificate,
                        trajectory=doc['trajectory'],
                        horizon=doc.get('horizon', 2),
                        max_contraction=doc.get('max_contraction', 0.999999),
                        input_kind=doc.get('input_kind', 'auto'),
                    )
                elif doc.get('mode') == 'parameter_box':
                    ok = verify_tv_svf_certificate(
                        certificate,
                        g_min=doc['g_min'],
                        g_max=doc['g_max'],
                        k_min=doc['k_min'],
                        k_max=doc['k_max'],
                        contraction=doc.get('contraction', 0.9999),
                    )
                else:
                    ok = False
                print(json.dumps({'verified': ok}))
                return 0 if ok else 1
            parsed, gamma = _load_cli_input(args)
            kind = parsed.kind if args.format == 'auto' or args.command == 'verify' else 'cascade'
            rows, precision, sample_rate = parsed.sections, parsed.precision, parsed.sample_rate_hz
        else:
            parsed, gamma = _load_cli_input(args)
            # Explicit JSON selection previously produced a cascade certificate for a biquad object.
            kind = parsed.kind if args.format == 'auto' or args.command == 'verify' else 'cascade'
            rows, precision, sample_rate = parsed.sections, parsed.precision, parsed.sample_rate_hz

        if args.command == 'verify':
            if certificate.get('schema') == 'dexted-dsp/cascade/v2':
                from dexted_dsp.certification.verify_hybrid import verify_hybrid_cascade
                ok = verify_hybrid_cascade(certificate, rows, gamma, precision=precision)
            elif certificate.get('schema') == 'dexted-dsp/cascade-partitioned/v1':
                from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
                ok = verify_partitioned_cascade(certificate, rows, gamma, precision=precision)
            elif certificate.get('schema') == 'dexted-dsp/rational-sos/v1':
                from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
                ok = verify_rational_sos_certificate(certificate, rows, gamma, precision=precision)
            elif certificate.get('schema') == 'dexted-dsp/mask/v1':
                from dexted_dsp.certification.verify_mask import verify_mask_certificate
                if sample_rate is None:
                    raise ValueError('--sample-rate is required to verify a mask certificate')
                bands = _load_cli_bands(args.mask, args.band)
                ok = verify_mask_certificate(certificate, rows, bands, sample_rate_hz=sample_rate, precision=precision)
            elif certificate.get('schema') == 'dexted-dsp/phase-delay/v1':
                from dexted_dsp.certification.verify_phase_delay import verify_phase_delay_certificate
                pd_bands, min_phase = _load_cli_phase_delay_specs(args.mask, args.delay_band, args.minimum_phase)
                if pd_bands and sample_rate is None:
                    raise ValueError('--sample-rate is required to verify group-delay bands')
                ok = verify_phase_delay_certificate(
                    certificate,
                    rows,
                    pd_bands,
                    sample_rate_hz=sample_rate,
                    minimum_phase=min_phase,
                    precision=precision,
                )
            elif certificate.get('schema') == 'dexted-dsp/wcpg/v1':
                from dexted_dsp.certification.verify_wcpg import verify_wcpg_certificate
                ok = verify_wcpg_certificate(
                    certificate,
                    rows,
                    fmt=args.fmt,
                    topology=args.topology,
                    quantization=args.quantization,
                    post_shift=args.post_shift,
                    max_input=args.max_input,
                    accumulator_guard_bits=args.acc_guard_bits,
                    precision=precision,
                )
            elif certificate.get('schema') in ('dexted-dsp/inspection/v1', 'dexted-dsp/inspection/v2'):
                from dexted_dsp.certification.inspection import verify_inspection
                ok = verify_inspection(certificate, rows[0] if kind == 'biquad' else rows,
                                       precision=precision, max_gain=gamma,
                                       fs=sample_rate)
            else:
                if certificate.get('schema') == 'dexted-dsp/biquad/v1':
                    ok = kind == 'biquad' and verify_biquad(certificate, rows[0], gamma)
                else:
                    ok = verify_cascade(certificate, rows, gamma)
            print(json.dumps({'verified': ok}))
            return 0 if ok else 1

        if args.output is not None and _same_file(args.output, args.input):
            raise ValueError('output must not overwrite input')

        if args.command == 'inspect':
            from dexted_dsp.certification.inspection import inspect_biquad, inspect_cascade
            if args.report is not None and _same_file(args.report, args.input):
                raise ValueError('report must not overwrite input')
            if args.output is not None and args.report is not None and _same_file(args.output, args.report):
                raise ValueError('report and JSON output must be different paths')
            report = (inspect_biquad(rows[0], max_gain=gamma, precision=precision, peak_bits=args.peak_bits,
                      region_bits=args.region_bits, fs=sample_rate)
                      if kind == 'biquad' else inspect_cascade(rows, max_gain=gamma, precision=precision, fs=sample_rate,
                      peak_bits=args.peak_bits, max_depth=args.max_depth, max_nodes=args.max_nodes))
            text = json.dumps(report.as_dict(), indent=2, ensure_ascii=False, allow_nan=False) + '\n'
            if args.output:
                args.output.write_text(text, encoding='utf-8')
            if args.report:
                args.report.write_text(report.markdown(), encoding='utf-8')
            print(text, end='')
            return 0 if report.certified else 3 if report.status == 'unknown' else 1

        chosen_engine = ('legacy' if len(rows) <= 32 else 'partitioned') if args.engine == 'auto' else args.engine
        if chosen_engine == 'hybrid':
            from dexted_dsp.certification.gate import check_hybrid_sos
            result = check_hybrid_sos(rows, gamma, precision=precision,
                                      max_depth=args.max_depth, max_nodes=args.max_nodes,
                                      sample_rate_hz=sample_rate)
        elif chosen_engine == 'partitioned':
            from dexted_dsp.certification.gate import check_partitioned_sos
            result = check_partitioned_sos(rows, gamma, precision=precision,
                                           max_depth=args.max_depth, max_nodes=args.max_nodes,
                                           sample_rate_hz=sample_rate)
        else:
            from dexted_dsp.certification.gate import check_biquad, check_sos
            result = (check_biquad(rows[0], gamma, sample_rate_hz=sample_rate) if kind == 'biquad' else
                      check_sos(rows, gamma, max_depth=args.max_depth, max_nodes=args.max_nodes,
                                sample_rate_hz=sample_rate))
        if result.math_status == 'certified' and not result.verified:
            report = {'status': 'verification_failed', 'math_status': result.math_status,
                      'certified': False, 'proof_status': result.proof_status, 'reason': result.reason}
        else:
            report = dict(result.proof) if isinstance(result.proof, dict) else {
                'status': result.math_status, 'reason': result.reason,
                'certified': False, 'proof_status': result.proof_status,
            }
            if not result.verified and result.diagnostic is not None:
                report['diagnostic'] = result.diagnostic.as_dict()
        text = json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
        if args.output:
            args.output.write_text(text, encoding='utf-8')
        print(text, end='')
        if result.verified:
            return 0
        if result.math_status == 'unknown' or result.execution_status == 'resource_limited':
            return 3
        return 2 if result.math_status == 'certified' else 1
    except MemoryError:
        print(json.dumps({'status': 'resource_limited'}), file=sys.stderr)
        return 3
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError, RecursionError) as exc:
        print(json.dumps({'status': 'invalid_input', 'error': str(exc)}), file=sys.stderr)
        return 2
