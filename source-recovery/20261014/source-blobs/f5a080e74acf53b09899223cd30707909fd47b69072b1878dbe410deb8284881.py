"""Eight prospective Linux software controls; no audio or detector execution.

Use the genuine original-file reader with tiny local leaves. Constructor/model
admission is outside these controls; the production proof methods are exercised
directly on an explicitly controlled session state.
"""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def proof_session(tmp_path):
    from djai.automatic_analysis import _queue_file_identity
    source=Path(__file__).with_name('residual_voice.py')
    spec=importlib.util.spec_from_file_location('_residual_proof_controls',source)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    assert Path(module.__file__).resolve()==source.resolve()
    folder=tmp_path/'output';folder.mkdir()
    code=tmp_path/'code';code.mkdir();leaf=code/'subject.py';leaf.write_bytes(b'original source\n')
    data=tmp_path/'data';data.mkdir();record=data/'record.json';record.write_bytes(b'{"a":1}\n')
    clock_calls=[]
    def clock():clock_calls.append('clock');return 100.0
    supervisor=lambda:None
    context=SimpleNamespace(started=0.0,deadline=600.0,clock=clock,
        _supervisor_guard=supervisor,memory_mib=3072,available_floor_mib=256,
        _launch=None,_closures=[],guard=lambda:None,verify_dependencies=lambda:None)
    budget=SimpleNamespace(deadline=600.0,clock=clock,supervisor_guard=supervisor,
        reserve_render=90,reserve_baseline=10,memory_mib=3072,guard_analysis=lambda:None)
    session=module.ResidualVoiceSession.__new__(module.ResidualVoiceSession)
    session.context=context;session.budget=budget
    session.identity=(0.0,600.0,clock,supervisor,3072,256,None,600.0,clock,supervisor,90,10,3072)
    session.launch_bytes=None;session.context_closures=module.encoded([])
    session.inputs={'scope':'controlled_file_proof_only'};session.input_copy=dict(session.inputs)
    session.input_bytes=module.encoded(session.inputs)
    session.original_documents=[];session.document_bytes=module.encoded([])
    session.reports=[];session.separations=[];session.original_voice=[];session.original_journals=[]
    session.view_bytes=module.encoded(([],[],[],[]))
    session.prepared={};session.prepared_originals={};session.proofs={}
    session.folder=folder;session.folder_parents=module.parent_identity(folder/'uncreated-leaf')
    session.current_code=(leaf,);session.terminal_attempted=False;session.terminal_epoch=None
    reads=[]
    def reader(path):reads.append(Path(path));return _queue_file_identity(path)
    session.file_identity=reader
    session.retain(leaf);ref=session.retain(record)
    return SimpleNamespace(session=session,module=module,path=record,ref=ref,reads=reads,
                           clock_calls=clock_calls,code=code)


def test_p1_existing_retain_preserves_original_digest_and_one_terminal_full_pass(proof_session):
    h=proof_session;s=h.session;original=dict(s.proofs)
    assert h.reads==[h.code/'subject.py',h.path]
    assert s.retain(h.path,h.ref)==h.ref
    s.pure();s.final()
    assert h.reads==[h.code/'subject.py',h.path] and s.proofs==original
    s.final_full()
    assert h.reads==[h.code/'subject.py',h.path,h.code/'subject.py',h.path]
    calls=list(h.clock_calls);s.terminal_continuity()
    assert h.clock_calls==calls and s.proofs==original
    with pytest.raises(ValueError,match='cannot be retried'):s.final_full()
    with pytest.raises(ValueError,match='No callback'):s.guard()


def test_p2_changed_content_with_restored_mtime_is_refused(proof_session):
    h=proof_session;s=h.session;original=s.proofs[h.path];old=h.path.stat()
    h.path.write_bytes(b'{"b":2}\n')
    os.utime(h.path,ns=(old.st_atime_ns,old.st_mtime_ns))
    now=h.path.stat()
    assert now.st_size==old.st_size and now.st_mtime_ns==old.st_mtime_ns
    assert now.st_ino==old.st_ino and now.st_ctime_ns!=old.st_ctime_ns
    with pytest.raises(ValueError,match='continuity changed'):s.pure()
    assert s.proofs[h.path]==original


def test_p3_same_bytes_foreign_inode_never_becomes_original(proof_session):
    h=proof_session;s=h.session;original=s.proofs[h.path];raw=h.path.read_bytes()
    replacement=h.path.with_name('replacement.json');replacement.write_bytes(raw)
    os.replace(replacement,h.path);foreign=h.path.stat()
    assert foreign.st_ino!=original[0][1] and h.path.read_bytes()==raw
    with pytest.raises(ValueError,match='continuity changed'):s.retain(h.path,h.ref)
    assert s.proofs[h.path]==original and h.path.stat().st_ino==foreign.st_ino


def test_p4_replaced_ancestor_is_refused_without_rebasing(proof_session):
    h=proof_session;s=h.session;original=s.proofs[h.path];parent=h.path.parent
    raw=h.path.read_bytes();parent.rename(parent.with_name('original-data'))
    parent.mkdir();h.path.write_bytes(raw)
    assert h.module.parent_identity(h.path)!=original[1]
    with pytest.raises(ValueError,match='continuity changed'):s.pure()
    assert s.proofs[h.path]==original


def test_p5_semantic_and_source_membership_mutation_are_refused(proof_session):
    h=proof_session;s=h.session;original=dict(s.proofs)
    s.inputs['scope']='changed'
    with pytest.raises(ValueError,match='semantics changed'):s.pure()
    s.inputs['scope']='controlled_file_proof_only'
    (h.code/'new_helper.py').write_bytes(b'# unexpected member\n')
    with pytest.raises(ValueError,match='membership changed'):s.pure()
    assert s.proofs==original


def test_p6_caller_digest_claim_cannot_replace_captured_digest(proof_session):
    h=proof_session;s=h.session;original=s.proofs[h.path]
    false_ref={**h.ref,'sha256':'0'*64}
    with pytest.raises(ValueError,match='Declared original evidence bytes differ'):s.retain(h.path,false_ref)
    assert s.proofs[h.path]==original and h.reads.count(h.path)==1


def test_p7_last_clock_semantic_mutation_is_caught_before_full_proof(proof_session):
    h=proof_session;s=h.session
    def last_clock():s.original_documents.append({'foreign':'semantic mutation'});return 100.0
    s.context.clock=s.budget.clock=last_clock
    identity=list(s.identity);identity[2]=identity[8]=last_clock;s.identity=tuple(identity)
    with pytest.raises(ValueError,match='semantics changed'):s.final_full()
    assert s.terminal_attempted is True and s.terminal_epoch is None


def test_p8_original_analysis_deadline_and_terminal_publication_are_enforced(proof_session):
    h=proof_session;s=h.session
    def expired_clock():return 510.0
    s.context.clock=s.budget.clock=expired_clock
    identity=list(s.identity);identity[2]=identity[8]=expired_clock;s.identity=tuple(identity)
    with pytest.raises(TimeoutError,match='Original analysis allowance expired'):s.final_full()
    assert s.terminal_epoch is None
    with pytest.raises(ValueError,match='has not completed'):s.terminal_continuity()
    assert s.context.deadline==600.0 and s.budget.reserve_render==90
