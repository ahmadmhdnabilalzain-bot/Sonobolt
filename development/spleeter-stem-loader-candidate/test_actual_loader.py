"""Execute the actual pinned component loader without models or subprocesses.

The private helper tree is byte-exact released source. No load_components,
module loader, pin verifier, or imported audio/cache implementation is replaced.
The two import observers call the genuine loader before their deliberate damage.
"""
import ast
from copy import deepcopy
import hashlib
import importlib.util
from pathlib import Path
import shutil
import sys

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ORIGINAL=ROOT/'development/spleeter-stem-only-bootstrap-candidate'
RELEASE=ROOT/'development/spleeter-optimized-connected-candidate'
FROZEN='95beaaadd351f8456f1cd2194bfd4cf11b4311ab01b996aea5a69995d2c4764b'


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


@pytest.fixture
def subject(tmp_path,monkeypatch):
    module=load('_actual_stem_loader_subject',HERE/'bootstrap_candidate.py')
    private=tmp_path/'private-helpers';private.mkdir()
    (private/'runtime').mkdir()
    for name in module._PINS:
        relative=Path(name) if name=='jobs.py' else Path('runtime')/name
        shutil.copyfile(RELEASE/relative,private/relative)
    monkeypatch.setattr(module,'_HELPERS',private)
    return module


def test_original_bootstrap_and_runner_remain_frozen_with_only_one_loader_literal_permitted():
    original=(ORIGINAL/'bootstrap_candidate.py').read_bytes()
    assert hashlib.sha256(original).hexdigest()==FROZEN
    assert original==(HERE/'frozen-before-loader-repair.py').read_bytes()
    assert hashlib.sha256((ORIGINAL/'test_bootstrap_candidate.py').read_bytes()).hexdigest()==(
        'f183f322e6448e585ad87e112e931ab7be8785f50e6dc887f21574dbe40685d5')
    before=ast.parse(original);after=ast.parse((HERE/'bootstrap_candidate.py').read_bytes())
    corrected=deepcopy(after)
    function=next(n for n in corrected.body if isinstance(n,ast.FunctionDef) and n.name=='load_components')
    assignment=next(n for n in function.body if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=='jobs' for t in n.targets))
    assert isinstance(assignment.value,ast.Call) and assignment.value.func.id=='load'
    assert assignment.value.args[0].value in {'_stem_only_jobs','djai._stem_only_jobs'}
    assignment.value.args[0].value='_stem_only_jobs'
    assert ast.dump(corrected,include_attributes=False)==ast.dump(before,include_attributes=False)


def test_actual_loader_resolves_existing_package_relatives_and_original_source(subject):
    import djai.audio
    import djai.cache
    components=subject.load_components()
    assert components.jobs.__package__=='djai'
    assert Path(components.jobs.__file__)==subject._HELPERS/'jobs.py'
    assert components.jobs.probe is djai.audio.probe
    assert components.jobs._hidden is djai.audio._hidden
    assert components.jobs.file_hash is djai.cache.file_hash
    assert components.jobs.atomic_json is djai.cache.atomic_json
    assert callable(components.jobs.run_isolated_worker)
    assert components.contract is components.backend._CONTRACT
    assert components.worker.contract.CONFIGURATION==components.contract.CONFIGURATION


def test_actual_private_loader_does_not_replace_default_production_jobs(subject):
    import djai.jobs
    original=djai.jobs
    first=subject.load_components();second=subject.load_components()
    assert sys.modules['djai.jobs'] is original and djai.jobs is original
    assert first.jobs is not original and second.jobs is not original
    assert first.jobs is not second.jobs
    assert first.jobs.run_isolated_worker.__globals__ is first.jobs.__dict__
    assert Path(original.__file__)==ROOT/'src/djai/jobs.py'


def test_actual_loaded_components_keep_the_complete_released_code_pin_inventory(subject):
    components=subject.load_components()
    rows=subject._code(components)
    expected={str(subject._HELPERS/('jobs.py' if name=='jobs.py' else 'runtime/'+name)):
              {'bytes':pin[0],'sha256':pin[1]} for name,pin in subject._PINS.items()}
    assert {row['path']:{k:row[k] for k in ('bytes','sha256')} for row in rows}==expected
    assert len(rows)==len(expected)


@pytest.mark.parametrize('name',['jobs.py','runtime/isolated_backend.py'])
def test_changed_released_source_is_rejected_before_any_component_import(subject,monkeypatch,name):
    path=subject._HELPERS/name;path.write_bytes(path.read_bytes()+b'\n# changed original\n')
    original=subject.importlib.util.spec_from_file_location;seen=[]
    def observer(*args,**kwargs):seen.append(args);return original(*args,**kwargs)
    monkeypatch.setattr(subject.importlib.util,'spec_from_file_location',observer)
    with pytest.raises(ValueError,match='original authority'):subject.load_components()
    assert not seen


@pytest.mark.parametrize('name',['isolated_backend.py','isolated_worker.py'])
def test_final_actual_import_cannot_change_an_earlier_pinned_component(subject,monkeypatch,name):
    original=subject.importlib.util.spec_from_file_location;reached=[]
    def observer(*args,**kwargs):
        spec=original(*args,**kwargs)
        if Path(args[1])==subject._HELPERS/'jobs.py':
            execute=spec.loader.exec_module
            def changed(module):
                execute(module)
                reached.append(module.__package__)
                path=subject._HELPERS/'runtime'/name
                raw=path.read_bytes();path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
            spec.loader.exec_module=changed
        return spec
    monkeypatch.setattr(subject.importlib.util,'spec_from_file_location',observer)
    with pytest.raises(ValueError,match='original authority'):subject.load_components()
    assert reached==['djai'],'The real final module import must finish before rejection.'
