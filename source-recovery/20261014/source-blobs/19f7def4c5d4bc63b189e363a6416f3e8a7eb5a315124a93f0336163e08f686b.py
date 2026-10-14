import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
base = root / '.runtime/decoded-pcm-normalizer-preparation/inherited-grant-successor'
prior = base / 'SOURCE-PROPOSAL.json'
raw = prior.read_bytes()
assert len(raw) == 4024 and hashlib.sha256(raw).hexdigest() == '75e94e83b5473b5842c20c2a197f406a372dfd6af05a8236e9d39a409216295c'
value = json.loads(raw)
folder = base.parent / 'callback-closure-successor'
folder.mkdir(exist_ok=False)
rows = []
for row in value['targets']:
    name = row['target']
    old = base / 'proposed' / name
    body = old.read_bytes()
    assert len(body) == row['after']['bytes'] and hashlib.sha256(body).hexdigest() == row['after']['sha256']
    if name == 'src/djai/prepared_set/decoded_source.py':
        source = body.decode()
        source = source.replace('context.memory_mib, context.available_floor_mib)', 'context.memory_mib, context.available_floor_mib, context._supervisor_guard)')
        source = source.replace('    inherited = _context_identity(context)\n', '    source_semantic = a.encoded(source_reference)\n    original_source_reference = deepcopy(source_reference)\n    inherited = _context_identity(context)\n')
        source = source.replace("            raise ValueError('Original normalization execution context changed.')", "            raise ValueError('Original normalization execution context changed.')\n        if a.encoded(source_reference) != source_semantic:\n            raise ValueError('Original normalization source reference changed.')")
        source = source.replace('original = a.prove(source_reference)', 'original = a.prove(original_source_reference)')
        source = source.replace("'encoded_source_reference': deepcopy(source_reference)", "'encoded_source_reference': deepcopy(original_source_reference)")
        body = source.encode()
    elif name == 'tests/test_decoded_source.py':
        source = body.decode()
        source = source.replace("'extended_grant', 'result_mutated_on_final_guard'])", "'extended_grant', 'result_mutated_on_final_guard', 'supervisor_replaced',\n    'source_reference_mutated_on_final_guard'])")
        source = source.replace("        if condition == 'result_mutated_on_final_guard'", "        if condition == 'supervisor_replaced' and observed['guards'] == 1:\n            context._supervisor_guard = lambda: None\n        if condition == 'source_reference_mutated_on_final_guard' and observed['guards'] == 3:\n            original['sha256'] = 'f' * 64\n        if condition == 'result_mutated_on_final_guard'")
        source = source.replace("elif condition == 'extended_grant':", "elif condition in ('extended_grant', 'supervisor_replaced'):")
        source = source.replace("if condition not in ('cancelled', 'extended_grant'):", "if condition not in ('cancelled', 'extended_grant', 'supervisor_replaced'):")
        body = source.encode()
    ast.parse(body, filename=name)
    compile(body, name, 'exec')
    new = folder / 'proposed' / name
    new.parent.mkdir(parents=True, exist_ok=True)
    with new.open('xb') as handle:
        handle.write(body)
    assert old.read_bytes() == (base / 'proposed' / name).read_bytes()
    rows.append({'target': name, 'before': row['after'], 'after': {
        'path': str(new.relative_to(root)).replace('\\', '/'), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}})
value.update(targets=rows, expected_wrapper_cases=8, expected_total_cases=19,
    predecessor={'path': str(prior.relative_to(root)).replace('\\', '/'), 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
    correction='Retain underlying original supervisor callback identity and caller source-reference semantics before callbacks; reject any substitution before return. Worker and original eleven decoder controls unchanged.',
    integration_pending=['Independent source peer and exact worker whitelist in coherent next jobs successor.',
        'Nineteen guarded decoder and wrapper controls.', 'Decoded/frontend clock comparison and actual producer integration.'])
proposal = folder / 'SOURCE-PROPOSAL.json'
with proposal.open('xb') as handle:
    handle.write((json.dumps(value, sort_keys=True, indent=2) + '\n').encode())
body = proposal.read_bytes()
print(json.dumps({'path': str(proposal), 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}))
