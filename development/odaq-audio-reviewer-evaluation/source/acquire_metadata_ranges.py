"""Bounded HTTP206 metadata-only ODAQ reader; no audio, installs or inference."""
import hashlib
import io
import json
from pathlib import Path
import struct
import urllib.request
import zipfile

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
OUT=ROOT/'range-metadata-v2'
URL='https://zenodo.org/records/10405774/files/ODAQ.zip?download=1'
assert ROOT.is_dir() and not OUT.exists()
OUT.mkdir()
MAX_TRANSFER=8*1024**2
MAX_METADATA=2*1024**2
requests=[]
state={'bytes':0,'etag':None,'length':None}
RECORD_URL='https://zenodo.org/api/records/10405774'
published=json.loads((ROOT/'public-record-api.json').read_bytes())
file_identity=published['files'][0]
assert file_identity['id']=='285c3bb8-f9b5-464d-835c-229d19d149b9'
assert file_identity['checksum']=='md5:9b4c1eba479ea698995798523eb80999'

def record_identity(label):
    request=urllib.request.Request(RECORD_URL,headers={'User-Agent':'DJAI-ODAQ-metadata-research/1.0','If-Match':'"4"'})
    with urllib.request.urlopen(request,timeout=90) as response:
        assert response.status==200 and response.headers.get('ETag')=='"4"'
        data=response.read(2*1024**2+1);assert len(data)<=2*1024**2
        value=json.loads(data)
        assert value['id']==10405774 and value['files']==published['files']
        assert value['modified']==published['modified']
        (OUT/('record-'+label+'.json')).write_bytes(data)
        return {'etag':response.headers['ETag'],'sha256':hashlib.sha256(data).hexdigest(),
            'file_identity':value['files'][0],'modified':value['modified']}

record_before=record_identity('before')

def fetch(first,last):
    assert 0<=first<=last and last-first+1<=2*1024**2
    headers={'User-Agent':'DJAI-ODAQ-metadata-research/1.0','Range':f'bytes={first}-{last}'}
    if state['etag']:
        headers['If-Match']=state['etag']
    request=urllib.request.Request(URL,headers=headers)
    with urllib.request.urlopen(request,timeout=90) as response:
        assert response.status==206,'Server did not honor HTTP range; refusing full-body fallback.'
        content_range=response.headers.get('Content-Range')
        unit,range_text=content_range.split(' ',1)
        span,total=range_text.split('/')
        left,right=map(int,span.split('-'))
        assert unit=='bytes' and (left,right)==(first,last)
        total=int(total)
        etag=response.headers.get('ETag')
        if state['length'] is None:
            state.update(etag=etag,length=total)
        assert state['etag']==etag and state['length']==total==file_identity['size']
        assert int(response.headers['Content-Length'])==last-first+1
        data=response.read(last-first+2)
        assert len(data)==last-first+1
        state['bytes']+=len(data)
        assert state['bytes']<=MAX_TRANSFER
        name=f'range-{len(requests):03d}-{first}-{last}.bin'
        (OUT/name).write_bytes(data)
        requests.append({'first':first,'last':last,'bytes':len(data),
            'sha256':hashlib.sha256(data).hexdigest(),'etag':etag,'length':total,
            'content_range':content_range,'final_url':response.url,'saved_path':name})
        return data

fetch(0,0)
assert 0<state['length']<=1200*1024**2
tail_first=max(0,state['length']-128*1024)
tail=fetch(tail_first,state['length']-1)
eocd=tail.rfind(b'PK\x05\x06')
assert eocd>=0
disk,cd_disk,disk_entries,entries,cd_bytes,cd_offset,comment_bytes=struct.unpack_from('<4H2IH',tail,eocd+4)
assert disk==cd_disk==0 and disk_entries==entries and entries<10000
assert eocd+22+comment_bytes==len(tail)
assert 0<cd_bytes<=2*1024**2 and cd_offset+cd_bytes<=tail_first+eocd

class RemoteArchive(io.RawIOBase):
    def __init__(self):
        self.position=0
        self.cache=[(tail_first,tail)]
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position
    def seek(self,offset,whence=0):
        self.position=offset if whence==0 else self.position+offset if whence==1 else state['length']+offset
        assert 0<=self.position<=state['length']
        return self.position
    def read(self,size=-1):
        if size<0:size=state['length']-self.position
        assert 0<=size<=2*1024**2,'Unbounded or whole-body read refused.'
        size=min(size,state['length']-self.position)
        if not size:return b''
        first,last=self.position,self.position+size-1
        for start,data in self.cache:
            if start<=first and last<start+len(data):
                result=data[first-start:last-start+1]
                self.position+=len(result)
                return result
        data=fetch(first,last)
        self.cache.append((first,data))
        self.position+=len(data)
        return data

reader=RemoteArchive()
with zipfile.ZipFile(reader) as archive:
    inventory=[{'name':item.filename,'bytes':item.file_size,'compressed_bytes':item.compress_size,
        'crc32':item.CRC,'header_offset':item.header_offset,'method':item.compress_type}
        for item in archive.infolist()]
    chosen=[item for item in archive.infolist() if Path(item.filename).name in
        ('_license_disclaimer.txt','_detailed_license.csv','ODAQ_results.csv')]
    assert len(chosen)==3
    extracted=[]
    for item in chosen:
        assert not item.flag_bits&1 and 0<item.file_size<=MAX_METADATA
        # zipfile verifies CRC against the central-directory declaration.
        data=archive.read(item)
        assert len(data)==item.file_size
        name=Path(item.filename).name
        (OUT/name).write_bytes(data)
        extracted.append({'archive_name':item.filename,'saved_path':name,'bytes':len(data),
            'sha256':hashlib.sha256(data).hexdigest(),'crc32':item.CRC,'crc_verified':True})
record_after=record_identity('after')
record={'status':'official_http206_metadata_identity_verified_whole_archive_pending',
    'url':URL,'expected_publisher_md5':'9b4c1eba479ea698995798523eb80999',
    'whole_archive_md5_verified':False,'archive_etag':state['etag'],'archive_bytes':state['length'],
    'record_identity_before':record_before,'record_identity_after':record_after,
    'content_version_binding':'Public record strong ETag4/file UUID/checksum/length unchanged before and after; content response has no ETag. Whole content MD5 remains unverified.',
    'range_requests':requests,'transferred_bytes':state['bytes'],'central_directory':
    {'bytes':cd_bytes,'offset':cd_offset,'entry_count':entries},'entries':inventory,
    'extracted_metadata':extracted,'audio_extracted':False,'inference_performed':False,
    'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
(OUT/'RANGE-ACQUISITION.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps({key:record[key] for key in ('status','archive_bytes','archive_etag','transferred_bytes','extracted_metadata','audio_extracted')},indent=2))
