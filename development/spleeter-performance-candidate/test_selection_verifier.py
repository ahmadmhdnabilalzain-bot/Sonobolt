"""Causal RED using genuine original schema/tree/hash verification on tiny files.

Only file reads and the genuine-verifier callback are observed or deliberately
mutated. No numerical import, model, media, package install or cloud dependency.
"""
from collections import Counter
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
ORIGINAL = HERE.parent/'spleeter-runtime-candidate'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixtures = load('_audit_original_external_fixtures',ORIGINAL/'test_external_assets.py')


@pytest.fixture
def case(tmp_path):
    model,runtime,_,assets = fixtures.installed(tmp_path)
    code = tmp_path/'private-code'
    code.mkdir()
    for name in ('runtime_candidate.py','external_contract.py'):
        shutil.copyfile(ORIGINAL/name,code/name)
    shutil.copyfile(HERE/'selection_verifier_candidate.py',code/'selection_verifier_candidate.py')
    contract = load('_audit_private_original_contract',code/'runtime_candidate.py')
    candidate = load('_audit_private_verifier',code/'selection_verifier_candidate.py')
    selected = contract.installed_selection(model,runtime)
    return SimpleNamespace(model=model,runtime=runtime,assets=assets,code=code,
        contract=contract,candidate=candidate,selected=selected,hook_fired=False)


def baseline(case):
    return case.candidate.FrozenSelectionVerifier(case.selected,contract=case.contract)


def same_length_change(path):
    before=path.stat();raw=path.read_bytes()
    assert raw
    path.write_bytes(bytes([raw[0]^1])+raw[1:])
    os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))


def target(case,role):
    return {'weights':case.model/'model.data-00000-of-00001',
        'model-index':case.model/'model.index','notice':case.model/'provenance/NOTICE.md',
        'runtime-code':case.runtime/'package-code.py','native':case.runtime/'tensorflow-native.bin',
        'external':Path(case.assets[1]['path']),
        'model-receipt':case.model/'install-manifest.json',
        'runtime-receipt':case.runtime/'runtime-manifest.json'}[role]


def rebound_selection(case,role):
    path=target(case,role);same_length_change(path)
    receipt_path=case.model/'install-manifest.json' if role in {'weights','notice'} else case.runtime/'runtime-manifest.json'
    receipt=json.loads(receipt_path.read_bytes())
    row={'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    if role=='weights':receipt['files'][path.name]=row
    elif role=='notice':receipt['provenance'][path.name]=row
    elif role=='runtime-code':receipt['files'][path.name]=row
    else:
        next(item for item in receipt['external_assets'] if item['path']==str(path)).update(row)
    fixtures.fixture.write(receipt_path,receipt)
    selected=case.contract.installed_selection(case.model,case.runtime)
    assert selected is not None  # Genuine current schema accepts the new install.
    return selected


def test_valid_baseline_and_equal_independent_selection_remain_accepted(case):
    before={p:p.read_bytes()for root in (case.model,case.runtime)for p in root.rglob('*')if p.is_file()}
    verifier=baseline(case)
    assert verifier.assert_frozen(deepcopy(case.selected)) is None
    assert before=={p:p.read_bytes()for root in (case.model,case.runtime)for p in root.rglob('*')if p.is_file()}


def test_baseline_really_runs_original_full_schema_verifier(case,monkeypatch):
    original=case.contract.installed_selection;calls=[]
    def observed(*args,**kwargs):calls.append(args);return original(*args,**kwargs)
    monkeypatch.setattr(case.contract,'installed_selection',observed)
    baseline(case)
    assert len(calls)==1


def test_repeated_checks_do_not_reconstruct_the_full_schema(case,monkeypatch):
    original=case.contract.installed_selection;calls=[]
    def observed(*args,**kwargs):calls.append(args);return original(*args,**kwargs)
    monkeypatch.setattr(case.contract,'installed_selection',observed)
    verifier=baseline(case)
    for _ in range(3):verifier.assert_frozen(deepcopy(case.selected))
    assert len(calls)==1


@pytest.mark.parametrize('repetitions',[1,3])
def test_each_repeat_hashes_every_original_asset_once_without_cached_bytes(case,monkeypatch,repetitions):
    verifier=baseline(case)
    original=case.contract._file;seen=Counter()
    def observed(path,expected=None):
        seen[str(Path(path))]+=1
        return original(path,expected)
    monkeypatch.setattr(case.contract,'_file',observed)
    for _ in range(repetitions):verifier.assert_frozen(deepcopy(case.selected))
    wanted={row['path'] for row in case.selected['local_assets']}
    assert {path:seen[path]for path in wanted}=={path:repetitions for path in wanted}


@pytest.mark.parametrize('role',['weights','model-index','notice','runtime-code','native','external','model-receipt','runtime-receipt'])
def test_repeat_rejects_changed_bytes_even_at_original_size_and_mtime(case,role):
    verifier=baseline(case);verifier.assert_frozen(case.selected)
    same_length_change(target(case,role))
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


@pytest.mark.parametrize('role',['weights','notice','runtime-code','external'])
def test_consistently_rewritten_receipt_and_selection_cannot_rebase_original_baseline(case,role):
    verifier=baseline(case)
    replacement=rebound_selection(case,role)
    case.selected.clear();case.selected.update(replacement)
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


@pytest.mark.parametrize('damage',['unknown-field','missing-asset','forged-hash','model-claim'])
def test_forged_initial_selection_must_not_earn_a_baseline(case,damage):
    selected=deepcopy(case.selected)
    if damage=='unknown-field':selected['trusted']=True
    elif damage=='missing-asset':selected['local_assets'].pop()
    elif damage=='forged-hash':selected['local_assets'][0]['sha256']='0'*64
    else:selected['model']['outside_model_band']='verified full band'
    with pytest.raises((ValueError,OSError)):
        case.candidate.FrozenSelectionVerifier(selected,contract=case.contract)


@pytest.mark.parametrize('root',['model','runtime'])
def test_repeat_rejects_extra_members_not_present_in_the_original_tree(case,root):
    verifier=baseline(case)
    (getattr(case,root)/'unexpected.py').write_bytes(b'new executable member')
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


@pytest.mark.parametrize('role',['model-index','runtime-code','external'])
def test_equal_bytes_cannot_hide_replaced_original_physical_asset(case,role):
    verifier=baseline(case);path=target(case,role)
    replacement=path.with_name(path.name+'.replacement');replacement.write_bytes(path.read_bytes())
    old=path.stat();os.replace(replacement,path)
    assert (path.stat().st_dev,path.stat().st_ino)!=(old.st_dev,old.st_ino)
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


@pytest.mark.parametrize('root',['model','runtime'])
def test_aliasing_an_original_root_is_not_an_equal_selection(case,root):
    verifier=baseline(case);path=getattr(case,root);moved=path.with_name(path.name+'-moved')
    path.rename(moved);path.symlink_to(moved,target_is_directory=True)
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


def test_a_valid_different_selection_requires_its_own_genuine_baseline(case,tmp_path):
    verifier=baseline(case)
    other=tmp_path/'different';other.mkdir()
    model,runtime,_,_=fixtures.installed(other)
    selected=case.contract.installed_selection(model,runtime)
    assert selected is not None
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(selected)
    independent=case.candidate.FrozenSelectionVerifier(selected,contract=case.contract)
    assert independent.assert_frozen(deepcopy(selected)) is None


@pytest.mark.parametrize('name',['selection_verifier_candidate.py','runtime_candidate.py','external_contract.py'])
def test_repeat_retains_original_verifier_and_helper_source_bytes(case,name):
    verifier=baseline(case);same_length_change(case.code/name)
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)


def test_baseline_callback_cannot_change_helper_source_after_full_verification(case,monkeypatch):
    original=case.contract.assert_frozen
    def changed(value):
        original(value);same_length_change(case.code/'external_contract.py');case.hook_fired=True
    monkeypatch.setattr(case.contract,'assert_frozen',changed)
    with pytest.raises((ValueError,OSError)):baseline(case)
    assert case.hook_fired


def test_baseline_callback_cannot_rebase_the_caller_expectations(case,monkeypatch):
    original=case.contract.assert_frozen
    def changed(value):
        original(value)
        replacement=rebound_selection(case,'runtime-code')
        value.clear();value.update(replacement);case.hook_fired=True
    monkeypatch.setattr(case.contract,'assert_frozen',changed)
    with pytest.raises((ValueError,OSError)):baseline(case)
    assert case.hook_fired


@pytest.mark.parametrize('damage',['earlier-bytes','earlier-aba','new-model-member','helper-code','caller-expectations'])
def test_read_callback_cannot_mutate_prior_authorities_or_expectations(case,monkeypatch,damage):
    verifier=baseline(case);original=case.contract._file
    last=case.selected['local_assets'][-1]['path']
    def changed(path,expected=None):
        answer=original(path,expected)
        if str(Path(path))==last and not case.hook_fired:
            case.hook_fired=True
            if damage in {'earlier-bytes','earlier-aba'}:
                first=case.model/'model.index';raw=first.read_bytes();details=first.stat()
                same_length_change(first)
                if damage=='earlier-aba':
                    first.write_bytes(raw);os.utime(first,ns=(details.st_atime_ns,details.st_mtime_ns))
            elif damage=='new-model-member':(case.model/'late-extra.py').write_bytes(b'unrecorded')
            elif damage=='helper-code':same_length_change(case.code/'selection_verifier_candidate.py')
            else:case.selected['runtime']['device']='cuda'
        return answer
    monkeypatch.setattr(case.contract,'_file',changed)
    with pytest.raises((ValueError,OSError)):verifier.assert_frozen(case.selected)
    assert case.hook_fired


def test_original_read_failure_is_preserved_without_another_baseline(case,monkeypatch):
    verifier=baseline(case);failure=RuntimeError('specific original read failure')
    def broken(*args,**kwargs):raise failure
    monkeypatch.setattr(case.contract,'_file',broken)
    with pytest.raises(RuntimeError)as captured:verifier.assert_frozen(case.selected)
    assert captured.value is failure


def test_candidate_never_imports_numerical_runtime(case,monkeypatch):
    import builtins
    original=builtins.__import__
    def guarded(name,*args,**kwargs):
        assert name.split('.')[0] not in {'numpy','scipy','tensorflow','spleeter','torch','jax'}
        return original(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',guarded)
    verifier=baseline(case)
    assert verifier.assert_frozen(case.selected) is None
