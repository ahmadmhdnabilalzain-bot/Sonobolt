"""Selected-only native ZIP admission; never computes a full-archive checksum."""
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import urllib.request
import zipfile
import admit_artifact as A

ROLES=('source','vocals','bass','drums','guitar','piano','other')
CAP=192*1024**2
INDEX_CAP=2*1024**2

def require(value):
    if not value:raise ValueError('selected_native_admission_invalid')
def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink())
    with p.open('rb') as f:return {'bytes':p.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def pin(row,cap=20*1024**2):return type(row) is dict and set(row)=={'bytes','sha256'} and type(row.get('bytes')) is int and 0<row['bytes']<=cap and type(row.get('sha256')) is str and re.fullmatch('[0-9a-f]{64}',row['sha256']) is not None
def read(path):
    require(Path(path).stat().st_size<=2*1024**2)
    def unique(pairs):
        out={}
        for k,v in pairs:require(k not in out);out[k]=v
        return out
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique,parse_constant=lambda _:require(False))
def save(path,value):
    with Path(path).open('x',encoding='utf8') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')

class State(A.TransferState):
    def __init__(self):
        super().__init__();self.downloaded=0;self.calls=0;self.etag=None
    def snapshot(self,status):return {'status':status,'downloaded_bytes':self.downloaded,'range_requests':self.calls,'elapsed_seconds':round(self.clock()-self.started,3),'deadline_seconds':A.DEADLINE_SECONDS,'full_archive_SHA_computed':False}

def authority(state):
    run=A.bounded_call(lambda:A.api('actions/runs/'+str(A.RUN),state),state)
    require(run['status']=='completed' and run['conclusion']=='success' and run['head_sha']==A.HEAD and type(run['run_attempt']) is int and run['run_attempt']==1)
    row=A.bounded_call(lambda:A.api('actions/artifacts/'+str(A.ARTIFACT),state),state)
    require(row['id']==A.ARTIFACT and row['name']==A.NAME and row['expired'] is False and row['size_in_bytes']==A.SIZE and row['digest']=='sha256:'+A.DIGEST and row['workflow_run']['id']==A.RUN and row['workflow_run']['head_sha']==A.HEAD)
    return A.bounded_call(lambda:A.resolve_storage(state),state)

def storage_fetch(url,start,end,etag,timeout):
    A.validate_storage_url(url);headers={'Range':f'bytes={start}-{end}','Accept-Encoding':'identity','User-Agent':'DJAI-selected-native-admission'}
    if etag is not None:headers['If-Match']=etag
    request=urllib.request.Request(url,headers=headers)
    with urllib.request.build_opener(A.NoRedirect()).open(request,timeout=timeout) as response:
        tag=response.headers.get('ETag');require(type(tag) is str and re.fullmatch(r'"[\x21\x23-\x7e]{1,200}"',tag) is not None and (etag is None or tag==etag))
        require(response.status==206 and response.headers.get('Content-Range')==f'bytes {start}-{end}/{A.SIZE}' and response.headers.get('Content-Length')==str(end-start+1) and response.headers.get('Content-Encoding','identity')=='identity')
        raw=response.read(end-start+2);require(len(raw)==end-start+1);return raw,tag

class RangeReader(io.RawIOBase):
    def __init__(self,fetch,state):self.fetch=fetch;self.state=state;self.position=0;self.allowed=[]
    def readable(self):return True
    def seekable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        pos=offset if whence==0 else self.position+offset if whence==1 else A.SIZE+offset if whence==2 else -1
        require(type(pos) is int and 0<=pos<=A.SIZE);self.position=pos;return pos
    def fetch_bytes(self,start,count):
        self.state.remaining();require(type(start) is int and type(count) is int and 0<=start and 0<count<=INDEX_CAP and start+count<=A.SIZE)
        require(self.state.calls<1024 and self.state.downloaded+count<=CAP);self.state.calls+=1
        raw,tag=A.bounded_call(lambda:self.fetch(start,start+count-1,self.state.etag,min(15.,self.state.remaining())),self.state)
        require(type(raw) is bytes and len(raw)==count and type(tag) is str and re.fullmatch(r'"[\x21\x23-\x7e]{1,200}"',tag) is not None and (self.state.etag is None or tag==self.state.etag))
        self.state.etag=tag;self.state.downloaded+=len(raw);self.state.remaining();return raw
    def read(self,count=-1):
        if count<0:count=A.SIZE-self.position
        if count==0:return b''
        end=self.position+count;require(any(a<=self.position and end<=b for a,b in self.allowed))
        raw=self.fetch_bytes(self.position,count);self.position=end;return raw

def directory(reader):
    tail_start=max(0,A.SIZE-65557);tail=reader.fetch_bytes(tail_start,A.SIZE-tail_start);at=tail.rfind(b'PK\x05\x06');require(at>=0 and at+22<=len(tail))
    sig,disk,cd_disk,local_count,count,size,offset,comment=struct.unpack_from('<4s4H2LH',tail,at)
    require(at+22+comment==len(tail) and disk==cd_disk==0 and local_count==count)
    end_record=tail_start+at;areas=[(tail_start,A.SIZE)]
    zip64=at>=20 and tail[at-20:at-16]==b'PK\x06\x07'
    require(zip64 or (count!=65535 and size!=0xffffffff and offset!=0xffffffff))
    if zip64:
        require(at>=20);sig,disk,where,disks=struct.unpack_from('<4sLQL',tail,at-20)
        require(sig==b'PK\x06\x07' and disk==0 and disks==1 and 0<=where<end_record-20)
        raw=reader.fetch_bytes(where,56);sig,length,_,_,disk,cd_disk,local_count,count,size,offset=struct.unpack('<4sQ2H2L4Q',raw)
        require(sig==b'PK\x06\x06' and 44<=length<=INDEX_CAP and where+12+length==end_record-20 and disk==cd_disk==0 and local_count==count)
        end_record=where;areas.append((where,where+12+length))
    require(0<count<=5000 and 0<size<=INDEX_CAP and 0<=offset and offset+size==end_record)
    reader.allowed=areas+[(offset,offset+size)]
    return offset,count

def safe_name(info):
    name=info.filename;parts=PurePosixPath(name).parts;mode=info.external_attr>>16
    require(name and info.orig_filename==name and parts and not name.startswith('/') and '\\' not in name and ':' not in name and '\x00' not in name and not any(p in ('.','..','') for p in name.rstrip('/').split('/')))
    require(not stat.S_ISLNK(mode) and stat.S_IFMT(mode) in (0,stat.S_IFREG,stat.S_IFDIR))
    require(info.compress_type in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) and not info.flag_bits&(1|32|64) and 0<=info.file_size<=32*1024**2 and 0<=info.compress_size<=32*1024**2)

def selected_index(bundle,order,recovery,central_start):
    infos=bundle.infolist();require(len(infos)<=5000 and sum(i.file_size for i in infos)<=6*1024**3);index={};folded=set()
    for info in infos:
        safe_name(info);require(info.filename not in index and info.filename.casefold() not in folded);index[info.filename]=info;folded.add(info.filename.casefold())
        require(0<=info.header_offset and info.header_offset+30+info.compress_size<=central_start)
    manifests=[name for name in index if PurePosixPath(name).parts[-4:]==('playlist24-acquisition','stems',f'{order:02d}','PRIVATE-LOCAL-STEMS.json')]
    require(len(manifests)==1);manifest=PurePosixPath(manifests[0]);stem=manifest.parent;provider=stem.parent.parent/'provider'/f'{order:02d}'
    expected={str(stem/(role+'.mp3')):recovery['files'][role] for role in ROLES};expected[str(manifest)]=recovery['raw_manifest_identity']
    ledgers=recovery['preserved_ledger_identities'];require(type(ledgers) is dict and 3<=len(ledgers)<=128 and {'INTENT.json','ACCEPTED.json','DONE.json'}<=set(ledgers))
    require(all(re.fullmatch('[A-Z][A-Z0-9-]{0,63}\\.json',k) and pin(v,128*1024) for k,v in ledgers.items()))
    actual={str(PurePosixPath(name).name) for name,i in index.items() if PurePosixPath(name).parent==provider and not i.is_dir()}
    require(all(PurePosixPath(name)==provider or PurePosixPath(name).parent==provider for name in index if PurePosixPath(name).is_relative_to(provider)))
    require(actual==set(ledgers));expected.update({str(provider/k):v for k,v in ledgers.items()})
    require(all(name in index and not index[name].is_dir() and index[name].file_size==row['bytes'] for name,row in expected.items()))
    return expected,index

@contextmanager
def private_output(root,order,state):
    require(not root.exists() and not root.is_symlink());root.mkdir(parents=True,mode=0o700)
    try:yield
    except Exception:
        save(root/'SELECTED-ARTIFACT-FAILED.json',dict(state.snapshot('selected_native_admission_refused'),order=order,reason_code='selected_native_admission_invalid',audio_processing_performed=False))
        raise

def admit_selected(order,normalization,recovery,expected_sources,output,*,normalization_sha256,recovery_sha256,fetch=None):
    require(type(order) is int and 1<=order<=30)
    paths={'normalization':Path(normalization),'recovery':Path(recovery),'expected_sources':Path(expected_sources),'admitter_code':Path(__file__),'shared_transport_code':Path(A.__file__)}
    before={k:identity(v) for k,v in paths.items()};require(before['normalization']['sha256']==normalization_sha256 and before['recovery']['sha256']==recovery_sha256)
    n,r,e=(read(paths[k]) for k in ('normalization','recovery','expected_sources'))
    require(n['schema']=='playlist24-common-rate-admission-v1' and n['status']=='seven_common_rate_files_equal_length' and set(n['files'])==set(ROLES))
    require(type(n['common_frames']) is int and 0<n['common_frames']<=600*44100 and type(n['sample_rate_hz']) is int and n['sample_rate_hz']==44100 and type(n['channels']) is int and n['channels']==2)
    require(r['schema']=='playlist24-analysis-recovery-v1' and r['status']=='seven_saved_stems_recovered_exactly' and type(r['order']) is int and r['order']==order and set(r['files'])==set(ROLES) and pin(r['raw_manifest_identity'],128*1024))
    require(all(pin(r['files'][role]) and r['files'][role]==n['files'][role]['input_identity'] for role in ROLES))
    require(e['schema']=='playlist24-original-source-pins-v1');original=[{k:v[k] for k in ('bytes','sha256')} for v in e['files'] if type(v['order']) is int and v['order']==order]
    require(original==[r['files']['source']])
    root=Path(output).absolute();state=State()
    with private_output(root,order,state):
        url=authority(state);A.validate_storage_url(url)
        reader=RangeReader(fetch or (lambda a,b,tag,timeout:storage_fetch(url,a,b,tag,timeout)),state)
        central,count=directory(reader);staging=root/'selected-pending';staging.mkdir(mode=0o700);verified={}
        with zipfile.ZipFile(reader) as bundle:
            require(len(bundle.infolist())==count);expected,index=selected_index(bundle,order,r,central);extents=[]
            for name,row in expected.items():
                info=index[name];header=reader.fetch_bytes(info.header_offset,30)
                sig,_,flags,method,_,_,crc,csize,usize,nlen,xlen=struct.unpack('<4s5H3L2H',header)
                require(sig==b'PK\x03\x04' and flags==info.flag_bits and method==info.compress_type)
                local=reader.fetch_bytes(info.header_offset+30,nlen+xlen) if nlen+xlen else b''
                require(local[:nlen].decode('utf8' if flags&2048 else 'cp437')==name)
                start=info.header_offset+30+nlen+xlen;end=start+info.compress_size
                require(info.header_offset<start<=end<=central and not any(info.header_offset<b and end>a for a,b in extents))
                if not flags&8:require(crc==info.CRC and csize in (info.compress_size,0xffffffff) and usize in (info.file_size,0xffffffff))
                extents.append((info.header_offset,end));reader.allowed.append((info.header_offset,end));dest=staging.joinpath(*PurePosixPath(name).parts);dest.parent.mkdir(parents=True,exist_ok=True)
                digest=hashlib.sha256();size=0
                with bundle.open(info) as source,dest.open('xb') as target:
                    while True:
                        block=source.read(1024**2)
                        if not block:break
                        state.remaining();size+=len(block);require(size<=row['bytes']);digest.update(block);target.write(block)
                require(size==row['bytes'] and digest.hexdigest()==row['sha256'] and identity(dest)==row);verified[name]=row
        require(all(identity(paths[k])==v for k,v in before.items()))
        require(all(identity(staging.joinpath(*PurePosixPath(name).parts))==v for name,v in verified.items()));state.remaining()
        result={'schema':'playlist24-selected-native-content-admission-v1','status':'selected_native_content_verified','order':order,
            'artifact_id':A.ARTIFACT,'producer_run':A.RUN,'producer_head':A.HEAD,'artifact_expected_bytes':A.SIZE,'artifact_expected_full_sha256':A.DIGEST,
            'full_archive_SHA_computed':False,'all_members_CRC_verified':False,'selected_files_CRC_and_SHA_verified':True,
            'central_directory_paths_and_declared_bounds_checked':True,'selected_local_header_extents_verified':True,'all_original_selected_ledgers_preserved':True,'selected_member_count':len(verified),
            'selected_file_identities':verified,'metadata_and_code_identities':before,'selected_original_identity':original[0],
            'storage_ETag_sha256':hashlib.sha256(state.etag.encode()).hexdigest(),'transported_bytes':state.downloaded,'range_requests':state.calls,
            'elapsed_seconds':round(state.clock()-state.started,3),'deadline_seconds':A.DEADLINE_SECONDS,'audio_processing_performed':False,'provider_requests':0,'musical_acceptance':False}
        staging.rename(root/'extracted');save(root/'SELECTED-ARTIFACT-ADMISSION.json',result);return result

def main():
    p=argparse.ArgumentParser();p.add_argument('--order',type=int,required=True)
    for k in ('normalization','recovery','expected-sources','output'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('normalization-sha256','recovery-sha256'):p.add_argument('--'+k,required=True)
    a=p.parse_args()
    try:
        q=admit_selected(a.order,a.normalization,a.recovery,a.expected_sources,a.output,normalization_sha256=a.normalization_sha256,recovery_sha256=a.recovery_sha256)
        print(json.dumps({'status':q['status'],'order':q['order'],'transported_bytes':q['transported_bytes'],'full_archive_SHA_computed':False}));return 0
    except Exception:
        q={'status':'selected_native_admission_refused','order':a.order,'reason_code':'selected_native_admission_invalid','full_archive_SHA_computed':False,'audio_processing_performed':False}
        print(json.dumps(q));return 2
if __name__=='__main__':raise SystemExit(main())
