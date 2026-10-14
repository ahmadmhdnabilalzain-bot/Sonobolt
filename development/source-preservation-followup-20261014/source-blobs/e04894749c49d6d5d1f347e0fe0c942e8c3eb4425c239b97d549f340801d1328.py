"""Read public official record identity; never retries authorization failures."""
import json
from pathlib import Path
import urllib.request
url='https://zenodo.org/api/records/10405774'
request=urllib.request.Request(url,headers={'User-Agent':'DJAI-ODAQ-metadata-research/1.0'})
with urllib.request.urlopen(request,timeout=90) as response:
    assert response.status==200
    raw=response.read(2*1024**2+1);assert len(raw)<=2*1024**2
    value=json.loads(raw)
    assert value['id']==10405774
    files=value['files'];assert len(files)==1 and files[0]['key']=='ODAQ.zip'
    assert files[0]['checksum']=='md5:9b4c1eba479ea698995798523eb80999'
    result={'id':value['id'],'created':value['created'],'modified':value['modified'],
        'record_etag':response.headers.get('ETag'),'files':files,
        'file_derived_links':value.get('links',{})}
    print(json.dumps(result,indent=2))
    path=Path('/tmp/djai-odaq-quality-reference-20261014/public-record-api.json')
    assert not path.exists();path.write_bytes(raw)
