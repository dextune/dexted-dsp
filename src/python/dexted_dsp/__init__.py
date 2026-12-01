"""Dexted DSP: zero-dependency exact H-infinity verifier, headroom calculator, and proof-carrying CI gate for IIR/SOS filters."""
from . import _compat

_compat.install()

from dexted_dsp.filters.model import Biquad, from_sos
from dexted_dsp.filters.biquad import BiquadCertificate, certify
from dexted_dsp.filters.cascade import certify_cascade
from dexted_dsp.certification.verify import verify_biquad, verify_cascade
from dexted_dsp.filters.peak import GainBounds, bound_peak_gain, bound_sos_peak_gain
from dexted_dsp.filters.peak_region import PeakRegion, localize_peak
from dexted_dsp.certification.inspection import InspectionReport, inspect_biquad, inspect_sos, inspect_cascade, verify_inspection
from dexted_dsp.certification.gate import CheckResult, check_sos, check_biquad, check_hybrid_sos
from dexted_dsp.certification.headroom import (
    BiboL1Bound,
    HeadroomReport,
    StageGainBound,
    StageOrderResult,
    bibo_l1_bound,
    compute_headroom,
    optimize_stage_order,
)
from dexted_dsp.io.envelope import parse_certificate_json, verify_serialized_certificate
from dexted_dsp.certification.prepared import PreparedCascade, prepare_cascade
from dexted_dsp.certification.hybrid import certify_hybrid_cascade
from dexted_dsp.certification.verify_hybrid import (
    verify_hybrid_cascade,
    verify_hybrid_rejection,
    PreparedFactorVerifier,
    prepare_factor_verifier,
)
from dexted_dsp.io.request import FilterRequest, parse_filter_request
from dexted_dsp.io.formats import (
    ParsedFilterInput,
    from_cmsis_q,
    load_filter_file,
    parse_autoeq_txt,
    parse_camilladsp_yaml,
    patch_autoeq_preamp,
    patch_camilladsp_preamp,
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

__version__ = '0.1.0'
__all__ = [
    'Biquad', 'BiquadCertificate', 'certify', 'from_sos', 'certify_cascade', 'verify_biquad', 'verify_cascade',
    'GainBounds', 'bound_peak_gain', 'bound_sos_peak_gain', 'InspectionReport', 'inspect_biquad', 'inspect_sos',
    'inspect_cascade', 'verify_inspection', 'PeakRegion', 'localize_peak',
    'CheckResult', 'check_sos', 'check_biquad', 'check_hybrid_sos',
    'BiboL1Bound', 'HeadroomReport', 'StageGainBound', 'StageOrderResult', 'bibo_l1_bound', 'compute_headroom', 'optimize_stage_order',
    'parse_certificate_json', 'verify_serialized_certificate',
    'PreparedCascade', 'prepare_cascade', 'certify_hybrid_cascade',
    'verify_hybrid_cascade', 'verify_hybrid_rejection',
    'PreparedFactorVerifier', 'prepare_factor_verifier',
    'FilterRequest', 'parse_filter_request',
    'ParsedFilterInput', 'from_cmsis_q', 'load_filter_file', 'parse_autoeq_txt', 'parse_camilladsp_yaml',
    'patch_autoeq_preamp', 'patch_camilladsp_preamp',
    'CmsisExportResult', 'export_cmsis_c_header',
    'WorkerLimits', 'IsolatedResult', 'run_isolated',
    'CgroupMemoryPolicy', 'CgroupReceipt',
    'ArtifactPolicy', 'ArtifactResult', 'PublicationResult',
    'decode_coefficient_artifact', 'approve_artifact', 'approve_artifact_file',
    'verify_artifact_bundle', 'read_artifact_bundle', 'publish_artifact_bundle',
]


def __getattr__(name):
    return _compat.module_attribute(__name__, name)


def __dir__():
    return _compat.module_names(__name__, globals())
