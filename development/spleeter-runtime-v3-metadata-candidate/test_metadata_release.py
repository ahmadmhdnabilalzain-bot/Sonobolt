"""Actual tiny clone/seal route for an explicit prospective helper release.

The parent's connected GREEN must precede this packet's execution. The initial
coordinator still has its old release/path; no pin is derived from its constants.
All copy/hash/tree/publication operations are genuine stdlib coordinator code.
"""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
HELPERS = ROOT/'development/spleeter-optimized-connected-candidate/runtime'
BACKEND = {'bytes':17246,'sha256':'754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d'}
VERIFIER = {'bytes':15507,'sha256':'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3'}
ENTRY = {'bytes':5950,'sha256':'aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90'}
WORKER = {'bytes':29434,'sha256':'8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4'}

_PATH = HERE/'test_clone_candidate.py'
assert hashlib.sha256(_PATH.read_bytes()).hexdigest() == '9468bdf8b0eafa680422dc0510296ac3acb1f6e1cb32f6d4635497bc3d803ebe'
_SPEC = importlib.util.spec_from_file_location('_explicit_metadata_clone_fixture',_PATH)
_FIXTURE = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_FIXTURE)
case = _FIXTURE.case


def backend_verifier_pin(path):
    module = ast.parse(path.read_bytes())
    declarations = [node for node in module.body if isinstance(node,ast.Assign)
        and any(isinstance(target,ast.Name) and target.id == '_VERIFIER_PIN'
                for target in node.targets)]
    assert len(declarations) == 1
    return ast.literal_eval(declarations[0].value)


def check_prospective_sources():
    # Explicit independent authority checks; this does not declare cloud GREEN.
    for name,pin in [('isolated_backend.py',BACKEND),
                     ('selection_verifier_candidate.py',VERIFIER),
                     ('isolated_entry.py',ENTRY),('isolated_worker.py',WORKER)]:
        assert _FIXTURE.file_row(HELPERS/name) == pin
    assert backend_verifier_pin(HELPERS/'isolated_backend.py') == VERIFIER


def test_clone_copies_exact_metadata_verifier_with_its_matching_backend(case):
    subject,_,before = case
    check_prospective_sources()
    receipt = subject.clone_runtime()
    assert receipt['files']['isolated_backend.py'] == BACKEND
    assert receipt['files']['selection_verifier_candidate.py'] == VERIFIER
    assert _FIXTURE.file_row(subject.DESTINATION/'isolated_backend.py') == BACKEND
    assert _FIXTURE.file_row(subject.DESTINATION/'selection_verifier_candidate.py') == VERIFIER
    assert receipt['helper_replacements']['isolated_backend.py']['replacement']['path'] == str(HELPERS/'isolated_backend.py')
    assert receipt['helper_additions']['selection_verifier_candidate.py']['path'] == str(HELPERS/'selection_verifier_candidate.py')
    assert receipt['files']['isolated_entry.py'] == ENTRY
    assert receipt['files']['isolated_worker.py'] == WORKER
    assert subject.V3_MANIFEST_PIN is None
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()
    _FIXTURE.unchanged(subject,before)


def test_seal_preflight_derives_the_actual_new_pair_without_blessing_a_manifest(case):
    subject,_,before = case
    check_prospective_sources()
    subject.clone_runtime()
    files = subject.validate_clone_for_seal()
    assert files['isolated_backend.py'] == BACKEND
    assert files['selection_verifier_candidate.py'] == VERIFIER
    assert _FIXTURE.saved(subject.OUTPUT/'clone-receipt.json')['files'] == files
    assert subject.V3_MANIFEST_PIN is None
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()
    _FIXTURE.unchanged(subject,before)


def test_backend_pin_in_completed_clone_matches_the_complete_copied_verifier(case):
    subject,_,before = case
    check_prospective_sources()
    subject.clone_runtime()
    assert backend_verifier_pin(subject.DESTINATION/'isolated_backend.py') == VERIFIER
    assert backend_verifier_pin(subject.DESTINATION/'isolated_backend.py') == _FIXTURE.file_row(subject.DESTINATION/'selection_verifier_candidate.py')
    _FIXTURE.unchanged(subject,before)


@pytest.mark.parametrize('stale',['isolated_backend.py','selection_verifier_candidate.py'])
def test_old_helper_cannot_be_paired_with_the_new_release(case,tmp_path,stale):
    subject,_,before = case
    check_prospective_sources()
    proposed = tmp_path/'proposed-helpers';proposed.mkdir()
    for name in [*subject.REPLACEMENTS,*subject.ADDITIONS]:
        (proposed/name).write_bytes((HELPERS/name).read_bytes())
    old = ROOT/'development/spleeter-performance-integration-candidate/runtime'/stale
    (proposed/stale).write_bytes(old.read_bytes())
    subject.HELPER_SOURCE = proposed
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()
    assert not subject.OUTPUT.exists()
    _FIXTURE.unchanged(subject,before)


@pytest.mark.parametrize('damaged',['isolated_backend.py','selection_verifier_candidate.py'])
def test_new_release_damage_is_rejected_before_any_prefix_creation(case,tmp_path,damaged):
    subject,_,before = case
    check_prospective_sources()
    proposed = tmp_path/'damaged-helpers';proposed.mkdir()
    for name in [*subject.REPLACEMENTS,*subject.ADDITIONS]:
        (proposed/name).write_bytes((HELPERS/name).read_bytes())
    path = proposed/damaged;raw = path.read_bytes()
    path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    subject.HELPER_SOURCE = proposed
    with pytest.raises(ValueError):subject.clone_runtime()
    assert not subject.DESTINATION.exists()
    assert not subject.OUTPUT.exists()
    _FIXTURE.unchanged(subject,before)


def test_receipt_callback_cannot_corrupt_the_copied_new_verifier(case,monkeypatch):
    subject,_,before = case
    check_prospective_sources()
    original = subject.save_new;observed = []
    def changed(path,value):
        answer = original(path,value)
        if path.name == 'clone-receipt.json':
            actual = subject.DESTINATION/'selection_verifier_candidate.py'
            assert _FIXTURE.file_row(actual) == VERIFIER
            observed.append(str(actual))
            raw = actual.read_bytes();actual.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
        return answer
    monkeypatch.setattr(subject,'save_new',changed)
    with pytest.raises(ValueError):subject.clone_runtime()
    assert observed
    _FIXTURE.assert_unpublished(subject)
    _FIXTURE.unchanged(subject,before)


def test_receipt_callback_cannot_rebase_the_declared_new_backend_release(case,monkeypatch):
    subject,_,before = case
    check_prospective_sources()
    original = subject.save_new;observed = []
    def changed(path,value):
        answer = original(path,value)
        if path.name == 'clone-receipt.json':
            assert value['files']['isolated_backend.py'] == BACKEND
            observed.append(path)
            subject.REPLACEMENTS['isolated_backend.py']['sha256'] = '0'*64
        return answer
    monkeypatch.setattr(subject,'save_new',changed)
    with pytest.raises(ValueError):subject.clone_runtime()
    assert observed
    _FIXTURE.assert_unpublished(subject)
    _FIXTURE.unchanged(subject,before)
