"""Observe native admission after a complete package-first interpreter import."""
import sys

sys.path.insert(0, sys.argv[1]+'/src')
import dexted_dsp
from abc import get_cache_token
from dexted_dsp import Biquad, model

row = Biquad.from_coefficients([.5, -0., 0., .25, .125])
frozen = model._FLOAT32_ABC_TOKEN
after_package = get_cache_token()
recognized_initial_registry = model._FLOAT32_REGISTRY_BUILTINS
native_after_package = model._float32_native_coefficients([row]) is not None
import decimal, fractions, pathlib

after_dependencies = get_cache_token()
native_after_dependencies = model._float32_native_coefficients([row]) is not None
print({'python': sys.version, 'frozen_token': frozen,
       'token_after_package': after_package,
       'recognized_builtin_initial_registry': recognized_initial_registry,
       'native_after_package': native_after_package,
       'token_after_existing_stdlib_dependencies': after_dependencies,
       'native_after_existing_stdlib_dependencies': native_after_dependencies}, flush=True)
assert frozen == after_package == after_dependencies
assert recognized_initial_registry is True
assert native_after_package and native_after_dependencies
