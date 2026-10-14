"""Stdlib-only source sealing for inactive canonical input binding design."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/decoded-source-production-integration-design'
NORMALIZER = ROOT / '.runtime/decoded-pcm-normalizer-preparation/callback-closure-successor/proposed'
CANONICAL = ROOT / '.runtime/prepared-mix-connected-union-preparation/packet'
TARGETS = ('src/djai/prepared_set/decoded_source.py', 'src/djai/prepared_set/decoded_mix_inputs.py',
           'tests/test_decoded_mix_inputs.py', 'tests/test_decoded_fair_grant.py')


def record(path):
    body = path.read_bytes()
    return {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
            'sha256': hashlib.sha256(body).hexdigest()}


before = (HERE / 'originals' / TARGETS[0]).read_bytes()
assert before == (NORMALIZER / TARGETS[0]).read_bytes()
after = (HERE / 'proposed' / TARGETS[0]).read_bytes()
before_tree, after_tree = ast.parse(before), ast.parse(after)
assert ast.dump(before_tree.body[5], include_attributes=False) == ast.dump(after_tree.body[5], include_attributes=False)
def top(tree, name):
    return next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)
old_normalize, new_normalize = top(before_tree, 'normalize_render_source'), top(after_tree, 'normalize_render_source')
for name in ('prove_context', 'guard'):
    old = next(node for node in old_normalize.body if isinstance(node, ast.FunctionDef) and node.name == name)
    new = next(node for node in new_normalize.body if isinstance(node, ast.FunctionDef) and node.name == name)
    assert ast.dump(old, include_attributes=False) == ast.dump(new, include_attributes=False)
assert tuple(arg.arg for arg in new_normalize.args.kwonlyargs) == ('remaining_operations', 'baseline_reserve_seconds')
assert [ast.literal_eval(value) for value in new_normalize.args.kw_defaults] == [1, 0]
for name in TARGETS:
    body = (HERE / 'proposed' / name).read_bytes()
    ast.parse(body, filename=name)
    assert body.endswith(b'\n')
    assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in body.splitlines(keepends=True))
test_ids = []
for name in TARGETS[2:]:
    tree = ast.parse((HERE / 'proposed' / name).read_bytes())
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or not node.name.startswith('test_'):
            continue
        if not node.decorator_list:
            test_ids.append(name + '::' + node.name)
            continue
        assert len(node.decorator_list) == 1
        decorator = node.decorator_list[0]
        rows = ast.literal_eval(decorator.args[1])
        explicit = next((keyword.value for keyword in decorator.keywords if keyword.arg == 'ids'), None)
        ids = ast.literal_eval(explicit) if explicit is not None else [str(row) for row in rows]
        assert len(ids) == len(rows)
        test_ids.extend(name + '::' + node.name + '[' + item + ']' for item in ids)
assert len(test_ids) == len(set(test_ids)) == 23
references = [record(NORMALIZER / name) for name in (
    'src/djai/pcm_normalize_worker.py', 'tests/test_pcm_normalize.py', 'tests/test_decoded_source.py')]
references += [record(CANONICAL / name) for name in (
    'src/djai/prepared_set/authority.py', 'src/djai/prepared_set/intro_contract.py',
    'src/djai/automatic_analysis.py', 'src/djai/mix_execution.py', 'src/djai/mix_job.py',
    'src/djai/mix_request.py', 'src/djai/audio.py', 'src/djai/lyrics_worker.py',
    'src/djai/htdemucs_worker.py', 'src/djai/rhythm_worker.py',
    'src/djai/prepared_set/natural_producer.py', 'src/djai/prepared_set/natural_render_contract.py')]
archive = HERE / 'SOURCE.zip'
with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED) as handle:
    for name in TARGETS:
        info = zipfile.ZipInfo(name, (2026, 10, 13, 0, 0, 0))
        info.compress_type = zipfile.ZIP_DEFLATED
        info.external_attr = 0o600 << 16
        handle.writestr(info, (HERE / 'proposed' / name).read_bytes())
with zipfile.ZipFile(archive) as handle:
    assert handle.testzip() is None
    assert handle.namelist() == list(TARGETS)
    for name in TARGETS:
        assert handle.read(name) == (HERE / 'proposed' / name).read_bytes()
targets = []
for name in TARGETS:
    targets.append({'target': name, 'before': record(NORMALIZER / name) if name == TARGETS[0] else None,
                    'retained_original': record(HERE / 'originals' / name) if name == TARGETS[0] else None,
                    'after': record(HERE / 'proposed' / name)})
proposal = {
    'schema': 'decoded-source-private-input-binding-source-v1',
    'canonical_mutations': False, 'target_imports_or_runtime_execution': False,
    'targets': targets, 'source_archive': record(archive), 'design': record(HERE / 'DESIGN.md'),
    'interfaces': ['Private prepare_decoded_mix_inputs(original_saved_customer_request, private_folder, original_context).',
                   'Opaque analysis_request/snapshot/verify methods preserve encoded identity and return actual separate canonical source identity.',
                   'Normalizer default grant unchanged; internal operation-count/baseline reserve keywords share the same original deadline.'],
    'typed_bundle_scope': {'status': 'complete_physical_input_binding_only',
                          'mixing_status': 'unsupported_pending_frontend_clock_qualification',
                          'frontend_origin_and_coverage_qualified': False, 'render_authorized': False,
                          'native_frame_inverse_mapping': 'not_measured', 'production_activation': False},
    'unchanged_source_reuse_and_reviewed_controls': references,
    'prospective_control_ids': test_ids, 'prospective_cases': 23,
    'controls_scope': '13 physical bundle controls and10 fair grant controls with explicit fake transport/file bytes; no numerical decoder/analysis/model/render acceptance.',
    'maximum_control_final_renders': 0, 'optional_model_calls': 0,
    'whole_job_bounds': {'maximum_sources': 20, 'maximum_source_seconds': 1200,
                        'deadline_seconds': 600, 'memory_mib': 3072, 'cpu_threads': 2,
                        'render_reserve_seconds': 90, 'unfinished_baseline_reserve_seconds_per_source': 10},
    'checks': ['Both production modules and both test modules AST parse without imports.',
               'Existing normalizer context identity and nested guard/prove_context AST unchanged.',
               'Default normalizer keyword values are1/0; existing reviewed controls remain unchanged.',
               '23 unique literal prospective IDs; archive CRC/members/bodies and source whitespace verified.'],
    'required_future_checks': ['Independent source peer review.', 'Eleven unchanged actual-format decoder controls and eight unchanged wrapper controls.',
                              'These23 new controlled-transport cases.',
                              'Actual consumed frontend PCM origin/coverage and full separation input equivalence.',
                              'A connected mixed-format customer path and20-source budget/instruction propagation test.'],
    'unverified': ['No parent create_mix integration or producer/compiler changes are installed or proposed here.',
                   'No worker/frontend clock measurements, native inverse mapping, normalized-input musical applicability or actual20-source performance established.',
                   'No tests executed, CI run, customer readiness, source activation or merge clearance.'],
}
path = HERE / 'SOURCE-PROPOSAL.json'
path.write_bytes(json.dumps(proposal, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
print(json.dumps({'proposal': record(path), 'archive': record(archive), 'targets': targets,
                  'cases': len(test_ids), 'design': record(HERE / 'DESIGN.md')}, sort_keys=True))
