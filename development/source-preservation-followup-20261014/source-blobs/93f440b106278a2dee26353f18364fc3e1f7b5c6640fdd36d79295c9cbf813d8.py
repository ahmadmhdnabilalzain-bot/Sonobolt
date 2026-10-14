"""Read one ordinary range response's version headers, without downloading audio."""
import json
import urllib.request
url='https://zenodo.org/api/records/10405774/files/ODAQ.zip/content'
request=urllib.request.Request(url,headers={'Range':'bytes=0-0','User-Agent':'DJAI-ODAQ-metadata-research/1.0'})
with urllib.request.urlopen(request,timeout=90) as response:
    assert response.status==206
    print(json.dumps({name:response.headers.get(name) for name in ('ETag','Last-Modified','Content-Range','Content-Length','Accept-Ranges','Digest','Content-MD5','X-Checksum-MD5')},indent=2))
    assert len(response.read(2))==1
