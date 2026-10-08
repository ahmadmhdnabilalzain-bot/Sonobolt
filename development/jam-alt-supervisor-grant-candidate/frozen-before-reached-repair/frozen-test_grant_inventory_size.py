"""Authentic primary code files as data, real grant/native child route.

No code from the copied inventory is executed. Numeric launcher operation and
actual child process remain the original fourteen-case explicit boundaries.
"""
import importlib.util
from pathlib import Path
import shutil
import sys
import uuid

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def test_original_native_launch_budget_admits_actual_primary_inventory(tmp_path,monkeypatch):
    spec=importlib.util.spec_from_file_location('_real_inventory_grant_'+uuid.uuid4().hex,HERE/'test_supervisor_child_grant.py')
    fixture=importlib.util.module_from_spec(spec);sys.modules[spec.name]=fixture;spec.loader.exec_module(fixture)
    case=fixture.Fixture(tmp_path,monkeypatch)
    originals=sorted((ROOT/'src/djai').glob('*.py'))
    assert len(originals)>100, 'The genuine current inventory must expose the real metadata scale.'
    for source in originals:
        destination=case.root/'src/djai'/source.name
        shutil.copyfile(source,destination)
        assert destination.read_bytes()==source.read_bytes()
    assert case.run()==0,case.output
    assert len(case.calls)==len(case.grants)==len(case.delegated)==1 and not case.errors
    path,sha,launch=case.grants[0]
    assert 64*1024 < path.stat().st_size <= 2*1024**2
    assert len(launch['execution']['implementation']['source_inventory'])==len(originals)
    assert sorted(launch['jam_supervisor']['source_hashes'])==sorted(str(case.root/'src/djai'/source.name) for source in originals)
    assert case.output['supervisor_grant']['sha256']==sha and case.output['status']=='complete'
