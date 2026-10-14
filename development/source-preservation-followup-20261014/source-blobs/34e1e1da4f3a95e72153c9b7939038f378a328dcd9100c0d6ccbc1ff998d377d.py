"""Read previously indexed, named documentation members only; do not execute."""
import hashlib
import json
import struct
import urllib.request
import zlib
from pathlib import Path
root=Path('/tmp/djai-genre-expansion-20261014')
index=json.loads((root/'JAMENDO93-METADATA.json').read_text(encoding='utf-8'))
record=json.loads((root/'jamendo93-record.json').read_bytes())
url=next(f for f in record['files'] if f['key']=='jamando.zip')['links']['self']
def ranged(start,end):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':f'bytes={start}-{end}'}),timeout=25) as r:
        if r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):
            raise ValueError('Exact metadata range not honored')
        if int(r.headers.get('Content-Length','0'))>65536:
            raise ValueError('Documentation byte limit exceeded')
        b=r.read(65537)
        if len(b)!=end-start+1 or len(b)>65536:
            raise ValueError('Invalid documentation range length')
        return b
allowed={'jamendo/README','jamendo/filelists/train','jamendo/filelists/valid','jamendo/filelists/test','jamendo/audio/recreate.sh','jamendo/labels/recreate.sh','jamendo/filelists/recreate.sh'}
result=[]
for row in index['entries']:
    if row['name'] not in allowed:
        continue
    start=row['local_header_offset']
    header=struct.unpack('<4s5H3L2H',ranged(start,start+29))
    body_start=start+30+header[-2]+header[-1]
    payload=ranged(body_start,body_start+row['compressed_bytes']-1)
    if row['method']==0:
        body=payload
    elif row['method']==8:
        d=zlib.decompressobj(-15)
        body=d.decompress(payload,65537)
        if len(body)>65536 or not d.eof:
            raise ValueError('Documentation inflate bound exceeded')
    else:
        raise ValueError('Unsupported documentation compression')
    if len(body)!=row['uncompressed_bytes'] or zlib.crc32(body)&0xffffffff!=row['crc32']:
        raise ValueError('Documentation CRC/size mismatch')
    target=root/('documentation-'+hashlib.sha256(row['name'].encode()).hexdigest()[:16]+'.txt')
    target.write_bytes(body)
    result.append({'name':row['name'],'text':body.decode('utf-8',errors='replace'),'sha256':hashlib.sha256(body).hexdigest()})
(root/'JAMENDO93-DOCUMENTATION.json').write_text(json.dumps({'metadata_only':True,'executed_publisher_scripts':False,'members':result},ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'metadata_only':True,'executed_publisher_scripts':False,'members':result},ensure_ascii=False))
