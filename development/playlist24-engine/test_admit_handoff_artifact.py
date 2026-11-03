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
    spec=importlib.util.spec_from_file_location('independent_handoff_admission',HERE/'admit_handoff_artifact.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def seam(monkeypatch,A,*,kind,rows=None,changes=None,corrupt=False):
    """Only transport is fake: fixed config and ZIP admission remain real."""
    record={'calls':[],'states':[]}
    artifact,name,size,digest=A.FIXED[kind]
    run={'status':'completed','conclusion':'success','head_sha':A.HEAD,'run_attempt':1}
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


def media_rows():
    return [(f'{order}/{name}',b'fake-'+name.encode(),None) for order in ('15','20')
            for name in ('full.wav','full.mp3','RESULT.json')]


def test_fixed_compact_pins_configure_transport_before_metadata_and_keep_only_reports(tmp_path,monkeypatch):
    A=load()
    assert A.RUN==38802527073 and A.HEAD=='ad489b46e825d0baebffc8a7e26176ffa6761702'
    assert A.FIXED['compact']==(12006135152,'playlist24-ending-pulse-compact-38802527073-1',1600762,
        'd23b0356f7b70241bc53c7a991fe35e5d2fd19b1c518e053f8ba667ea219e34a')
    record=seam(monkeypatch,A,kind='compact',rows=[('nested/RESULT.json',b'{}',None),('tests.xml',b'<x/>',None),('stdout.txt',b'ok',None)])
    root=tmp_path/'compact';result=A.run('compact',root)
    assert record['calls'][:2]==[('api','actions/runs/38802527073'),('api','actions/artifacts/12006135152')]
    assert result['all_members_CRC_verified'] is True and result['extracted_members']==3
    assert (root/'extracted/nested/RESULT.json').read_bytes()==b'{}' and json.loads((root/'ADMISSION.json').read_bytes())==result
    assert record['states'][0].stop.is_set() and not record['archive'].exists()


def test_media_extracts_exact_six_case15_20_members_after_whole_archive_crc(tmp_path,monkeypatch):
    A=load();record=seam(monkeypatch,A,kind='media',rows=media_rows()+[('06/full.wav',b'not-selected',None),('20/preview.wav',b'not-selected',None)])
    root=tmp_path/'media';result=A.run('media',root)
    observed={p.relative_to(root/'extracted').as_posix() for p in (root/'extracted').rglob('*') if p.is_file()}
    assert observed=={f'{order}/{name}' for order in ('15','20') for name in ('full.wav','full.mp3','RESULT.json')}
    assert result['members']==8 and result['extracted_members']==6 and record['states'][0].stop.is_set()
    assert not record['archive'].exists()


def test_paths_symlinks_missing_roles_and_crc_refuse_before_any_member_extraction(tmp_path,monkeypatch):
    scenes=[([('../outside.json',b'{}',None)],False),
            ([('link.json',b'outside',stat.S_IFLNK|0o777)],False),
            ([('raw.npy',b'not-compact-metadata',None)],False),
            ([('same.json',b'{}',None),('same.json',b'{}',None)],False),
            (media_rows()[:-1],False),(media_rows()+[('27/other.wav',b'CRC-control',None)],True)]
    for i,(rows,corrupt) in enumerate(scenes):
        with monkeypatch.context() as scoped:
            A=load();kind='media' if i>=4 else 'compact'
            record=seam(scoped,A,kind=kind,rows=rows,corrupt=corrupt);root=tmp_path/f'case-{i}'
            with pytest.raises(ValueError,match='^handoff_artifact_admission_failed$'):
                A.run(kind,root)
            assert record['states'][0].stop.is_set() and record['archive'].exists()
            assert not (root/'ADMISSION.json').exists()
            assert json.loads((root/'ADMISSION-FAILED.json').read_bytes())['reason_code']=='artifact_admission_refused'
            assert not any(p.is_file() for p in (root/'extracted').rglob('*'))
            assert not (tmp_path/'outside.json').exists()


def test_metadata_mismatches_prevent_transfer_and_unknown_failure_is_sanitized(tmp_path,monkeypatch,capsys):
    for i,change in enumerate((('run','head_sha','b'*40),('run','run_attempt',2),('row','expired',True),
        ('row','digest','sha256:'+'0'*64),('row','size_in_bytes',1),('row','workflow_run',{'id':1,'head_sha':'b'*40}))):
        with monkeypatch.context() as scoped:
            A=load();record=seam(scoped,A,kind='compact',changes=change)
            with pytest.raises(ValueError,match='^handoff_artifact_admission_failed$'):A.run('compact',tmp_path/f'bad-{i}')
            assert not any(c[0]=='transfer' for c in record['calls']) and record['states'][0].stop.is_set()
    A=load();root=tmp_path/'failure';record=seam(monkeypatch,A,kind='media')
    token='PRIVATE_DO_NOT_PERSIST';url='https://productionresultsx.blob.core.windows.net/x?sig='+token
    def fail(*args,**kwargs):raise ValueError(url)
    record['module'].api=fail
    monkeypatch.setattr(sys,'argv',['admit_handoff_artifact.py','--kind','media','--work-root',str(root)])
    assert A.main()==2
    captured=capsys.readouterr();text=captured.out+captured.err
    assert token not in text and url not in text
    assert json.loads(captured.out.strip().splitlines()[-1])['status']=='handoff_artifact_admission_failed'
    raw=(root/'ADMISSION-FAILED.json').read_text(encoding='utf8');assert token not in raw and url not in raw
    assert record['states'][0].stop.is_set()
    assert not (root/'ADMISSION.json').exists()
