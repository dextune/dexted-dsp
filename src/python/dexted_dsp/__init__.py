"""Dexted DSP: zero-dependency exact H-infinity verifier, headroom calculator, and proof-carrying CI gate for IIR/SOS filters."""
from importlib import import_module
from typing import TYPE_CHECKING

from . import _compat

_compat.install()

from dexted_dsp.filters.model import Biquad, coerce_sos, from_sos
from dexted_dsp.filters.biquad import BiquadCertificate, certify
from dexted_dsp.filters.cascade import certify_cascade
from dexted_dsp.certification.verify import verify_biquad, verify_cascade
from dexted_dsp.filters.peak import GainBounds, bound_peak_gain, bound_sos_peak_gain
from dexted_dsp.filters.peak_region import PeakRegion, localize_peak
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
    from dexted_dsp.certification.mask import BandSpec, certify_mask, check_mask, hz_to_cos_enclosure
    from dexted_dsp.certification.verify_mask import verify_mask_certificate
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
    from dexted_dsp.io.cmsis import CmsisExportResult, export_cmsis_c_header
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
    'verify_mask_certificate': '.certification.verify_mask',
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
    'CmsisExportResult': '.io.cmsis',
    'export_cmsis_c_header': '.io.cmsis',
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

__version__ = '0.3.0'
__all__ = [
    'Biquad', 'coerce_sos', 'from_sos',
    'CheckResult', 'DiagnosticWitness',
    'check_filter', 'check_biquad', 'check_sos', 'check_partitioned_sos', 'check_hybrid_sos',
    'BandSpec', 'check_mask', 'verify_mask_certificate',
    'GainBounds', 'bound_peak_gain', 'bound_sos_peak_gain',
    'HeadroomReport', 'compute_headroom', 'bibo_l1_bound',
    'optimize_stage_order', 'balance_cascade_gains', 'pair_and_scale_sos',
    'FixedPointReport', 'analyze_fixed_point',
    'CmsisExportResult', 'export_cmsis_c_header',
    'from_cmsis_float', 'from_cmsis_q', 'load_filter_file',
    'parse_autoeq_txt', 'parse_camilladsp_yaml',
    'verify_serialized_certificate',
]


def __getattr__(name):
    module = _LAZY_EXPORTS.get(name)
    if module is None:
        return _compat.module_attribute(__name__, name)
    value = getattr(import_module(module, __name__), name)
    globals()[name] = value
    return value


def __dir__():
    return _compat.module_names(__name__, globals().keys() | _LAZY_EXPORTS.keys())
