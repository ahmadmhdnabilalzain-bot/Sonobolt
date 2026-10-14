"""Read-only static publication checks; no project imports or execution."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()
errors = []
entries = git('ls-files', '--stage', '-z').split(b'\0')
paths, objects = [], []
for entry in filter(None, entries):
    metadata, name = entry.split(b'\t', 1)
    mode, oid, stage = metadata.split()
    path = name.decode('utf-8')
    if stage != b'0':
        errors.append('Unmerged index: '+path)
    if mode == b'120000':
        errors.append('Tracked symbolic link: '+path)
    paths.append(path)
    objects.append(oid)
if not objects:
    raise ValueError('Publication index is empty.')
batch = subprocess.Popen(['git','cat-file','--batch'], cwd=ROOT,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
total = syntax = 0
for path, oid in zip(paths, objects):
    batch.stdin.write(oid+b'\n'); batch.stdin.flush()
    header = batch.stdout.readline().split()
    if len(header)!=3 or header[0]!=oid or header[1]!=b'blob':
        raise ValueError('Unexpected Git blob header.')
    size=int(header[2]); remaining=size; differs=False
    with (ROOT/path).open('rb') as working:
        while remaining:
            content=batch.stdout.read(min(1024**2,remaining))
            if not content:
                raise ValueError('Truncated Git blob.')
            remaining-=len(content)
            if content!=working.read(len(content)):
                differs=True
        if working.read(1):
            differs=True
    if batch.stdout.read(1)!=b'\n':
        raise ValueError('Missing Git blob delimiter.')
    total += (ROOT/path).stat().st_size
    if differs:
        errors.append('Index differs from working bytes: '+path)
    if path.endswith('.py'):
        try:
            ast.parse((ROOT/path).read_bytes(), filename=path); syntax += 1
        except (SyntaxError, UnicodeError) as error:
            errors.append('Syntax '+path+': '+str(error))
    if path.startswith(('.runtime/','.venv/','models/','benchmarks/')) or Path(path).suffix.lower() in {
            '.wav','.mp3','.flac','.pth','.onnx','.zip','.whl','.exe','.dll'}:
        errors.append('Excluded asset appears in index: '+path)
batch.stdin.close()
if batch.wait(timeout=30)!=0:
    raise ValueError('Git blob inspection failed.')
preserved = json.loads((ROOT/'evidence/TRANSFER-MANIFEST.json').read_bytes())['records']
for row in preserved:
    raw = (ROOT/row['tracked']).read_bytes()
    if (len(raw), digest(raw)) != (row['bytes'], row['sha256']):
        errors.append('Original preservation mismatch: '+row['tracked'])
receipt_rows=json.loads(git('show',':evidence/cloud/2026-10-07/RECEIPTS.json'))['files']
tracked=set(paths)
for row in receipt_rows:
    name=row['tracked_path']
    if name not in tracked:
        errors.append('Declared receipt absent from index: '+name)
        continue
    raw=(ROOT/name).read_bytes()
    if (len(raw),digest(raw))!=(row['bytes'],row['sha256']):
        errors.append('Declared receipt byte identity differs: '+name)
documents = ['README.md','PLAN.md','AGENTS.md','docs/ACTIVE-CHECKPOINT.md',
             'docs/CLOUD-DEVELOPMENT.md','docs/REPOSITORY-TRANSFER.md',
             'docs/PRODUCT-ACCEPTANCE.md','docs/CAPABILITIES.md']
links = 0
for name in documents:
    text = (ROOT/name).read_text(encoding='utf-8')
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)', text):
        target = target.strip('<>').split('#',1)[0]
        if not target or re.match(r'[a-zA-Z][a-zA-Z0-9+.-]*:',target):
            continue
        links += 1
        if not ((ROOT/name).parent/target).exists():
            errors.append('Missing selected-document link '+name+': '+target)
result = {'tracked_files':len(paths),'tracked_bytes':total,
          'index_bytes_match_working_files':not any('Index differs' in e for e in errors),
          'preserved_files':len(preserved),'python_syntax_files':syntax,
          'declared_cloud_receipts_checked':len(receipt_rows),
          'documents_checked':len(documents),'local_links_checked':links,'errors':errors,
          'limits':'Static syntax, explicit exclusion patterns, preservation hashes and selected documentation links only. No runtime, model, audio-quality or complete secret-detection claim.'}
(ROOT/'.runtime/cloud-reports/transfer-postced-static.json').write_text(
    json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,sort_keys=True))
raise SystemExit(bool(errors))
