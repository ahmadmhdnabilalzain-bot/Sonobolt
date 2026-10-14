"""Preserve compiled semantic authority and derive a separate execution view."""
import ast
import difflib
import hashlib
from pathlib import Path

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/prepared-mix-connected-union-preparation/packet/src/djai/prepared_set/__init__.py'
HERE = ROOT / '.runtime/natural-compiled-transport-snapshot-successor'
before = BASE.read_bytes()
assert len(before) == 22636
assert hashlib.sha256(before).hexdigest() == '41c01e0fbdcc57c5fd854a85067fab7d0f4a01edc51f377d0f27a794e3bb0b06'
old = ("            supplied['map_references']=deepcopy(map_references)\n"
       "            seal(supplied); guard()\n"
       "            return execute_from_reports(request,reports,automatic_closures,folder,context,supplied,\n"
       "                guard=guard,publish=publish_original)\n")
new = ("            execution_transport = deepcopy(supplied)\n"
       "            execution_transport['map_references'] = deepcopy(map_references)\n"
       "            seal(execution_transport); guard()\n"
       "            return execute_from_reports(request,reports,automatic_closures,folder,context,execution_transport,\n"
       "                guard=guard,publish=publish_original)\n")
text = before.decode('utf-8')
assert text.count(old) == 1
after = text.replace(old, new)
assert after.replace(new, old).encode('utf-8') == before
ast.parse(after)
target = Path('src/djai/prepared_set/__init__.py')
for folder in ('originals', 'proposed', 'diffs'):
    (HERE / folder / target.parent).mkdir(parents=True, exist_ok=True)
(HERE / 'originals' / target).write_bytes(before)
(HERE / 'proposed' / target).write_bytes(after.encode('utf-8'))
(HERE / 'diffs' / (str(target) + '.patch')).write_bytes(''.join(difflib.unified_diff(
    text.splitlines(True), after.splitlines(True), fromfile='exact110/' + target.as_posix(),
    tofile='compiled-transport-successor/' + target.as_posix())).encode('utf-8'))
assert BASE.read_bytes() == before
print(len(after.encode('utf-8')), hashlib.sha256(after.encode('utf-8')).hexdigest())
