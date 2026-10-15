"""Admit one pinned private artifact using bounded parallel resumable ranges."""
import hashlib
import http.client
import json
import os
from pathlib import Path, PurePosixPath
import queue
import re
import stat
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

REPOSITORY='ahmadmhdnabilalzain-bot/djai-engine'
RUN=38772293354
HEAD='4fbadbc578d4dd3dac94c277a1604d7602d1de66'
ARTIFACT=11994365596
NAME='playlist24-acquisition-private-38772293354-1'
SIZE=1788794083
DIGEST='98c5c7e17f96e8bb10b0f846f1984c3d9d2faf8b1815c12e5294f5bebd9bbbc9'
DEADLINE_SECONDS=900
PARALLEL_RANGES=4
MAX_RANGE_REQUESTS=3
CHUNK=1024**2
SAFE_REASONS=frozenset({'transport_deadline_or_cancelled','github_token_missing_or_invalid',
    'github_metadata_response_invalid','github_metadata_size_invalid','storage_redirect_not_allowed',
    'github_archive_redirect_required','storage_range_response_invalid','storage_range_body_exceeds_bound',
    'storage_http_response_refused','storage_range_attempts_exhausted','whole_archive_identity_mismatch'})


class TransportError(ValueError):pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None


def public_emit(value):print(json.dumps(value,sort_keys=True),flush=True)


class TransferState:
    def __init__(self,clock=time.monotonic,emit=public_emit):
        self.clock=clock;self.emit=emit;self.started=clock();self.deadline=self.started+DEADLINE_SECONDS
        self.counts=[0]*PARALLEL_RANGES;self.requests=[0]*PARALLEL_RANGES
        self.lock=threading.Lock();self.stop=threading.Event();self.phase='metadata'

    def remaining(self):
        value=self.deadline-self.clock()
        if value<=0 or self.stop.is_set():raise TransportError('transport_deadline_or_cancelled')
        return value

    def snapshot(self,status):
        with self.lock:
            return {'status':status,'phase':self.phase,'downloaded_bytes':sum(self.counts),
                'range_bytes':list(self.counts),'range_requests':list(self.requests),
                'expected_bytes':SIZE,'elapsed_seconds':round(max(0.,self.clock()-self.started),3),
                'deadline_seconds':DEADLINE_SECONDS}


def bounded_call(action,state):
    completed=queue.Queue()
    def execute():
        try:completed.put((True,action()))
        except Exception as error:completed.put((False,error))
    threading.Thread(target=execute,daemon=True).start()
    while True:
        try:success,value=completed.get(timeout=min(15.,state.remaining()))
        except queue.Empty:state.emit(state.snapshot('transfer_progress'))
        else:
            state.remaining()
            if success:return value
            raise value


def fixed_api_url(suffix):return 'https://api.github.com/repos/'+REPOSITORY+'/'+suffix


def github_request(suffix,state):
    token=os.environ.get('GH_TOKEN','')
    if not token or any(c.isspace() for c in token):raise TransportError('github_token_missing_or_invalid')
    request=urllib.request.Request(fixed_api_url(suffix),headers={
        'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','User-Agent':'DJAI-artifact-transport'})
    return urllib.request.build_opener(NoRedirect()).open(request,timeout=min(30.,state.remaining()))


def api(suffix,state):
    with github_request(suffix,state) as response:
        if response.status!=200:raise TransportError('github_metadata_response_invalid')
        raw=read_chunk(response,1024**2+1,min(30.,state.remaining()))
        if len(raw)>1024**2:raise TransportError('github_metadata_size_invalid')
    state.remaining();return json.loads(raw)


def validate_storage_url(url):
    parsed=urllib.parse.urlsplit(url)
    if (parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443)
            or parsed.fragment or not re.fullmatch(r'productionresults[a-z0-9]+\.blob\.core\.windows\.net',parsed.hostname or '')
            or not parsed.path.startswith('/') or not parsed.query):
        raise TransportError('storage_redirect_not_allowed')
    return url


def resolve_storage(state):
    try:
        response=github_request('actions/artifacts/'+str(ARTIFACT)+'/zip',state)
    except urllib.error.HTTPError as error:
        try:
            if error.code!=302:raise TransportError('github_archive_redirect_required')
            return validate_storage_url(error.headers.get('Location',''))
        finally:error.close()
    else:
        response.close();raise TransportError('github_archive_redirect_required')


def open_storage(url,start,end,timeout):
    request=urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}',
        'User-Agent':'DJAI-artifact-transport','Accept-Encoding':'identity'})
    return urllib.request.build_opener(NoRedirect()).open(request,timeout=timeout)


def read_chunk(response,count,timeout):
    # Public response API; finite network timeout is inherited from open.
    # The daemon supervisor owns the shared deadline, including stalled reads.
    return response.read(count)


def transfer_archive(root,signed_url,state,*,open_range=open_storage):
    validate_storage_url(signed_url);state.phase='parallel_ranges'
    partial=root/'native-acquisition.zip.part';archive=root/'native-acquisition.zip'
    with partial.open('xb') as stream:stream.truncate(SIZE)
    ranges=[(SIZE*i//PARALLEL_RANGES,SIZE*(i+1)//PARALLEL_RANGES-1) for i in range(PARALLEL_RANGES)]

    def transfer(index,start,end):
        for attempt in range(MAX_RANGE_REQUESTS):
            state.remaining()
            with state.lock:current=start+state.counts[index];state.requests[index]+=1
            try:
                with open_range(signed_url,current,end,min(15.,state.remaining())) as response:
                    if (response.status!=206 or response.headers.get('Content-Range')!=f'bytes {current}-{end}/{SIZE}'
                            or response.headers.get('Content-Length')!=str(end-current+1)
                            or response.headers.get('Content-Encoding','identity')!='identity'):
                        raise TransportError('storage_range_response_invalid')
                    with partial.open('r+b') as output:
                        output.seek(current)
                        while current<=end:
                            data=read_chunk(response,min(CHUNK,end-current+1),min(15.,state.remaining()))
                            state.remaining()
                            if not data:break
                            if len(data)>end-current+1:raise TransportError('storage_range_body_exceeds_bound')
                            output.write(data);current+=len(data)
                            with state.lock:state.counts[index]=current-start
                    if current==end+1:return
            except TransportError:raise
            except urllib.error.HTTPError as error:
                error.close();raise TransportError('storage_http_response_refused') from None
            except (OSError,EOFError,urllib.error.URLError,http.client.IncompleteRead):
                state.remaining()
        raise TransportError('storage_range_attempts_exhausted')

    completions=queue.Queue()
    def worker(index,start,end):
        try:transfer(index,start,end);completions.put(None)
        except Exception as error:completions.put(error)
    threads=[threading.Thread(target=worker,args=(i,a,b),daemon=True) for i,(a,b) in enumerate(ranges)]
    for thread in threads:thread.start()
    try:
        pending=len(threads);next_progress=state.clock()+15.
        while pending:
            remaining=state.remaining()
            try:
                error=completions.get(timeout=min(15.,max(.001,next_progress-state.clock()),remaining))
            except queue.Empty:pass
            else:
                pending-=1
                if error is not None:raise error
            if state.clock()>=next_progress or not pending:
                state.emit(state.snapshot('transfer_progress'));next_progress=state.clock()+15.
    finally:
        # Daemon threads cannot make interpreter exit wait on DNS/TLS. Each
        # checks cancellation/deadline again before any partial-file write.
        state.stop.set()
    state.stop.clear()
    state.phase='whole_archive_identity';state.remaining()
    digest=hashlib.sha256()
    with partial.open('rb') as stream:
        for block in iter(lambda:stream.read(CHUNK),b''):
            state.remaining();digest.update(block)
    if partial.stat().st_size!=SIZE or sum(state.counts)!=SIZE or digest.hexdigest()!=DIGEST:
        raise TransportError('whole_archive_identity_mismatch')
    state.remaining();partial.rename(archive)
    return archive


def main():
    root=Path(sys.argv[1]).absolute();state=TransferState()
    try:
        root.mkdir(mode=0o700,parents=True,exist_ok=False)
        run=bounded_call(lambda:api('actions/runs/'+str(RUN),state),state)
        assert (run['status']=='completed' and run['conclusion']=='success'
                and run['head_sha']==HEAD and run['run_attempt']==1)
        row=bounded_call(lambda:api('actions/artifacts/'+str(ARTIFACT),state),state)
        assert (row['id']==ARTIFACT and row['name']==NAME and row['expired'] is False
                and row['size_in_bytes']==SIZE and row['digest']=='sha256:'+DIGEST
                and row['workflow_run']['id']==RUN and row['workflow_run']['head_sha']==HEAD)
        archive=transfer_archive(root,bounded_call(lambda:resolve_storage(state),state),state)
        state.phase='existing_CRC_and_path_admission'
        output=root/'extracted';output.mkdir(mode=0o700)
        with zipfile.ZipFile(archive) as bundle:
            members=bundle.infolist();assert 1<=len(members)<=5000
            assert sum(info.file_size for info in members)<=6*1024**3
            seen=set()
            for info in members:
                name=info.filename;parts=PurePosixPath(name).parts;mode=info.external_attr>>16
                assert (name and info.orig_filename==name and not name.startswith('/')
                        and '\\' not in name and ':' not in name and '\x00' not in name
                        and not any(part in ('.','..') for part in name.rstrip('/').split('/'))
                        and parts and name not in seen and info.file_size<=32*1024**2
                        and not stat.S_ISLNK(mode)
                        and (stat.S_IFMT(mode)==0 or stat.S_ISREG(mode) or stat.S_ISDIR(mode)))
                seen.add(name)
                assert (output/name).resolve().is_relative_to(output.resolve())
            assert bundle.testzip() is None
            bundle.extractall(output)
        result={'schema':'playlist24-private-artifact-admission-v1','run':RUN,'head':HEAD,
                'artifact_id':ARTIFACT,'artifact_bytes':SIZE,'archive_sha256':DIGEST,
                'all_members_CRC_verified':True,'members':len(members),'symlinks_and_path_escapes_refused':True,
                'original_acquisition_artifact_preserved_on_GitHub':True,'audio_processing_performed':False,
                'transport':state.snapshot('complete')}
        (root/'ARTIFACT-ADMISSION.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        archive.unlink();public_emit(result);return 0
    except Exception as error:
        state.stop.set()
        failure=state.snapshot('artifact_transport_or_admission_failed')
        failure['reason_code']=(error.args[0] if type(error) is TransportError and len(error.args)==1
            and type(error.args[0]) is str and error.args[0] in SAFE_REASONS else 'artifact_admission_refused')
        if root.is_dir() and not (root/'ARTIFACT-TRANSFER-FAILED.json').exists():
            (root/'ARTIFACT-TRANSFER-FAILED.json').write_text(json.dumps(failure,indent=2)+'\n',encoding='utf8')
        public_emit(failure);return 2


if __name__=='__main__':raise SystemExit(main())
