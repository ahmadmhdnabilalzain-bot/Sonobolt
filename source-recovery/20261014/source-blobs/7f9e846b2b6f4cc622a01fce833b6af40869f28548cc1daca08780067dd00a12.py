"""Preserve and adapt the synthetic fixture's newly selected pair seam only."""
import ast
import hashlib
import json
from pathlib import Path

root = Path(r'C:\Users\Opera\Projects\DJAI')
source = root / 'development/technique-integration-candidate/harness.py'
folder = root / '.runtime/technique-harness-pair-successor'
folder.mkdir(exist_ok=False)
original = source.read_bytes()
with (folder / 'ORIGINAL.py').open('xb') as stream:
    stream.write(original)
text = original.decode('utf-8')
anchor = "    monkeypatch.setattr(mix_job, 'analyze_automatic', automatic)\n"
assert text.count(anchor) == 1
insertion = '''    def automatic_pair(pair_paths, *, output_root, budget):
        # Controlled contract fixture only: this does not run or simulate the
        # production obligation queue. Keep the supplied maps, original source
        # order and one shared budget used by the existing fixture assertions.
        assert len(pair_paths) == 2
        assert [Path(path) for path in pair_paths] == paths
        return [automatic(path, output_root=output_root, budget=budget,
                          remaining_tracks=len(pair_paths)-index-1)
                for index, path in enumerate(pair_paths)]

    monkeypatch.setattr(mix_job, 'analyze_automatic_pair', automatic_pair)
'''
successor = text.replace(anchor, insertion + anchor).encode('utf-8')
ast.parse(successor)
before = ast.parse(original)
after = ast.parse(successor)
for left, right in zip(before.body, after.body):
    if isinstance(left, ast.FunctionDef) and left.name == 'make_case':
        continue
    assert ast.dump(left, include_attributes=False) == ast.dump(right, include_attributes=False)
assert len(before.body) == len(after.body)
assert source.read_bytes() == original
with (folder / 'harness.py').open('xb') as stream:
    stream.write(successor)
def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}
record = {'status': 'inactive_source_only_not_executed', 'original': pin(original),
          'successor': pin(successor), 'changed_function': 'make_case',
          'scope': 'Explicit synthetic detector publication at new two-source seam; no production queue inference or scheduling proof.',
          'unchanged': ['all existing assertions', 'renderer', 'supplied evidence', 'source order', 'one shared budget', 'three-source route', 'production source']}
with (folder / 'SOURCE-ASSOCIATION.json').open('x', encoding='utf-8') as stream:
    json.dump(record, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps(record))
