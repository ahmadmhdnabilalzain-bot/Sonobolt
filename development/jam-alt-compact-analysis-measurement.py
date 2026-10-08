"""Bounded lossless serialization measurement, without model or reference reads."""
import hashlib
import json
from pathlib import Path

root = Path.cwd()
base = root/'.runtime/verification/guarded-5e3c13382b7f4eb98ff677a39b40a3fa/worker/analysis'
inputs = [
    ('automatic-map-644635955dd944769fff6d06098f2c22',15732147,'a224962b875dd325182b8dd36732e96fc54a9441f6f06fcbd679c67aa2afb38b'),
    ('automatic-map-1ef3c95e7421437a96d18ab2a2515cb4',17082786,'90ad7105b67a44ec7e4ae3f5593af45db567fcab02acc6c42f92746940b6933a'),
]
output = root/'.runtime/cloud-reports/jam-budget-compact-measurement.json'
assert not output.exists(), 'Do not replay the measurement.'
rows = []
for name, size, sha in inputs:
    path = base/name/'analysis.json'
    assert path.stat().st_size == size <= 32*1024**2
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == sha
    value = json.loads(raw)
    expected_semantic = json.loads((path.parent/'result.json').read_bytes())['map_semantic_sha256']
    semantic = hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),
        ensure_ascii=False,allow_nan=False).encode('utf-8')).hexdigest()
    assert semantic == expected_semantic
    compact = json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf-8')
    assert json.loads(compact) == value
    assert path.read_bytes() == raw
    rows.append({'original_path':str(path),'original_bytes':size,'original_sha256':sha,
        'compact_bytes':len(compact),'compact_sha256':hashlib.sha256(compact).hexdigest(),
        'semantic_sha256':semantic,'semantic_matches_bound_manifest':True,
        'round_trip_exact':True,'compact_fits_16_mib':len(compact)<=16*1024**2})
    del raw,value,compact
result = {'status':'lossless_formatting_measurement_only','files':rows,
          'limits':'No production write, transcript emission, gold read, model execution or accepted mix. Original maps unchanged; both full arrays and unknown fields retained.'}
output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(output)
