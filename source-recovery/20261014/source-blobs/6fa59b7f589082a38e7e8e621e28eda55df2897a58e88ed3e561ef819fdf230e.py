import ast
import json
from pathlib import Path
import re
from urllib.parse import unquote
from djai.cache import file_hash
root = Path.cwd()
runtime = root/'.runtime/el-haraka-intro-20261014'
output = root/'demo-output/el-haraka-intro-20261014'
evidence = json.loads((output/'delivery-evidence.json').read_text())
assert evidence['status'] == 'complete'
assert evidence['independent_audit']['technical_contract_passed']
assert evidence['independent_audit']['evidence']['post_cue_float32_pcm_identity']
assert evidence['independent_audit']['evidence']['repeated_pre_effect_pcm_identity']
assert evidence['fresh_handoff']['status'] == 'passed_engineering_policy'
assert evidence['encoded_delivery']['status'] == 'passed_engineering_policy'
for raw,identity in evidence['input_bindings_sha256'].items():
    assert file_hash(Path(raw)) == identity
mp3 = Path(evidence['artifacts']['mp3'])
assert file_hash(mp3) == evidence['encoded_delivery']['sha256']
for name,identity in json.loads((runtime/'current-full-verified-FREEZE.json').read_text()).items():
    if name.startswith(('src/','tests/')):
        assert file_hash(root/name) == identity,name
manual = (root/'docs/PRODUCTION-KNOWLEDGE.md').read_text()
rules = re.split(r'^### [TSPLFQG]\d+ .*$',manual,flags=re.M)[1:]
assert len(rules) == 29
for rule in rules:
    for field in ('Context','Evidence','Action','Verification','Exceptions'):
        assert '**'+field+':**' in rule
page = (output/'waveform.html').read_text(encoding='utf-8')
assets = []
for raw in re.findall(r'(?:href|src)=["\x27]([^"\x27]+)["\x27]',page):
    if raw.startswith(('http:','https:','#','data:')): continue
    path = output/unquote(raw)
    assert path.is_file(),str(path)
    assets.append(str(path))
files = ['src/djai/intro_audio.py','src/djai/intro_preparation.py',
         'tests/test_intro_audio.py','tests/test_intro_preparation.py',
         'docs/INTRO-PREPARATION.md','docs/PRODUCTION-KNOWLEDGE.md']
for name in files:
    text = (root/name).read_text(encoding='utf-8')
    assert all(line == line.rstrip() for line in text.splitlines()),name
    if name.endswith('.py'): ast.parse(text,filename=name)
report = {'status':'passed','source_unchanged':True,'body_pcm_identity':True,
          'repeat_pre_effect_pcm_identity':True,'source_and_test_freeze_unchanged':True,
          'manual_rules':29,'required_fields':145,'local_assets':assets,
          'browser_render_verified':False,'professional_qualified':False}
(runtime/'final-validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
