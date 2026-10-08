"""Connected clone/seal boundaries, actual tiny files and genuine released code.

No runtime/model packages are imported. Only the original prefix/package counts
are replaced by explicit fixture counts; physical/hash/tree/copy/publication
operations and exact helper release pins remain real.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
ORIGINAL_HELPERS = ROOT/'development/spleeter-runtime-candidate'


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def file_row(path):
    raw = path.read_bytes()
    return {'bytes':len(raw),'sha256':digest(raw)}


def saved(path):
    return json.loads(path.read_bytes())


@pytest.fixture
def case(tmp_path, monkeypatch):
    path = Path(__file__).with_name('clone_candidate.py')
    spec = importlib.util.spec_from_file_location('_explicit_v3_clone_fixture',path)
    subject = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(subject)
    root = tmp_path/'project'
    source = root/'.runtime/spleeter-runtime-v2'
    source.mkdir(parents=True)
    for name in ['runtime_candidate.py','external_contract.py','isolated_main.py',
                 'isolated_backend.py','isolated_entry.py','isolated_worker.py']:
        (source/name).write_bytes((ORIGINAL_HELPERS/name).read_bytes())
    (source/'4stems.json').write_bytes((ORIGINAL_HELPERS/'publisher-4stems.json').read_bytes())
    (source/'bin').mkdir()
    (source/'bin/python').write_bytes(b'synthetic executable bytes; never executed\n')
    (source/'bin/python').chmod(0o700)
    (source/'lib').mkdir()
    (source/'lib/LICENSE.package').write_bytes(b'fixture package notice retained exactly\n')
    external = []
    for role in ['base-interpreter','stdlib','native-library']:
        p = root/('external-'+role)
        p.write_bytes(('fixture outside-prefix '+role).encode())
        external.append({'path':str(p),**file_row(p),'role':role})
    files = {p.relative_to(source).as_posix():file_row(p)
             for p in source.rglob('*') if p.is_file()}
    manifest = {'schema_version':'djai.spleeter-runtime.v1','inventory_complete':True,
                'packages':{'fixture-package':'1.0'},'files':files,
                'external_assets':external,
                'external_scope':'explicit-reviewed-files; operating-system-dependencies-not-exhaustive',
                'wheel_provenance':{'schema':'djai.spleeter-wheelhouse.v1',
                    'report_sha256':'a'*64,'packages':{'fixture-package':'1.0'},
                    'wheels':{'fixture.whl':{'name':'fixture-package','version':'1.0',
                         'url':'https://files.pythonhosted.org/fixture.whl','bytes':10,'sha256':'b'*64}}}}
    raw = json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    (source/'runtime-manifest.json').write_bytes(raw)
    monkeypatch.setattr(subject,'ROOT',root)
    monkeypatch.setattr(subject,'SOURCE',source)
    monkeypatch.setattr(subject,'DESTINATION',root/'.runtime/spleeter-runtime-v3')
    monkeypatch.setattr(subject,'OUTPUT',root/'.runtime/spleeter-setup-v3')
    monkeypatch.setattr(subject,'MANIFEST',{'bytes':len(raw),'sha256':digest(raw)})
    monkeypatch.setattr(subject,'SOURCE_FILES_COUNT',len(files))
    monkeypatch.setattr(subject,'PACKAGE_COUNT',1)
    monkeypatch.setattr(subject.sys,'argv',['clone_candidate.py','--run'])
    monkeypatch.setattr(subject.sys,'platform','linux')
    monkeypatch.setattr(subject.platform,'machine',lambda:'x86_64')
    before = {p.relative_to(source).as_posix():file_row(p)
              for p in source.rglob('*') if p.is_file()}
    return subject,manifest,before


def unchanged(subject,before):
    assert {p.relative_to(subject.SOURCE).as_posix():file_row(p)
            for p in subject.SOURCE.rglob('*') if p.is_file()} == before


def assert_unpublished(subject):
    assert not (subject.OUTPUT/'clone-receipt.json').exists()
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()


def expected_members(subject,manifest):
    expected = dict(manifest['files'])
    for name,pin in {**subject.REPLACEMENTS,**subject.ADDITIONS}.items():
        expected[name] = {k:pin[k] for k in ['bytes','sha256']}
    return expected


def test_exact_three_replacements_one_addition_full_tree_and_v2_preserved(case):
    subject,manifest,before = case
    receipt = subject.clone_runtime()
    assert receipt['schema'] == 'djai.spleeter-prefix-clone.v3'
    assert receipt['status'] == 'copied_not_sealed_not_inference_verified'
    assert receipt['original_v2_unchanged'] is True
    assert receipt['files'] == expected_members(subject,manifest)
    actual = {p.relative_to(subject.DESTINATION).as_posix():file_row(p)
              for p in subject.DESTINATION.rglob('*') if p.is_file()}
    assert actual == receipt['files']
    assert set(receipt['helper_replacements']) == set(subject.REPLACEMENTS)
    assert set(receipt['helper_additions']) == {'selection_verifier_candidate.py'}
    assert saved(subject.OUTPUT/'clone-receipt.json') == receipt
    assert (subject.OUTPUT/'original-runtime-v2-manifest.json').read_bytes() == (subject.SOURCE/'runtime-manifest.json').read_bytes()
    assert subject.V3_MANIFEST_PIN is None
    unchanged(subject,before)


def test_seal_preflight_derives_exact_new_map_not_a_v3_manifest_pin(case):
    subject,manifest,before = case
    subject.clone_runtime()
    assert subject.validate_clone_for_seal() == expected_members(subject,manifest)
    assert subject.V3_MANIFEST_PIN is None
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()
    unchanged(subject,before)


@pytest.mark.parametrize('which',['DESTINATION','OUTPUT'])
def test_preexisting_root_is_never_adopted_or_replaced(case,which):
    subject,_,before = case
    location = getattr(subject,which);location.mkdir()
    witness = location/'unrelated.txt';witness.write_bytes(b'keep original')
    with pytest.raises(FileExistsError):subject.clone_runtime()
    assert witness.read_bytes() == b'keep original'
    unchanged(subject,before)


def test_original_manifest_hash_failure_precedes_all_destination_creation(case):
    subject,_,before = case
    subject.MANIFEST['sha256']='0'*64
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists() and not subject.OUTPUT.exists()
    unchanged(subject,before)


def test_unknown_original_prefix_member_is_rejected_before_copy(case):
    subject,_,_ = case
    (subject.SOURCE/'unknown.py').write_bytes(b'foreign prefix member')
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()


def test_damaged_original_native_member_is_rejected_before_copy(case):
    subject,_,_ = case
    (subject.SOURCE/'bin/python').write_bytes(b'changed binary')
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()


@pytest.mark.parametrize('name',['runtime_candidate.py','external_contract.py','isolated_main.py'])
def test_unchanged_helper_cannot_be_substituted_by_another_manifest(case,name):
    subject,manifest,_ = case
    path=subject.SOURCE/name;path.write_bytes(b'foreign helper')
    manifest['files'][name]=file_row(path)
    raw=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    (subject.SOURCE/'runtime-manifest.json').write_bytes(raw)
    subject.MANIFEST={'bytes':len(raw),'sha256':digest(raw)}
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()


def test_changed_released_addition_is_not_blessed_from_current_files(case,tmp_path):
    subject,_,before = case
    copied=tmp_path/'released';copied.mkdir()
    for name in [*subject.REPLACEMENTS,*subject.ADDITIONS]:
        (copied/name).write_bytes((subject.HELPER_SOURCE/name).read_bytes())
    (copied/'selection_verifier_candidate.py').write_bytes(b'foreign verifier')
    subject.HELPER_SOURCE=copied
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()
    unchanged(subject,before)


def test_missing_released_addition_never_leaves_a_destination(case,tmp_path):
    subject,_,before = case
    copied=tmp_path/'released';copied.mkdir()
    for name in subject.REPLACEMENTS:
        (copied/name).write_bytes((subject.HELPER_SOURCE/name).read_bytes())
    subject.HELPER_SOURCE=copied
    with pytest.raises((OSError,ValueError)):subject.clone_runtime()
    assert not subject.DESTINATION.exists()
    unchanged(subject,before)


def test_changed_external_original_authority_is_rejected_before_copy(case):
    subject,manifest,before = case
    Path(manifest['external_assets'][0]['path']).write_bytes(b'changed base binary')
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()
    unchanged(subject,before)


def test_copy_callback_source_mutation_prevents_complete_receipt(case,monkeypatch):
    subject,_,_ = case
    original=subject.copy_file;fired=[]
    def copy(source,target,expected):
        owner=original(source,target,expected)
        if not fired:
            fired.append(True);(subject.SOURCE/'lib/LICENSE.package').write_bytes(b'late original damage')
        return owner
    monkeypatch.setattr(subject,'copy_file',copy)
    with pytest.raises(ValueError):subject.clone_runtime()
    assert fired
    assert_unpublished(subject)


def test_copy_callback_external_mutation_prevents_complete_receipt(case,monkeypatch):
    subject,manifest,before = case
    original=subject.copy_file;fired=[]
    def copy(source,target,expected):
        owner=original(source,target,expected)
        if not fired:
            fired.append(True);Path(manifest['external_assets'][1]['path']).write_bytes(b'late external damage')
        return owner
    monkeypatch.setattr(subject,'copy_file',copy)
    with pytest.raises(ValueError):subject.clone_runtime()
    assert fired
    assert_unpublished(subject)
    unchanged(subject,before)


def test_receipt_writer_extra_member_retracts_only_complete_owned_receipt(case,monkeypatch):
    subject,_,before = case
    original=subject.save_new;foreign=[]
    def publish(path,value):
        result=original(path,value)
        if path.name=='clone-receipt.json':
            p=subject.DESTINATION/'foreign.py';p.write_bytes(b'callback addition');foreign.append(p)
        return result
    monkeypatch.setattr(subject,'save_new',publish)
    with pytest.raises(ValueError):subject.clone_runtime()
    assert foreign and foreign[0].read_bytes()==b'callback addition'
    assert_unpublished(subject)
    unchanged(subject,before)


@pytest.mark.parametrize('change',['add-member','change-helper','change-notice','change-receipt','change-retained-manifest','change-external'])
def test_seal_preflight_rejects_late_clone_or_authority_corruption(case,change):
    subject,manifest,before = case
    subject.clone_runtime()
    if change=='add-member':(subject.DESTINATION/'extra.py').write_bytes(b'unknown')
    elif change=='change-helper':(subject.DESTINATION/'isolated_backend.py').write_bytes(b'foreign backend')
    elif change=='change-notice':(subject.DESTINATION/'lib/LICENSE.package').write_bytes(b'changed license')
    elif change=='change-receipt':
        path=subject.OUTPUT/'clone-receipt.json';r=saved(path);r['files']['selection_verifier_candidate.py']['sha256']='0'*64;path.write_text(json.dumps(r))
    elif change=='change-retained-manifest':(subject.OUTPUT/'original-runtime-v2-manifest.json').write_bytes(b'{}')
    else:Path(manifest['external_assets'][2]['path']).write_bytes(b'changed external native')
    with pytest.raises(ValueError):subject.validate_clone_for_seal()
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()
    unchanged(subject,before)


def test_seal_preflight_rejects_sealed_output_instead_of_reusing_old_manifest(case):
    subject,_,before = case
    subject.clone_runtime()
    path=subject.DESTINATION/'runtime-manifest.json';path.write_bytes(b'preexisting seal must not be adopted')
    with pytest.raises((ValueError,FileExistsError)):subject.validate_clone_for_seal()
    assert path.read_bytes()==b'preexisting seal must not be adopted'
    unchanged(subject,before)
