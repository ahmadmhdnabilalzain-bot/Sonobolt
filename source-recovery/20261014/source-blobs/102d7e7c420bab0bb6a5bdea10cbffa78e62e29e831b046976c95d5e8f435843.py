"""Seal only the original selector status after actual runtime qualification."""
import hashlib
import json
import os
from pathlib import Path
import stat
root = Path(__file__).resolve().parents[1]
cloud = '/workspaces/djai-engine/'
def ref(name):
    raw = (root / name).read_bytes()
    return {'path': name, 'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}, raw
qref, qraw = ref('.runtime/artbeat-timing-runtime349-actual/QUALIFIED-INDEPENDENT.json')
assert (qref['bytes'], qref['sha256']) == (80909, '26e4dc43216a51d657c7b84421bed3e9a7bd522c4be5fa2840cc6d83cc2e2072')
q = json.loads(qraw)
assert q['status'] == 'qualified_metadata_composition_original_transport_scope'
runtime_ref = {'path': cloud + '.runtime/cloud-reports/artbeat-timing-diagnostic-runtime-admission.json',
               'bytes': 7850636, 'sha256': '557f1438393e29cf2cc2d711f5d678de852d790e74644c35cb3c6880f5842831'}
rref, rraw = ref('.runtime/artbeat-timing-runtime349-actual/runtime.json')
assert (rref['bytes'], rref['sha256']) == (runtime_ref['bytes'], runtime_ref['sha256'])
runtime = json.loads(rraw)
assert q['runtime_reference'] == runtime_ref
assert runtime['schema'] == 'artbeat-timing-diagnostic-runtime-admission-v1'
assert len(runtime['files']) == 20609 and len(runtime['diagnostic_roles']) == 13
source_ref, source_raw = ref('development/artbeat-timing-diagnostic-candidate/implementation/SOURCE-SUCCESSOR-FREEZE.json')
assert (source_ref['bytes'], source_ref['sha256']) == (59920, '06d108f63ebcf1c30b7efb481c87cc7f2149881b78567caffdb55634a4358b1f')
template_ref, raw = ref('development/artbeat-timing-diagnostic-candidate/implementation/SELECTION-TEMPLATE.json')
assert (template_ref['bytes'], template_ref['sha256']) == (11472, 'b4028c3a3539c1e8e01ec5c85c72d0499aef80b867dccec0727fa9a26a5bf593')
old = b'"status": "inactive_pending_actual_controls_and_fresh_runtime"'
new = b'"status": "root_sealed_diagnostic_selection"'
assert raw.count(old) == 1
payload = raw.replace(old, new)
before = json.loads(raw)
after = json.loads(payload)
assert before.pop('status') == 'inactive_pending_actual_controls_and_fresh_runtime'
assert after.pop('status') == 'root_sealed_diagnostic_selection' and after == before
name = '.runtime/cloud-reports/artbeat-timing-diagnostic-selection.json'
out = root / name
for parent in out.parents:
    item = parent.lstat()
    assert stat.S_ISDIR(item.st_mode) and not stat.S_ISLNK(item.st_mode)
    assert not getattr(item, 'st_file_attributes', 0) & 1024
with out.open('xb') as stream:
    opened = os.fstat(stream.fileno())
    stream.write(payload)
    stream.flush()
    os.fsync(stream.fileno())
held = out.lstat()
assert (held.st_dev, held.st_ino, held.st_mode) == (opened.st_dev, opened.st_ino, opened.st_mode)
assert held.st_nlink == 1 and out.read_bytes() == payload
assert ref(template_ref['path'])[1] == raw and ref(source_ref['path'])[1] == source_raw
assert ref(qref['path'])[1] == qraw and ref(rref['path'])[1] == rraw
selection_ref = {'path': cloud + name, 'bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()}
child = ['.venv/bin/python', '-B', cloud + 'development/artbeat-timing-diagnostic-candidate/implementation/run_diagnostic.py',
         '--runtime', runtime_ref['path'], '--runtime-bytes', str(runtime_ref['bytes']), '--runtime-sha256', runtime_ref['sha256'],
         '--selection', selection_ref['path'], '--selection-bytes', str(selection_ref['bytes']), '--selection-sha256', selection_ref['sha256']]
parent = ['.venv/bin/python', cloud + 'development/generated-intro-tempo-candidate/musical_qualification/guard_b03.py',
          '--minimum-launch-mib', '1536', '--', *child]
association = {'schema': 'root-sealed-fixed-eight-timing-diagnostic-dispatch-v1',
    'status': 'reviewable_sealed_selection_no_dispatch', 'runtime_reference': runtime_ref,
    'selection_reference': selection_ref, 'original_template': template_ref,
    'runtime_qualification': qref, 'source333': source_ref, 'child_argv': child, 'outer_argv': parent,
    'environment': {'PYTHONPATH': 'src', 'PYTHONDONTWRITEBYTECODE': '1'},
    'no_forwards_or_new_postprocessors': True, 'scores_or_time_coordinates_changed': False,
    'actual_dispatch_performed': False, 'provider_activated': False}
with (root / '.runtime/artbeat-timing-diagnostic-dispatch-association.json').open('x', encoding='utf-8') as stream:
    stream.write(json.dumps(association, indent=2, sort_keys=True) + '\n')
print(json.dumps({'selection_reference': selection_ref, 'only_status_changed': True, 'dispatch_performed': False}))
