"""Acquire the official expert quality reference archive; inspect rights first.

No model inference or media extraction occurs before item-level rights review.
"""
from pathlib import Path
import urllib.request, hashlib, json, time, zipfile

root=Path('/tmp/djai-odaq-quality-reference-20261014')
root.mkdir(exist_ok=False)
url='https://zenodo.org/records/10405774/files/ODAQ.zip?download=1'
archive=root/'ODAQ.zip'
sha=hashlib.sha256();md5=hashlib.md5();size=0;started=time.monotonic()
request=urllib.request.Request(url,headers={'User-Agent':'DJAI-reference-research/1.0'})
with urllib.request.urlopen(request,timeout=120) as response, archive.open('xb') as saved:
    assert response.status==200
    expected=int(response.headers['Content-Length'])
    assert 0<expected<=1200*1024**2
    while True:
        chunk=response.read(1024**2)
        if not chunk:break
        size+=len(chunk)
        assert size<=expected and time.monotonic()-started<600
        sha.update(chunk);md5.update(chunk);saved.write(chunk)
assert size==expected and md5.hexdigest()=='9b4c1eba479ea698995798523eb80999'
with zipfile.ZipFile(archive) as z:
    entries=[{'name':p.filename,'bytes':p.file_size,'crc32':p.CRC} for p in z.infolist()]
    licences=[p for p in z.infolist() if Path(p.filename).name in ('_license_disclaimer.txt','_detailed_license.csv')]
    assert len(licences)==2
    for item in licences:
        assert item.file_size<=1024**2
        data=z.read(item)
        (root/Path(item.filename).name).write_bytes(data)
receipt={'status':'official_archive_hash_verified_item_rights_pending','url':url,'bytes':size,
         'sha256':sha.hexdigest(),'md5':md5.hexdigest(),'entries':entries,
         'audio_extracted':False,'inference_performed':False,
         'scope':'Independent expert technical fidelity reference, not DJ taste labels'}
(root/'ACQUISITION.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ('status','bytes','sha256','md5','audio_extracted')}))
