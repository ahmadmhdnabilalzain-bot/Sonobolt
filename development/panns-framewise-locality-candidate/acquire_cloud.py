"""Bounded range recovery after retained failed acquisition; never model inference."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import shutil
import time
import urllib.request

ROOT=Path('/tmp/djai-panns-framewise-candidate-20261014')
A=ROOT/'assets';R=ROOT/'recovery-v3';R.mkdir(exist_ok=False)
URL='https://zenodo.org/records/3987831/files/Cnn14_DecisionLevelMax_mAP%3D0.385.pth?download=1'
DATE='Tue, 24 Mar 2026 06:01:21 GMT';SIZE=327428481;MD5='70539c43c18b6a289b3199c503a82c5a'
COMMIT='f673f604ec6f4805a61c5b3be087e24776ec5fda'
def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def save(p,v):p.write_text(json.dumps(v,indent=2,sort_keys=True)+'\n')
old=A/'checkpoint.pth.part';assert old.stat().st_size==58720256
oldsha=sha(old);save(R/'ORIGINAL-PARTIAL.json',{'path':str(old),'bytes':old.stat().st_size,'sha256':oldsha,'retained_unchanged':True})
started=time.monotonic()
def chunk(bounds):
    start,end=bounds;p=R/f'chunk-{start}-{end}.part';length=end-start+1
    def head():
        with urllib.request.urlopen(urllib.request.Request(URL,method='HEAD'),timeout=30) as h:
            assert int(h.headers['Content-Length'])==SIZE and h.headers.get('Last-Modified')==DATE
            return dict(h.headers)
    before=head()
    request=urllib.request.Request(URL,headers={'Range':f'bytes={start}-{end}','If-Unmodified-Since':DATE})
    with urllib.request.urlopen(request,timeout=30) as r,p.open('xb') as w:
        headers=dict(r.headers);assert r.status==206 and r.headers.get('Content-Range')==f'bytes {start}-{end}/{SIZE}'
        assert int(r.headers['Content-Length'])==length
        count=0
        while True:
            if time.monotonic()-started>600:raise TimeoutError('Recovery deadline, chunks preserved')
            block=r.read(min(1024*1024,length-count+1))
            if not block:break
            count+=len(block);assert count<=length;w.write(block)
        assert count==length
    after=head()
    row={'head_before':before,'head_after':after,'timestamps_support_only_final_md5_is_byte_authority':True,'start':start,'end':end,'bytes':count,'sha256':sha(p),'headers':headers,'etag_absent':r.headers.get('ETag') is None}
    save(p.with_suffix('.json'),row);print(json.dumps({'range_complete':row['start'],'bytes':count}),flush=True);return row
step=16*1024*1024
bounds=[(s,min(SIZE-1,s+step-1)) for s in range(old.stat().st_size,SIZE,step)]
try:
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:rows=list(executor.map(chunk,bounds))
    assembled=A/'checkpoint-recovered-v3.pth'
    with assembled.open('xb') as out:
        with old.open('rb') as stream:shutil.copyfileobj(stream,out,1024*1024)
        for s,e in bounds:
            with (R/f'chunk-{s}-{e}.part').open('rb') as stream:shutil.copyfileobj(stream,out,1024*1024)
    assert old.stat().st_size==58720256 and sha(old)==oldsha and assembled.stat().st_size==SIZE
    with assembled.open('rb') as f:assert hashlib.file_digest(f,'md5').hexdigest()==MD5
    records={'checkpoint.pth':{'url':URL,'bytes':SIZE,'sha256':sha(assembled),'md5':MD5,'recovered_from':str(assembled)}}
    shutil.copyfile(assembled,A/'checkpoint.pth')
    def get(name,url,limit,expected_sha=None):
        p=A/name;p.parent.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(url,timeout=30) as r:data=r.read(limit+1)
        assert len(data)<=limit
        digest=hashlib.sha256(data).hexdigest()
        if expected_sha:assert digest==expected_sha
        with p.open('xb') as f:f.write(data)
        records[name]={'url':url,'bytes':len(data),'sha256':digest,'md5':hashlib.md5(data).hexdigest()}
        return p
    metadata=A/'zenodo-metadata.json';records[metadata.name]={'url':'https://zenodo.org/api/records/3987831','bytes':metadata.stat().st_size,'sha256':sha(metadata)}
    records.update(json.loads((ROOT/'SMALL-ASSET-MANIFEST.json').read_bytes())['assets'])
    manifest={'status':'explicit_assets_acquired_no_inference','upstream_commit':COMMIT,'assets':records,'checkpoint_license':'CC-BY-4.0','code_license':'MIT','base_environment_changed':False,'model_inference':False}
    save(ROOT/'ASSET-MANIFEST.json',manifest)
    save(R/'RESULT.json',{'status':'complete','etag_absent':True,'last_modified':DATE,'publisher_md5_verified':True,'checkpoint_sha256':records['checkpoint.pth']['sha256'],'ranges':rows,'elapsed_seconds':time.monotonic()-started,'original_partial_unchanged':sha(old)==oldsha})
    print(json.dumps({'status':'complete','checkpoint_sha256':records['checkpoint.pth']['sha256'],'elapsed_seconds':time.monotonic()-started}),flush=True)
except Exception as error:
    save(R/'FAILURE.json',{'status':'failed','type':type(error).__name__,'error':str(error),'elapsed_seconds':time.monotonic()-started,'original_partial_unchanged':sha(old)==oldsha,'model_inference':False})
    raise
