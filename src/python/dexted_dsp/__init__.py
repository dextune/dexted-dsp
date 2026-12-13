"""Dexted DSP: zero-dependency fixed-point Q15/Q31 scaling, fail-closed Arm CMSIS-DSP firmware export, and exact CI safety gate for IIR/SOS filters."""
from importlib import import_module
from typing import TYPE_CHECKING

from . import _compat

_compat.install()

from dexted_dsp.filters.model import Biquad, coerce_sos, from_sos
from dexted_dsp.filters.biquad import BiquadCertificate, certify
from dexted_dsp.filters.cascade import certify_cascade
from dexted_dsp.certification.verify import verify_biquad, verify_cascade
from dexted_dsp.filters.peak import GainBounds, bound_peak_gain, bound_sos_peak_gain
from dexted_dsp.filters.peak_region import PeakRegion, cos_to_hz_enclosure, localize_peak
from dexted_dsp.certification.gate import CheckResult, DiagnosticWitness, check_filter, check_sos, check_biquad, check_hybrid_sos, check_partitioned_sos
from dexted_dsp.io.envelope import parse_certificate_json, verify_serialized_certificate
from dexted_dsp.io.request import FilterRequest, parse_filter_request
from dexted_dsp.io.formats import (
    ParsedFilterInput,
    from_cmsis_float,
    from_cmsis_q,
    load_filter_file,
    parse_autoeq_txt,
    parse_camilladsp_yaml,
    patch_autoeq_preamp,
    patch_camilladsp_preamp,
)

if TYPE_CHECKING:
    from dexted_dsp.runtime.quality import measure_cmsis_quality
    from dexted_dsp.certification.inspection import InspectionReport, inspect_biquad, inspect_sos, inspect_cascade, verify_inspection
    from dexted_dsp.certification.headroom import (
        BiboL1Bound,
        HeadroomReport,
        StageGainBound,
        StageOrderResult,
        bibo_l1_bound,
        compute_headroom,
        optimize_stage_order,
    )
    from dexted_dsp.certification.prepared import PreparedCascade, prepare_cascade
    from dexted_dsp.certification.hybrid import certify_hybrid_cascade
    from dexted_dsp.certification.partitioned import certify_partitioned_cascade
    from dexted_dsp.certification.verify_partitioned import verify_partitioned_cascade
    from dexted_dsp.certification.mask import BandSpec, certify_mask, check_mask, hz_to_cos_enclosure, hz_to_cos_inward_enclosure
    from dexted_dsp.certification.verify_mask import verify_mask_certificate
    from dexted_dsp.certification.phase_delay import (
        MinimumPhaseReport,
        PhaseDelayBandSpec,
        SectionMinimumPhaseStatus,
        certify_phase_delay,
        check_minimum_phase,
        check_phase_delay,
        exact_cascade_group_delay,
    )
    from dexted_dsp.certification.verify_phase_delay import verify_phase_delay_certificate
    from dexted_dsp.certification.wcpg import (
        FixedPointOverflowWitness,
        FixedPointWitnessReport,
        LimitCycleWitness,
        WcpgNodeBound,
        certify_wcpg,
        check_wcpg,
        synthesize_fixed_point_witness,
    )
    from dexted_dsp.certification.verify_wcpg import verify_wcpg_certificate
    from dexted_dsp.certification.fdn import certify_fdn, check_fdn
    from dexted_dsp.certification.verify_fdn import verify_fdn_certificate
    from dexted_dsp.certification.tv_svf import (
        certify_tv_svf_box,
        certify_tv_svf_trajectory,
        check_tv_svf_box,
        check_tv_svf_trajectory,
        svf_state_matrix,
    )
    from dexted_dsp.certification.verify_tv_svf import verify_tv_svf_certificate
    from dexted_dsp.certification.rational_sos import certify_rational_sos, check_rational_sos
    from dexted_dsp.certification.verify_rational_sos import verify_rational_sos_certificate
    from dexted_dsp.certification.scaling import (
        CascadeScalingResult,
        FixedPointReport,
        StageFixedPointMetrics,
        analyze_fixed_point,
        balance_cascade_gains,
        exact_sos_l2_norm_sq,
        pair_and_scale_sos,
    )
    from dexted_dsp.certification.verify_hybrid import (
        verify_hybrid_cascade,
        verify_hybrid_rejection,
        PreparedFactorVerifier,
        prepare_factor_verifier,
    )
    from dexted_dsp.io.cmsis import CmsisExportResult, VerificationLevel, export_cmsis_c_header
    from dexted_dsp.io.cmsis_manifest import CmsisDeploymentVerification, verify_cmsis_deployment
    from dexted_dsp.io.cmsis_profiles import CmsisDeploymentPolicy
    from dexted_dsp.runtime.worker import WorkerLimits, IsolatedResult, run_isolated
    from dexted_dsp.runtime.worker_cgroup import CgroupMemoryPolicy, CgroupReceipt
    from dexted_dsp.io.artifact import (
        ArtifactPolicy,
        ArtifactResult,
        PublicationResult,
        decode_coefficient_artifact,
        approve_artifact,
        approve_artifact_file,
        verify_artifact_bundle,
        read_artifact_bundle,
        publish_artifact_bundle,
    )

_LAZY_EXPORTS = {
    'InspectionReport': '.certification.inspection',
    'inspect_biquad': '.certification.inspection',
    'inspect_sos': '.certification.inspection',
    'inspect_cascade': '.certification.inspection',
    'verify_inspection': '.certification.inspection',
    'BiboL1Bound': '.certification.headroom',
    'HeadroomReport': '.certification.headroom',
    'StageGainBound': '.certification.headroom',
    'StageOrderResult': '.certification.headroom',
    'bibo_l1_bound': '.certification.headroom',
    'compute_headroom': '.certification.headroom',
    'optimize_stage_order': '.certification.headroom',
    'PreparedCascade': '.certification.prepared',
    'prepare_cascade': '.certification.prepared',
    'certify_hybrid_cascade': '.certification.hybrid',
    'certify_partitioned_cascade': '.certification.partitioned',
    'verify_partitioned_cascade': '.certification.verify_partitioned',
    'BandSpec': '.certification.mask',
    'certify_mask': '.certification.mask',
    'check_mask': '.certification.mask',
    'hz_to_cos_enclosure': '.certification.mask',
    'hz_to_cos_inward_enclosure': '.certification.mask',
    'verify_mask_certificate': '.certification.verify_mask',
    'MinimumPhaseReport': '.certification.phase_delay',
    'PhaseDelayBandSpec': '.certification.phase_delay',
    'SectionMinimumPhaseStatus': '.certification.phase_delay',
    'certify_phase_delay': '.certification.phase_delay',
    'check_minimum_phase': '.certification.phase_delay',
    'check_phase_delay': '.certification.phase_delay',
    'exact_cascade_group_delay': '.certification.phase_delay',
    'verify_phase_delay_certificate': '.certification.verify_phase_delay',
    'FixedPointOverflowWitness': '.certification.wcpg',
    'FixedPointWitnessReport': '.certification.wcpg',
    'LimitCycleWitness': '.certification.wcpg',
    'WcpgNodeBound': '.certification.wcpg',
    'certify_wcpg': '.certification.wcpg',
    'check_wcpg': '.certification.wcpg',
    'synthesize_fixed_point_witness': '.certification.wcpg',
    'verify_wcpg_certificate': '.certification.verify_wcpg',
    'certify_fdn': '.certification.fdn',
    'check_fdn': '.certification.fdn',
    'verify_fdn_certificate': '.certification.verify_fdn',
    'svf_state_matrix': '.certification.tv_svf',
    'certify_tv_svf_trajectory': '.certification.tv_svf',
    'check_tv_svf_trajectory': '.certification.tv_svf',
    'certify_tv_svf_box': '.certification.tv_svf',
    'check_tv_svf_box': '.certification.tv_svf',
    'verify_tv_svf_certificate': '.certification.verify_tv_svf',
    'certify_rational_sos': '.certification.rational_sos',
    'check_rational_sos': '.certification.rational_sos',
    'verify_rational_sos_certificate': '.certification.verify_rational_sos',
    'CascadeScalingResult': '.certification.scaling',
    'FixedPointReport': '.certification.scaling',
    'StageFixedPointMetrics': '.certification.scaling',
    'analyze_fixed_point': '.certification.scaling',
    'balance_cascade_gains': '.certification.scaling',
    'exact_sos_l2_norm_sq': '.certification.scaling',
    'pair_and_scale_sos': '.certification.scaling',
    'verify_hybrid_cascade': '.certification.verify_hybrid',
    'verify_hybrid_rejection': '.certification.verify_hybrid',
    'PreparedFactorVerifier': '.certification.verify_hybrid',
    'prepare_factor_verifier': '.certification.verify_hybrid',
    'measure_cmsis_quality': '.runtime.quality',
    'CmsisExportResult': '.io.cmsis',
    'export_cmsis_c_header': '.io.cmsis',
    'VerificationLevel': '.io.cmsis',
    'CmsisDeploymentPolicy': '.io.cmsis_profiles',
    'CmsisDeploymentVerification': '.io.cmsis_manifest',
    'verify_cmsis_deployment': '.io.cmsis_manifest',
    'WorkerLimits': '.runtime.worker',
    'IsolatedResult': '.runtime.worker',
    'run_isolated': '.runtime.worker',
    'CgroupMemoryPolicy': '.runtime.worker_cgroup',
    'CgroupReceipt': '.runtime.worker_cgroup',
    'ArtifactPolicy': '.io.artifact',
    'ArtifactResult': '.io.artifact',
    'PublicationResult': '.io.artifact',
    'decode_coefficient_artifact': '.io.artifact',
    'approve_artifact': '.io.artifact',
    'approve_artifact_file': '.io.artifact',
    'verify_artifact_bundle': '.io.artifact',
    'read_artifact_bundle': '.io.artifact',
    'publish_artifact_bundle': '.io.artifact',
}

__version__ = '0.7.0'
# Core production front-door API (everyday embedded & CI DSP safety workflows).
# Specialized/research verifiers (phase_delay, wcpg, fdn, tv_svf, rational_sos, hybrid)
# are grouped under `dexted_dsp.advanced` and remain lazily importable at top level
# for full backwards compatibility.
__all__ = [
    'advanced',
    'Biquad', 'coerce_sos', 'from_sos',
    'CheckResult', 'DiagnosticWitness',
    'check_filter', 'check_mask', 'BandSpec',
    'HeadroomReport', 'compute_headroom', 'bibo_l1_bound',
    'pair_and_scale_sos', 'balance_cascade_gains', 'optimize_stage_order',
    'FixedPointReport', 'analyze_fixed_point',
    'measure_cmsis_quality',
    'CmsisExportResult', 'export_cmsis_c_header', 'VerificationLevel',
    'CmsisDeploymentPolicy', 'CmsisDeploymentVerification', 'verify_cmsis_deployment',
    'from_cmsis_float', 'from_cmsis_q', 'load_filter_file',
    'parse_autoeq_txt', 'parse_camilladsp_yaml',
    'verify_serialized_certificate',
]


def __getattr__(name):
    if name == 'advanced':
        value = import_module('.advanced', __name__)
        globals()[name] = value
        return value
    module = _LAZY_EXPORTS.get(name)
    if module is None:
        return _compat.module_attribute(__name__, name)
    value = getattr(import_module(module, __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return _compat.module_names(__name__, globals().keys() | _LAZY_EXPORTS.keys())
