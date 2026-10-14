"""Prospective connected composed controls; no natural qualification or activation."""
from copy import deepcopy
from fractions import Fraction
import hashlib
import importlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
from types import ModuleType

import pytest

HERE=Path(__file__).resolve().parent
CANDIDATE=HERE.parent
ROOT=Path('/workspaces/djai-engine') if sys.platform=='linux' else Path('C:/Users/Opera/Projects/DJAI')
RATE=44100


def hold(path):
    def stamp():
        s=path.lstat()
        assert path.resolve(strict=True)==path and stat.S_ISREG(s.st_mode) and s.st_nlink==1
        parents=[]
        for p in path.parents:
            q=p.lstat();assert p.resolve(strict=True)==p and stat.S_ISDIR(q.st_mode)
            parents.append((str(p),q.st_dev,q.st_ino,q.st_mode))
        return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns,tuple(parents))
    first=stamp()
    with path.open('rb') as f:
        q=os.fstat(f.fileno())
        assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==first[:6]
        raw=f.read()
        q=os.fstat(f.fileno());assert (q.st_dev,q.st_ino,q.st_mode,q.st_nlink,q.st_size,q.st_mtime_ns)==first[:6]
    assert stamp()==first
    return raw,first


@pytest.fixture(scope='module',autouse=True)
def epoch():
    freeze=CANDIDATE/'SOURCE-FREEZE.json';original=hold(freeze)
    plan=json.loads(original[0]);held={freeze:original}
    members=lambda folder:sorted(p.relative_to(ROOT).as_posix() for p in folder.rglob('*.py'))
    sources=members(ROOT/'src/djai');tests=members(ROOT/'tests')
    own=sorted(p.relative_to(CANDIDATE).as_posix() for folder in (CANDIDATE/'src/djai',CANDIDATE/'tests') for p in folder.rglob('*.py'))
    assert len(sources)==116 and len(tests)==126
    assert sources==plan['production_members'] and tests==plan['permanent_test_members']
    rows=plan['owned_files']+plan['external_files']
    assert len(rows)==plan['row_count']==len({r['path'] for r in rows})
    assert set(sources+tests)<={r['path'] for r in plan['external_files']}
    assert set(own)<={r['candidate_path'] for r in plan['owned_files']}
    for row in rows:
        p=CANDIDATE/row['candidate_path'] if 'candidate_path' in row else ROOT/row['path']
        proof=hold(p)
        assert (len(proof[0]),hashlib.sha256(proof[0]).hexdigest())==(row['bytes'],row['sha256'])
        held[p]=proof
    try:yield
    finally:
        assert members(ROOT/'src/djai')==sources and members(ROOT/'tests')==tests
        assert sorted(p.relative_to(CANDIDATE).as_posix() for folder in (CANDIDATE/'src/djai',CANDIDATE/'tests') for p in folder.rglob('*.py'))==own
        for p,proof in held.items():assert hold(p)==proof


@pytest.fixture(scope='module')
def subjects(epoch):
    # All eight controls use this one private implementation tree.
    job=importlib.import_module('djai.mix_job')
    prepared=importlib.import_module('djai.prepared_set')
    assert Path(job.__file__).resolve()==CANDIDATE/'src/djai/mix_job.py'
    assert Path(prepared.__file__).resolve()==CANDIDATE/'src/djai/prepared_set/__init__.py'
    spec=importlib.util.spec_from_file_location('_prepared_public_composition',HERE/'controlled_sources.py')
    fixture=importlib.util.module_from_spec(spec);sys.modules[spec.name]=fixture;spec.loader.exec_module(fixture)
    try:yield job,prepared,fixture
    finally:sys.modules.pop(spec.name,None)

