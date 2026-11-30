"""Audit the separately declared eight-row Jury revision's complete AST scope."""
import ast
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / 'src/dexted_dsp/verify_hybrid.py'
PREVIOUS = ROOT.with_name('dexted-dsp-r27-repair') / 'src/dexted_dsp/verify_hybrid.py'
EXPECTED_PREVIOUS = '9ad2512bff0fa0bf2322570222c69b49ee6481459e573cc2659673a70d0f097b'
assert sha256(PREVIOUS.read_bytes()).hexdigest() == EXPECTED_PREVIOUS
previous = ast.parse(PREVIOUS.read_text())
current = ast.parse(SOURCE.read_text())
baseline_bytes = subprocess.check_output(
    ['git', 'show', 'd7013e0:src/dexted_dsp/verify_hybrid.py'], cwd=ROOT)
baseline = ast.parse(baseline_bytes)


def definitions(tree):
    return {node.name: node for node in tree.body
            if isinstance(node, (ast.FunctionDef, ast.ClassDef))}


def same(left, right):
    return ast.dump(left, include_attributes=False) == ast.dump(right, include_attributes=False)


old_defs, new_defs, base_defs = map(definitions, (previous, current, baseline))
changed = sorted(name for name in old_defs if not same(old_defs[name], new_defs[name]))
assert changed == ['_jury_integer_rows'], changed
old_dispatch = old_defs['_jury_integer_rows']
new_dispatch = new_defs['_jury_integer_rows']
assert len(old_dispatch.body) + 1 == len(new_dispatch.body)
assert same(ast.Module(body=old_dispatch.body[2:], type_ignores=[]),
            ast.Module(body=new_dispatch.body[3:], type_ignores=[]))
expected_gate = ast.parse('row_type = type(rows)\n'
                         'if (row_type is not list and row_type is not tuple) or len(rows) < 8:\n'
                         '    return None\n')
assert same(ast.Module(body=new_dispatch.body[1:3], type_ignores=[]), expected_gate)
restored_module = deepcopy(current)
for index, node in enumerate(restored_module.body):
    if isinstance(node, ast.FunctionDef) and node.name == '_jury_integer_rows':
        restored_module.body[index] = deepcopy(old_dispatch)
        break
assert same(restored_module, previous), 'out-of-scope module-level changes'

restored_verify = deepcopy(new_defs['_verify'])
for index, node in enumerate(restored_verify.body):
    if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == '_jury_integer_rows'):
        fallback = restored_verify.body[index+1]
        assert isinstance(fallback, ast.If)
        restored_verify.body[index:index+2] = fallback.body
        break
else:
    raise AssertionError('missing public literal branch')
assert same(restored_verify, base_defs['_verify']), 'literal scope differs from pre-R27'
baseline_unchanged = sorted(name for name in base_defs if name != '_verify')
assert all(same(base_defs[name], new_defs[name]) for name in baseline_unchanged)
paths = ['src/dexted_dsp/verify_hybrid.py', 'tests/test_hybrid_integer_jury.py',
         'tests/test_hybrid_integer_jury_protocol.py']
record = {
    'schema': 'dexted-dsp/recursive-optimization-source-review/v1',
    'candidate': 'R27-large: separately declared minimum eight-row integer Jury admission',
    'baseline_commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
    'previous_candidate_source_sha256': EXPECTED_PREVIOUS,
    'source_sha256': {path: sha256((ROOT/path).read_bytes()).hexdigest() for path in paths},
    'only_changed_definition_from_rejected_repair': changed,
    'complete_module_ast_identical_after_restoring_that_definition': True,
    'integer_formula_and_protocol_body_ast_identical': True,
    'public_literal_branch_ast_identical_to_pre_R27': True,
    'all_other_pre_R27_definitions_ast_identical': baseline_unchanged,
    'new_pre_R27_definitions': sorted(set(new_defs)-set(base_defs)),
    'declared_dispatch': 'Exact builtin list/tuple with at least eight rows; smaller inputs return before native-protocol inspection.',
    'previous_evidence': 'The four-row 9ad source and all four measurements remain unchanged; the eight-row revision receives fresh full-corpus comparisons.',
    'test_change': 'Native protocol cases use eight rows. Every size 1..7 bypasses protocol inspection. A fresh-process test exercises MemoryError in the optional integer compiler at eight rows.'
}
output = Path(__file__).with_name('r27-large-source-review.json')
with output.open('x') as stream:
    json.dump(record, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps(record, indent=2, sort_keys=True))
