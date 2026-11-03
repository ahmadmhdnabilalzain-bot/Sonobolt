"""Independent fixed-artifact admission controls; cloud execution only.

The reused transport is an injected nonnetwork seam here. Its original range,
deadline and authentication controls remain separate unchanged tests.
"""
import copy
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile
import pytest


def load():
    p=Path(__file__).with_name('admit_demixed_render_artifact.py')
    s=importlib.util.spec_from_file_location('independent_fixed_demixed_transport',p)
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m


C=load()


def setup_transport(tmp_path,monkeypatch,*,fault=None,entries=None):
    tmp_path.mkdir(parents=True,exist_ok=True)
    script=tmp_path/'admit_demixed_render_artifact.py';script.write_bytes(b'# fixed transport fixture\n')
    monkeypatch.setattr(C,'__file__',str(script))
    authority=script.with_name(C.AUTHORITY)
    actual={'run_id':C.RUN,'head_sha':C.HEAD,'run_attempt':1,'run_status':'completed','run_conclusion':'success','artifact_id':501,'artifact_name':f'playlist24-demixed-metadata-{C.RUN}-1','artifact_bytes':10,'artifact_sha256':'a'*64}
    authority.write_text(json.dumps({'schema':'playlist24-retained-demixed-render-evidence-v1','status':'independently_reviewed_actual_diagnostic','musical_acceptance':False,'professional_audio_review_passed':False,'actual':actual}),encoding='utf8')
    archive=io.BytesIO()
    with zipfile.ZipFile(archive,'w') as z:
        for name,body in (entries or [('case12/INPUTS.json',b'{"synthetic":true}'),('case12/RAW-LOGITS.npy',b'inert array bytes')]):
            z.writestr(name,body)
    payload=archive.getvalue()
    if fault=='CRC':
        changed=bytearray(payload)
        offset=30+int.from_bytes(changed[26:28],'little')+int.from_bytes(changed[28:30],'little')
        changed[offset]^=1;payload=bytes(changed)
    state={'calls':[],'transfers':0,'stop':0}
    class TransferState:
        def __init__(self):self.stop=SimpleNamespace(set=lambda:state.__setitem__('stop',state['stop']+1))
        def snapshot(self,status):return {'status':status,'bytes_received':len(payload),'elapsed_seconds':1.}
    def api(path,s):
        state['calls'].append(path)
        if fault=='HTTP_private':raise ValueError('https://private.invalid/token=SECRET')
        if path==f'actions/runs/{C.RUN}':
            return {'id':C.RUN,'head_sha':C.HEAD,'run_attempt':1,'status':'completed','conclusion':'failure' if fault=='run' else 'success'}
        assert path=='actions/artifacts/501'
        return {'id':501,'name':actual['artifact_name'],'expired':fault=='expired','size_in_bytes':11 if fault=='size' else 10,'digest':'sha256:'+('b'*64 if fault=='digest' else 'a'*64),'workflow_run':{'id':C.RUN,'head_sha':'0'*40 if fault=='head' else C.HEAD}}
    def transfer(root,url,s):
        state['transfers']+=1;assert url=='opaque storage capability never logged'
        p=root/'fixed.zip';p.write_bytes(payload)
        if fault=='authority_changed':authority.write_bytes(b'changed after pinned first read')
        return p
    transport=SimpleNamespace(TransferState=TransferState,bounded_call=lambda fn,s:fn(),api=api,resolve_storage=lambda s:'opaque storage capability never logged',transfer_archive=transfer)
    util=SimpleNamespace(spec_from_file_location=lambda *a:SimpleNamespace(loader=SimpleNamespace(exec_module=lambda m:None)),module_from_spec=lambda s:transport)
    monkeypatch.setattr(C,'importlib',SimpleNamespace(util=util))
    return SimpleNamespace(state=state,authority=authority,actual=actual,transport=transport,run=lambda:C.admit(tmp_path/'work'),work=tmp_path/'work')


def test_fixed_actual_metadata_and_evidence_only_archive_admit(tmp_path,monkeypatch,capsys):
    x=setup_transport(tmp_path,monkeypatch);before=x.authority.read_bytes();answer=x.run()
    assert answer['schema']=='playlist24-fixed-demixed-artifact-v1' and answer['all_members_CRC_verified'] is True
    assert answer['all_paths_verified'] is answer['extracted_evidence_only_no_audio_or_model'] is True
    assert answer['authority_identity']==C.identity(x.authority) and x.authority.read_bytes()==before
    assert x.state['calls']==[f'actions/runs/{C.RUN}','actions/artifacts/501'] and x.state['transfers']==1 and x.state['stop']==1
    assert (x.transport.RUN,x.transport.HEAD,x.transport.ARTIFACT,x.transport.SIZE,x.transport.DIGEST)==(C.RUN,C.HEAD,501,10,'a'*64)
    assert (x.work/'ADMISSION.json').is_file() and not (x.work/'ADMISSION-FAILED.json').exists() and not (x.work/'fixed.zip').exists()
    assert 'opaque storage' not in capsys.readouterr().out


def test_wrong_run_artifact_head_size_digest_or_expiry_refuses_before_transfer(tmp_path,monkeypatch,capsys):
    for fault in ('run','head','size','digest','expired','HTTP_private'):
        with monkeypatch.context() as patch:
            x=setup_transport(tmp_path/fault,patch,fault=fault)
            with pytest.raises(ValueError,match='fixed_demixed_evidence_admission_refused'):x.run()
            assert x.state['transfers']==0 and x.state['stop']==1 and not (x.work/'ADMISSION.json').exists()
            failure=json.loads((x.work/'ADMISSION-FAILED.json').read_bytes())
            assert failure['reason_code']=='fixed_demixed_evidence_admission_refused'
            assert 'private.invalid' not in json.dumps(failure) and 'SECRET' not in capsys.readouterr().out


def test_archive_alias_traversal_media_duplicate_symlink_and_late_authority_change_refuse(tmp_path,monkeypatch):
    link=zipfile.ZipInfo('case12/link.json');link.create_system=3;link.external_attr=(0o120777<<16)
    samples=[('../outside.json',b'{}'),('case12/./alias.json',b'{}'),('case12/song.mp3',b'private audio'),(link,b'target')]
    for n,entry in enumerate(samples):
        with monkeypatch.context() as patch:
            x=setup_transport(tmp_path/str(n),patch,entries=[entry])
            with pytest.raises(ValueError,match='fixed_demixed_evidence_admission_refused'):x.run()
            assert not (x.work/'ADMISSION.json').exists() and not (tmp_path/str(n)/'outside.json').exists()
    with monkeypatch.context() as patch:
        x=setup_transport(tmp_path/'duplicate',patch,entries=[('case12/X.json',b'{}'),('case12/X.json',b'{}')])
        with pytest.raises(ValueError,match='fixed_demixed_evidence_admission_refused'):x.run()
        assert not (x.work/'ADMISSION.json').exists()
    with monkeypatch.context() as patch:
        x=setup_transport(tmp_path/'late',patch,fault='authority_changed')
        with pytest.raises(ValueError,match='fixed_demixed_evidence_admission_refused'):x.run()
        assert not (x.work/'ADMISSION.json').exists() and (x.work/'ADMISSION-FAILED.json').is_file()
    with monkeypatch.context() as patch:
        x=setup_transport(tmp_path/'CRC',patch,fault='CRC')
        with pytest.raises(ValueError,match='fixed_demixed_evidence_admission_refused'):x.run()
        assert not (x.work/'ADMISSION.json').exists()
