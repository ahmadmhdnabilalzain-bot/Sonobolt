"""Fresh audit source and documentation checks; no target imports."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
HERE = ROOT / '.runtime/three-song-second-chorus-demo/intro-path-audit'
audit_path = HERE / 'INTRO-PATH-AUDIT.json'
audit_body = audit_path.read_bytes()
audit = json.loads(audit_body)


def verify(row):
    body = (ROOT / row['path']).read_bytes()
    assert len(body) == row['bytes']
    assert hashlib.sha256(body).hexdigest() == row['sha256']
    return body


reference_body = verify(audit['source_references'])
references = json.loads(reference_body)['references']
for row in references:
    body = verify(row)
    tree = ast.parse(body, filename=row['path'])
    for symbol in row['symbols']:
        node = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == symbol['name'])
        assert node.lineno == symbol['line'] and node.end_lineno == symbol['end_line']
        assert hashlib.sha256(ast.dump(node, include_attributes=False).encode('utf-8')).hexdigest() == symbol['ast_sha256']
document = verify(audit['documentation'])
document.decode('utf-8')
assert document.endswith(b'\n')
assert not any(line.rstrip(b'\r\n').endswith((b' ', b'\t')) for line in document.splitlines(keepends=True))
receipt = {'schema': 'three-song-intro-path-source-audit-metadata-checks-v1', 'outcome': 'PASS',
    'audit': {'path': audit_path.relative_to(ROOT).as_posix(), 'bytes': len(audit_body),
              'sha256': hashlib.sha256(audit_body).hexdigest()},
    'source_files': len(references), 'source_symbols': sum(len(row['symbols']) for row in references),
    'checks': ['All19 pinned source bodies and symbol line/AST hashes exact.',
               'Audit/reference/documentation joins and documentation whitespace pass.'],
    'target_imports': 0, 'numeric_calls': 0, 'model_loads': 0, 'audio_reads_or_uploads': 0,
    'unverified': ['All actual runtimes/models/recordings and demo selection, inference, rendering, waveform assessment and delivery.']}
path = HERE / 'METADATA-CHECKS.json'
path.write_bytes(json.dumps(receipt, sort_keys=True, indent=2, allow_nan=False).encode('utf-8') + b'\n')
body = path.read_bytes()
print(json.dumps({'receipt': {'path': path.relative_to(ROOT).as_posix(), 'bytes': len(body),
                             'sha256': hashlib.sha256(body).hexdigest()}, 'outcome': 'PASS'}, sort_keys=True))
