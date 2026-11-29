"""Dexted DSP: exact, offline gain verification for fixed real filters."""
from .model import Biquad, from_sos
from .biquad import BiquadCertificate, certify
from .cascade import certify_cascade
from .verify import verify_biquad, verify_cascade
from .peak import GainBounds, bound_peak_gain, bound_sos_peak_gain
from .peak_region import PeakRegion, localize_peak
from .inspection import InspectionReport, inspect_biquad, inspect_sos, inspect_cascade, verify_inspection
from .gate import CheckResult, check_sos, check_biquad, check_hybrid_sos
from .envelope import parse_certificate_json, verify_serialized_certificate
from .prepared import PreparedCascade, prepare_cascade
from .hybrid import certify_hybrid_cascade
from .verify_hybrid import (verify_hybrid_cascade, verify_hybrid_rejection,
                            PreparedFactorVerifier, prepare_factor_verifier)
from .request import FilterRequest, parse_filter_request
from .worker import WorkerLimits, IsolatedResult, run_isolated
from .worker_cgroup import CgroupMemoryPolicy, CgroupReceipt
from .artifact import (ArtifactPolicy, ArtifactResult, PublicationResult,
                       decode_coefficient_artifact, approve_artifact,
                       approve_artifact_file, verify_artifact_bundle,
                       read_artifact_bundle, publish_artifact_bundle)

__version__ = '0.1.0'
__all__ = ['Biquad','BiquadCertificate','certify','from_sos','certify_cascade','verify_biquad','verify_cascade',
           'GainBounds','bound_peak_gain','bound_sos_peak_gain','InspectionReport','inspect_biquad','inspect_sos',
           'inspect_cascade','verify_inspection','PeakRegion','localize_peak',
           'CheckResult','check_sos','check_biquad','check_hybrid_sos',
           'parse_certificate_json','verify_serialized_certificate',
           'PreparedCascade','prepare_cascade','certify_hybrid_cascade',
           'verify_hybrid_cascade','verify_hybrid_rejection',
           'PreparedFactorVerifier','prepare_factor_verifier',
           'FilterRequest','parse_filter_request','WorkerLimits','IsolatedResult','run_isolated',
           'CgroupMemoryPolicy','CgroupReceipt',
           'ArtifactPolicy','ArtifactResult','PublicationResult',
           'decode_coefficient_artifact','approve_artifact','approve_artifact_file',
           'verify_artifact_bundle','read_artifact_bundle','publish_artifact_bundle']
