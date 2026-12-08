"""Advanced and research-grade proof-carrying verifiers for Dexted DSP.

Everyday DSP workflows (whole-band checks, frequency masks, headroom patching,
L-infinity stage scaling, Parseval L2 noise audits, and Arm CMSIS-DSP export)
live directly in the top-level ``dexted_dsp`` namespace.

Import from ``dexted_dsp.advanced`` when you need specialized verifiers:
- Phase / minimum-phase & group-delay ripple (``dexted-dsp/phase-delay/v1``)
- State-space WCPG fixed-point non-overflow & bit-true witnesses (``dexted-dsp/wcpg/v1``)
- Feedback Delay Network small-gain stability (``dexted-dsp/fdn/v1``)
- Time-varying TPT-SVF trajectory & parameter-box stability (``dexted-dsp/tv-svf/v1``)
- Chebyshev Rational Sum-of-Squares positivity certificates (``dexted-dsp/rational-sos/v1``)
- Prepared / hybrid Sturm-Bernstein cascades (``dexted-dsp/cascade/v2``)
- Exact cosine peak localization & certified outward Hz enclosures
"""
from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from dexted_dsp.certification.fdn import certify_fdn, check_fdn
    from dexted_dsp.certification.hybrid import certify_hybrid_cascade
    from dexted_dsp.certification.inspection import (
        InspectionReport,
        inspect_biquad,
        inspect_cascade,
        inspect_sos,
        verify_inspection,
    )
    from dexted_dsp.certification.phase_delay import (
        MinimumPhaseReport,
        PhaseDelayBandSpec,
        SectionMinimumPhaseStatus,
        certify_phase_delay,
        check_minimum_phase,
        check_phase_delay,
        exact_cascade_group_delay,
    )
    from dexted_dsp.certification.prepared import PreparedCascade, prepare_cascade
    from dexted_dsp.certification.rational_sos import certify_rational_sos, check_rational_sos
    from dexted_dsp.certification.tv_svf import (
        certify_tv_svf_box,
        certify_tv_svf_trajectory,
        check_tv_svf_box,
        check_tv_svf_trajectory,
        svf_state_matrix,
    )
    from dexted_dsp.certification.verify_fdn import verify_fdn_certificate
    from dexted_dsp.certification.verify_hybrid import (
        PreparedFactorVerifier,
        prepare_factor_verifier,
        verify_hybrid_cascade,
        verify_hybrid_rejection,
    )
    from dexted_dsp.certification.verify_phase_delay import verify_phase_delay_certificate
    from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
    from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate
    from dexted_dsp.certification.verify_wcpg import verify_wcpg_certificate
    from dexted_dsp.certification.wcpg import (
        FixedPointOverflowWitness,
        FixedPointWitnessReport,
        LimitCycleWitness,
        WcpgNodeBound,
        certify_wcpg,
        check_wcpg,
        synthesize_fixed_point_witness,
    )
    from dexted_dsp.filters.peak_region import PeakRegion, cos_to_hz_enclosure, localize_peak

_EXPORTS: dict[str, str] = {
    # Phase & group delay
    'MinimumPhaseReport': 'dexted_dsp.certification.phase_delay',
    'PhaseDelayBandSpec': 'dexted_dsp.certification.phase_delay',
    'SectionMinimumPhaseStatus': 'dexted_dsp.certification.phase_delay',
    'certify_phase_delay': 'dexted_dsp.certification.phase_delay',
    'check_minimum_phase': 'dexted_dsp.certification.phase_delay',
    'check_phase_delay': 'dexted_dsp.certification.phase_delay',
    'exact_cascade_group_delay': 'dexted_dsp.certification.phase_delay',
    'verify_phase_delay_certificate': 'dexted_dsp.certification.verify_phase_delay',
    # State-space WCPG & bit-true fixed-point witnesses
    'FixedPointOverflowWitness': 'dexted_dsp.certification.wcpg',
    'FixedPointWitnessReport': 'dexted_dsp.certification.wcpg',
    'LimitCycleWitness': 'dexted_dsp.certification.wcpg',
    'WcpgNodeBound': 'dexted_dsp.certification.wcpg',
    'certify_wcpg': 'dexted_dsp.certification.wcpg',
    'check_wcpg': 'dexted_dsp.certification.wcpg',
    'synthesize_fixed_point_witness': 'dexted_dsp.certification.wcpg',
    'verify_wcpg_certificate': 'dexted_dsp.certification.verify_wcpg',
    # Feedback Delay Networks (FDN)
    'certify_fdn': 'dexted_dsp.certification.fdn',
    'check_fdn': 'dexted_dsp.certification.fdn',
    'verify_fdn_certificate': 'dexted_dsp.certification.verify_fdn',
    # Time-Varying TPT-SVF
    'svf_state_matrix': 'dexted_dsp.certification.tv_svf',
    'certify_tv_svf_trajectory': 'dexted_dsp.certification.tv_svf',
    'check_tv_svf_trajectory': 'dexted_dsp.certification.tv_svf',
    'certify_tv_svf_box': 'dexted_dsp.certification.tv_svf',
    'check_tv_svf_box': 'dexted_dsp.certification.tv_svf',
    'verify_tv_svf_certificate': 'dexted_dsp.certification.verify_tv_svf',
    # Chebyshev Rational Sum-of-Squares
    'certify_rational_sos': 'dexted_dsp.certification.rational_sos',
    'check_rational_sos': 'dexted_dsp.certification.rational_sos',
    'verify_rational_sos_certificate': 'dexted_dsp.certification.verify_rational_sos',
    # Hybrid v2 & inspection / peak Hz localization
    'PreparedCascade': 'dexted_dsp.certification.prepared',
    'prepare_cascade': 'dexted_dsp.certification.prepared',
    'certify_hybrid_cascade': 'dexted_dsp.certification.hybrid',
    'verify_hybrid_cascade': 'dexted_dsp.certification.verify_hybrid',
    'verify_hybrid_rejection': 'dexted_dsp.certification.verify_hybrid',
    'PreparedFactorVerifier': 'dexted_dsp.certification.verify_hybrid',
    'prepare_factor_verifier': 'dexted_dsp.certification.verify_hybrid',
    'InspectionReport': 'dexted_dsp.certification.inspection',
    'inspect_biquad': 'dexted_dsp.certification.inspection',
    'inspect_sos': 'dexted_dsp.certification.inspection',
    'inspect_cascade': 'dexted_dsp.certification.inspection',
    'verify_inspection': 'dexted_dsp.certification.inspection',
    'PeakRegion': 'dexted_dsp.filters.peak_region',
    'localize_peak': 'dexted_dsp.filters.peak_region',
    'cos_to_hz_enclosure': 'dexted_dsp.filters.peak_region',
}

__all__ = list(_EXPORTS.keys())


def __getattr__(name: str):
    mod_name = _EXPORTS.get(name)
    if mod_name is None:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(import_module(mod_name), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals().keys()) | set(_EXPORTS.keys()))
