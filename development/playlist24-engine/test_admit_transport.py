"""Three independent tiny-byte transport controls; cloud execution only.

Thread scheduling is an immediate explicit seam, not a concurrency benchmark.
No real credential, URL capability, GitHub request or archive is used.
"""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import urllib.error

import pytest

spec=importlib.util.spec_from_file_location('independent_admit_transport',Path(__file__).with_name('admit_artifact.py'))
A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
SIGNED='https://productionresults001.blob.core.windows.net/test/archive?sig=SYNTHETIC-CAPABILITY'


class ImmediateThread:
    def __init__(self,*,target,args=(),daemon=False):
        assert daemon is True
        self.target,self.args=target,args
    def start(self):self.target(*self.args)


class Clock:
    def __init__(self):self.now=0.
    def __call__(self):return self.now


class Response:
    def __init__(self,data,start,end,*,status=206,headers=None,break_after=None):
        self.status=status;self.position=start;self.end=end;self.data=data
        self.break_after=break_after;self.reads=0
        self.headers={'Content-Range':f'bytes {start}-{end}/{len(data)}',
            'Content-Length':str(end-start+1),'Content-Encoding':'identity'}
        if headers:self.headers.update(headers)
        self.closed=False
    def __enter__(self):return self
    def __exit__(self,*args):self.close()
    def close(self):self.closed=True
    def read(self,count):
        self.reads+=1
        if self.break_after is not None and self.reads>1:raise OSError('synthetic connection break')
        count=min(count,self.end-self.position+1)
        if self.break_after is not None:count=min(count,self.break_after)
        part=self.data[self.position:self.position+count];self.position+=len(part)
        return part


def setup(monkeypatch,data):
    monkeypatch.setattr(A,'SIZE',len(data));monkeypatch.setattr(A,'DIGEST',hashlib.sha256(data).hexdigest())
    monkeypatch.setattr(A,'CHUNK',3)
    monkeypatch.setattr(A.threading,'Thread',ImmediateThread)
    time=Clock();events=[];state=A.TransferState(clock=time,emit=events.append)
    return time,events,state


def test_four_disjoint_ranges_resume_only_from_written_offset_and_admit_exact_whole_identity(tmp_path,monkeypatch):
    data=bytes(range(64));clock,events,state=setup(monkeypatch,data)
    calls=[];reads=[];timeouts=[]
    def open_range(url,start,end,timeout):
        assert url==SIGNED and 0<timeout<=15
        calls.append((start,end));return Response(data,start,end,break_after=3 if start==0 else None)
    def read(response,count,timeout):
        assert 0<timeout<=15;timeouts.append(timeout)
        start=response.position;part=response.read(count)
        if part:reads.append((start,start+len(part)))
        return part
    monkeypatch.setattr(A,'read_chunk',read)
    archive=A.transfer_archive(tmp_path,SIGNED,state,open_range=open_range)
    assert archive.read_bytes()==data
    assert archive.name=='native-acquisition.zip' and not (tmp_path/'native-acquisition.zip.part').exists()
    assert calls==[(0,15),(3,15),(16,31),(32,47),(48,63)]
    assert state.counts==[16]*4 and state.requests==[2,1,1,1]
    assert sorted(position for start,end in reads for position in range(start,end))==list(range(64))
    assert events and events[-1]['status']=='transfer_progress'
    assert events[-1]['downloaded_bytes']==64 and events[-1]['range_requests']==[2,1,1,1]
    assert len(timeouts)>4
    for row in events:
        text=json.dumps(row)
        assert SIGNED not in text and 'SYNTHETIC-CAPABILITY' not in text


def test_range_identity_and_whole_digest_refuse_and_shared900_deadline_prevents_further_reads(tmp_path,monkeypatch):
    data=bytes(range(64))
    for index,change in enumerate(({'status':200},
            {'headers':{'Content-Range':'bytes 1-15/64'}},
            {'headers':{'Content-Length':'999'}},{'headers':{'Content-Encoding':'gzip'}})):
        with monkeypatch.context() as patch:
            clock,events,state=setup(patch,data);reads=[];opened=[]
            def open_range(url,start,end,timeout):
                opened.append((start,end));return Response(data,start,end,**change)
            patch.setattr(A,'read_chunk',lambda *args:reads.append(True) or b'')
            root=tmp_path/f'bad-header-{index}';root.mkdir()
            with pytest.raises(A.TransportError,match='storage_range_response_invalid'):
                A.transfer_archive(root,SIGNED,state,open_range=open_range)
            assert reads==[] and all(n<=A.MAX_RANGE_REQUESTS for n in state.requests)
            assert not (root/'native-acquisition.zip').exists()
    with monkeypatch.context() as patch:
        clock,events,state=setup(patch,data);root=tmp_path/'wrong-digest';root.mkdir()
        wrong=bytes([255])+data[1:]
        patch.setattr(A,'read_chunk',lambda response,count,timeout:response.read(count))
        with pytest.raises(A.TransportError,match='whole_archive_identity_mismatch'):
            A.transfer_archive(root,SIGNED,state,
                open_range=lambda url,start,end,timeout:Response(wrong,start,end))
        assert not (root/'native-acquisition.zip').exists() and sum(state.counts)==64
    with monkeypatch.context() as patch:
        clock,events,state=setup(patch,data);root=tmp_path/'deadline';root.mkdir();opened=[];timeouts=[]
        def open_range(url,start,end,timeout):
            opened.append((start,end));return Response(data,start,end)
        def expire(response,count,timeout):
            assert 0<timeout<=min(15.,state.deadline-clock())
            timeouts.append(timeout);clock.now=state.deadline
            return response.read(count)
        patch.setattr(A,'read_chunk',expire)
        with pytest.raises(A.TransportError,match='transport_deadline_or_cancelled'):
            A.transfer_archive(root,SIGNED,state,open_range=open_range)
        assert clock.now-state.started==900 and len(opened)==len(timeouts)==1
        assert sum(state.counts)==0 and not (root/'native-acquisition.zip').exists()
        assert state.snapshot('failed')['elapsed_seconds']==900
        with pytest.raises(A.TransportError,match='transport_deadline_or_cancelled'):
            A.bounded_call(lambda:None,state)


def test_github_only_auth_storage_redirect_refusal_and_failure_receipt_never_persist_capabilities(tmp_path,monkeypatch,capsys):
    token='SYNTHETIC-ONLY-GITHUB-TOKEN'
    monkeypatch.setenv('GH_TOKEN',token)
    calls=[];location=[SIGNED]
    class Opener:
        def open(self,request,timeout):
            headers={k.lower():v for k,v in request.header_items()}
            calls.append((request.full_url,headers,timeout))
            if request.full_url.startswith('https://api.github.com/'):
                assert headers['authorization']=='Bearer '+token
                assert request.full_url==A.fixed_api_url('actions/artifacts/'+str(A.ARTIFACT)+'/zip')
                raise urllib.error.HTTPError(request.full_url,302,'not retained',{'Location':location[0]},io.BytesIO())
            assert request.full_url==SIGNED
            assert 'authorization' not in headers and 'cookie' not in headers
            assert headers['accept-encoding']=='identity' and headers['range']=='bytes=0-1'
            raise urllib.error.HTTPError(request.full_url,302,'not retained',{'Location':'https://untrusted.invalid/'},io.BytesIO())
    def opener(*handlers):
        assert len(handlers)==1 and isinstance(handlers[0],A.NoRedirect)
        assert handlers[0].redirect_request(None,None,302,'',{},'https://untrusted.invalid/') is None
        return Opener()
    monkeypatch.setattr(A.urllib.request,'build_opener',opener)
    state=A.TransferState(clock=Clock(),emit=lambda value:None)
    assert A.resolve_storage(state)==SIGNED
    with pytest.raises(urllib.error.HTTPError):A.open_storage(SIGNED,0,1,1.)
    location[0]='https://untrusted.invalid/archive?token='+token
    with pytest.raises(A.TransportError,match='storage_redirect_not_allowed'):A.resolve_storage(state)
    assert len(calls)==3
    def metadata(suffix,state):
        if suffix.startswith('actions/runs/'):
            return dict(status='completed',conclusion='success',head_sha=A.HEAD,run_attempt=1)
        return dict(id=A.ARTIFACT,name=A.NAME,expired=False,size_in_bytes=A.SIZE,
            digest='sha256:'+A.DIGEST,workflow_run={'id':A.RUN,'head_sha':A.HEAD})
    monkeypatch.setattr(A,'api',metadata)
    def secret_failure(state):
        raise RuntimeError(SIGNED+' '+token+' '+str(tmp_path))
    monkeypatch.setattr(A,'resolve_storage',secret_failure)
    root=tmp_path/'private-probe'
    monkeypatch.setattr(sys,'argv',['admit_artifact.py',str(root)])
    assert A.main()==2
    printed=capsys.readouterr().out.strip();public=json.loads(printed)
    receipt=json.loads((root/'ARTIFACT-TRANSFER-FAILED.json').read_bytes())
    assert receipt==public and receipt['reason_code']=='artifact_admission_refused'
    assert receipt['status']=='artifact_transport_or_admission_failed'
    assert receipt['downloaded_bytes']==0 and receipt['deadline_seconds']==900
    assert not (root/'ARTIFACT-ADMISSION.json').exists()
    text=printed+json.dumps(receipt)
    for forbidden in (SIGNED,'SYNTHETIC-CAPABILITY',token,str(tmp_path),'RuntimeError','not retained'):
        assert forbidden not in text
