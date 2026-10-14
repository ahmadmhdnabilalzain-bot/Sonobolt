import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from urllib.parse import unquote
import psutil
from djai.cache import file_hash

root = Path.cwd()
manual = root/'docs/PRODUCTION-KNOWLEDGE.md'
text = manual.read_text(encoding='utf-8')
rules = re.split(r'^### [TSPLFQG]\d+ .*$', text, flags=re.M)[1:]
assert len(rules) == 29
for rule in rules:
    for field in ('Context', 'Evidence', 'Action', 'Verification', 'Exceptions'):
        assert '**'+field+':**' in rule
references = set(re.findall(r'`(?:src/djai/)?([a-z_]+\.py)`', text))
for reference in references:
    assert (root/'src/djai'/reference).is_file(), reference
files = ['src/djai/intro_audio.py', 'src/djai/intro_preparation.py', 'src/djai/quality.py',
         'tests/test_intro_audio.py', 'tests/test_intro_preparation.py', 'tests/test_intro_worker.py',
         'tests/test_quality.py', 'docs/PRODUCTION-KNOWLEDGE.md', 'docs/INTRO-PREPARATION.md']
for name in files:
    content = (root/name).read_text(encoding='utf-8')
    assert all(line == line.rstrip() for line in content.splitlines()), name
out = root/'demo-output/mamma-mia-smooth-levels-final-20261014'
html = (out/'waveform.html').read_text(encoding='utf-8')
assets = []
for raw in re.findall(r'(?:href|src)=["\x27]([^"\x27]+)["\x27]', html):
    if raw.startswith(('http:', 'https:', '#', 'data:')):
        continue
    path = out/unquote(raw)
    assert path.is_file(), str(path)
    assets.append(str(path.relative_to(out)))
result = json.loads((root/'.runtime/intro-build-20261014/mamma-final-result.json').read_text())
for raw in result['audio'].values():
    path = Path(raw)
    assert file_hash(path) == result['output_sha256'][path.name]
source = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/Mamma Mia.mp3')
assert file_hash(source) == result['source_sha256']
xml = ET.parse(root/'.runtime/intro-build-20261014/final-integrated.xml').getroot()
suite = xml.find('testsuite')
assert int(suite.attrib['tests']) == 245
assert suite.attrib['failures'] == suite.attrib['errors'] == '0'
report = {'status': 'passed', 'manual_rules': len(rules), 'required_rule_fields': 145,
          'module_references': len(references), 'manual_words': len(text.split()),
          'manual_lines': len(text.splitlines()), 'html_local_assets': assets,
          'browser_render_verified': False, 'source_unchanged': True,
          'pytest': suite.attrib, 'available_ram_mib': round(psutil.virtual_memory().available/1024**2),
          'full_suite_ram_guard_mib': 1536}
(root/'.runtime/intro-build-20261014/delivery-validation.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report, indent=2))
