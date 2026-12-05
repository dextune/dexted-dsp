"""Identity-preserving imports for the pre-layout Python module paths."""

from importlib import import_module
from importlib.machinery import ModuleSpec
import sys

_ALIASES = {
    'dexted_dsp._exact_poly': 'dexted_dsp.certification._exact_poly',
    'dexted_dsp.artifact': 'dexted_dsp.io.artifact',
    'dexted_dsp.biquad': 'dexted_dsp.filters.biquad',
    'dexted_dsp.cascade': 'dexted_dsp.filters.cascade',
    'dexted_dsp.cli': 'dexted_dsp.io.cli',
    'dexted_dsp.compact': 'dexted_dsp.io.compact',
    'dexted_dsp.demo': 'dexted_dsp.io.demo',
    'dexted_dsp.envelope': 'dexted_dsp.io.envelope',
    'dexted_dsp.formats': 'dexted_dsp.io.formats',
    'dexted_dsp.gate': 'dexted_dsp.certification.gate',
    'dexted_dsp.headroom': 'dexted_dsp.certification.headroom',
    'dexted_dsp.hybrid': 'dexted_dsp.certification.hybrid',
    'dexted_dsp.inspection': 'dexted_dsp.certification.inspection',
    'dexted_dsp.model': 'dexted_dsp.filters.model',
    'dexted_dsp.native': 'dexted_dsp.runtime.native',
    'dexted_dsp.partitioned': 'dexted_dsp.certification.partitioned',
    'dexted_dsp.peak': 'dexted_dsp.filters.peak',
    'dexted_dsp.peak_region': 'dexted_dsp.filters.peak_region',
    'dexted_dsp.prepared': 'dexted_dsp.certification.prepared',
    'dexted_dsp.reference': 'dexted_dsp.certification.reference',
    'dexted_dsp.request': 'dexted_dsp.io.request',
    'dexted_dsp.verify': 'dexted_dsp.certification.verify',
    'dexted_dsp.verify_hybrid': 'dexted_dsp.certification.verify_hybrid',
    'dexted_dsp.verify_partitioned': 'dexted_dsp.certification.verify_partitioned',
    'dexted_dsp.worker': 'dexted_dsp.runtime.worker',
    'dexted_dsp.worker_cgroup': 'dexted_dsp.runtime.worker_cgroup',
}


class _AliasLoader:
    def __init__(self, canonical):
        self._canonical = canonical

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        sys.modules[module.__name__] = import_module(self._canonical)


class _AliasFinder:
    def find_spec(self, fullname, path=None, target=None):
        canonical = _ALIASES.get(fullname)
        if canonical is None:
            return None
        return ModuleSpec(fullname, _AliasLoader(canonical))


def install():
    if not any(isinstance(finder, _AliasFinder) for finder in sys.meta_path):
        sys.meta_path.append(_AliasFinder())


def module_attribute(package, name):
    fullname = f'{package}.{name}'
    if fullname in _ALIASES:
        return import_module(fullname)
    raise AttributeError(f"module {package!r} has no attribute {name!r}")


def module_names(package, namespace):
    return sorted(set(namespace) | {
        name.rpartition('.')[2] for name in _ALIASES if name.rpartition('.')[0] == package
    })
