from pathlib import Path
from zipfile import ZipFile
p=Path('tests/test_intro_selection.py')
with ZipFile('.runtime/el-haraka-intro-20261014/current-full-verified.zip') as z:
    names=[n for n in z.namelist() if n.endswith('tests/test_intro_selection.py')]
    assert len(names)==1,names
    p.write_bytes(z.read(names[0]))
e=Path('.runtime/vocal-cue-fix-20261014/edit-tests.py')
s=e.read_text(encoding='utf-8-sig').replace('p.read_text()',"p.read_text(encoding='utf-8')").replace('p.write_text(s)',"p.write_text(s, encoding='utf-8')")
e.write_text(s,encoding='utf-8')
