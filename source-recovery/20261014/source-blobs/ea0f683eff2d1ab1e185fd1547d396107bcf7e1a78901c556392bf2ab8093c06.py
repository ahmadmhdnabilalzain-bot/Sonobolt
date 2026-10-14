"""Prepare final current fixtures and four job definitions' input receipts."""
from pathlib import Path
import hashlib
import json
import re

root = Path.cwd()
base = (root / '.runtime/verify-workflow-successor-proposed.yml').read_bytes()
assert (len(base), hashlib.sha256(base).hexdigest()) == (28022, '20986cda5875bcf0cc02b980ad84177f2da3b5193d6254402f081d18094a478a')
original = (root / '.github/workflows/verify.yml').read_bytes()
assert (len(original), hashlib.sha256(original).hexdigest()) == (26923, 'd4055f72ab0d89a7422cf415bbdb5119e08b7c67769adfc551ad98b1fbc38944')
text = base.decode()
before = '          development/technique-integration-candidate\n'
after = ('          development/technique-integration-candidate/test_parent_publication.py\n'
         '          development/technique-integration-candidate/test_real_selection_render.py\n'
         '          development/ci-selector-final-current-contract-candidate/test_public_selection.py\n')
assert text.count(before) == 1
text = text.replace(before, after)
snippet = (root / 'development/merge-qualification-candidate/selected-input-step.yml').read_bytes()
body = snippet.decode().split('- name:', 1)[1]
body = '- name:' + body
step = '\n'.join('      ' + line if line else '' for line in body.splitlines()) + '\n'
targets = {'candidates', 'connected_candidates', 'base', 'torch'}
sections = list(re.finditer(r'^  ([a-z_]+):\n', text, re.MULTILINE))
seen = set()
for index in range(len(sections) - 1, -1, -1):
    match = sections[index]
    name = match.group(1)
    if name not in targets:
        continue
    start = match.start()
    end = sections[index + 1].start() if index + 1 < len(sections) else len(text)
    block = text[start:end]
    needle = "          python-version: '3.11'\n"
    assert block.count(needle) == 1, name
    assert 'Capture selected verification input authority' not in block
    block = block.replace(needle, needle + step)
    text = text[:start] + block + text[end:]
    seen.add(name)
assert seen == targets
assert text.count('Capture selected verification input authority') == 4
assert text.count('run: python -B scripts/prepare_veracity_test_source.py') == 1
assert text.count('-p current_admission_plugin') == 1
assert text.count('development/ci-selector-final-current-contract-candidate/test_public_selection.py') == 1
value = text.encode()
target = root / '.runtime/verify-workflow-final-review.yml'
with target.open('xb') as stream:
    stream.write(value)
assert (root / '.github/workflows/verify.yml').read_bytes() == original
print(json.dumps({'bytes': len(value), 'sha256': hashlib.sha256(value).hexdigest(), 'receipt_job_definitions': sorted(seen), 'matrix_base_executes_both_platforms': True, 'workflow_mutated': False}))
