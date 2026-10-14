"""Fresh complete source/test epoch for the broader production gate."""
import hashlib
import json
from pathlib import Path
root=Path.cwd()
target=root/'development/observed-word-production-integration/FULL-SUITE-PINS.json'
assert not target.exists()
paths=sorted((root/'src/djai').rglob('*.py'))+sorted((root/'tests').rglob('*.py'))
paths += sorted((root/'tests/fixtures/observed-word').iterdir())
paths += [root/'pyproject.toml',root/'scripts/run_guarded_check.py']
assert len(paths)==len(set(paths))
rows={}
for p in sorted(paths):
    assert p.is_file() and p.resolve().is_relative_to(root)
    raw=p.read_bytes(); rows[p.relative_to(root).as_posix()]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
doc={'schema':'observed-word-full-suite-source-epoch-v1','status':'full_runtime_gate_pending',
     'files':rows,'core_count':sum(n.startswith('src/djai/') for n in rows),
     'test_module_count':sum(n.startswith('tests/') and n.endswith('.py') for n in rows),
     'scope':'Fresh integrated production and complete current test source inventory. Historical code/map/grant/receipt identities are not rebased.',
     'planned_command':['.venv/bin/python','-B','-m','pytest','-q','--junitxml=.runtime/cloud-reports/observed-word-production-full-tests.xml'],
     'environment_extra':{'DJAI_TECHNIQUES_REAL':'1'}}
raw=(json.dumps(doc,indent=2)+'\n').encode(); target.write_bytes(raw)
print(json.dumps({'files':len(rows),'core':doc['core_count'],'test_modules':doc['test_module_count'],
                  'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))
