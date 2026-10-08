"""Real earned clone authority reaches the next inventory's stdlib preflight.

No package inventory, subprocess, numerical or model work is run. The original
clone fixture provides explicitly reduced counts/root and actual released code;
the loaded-clone boundary uses that real, already configured module. Main stops
at its first original wheel-receipt read, after genuine preflight must finish.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil

import pytest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLONE_FOLDER = ROOT/'development/spleeter-runtime-v3-metadata-candidate'
CLONE_SHA = 'd1b8b4973d9200de8bcc0b8b3252318991a388bf0e0d81f3d503a3494a382317'
EXPECTED = {
    'isolated_backend.py':{'bytes':17246,'sha256':'754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d'},
    'selection_verifier_candidate.py':{'bytes':15507,'sha256':'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3'},
}


def load(name,path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


_PATH = CLONE_FOLDER/'test_clone_candidate.py'
assert hashlib.sha256(_PATH.read_bytes()).hexdigest() == '9468bdf8b0eafa680422dc0510296ac3acb1f6e1cb32f6d4635497bc3d803ebe'
_FIXTURE = load('_inventory_earned_clone_physical_fixture',_PATH)


@pytest.fixture
def case(tmp_path,monkeypatch):
    clone,manifest,before = _FIXTURE.case.__wrapped__(tmp_path,monkeypatch)
    assert hashlib.sha256(Path(clone.__file__).read_bytes()).hexdigest() == CLONE_SHA
    # Mutable test inputs are exclusively owned copies, never project helpers.
    helpers = tmp_path/'owned-helper-source';helpers.mkdir()
    for name in [*clone.REPLACEMENTS,*clone.ADDITIONS]:
        shutil.copyfile(clone.HELPER_SOURCE/name,helpers/name)
    clone.HELPER_SOURCE = helpers
    receipt = clone.clone_runtime()
    assert clone.validate_clone_for_seal() == receipt['files']
    for name,pin in EXPECTED.items():assert receipt['files'][name] == pin
    subject = load('_explicit_v3_inventory_fixture',HERE/'prepare_inventory_candidate.py')
    for name,value in {
        'ROOT':clone.ROOT,'PREFIX':clone.DESTINATION,'SOURCE_PREFIX':clone.SOURCE,
        'SETUP':clone.ROOT/'.runtime/spleeter-setup','OUTPUT_SETUP':clone.OUTPUT,
        'CLONE_SOURCE':Path(clone.__file__),'CLONE_SHA':CLONE_SHA,
        'ORIGINAL_MANIFEST_SHA':clone.MANIFEST['sha256'],
        'ORIGINAL_MANIFEST_BYTES':clone.MANIFEST['bytes'],
        'SOURCE':helpers,'ALIAS_PREFIX':clone.ROOT/'.runtime/spleeter-runtime-v1',
        'ENV_SOURCE':ROOT/'development/spleeter-environment-candidate/environment_candidate.py',
    }.items():monkeypatch.setattr(subject,name,value)
    subject.SETUP.mkdir()
    monkeypatch.setattr(subject,'_load_clone',lambda:clone)
    return subject,clone,receipt,before


def assert_unpublished(subject):
    assert not (subject.PREFIX/'runtime-manifest.json').exists()
    assert not (subject.OUTPUT_SETUP/'external-assets.json').exists()
    assert not (subject.OUTPUT_SETUP/'runtime-inventory.json').exists()


def test_genuine_v3_clone_preflight_derives_new_map_and_original_source_identities(case):
    subject,clone,receipt,before = case
    result = subject.validate_v3_clone()
    assert result['expected_files'] == receipt['files']
    for name,pin in EXPECTED.items():assert result['expected_files'][name] == pin
    paths = {row['path'] for row in result['source_identities']}
    assert {str(subject.CLONE_SOURCE),str(clone.SOURCE/'runtime-manifest.json'),
            str(clone.OUTPUT/'original-runtime-v2-manifest.json'),
            str(clone.OUTPUT/'clone-receipt.json')} <= paths
    for name in [*clone.REPLACEMENTS,*clone.ADDITIONS]:assert str(clone.HELPER_SOURCE/name) in paths
    for row in result['source_identities']:assert subject.identity(row['path'],row) == row
    _FIXTURE.unchanged(clone,before)
    assert_unpublished(subject)


@pytest.mark.parametrize('which',['copied-verifier','original-prefix','receipt','source-helper'])
def test_invalid_genuine_clone_or_release_cannot_seed_a_new_inventory(case,which):
    subject,clone,_,_ = case
    path = {'copied-verifier':clone.DESTINATION/'selection_verifier_candidate.py',
            'original-prefix':clone.SOURCE/'bin/python',
            'receipt':clone.OUTPUT/'clone-receipt.json',
            'source-helper':clone.HELPER_SOURCE/'isolated_backend.py'}[which]
    raw = path.read_bytes();assert raw
    path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    with pytest.raises((ValueError,OSError)):subject.validate_v3_clone()
    assert_unpublished(subject)


@pytest.mark.parametrize('which',['source-helper','clone-receipt'])
def test_loaded_clone_callback_cannot_change_an_earlier_authority(case,monkeypatch,which):
    subject,clone,_,_ = case
    original = clone.validate_clone_for_seal;observed = []
    def changed():
        answer = original();observed.append(True)
        path = (clone.HELPER_SOURCE/'isolated_backend.py' if which == 'source-helper'
                else clone.OUTPUT/'clone-receipt.json')
        raw = path.read_bytes();path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        return answer
    monkeypatch.setattr(clone,'validate_clone_for_seal',changed)
    with pytest.raises((ValueError,OSError)):subject.validate_v3_clone()
    assert observed,'The genuine validator must finish before the intended mutation.'
    assert_unpublished(subject)


def test_main_connects_new_preflight_before_any_original_wheel_or_native_work(case,monkeypatch):
    subject,clone,_,before = case
    original = subject.validate_v3_clone;seen = []
    def checked():
        value = original();seen.append(value)
        return value
    monkeypatch.setattr(subject,'validate_v3_clone',checked)
    original_read = subject.read_pinned
    class OriginalReceiptBoundaryReached(RuntimeError):pass
    def stop(path,digest):
        if Path(path) == subject.SETUP/'reviewed.json':
            raise OriginalReceiptBoundaryReached('Actual main reached original wheel receipt boundary.')
        return original_read(path,digest)
    monkeypatch.setattr(subject,'read_pinned',stop)
    # Heavy/native work must remain unreachable in this connected preflight test.
    def forbidden(*args,**kwargs):raise AssertionError('Subprocess/native work ran before the test boundary.')
    monkeypatch.setattr(subject,'command',forbidden)
    with pytest.raises(OriginalReceiptBoundaryReached):subject.main()
    assert len(seen) == 1 and seen[0]['expected_files'] == clone.validate_clone_for_seal()
    _FIXTURE.unchanged(clone,before)
    assert_unpublished(subject)


def test_seal_preflight_does_not_adopt_an_existing_manifest(case):
    subject,_,_,_ = case
    witness = subject.PREFIX/'runtime-manifest.json';witness.write_bytes(b'foreign manifest')
    with pytest.raises((ValueError,FileExistsError)):subject.validate_v3_clone()
    assert witness.read_bytes() == b'foreign manifest'


def test_genuine_loader_binds_the_fixed_clone_source_before_returning_a_module(case,monkeypatch):
    subject,_,_,_ = case
    # Undo only the fixture loader seam; loading source has no model/package work.
    literal = load('_inventory_loader_contract_fixture',HERE/'prepare_inventory_candidate.py')
    monkeypatch.setattr(literal,'CLONE_SOURCE',subject.CLONE_SOURCE)
    monkeypatch.setattr(literal,'CLONE_SHA',CLONE_SHA)
    result = literal._load_clone()
    assert Path(result.__file__) == subject.CLONE_SOURCE
    assert callable(result.validate_clone_for_seal)
    assert hashlib.sha256(Path(result.__file__).read_bytes()).hexdigest() == CLONE_SHA


def test_genuine_loader_rejects_a_changed_source_pin_before_import(case,monkeypatch):
    subject,_,_,_ = case
    literal = load('_inventory_loader_bad_pin_fixture',HERE/'prepare_inventory_candidate.py')
    monkeypatch.setattr(literal,'CLONE_SOURCE',subject.CLONE_SOURCE)
    monkeypatch.setattr(literal,'CLONE_SHA','0'*64)
    with pytest.raises(ValueError):literal._load_clone()


def alias_fixture(subject):
    return {'prefix':str(subject.ALIAS_PREFIX),
            'base_prefix':'/usr/local',
            'sysconfig':{'stdlib':'/usr/local/lib/python3.11',
                         'platstdlib':str(subject.ALIAS_PREFIX/'lib/python3.11'),
                         'purelib':str(subject.ALIAS_PREFIX/'lib/python3.11/site-packages'),
                         'platlib':str(subject.ALIAS_PREFIX/'lib/python3.11/site-packages'),
                         'include':'/usr/local/include/python3.11',
                         'platinclude':'/usr/local/include/python3.11',
                         'scripts':str(subject.ALIAS_PREFIX/'bin'),
                         'data':str(subject.ALIAS_PREFIX)}}


def test_original_v1_alias_derives_v3_paths_without_using_v2_source_prefix(case):
    subject,_,_,_ = case
    alias = alias_fixture(subject);before = deepcopy(alias)
    derived = subject.derive_v3_sysconfig(alias)
    assert derived['scripts'] == str(subject.PREFIX/'bin')
    assert derived['data'] == str(subject.PREFIX)
    assert derived['purelib'] == str(subject.PREFIX/'lib/python3.11/site-packages')
    assert derived['platlib'] == str(subject.PREFIX/'lib/python3.11/site-packages')
    assert derived['platstdlib'] == str(subject.PREFIX/'lib/python3.11')
    assert derived['stdlib'] == '/usr/local/lib/python3.11'
    assert derived['include'] == '/usr/local/include/python3.11'
    assert derived['platinclude'] == '/usr/local/include/python3.11'
    assert alias == before


@pytest.mark.parametrize('which',['wrong-prefix','non-string','unbound-prefix'])
def test_original_alias_corruption_cannot_create_v3_sysconfig_authority(case,which):
    subject,_,_,_ = case
    alias = alias_fixture(subject)
    if which == 'wrong-prefix':alias['prefix'] = str(subject.SOURCE_PREFIX)
    elif which == 'non-string':alias['sysconfig']['scripts'] = ['not','a','path']
    else:alias['sysconfig']['scripts'] = str(subject.SOURCE_PREFIX/'bin')
    with pytest.raises(ValueError):subject.derive_v3_sysconfig(alias)


def test_original_schema_loader_and_publication_operations_remain_in_candidate():
    # Preservation control: this source packet adds only unimplemented helpers.
    original = (HERE/'frozen-original-prepare_spleeter_runtime_inventory_v2.py').read_bytes()
    import ast
    old = ast.parse(original);new = ast.parse((HERE/'prepare_inventory_candidate.py').read_bytes())
    names = {'identity','read_pinned','pinned_buffer','command','publish'}
    old_funcs = {node.name:ast.dump(node,include_attributes=False)
                 for node in old.body if isinstance(node,ast.FunctionDef) and node.name in names}
    new_funcs = {node.name:ast.dump(node,include_attributes=False)
                 for node in new.body if isinstance(node,ast.FunctionDef) and node.name in names}
    assert old_funcs == new_funcs
