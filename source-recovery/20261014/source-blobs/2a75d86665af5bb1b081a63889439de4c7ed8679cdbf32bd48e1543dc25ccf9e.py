"""Retain a source-only fair-grant successor of the reviewed decoder wrapper."""
import ast
import difflib
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/decoded-pcm-normalizer-preparation/callback-closure-successor/proposed/src/djai/prepared_set/decoded_source.py'
HERE = ROOT / '.runtime/decoded-source-production-integration-design'
before = BASE.read_bytes()
text = before.decode('utf-8')
signature = 'def normalize_render_source(source_reference, output_root, context):\n'
new_signature = ('def normalize_render_source(source_reference, output_root, context, *,\n'
                 '                            remaining_operations=1, baseline_reserve_seconds=0):\n')
assert text.count(signature) == 1
text = text.replace(signature, new_signature)
marker = '    source_semantic = a.encoded(source_reference)\n'
validation = ("    if (type(remaining_operations) is not int or not 1 <= remaining_operations <= 40\n"
              "            or type(baseline_reserve_seconds) is not int or not 0 <= baseline_reserve_seconds <= 200):\n"
              "        raise ValueError('Normalizer requires a bounded internal unfinished-operation reservation.')\n")
assert text.count(marker) == 1
text = text.replace(marker, validation + marker)
grant = '    allowance = inherited[1] - now - 90\n'
assert text.count(grant) == 1
text = text.replace(grant, '    allowance = (inherited[1] - now - 90 - baseline_reserve_seconds) / remaining_operations\n')
deadline = '    deadline = inherited[1] - 90\n'
assert text.count(deadline) == 1
text = text.replace(deadline, '    deadline = now + allowance\n')
comment = ('    # The worker deadline ends at the same reserved boundary. Launch preflight\n'
           '    # and decoder/validation all spend this one caller-owned allowance.\n')
assert text.count(comment) == 1
text = text.replace(comment, '    # All other normalization/analysis obligations and baseline startup time\n'
                           '    # retain their share; this subset never extends the enclosing deadline.\n')
for folder in ('originals/src/djai/prepared_set', 'proposed/src/djai/prepared_set', 'diffs'):
    (HERE / folder).mkdir(parents=True, exist_ok=True)
(HERE / 'originals/src/djai/prepared_set/decoded_source.py').write_bytes(before)
(HERE / 'proposed/src/djai/prepared_set/decoded_source.py').write_bytes(text.encode('utf-8'))
ast.parse(text)
(HERE / 'diffs/decoded_source.py.patch').write_bytes(''.join(difflib.unified_diff(
    before.decode('utf-8').splitlines(True), text.splitlines(True),
    fromfile='reviewed-wrapper/decoded_source.py', tofile='fair-grant-successor/decoded_source.py')).encode('utf-8'))
assert BASE.read_bytes() == before
print('Prepared fair-grant source successor; no target imports or execution.')
