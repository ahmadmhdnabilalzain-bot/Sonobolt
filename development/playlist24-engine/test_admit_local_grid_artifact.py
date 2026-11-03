"""Metadata/extraction seams only; guarded cloud execution, never local audio."""
import copy
import importlib.util
import json
from pathlib import Path
import stat
import struct
import sys
import threading
from types import SimpleNamespace
import zipfile

import pytest

HERE=Path(__file__).resolve().parent


def load():
    spec=importlib.util.spec_from_file_location('independent_local_grid_admission',HERE/'admit_local_grid_artifact.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def seam(monkeypatch,A,*,kind,rows=None,changes=None,corrupt=False):
    """Only transport is fake: fixed config and ZIP admission remain real."""
    record={'calls':[],'states':[]}
    artifact,name,size,digest=A.FIXED[kind]
    run={'status':'completed','conclusion':'failure','head_sha':A.HEAD,'run_attempt':1}
    row={'id':artifact,'name':name,'expired':False,'size_in_bytes':size,'digest':'sha256:'+digest,
         'workflow_run':{'id':A.RUN,'head_sha':A.HEAD}}
    if changes:
        target,field,value=changes
        (run if target=='run' else row)[field]=value
    class State:
        def __init__(self):self.stop=threading.Event();record['states'].append(self)
        def snapshot(self,status):return {'status':status,'expected_bytes':M.SIZE,'deadline_seconds':900}
    def api(path,state):
        record['calls'].append(('api',path))
        assert (M.RUN,M.HEAD,M.ARTIFACT,M.NAME,M.SIZE,M.DIGEST)==(A.RUN,A.HEAD,artifact,name,size,digest)
        return copy.deepcopy(run if path=='actions/runs/'+str(A.RUN) else row)
    def transfer(root,url,state):
        record['calls'].append(('transfer',url));assert url=='synthetic-storage-capability'
        path=root/'native-acquisition.zip'
        values=rows or [('safe/metadata.json',b'{}',None)]
        with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_STORED) as bundle:
            for name,data,mode in values:
                info=zipfile.ZipInfo(name)
                if mode is not None:info.create_system=3;info.external_attr=mode<<16
                bundle.writestr(info,data)
        if corrupt:
            raw=bytearray(path.read_bytes());name_len,extra_len=struct.unpack('<HH',raw[26:30]);raw[30+name_len+extra_len]^=1;path.write_bytes(raw)
        record['archive']=path;return path
    class TransportError(ValueError):pass
    M=SimpleNamespace(TransferState=State,TransportError=TransportError,SAFE_REASONS=frozenset(),api=api,bounded_call=lambda action,state:action(),
        resolve_storage=lambda state:'synthetic-storage-capability',transfer_archive=transfer)
    record['module']=M
    class Loader:
        def exec_module(self,module):module.__dict__.update(M.__dict__)
    spec=SimpleNamespace(loader=Loader())
    # Root's wrapper dynamically configures a fresh inherited transport module.
    # Patch the returned object directly so its assigned constants stay visible.
    monkeypatch.setattr(A.importlib.util,'spec_from_file_location',lambda *a,**k:spec)
    monkeypatch.setattr(A.importlib.util,'module_from_spec',lambda value:M)
    return record


def test_fixed_failed_compact_pins_and_metadata_only_extraction(tmp_path,monkeypatch):
    A=load()
    assert A.RUN==38808454280 and A.HEAD=='628820b8106033b82f057b243a390f57d4ac76ae'
    assert A.FIXED=={'compact':(12007943237,'playlist24-local-compact-38808454280-1',1518342,
        'f97d86b8fed62081dbd5ed5223f2221101521a373847bc7bcb8386c132fc0646')}
    record=seam(monkeypatch,A,kind='compact',rows=[('nested/RESULT.json',b'{}',None),('tests.xml',b'<x/>',None),('stdout.txt',b'ok',None)])
    root=tmp_path/'compact';result=A.run('compact',root)
    assert record['calls'][:2]==[('api','actions/runs/38808454280'),('api','actions/artifacts/12007943237')]
    assert result['schema']=='playlist24-fixed-local-grid-artifact-v1'
    assert result['prior_run_expected_failure_not_acceptance'] is True
    assert result['all_members_CRC_verified'] is True and result['members']==result['extracted_members']==3
    assert (root/'extracted/nested/RESULT.json').read_bytes()==b'{}'
    assert json.loads((root/'ADMISSION.json').read_bytes())==result
    assert record['states'][0].stop.is_set() and not record['archive'].exists()


def test_wrong_status_head_attempt_and_artifact_identity_refuse_before_transfer(tmp_path,monkeypatch):
    changes=(('run','status','in_progress'),('run','conclusion','success'),('run','conclusion',None),
        ('run','head_sha','b'*40),('run','run_attempt',2),('row','id',1),('row','name','other-compact'),
        ('row','expired',True),('row','size_in_bytes',1518343),('row','digest','sha256:'+'0'*64),
        ('row','workflow_run',{'id':1,'head_sha':'b'*40}))
    for i,change in enumerate(changes):
        with monkeypatch.context() as scoped:
            A=load();record=seam(scoped,A,kind='compact',changes=change);root=tmp_path/f'identity-{i}'
            with pytest.raises(ValueError,match='^local_grid_artifact_admission_failed$'):A.run('compact',root)
            assert not any(c[0]=='transfer' for c in record['calls']) and record['states'][0].stop.is_set()
            assert not (root/'ADMISSION.json').exists()
            assert json.loads((root/'ADMISSION-FAILED.json').read_bytes())['reason_code']=='artifact_admission_refused'


def test_audio_unsafe_paths_symlinks_duplicates_and_crc_refuse_before_extraction(tmp_path,monkeypatch):
    scenes=[([('../outside.json',b'{}',None)],False),([('/absolute.json',b'{}',None)],False),
        ([('folder\\escape.json',b'{}',None)],False),([('C:/drive.json',b'{}',None)],False),
        ([('link.json',b'outside',stat.S_IFLNK|0o777)],False),([('raw.npy',b'not-metadata',None)],False),
        ([('15/full.wav',b'not-audio-admission',None)],False),([('20/full.mp3',b'not-audio-admission',None)],False),
        ([('same.json',b'{}',None),('same.json',b'{}',None)],False),([('safe.json',b'CRC-control',None)],True)]
    for i,(rows,corrupt) in enumerate(scenes):
        with monkeypatch.context() as scoped:
            A=load();record=seam(scoped,A,kind='compact',rows=rows,corrupt=corrupt);root=tmp_path/f'archive-{i}'
            with pytest.raises(ValueError,match='^local_grid_artifact_admission_failed$'):A.run('compact',root)
            assert record['states'][0].stop.is_set() and record['archive'].exists()
            assert not (root/'ADMISSION.json').exists()
            assert json.loads((root/'ADMISSION-FAILED.json').read_bytes())['reason_code']=='artifact_admission_refused'
            assert not any(p.is_file() for p in (root/'extracted').rglob('*'))
            assert not (tmp_path/'outside.json').exists()


def test_unknown_and_owned_transport_failures_have_closed_private_projection(tmp_path,monkeypatch,capsys):
    token='PRIVATE_DO_NOT_PERSIST';url='https://productionresultsx.blob.core.windows.net/x?sig='+token
    for i,known in enumerate((False,True)):
        with monkeypatch.context() as scoped:
            A=load();root=tmp_path/f'failure-{i}';record=seam(scoped,A,kind='compact');M=record['module']
            M.SAFE_REASONS=frozenset({'transport_deadline'})
            def fail(*args,**kwargs):
                if known:raise M.TransportError('transport_deadline')
                raise ValueError(url)
            M.api=fail
            scoped.setattr(sys,'argv',['admit_local_grid_artifact.py','--kind','compact','--work-root',str(root)])
            assert A.main()==2
            captured=capsys.readouterr();text=captured.out+captured.err
            assert token not in text and url not in text and 'Traceback' not in text
            assert json.loads(captured.out.strip().splitlines()[-1])['status']=='local_grid_artifact_admission_failed'
            raw=(root/'ADMISSION-FAILED.json').read_text(encoding='utf8')
            assert token not in raw and url not in raw
            assert json.loads(raw)['reason_code']==('transport_deadline' if known else 'artifact_admission_refused')
            assert record['states'][0].stop.is_set() and not (root/'ADMISSION.json').exists()
