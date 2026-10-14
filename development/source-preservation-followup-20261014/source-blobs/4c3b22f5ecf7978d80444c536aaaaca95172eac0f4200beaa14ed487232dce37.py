"""Resume a retained bounded acquisition, then prove the whole official checksum."""
from pathlib import Path
import hashlib,json,urllib.request,time,zipfile
root=Path('/tmp/djai-odaq-quality-reference-20261014')
prior=root/'ODAQ.zip';output=root/'ODAQ-complete-v2.zip'
total=1048071792;offset=prior.stat().st_size
assert 0<offset<total and not output.exists()
sha=hashlib.sha256();md5=hashlib.md5();prefix=hashlib.sha256()
with prior.open('rb') as original,output.open('xb') as saved:
    for block in iter(lambda:original.read(1024**2),b''):
        saved.write(block);sha.update(block);md5.update(block);prefix.update(block)
    request=urllib.request.Request('https://zenodo.org/records/10405774/files/ODAQ.zip?download=1',
        headers={'User-Agent':'DJAI-reference-research/1.0','Range':f'bytes={offset}-{total-1}'})
    started=time.monotonic();size=offset
    with urllib.request.urlopen(request,timeout=120) as response:
        assert response.status==206 and response.headers['Content-Range']==f'bytes {offset}-{total-1}/{total}'
        while True:
            block=response.read(1024**2)
            if not block:break
            size+=len(block);assert size<=total and time.monotonic()-started<900
            saved.write(block);sha.update(block);md5.update(block)
assert size==total and md5.hexdigest()=='9b4c1eba479ea698995798523eb80999'
with prior.open('rb') as original:assert hashlib.file_digest(original,'sha256').hexdigest()==prefix.hexdigest()
with zipfile.ZipFile(output) as z:
    entries=[{'name':p.filename,'bytes':p.file_size,'crc32':p.CRC} for p in z.infolist()]
    licenses=[p for p in z.infolist() if Path(p.filename).name in ('_license_disclaimer.txt','_detailed_license.csv')]
    assert len(licenses)==2
    for item in licenses:
        assert item.file_size<=1024**2
        (root/Path(item.filename).name).write_bytes(z.read(item))
receipt={'status':'passed_complete_official_archive_checksum_item_rights_pending','archive':str(output),
         'sha256':sha.hexdigest(),'md5':md5.hexdigest(),'bytes':size,'retained_failed_prefix':str(prior),
         'retained_prefix_bytes':offset,'retained_prefix_sha256':prefix.hexdigest(),'entries':entries,
         'audio_extracted':False,'inference_performed':False,'whole_archive_checksum_verified':True}
(root/'ACQUISITION-V2.json').write_text(json.dumps(receipt,indent=2)+'\n')
print(json.dumps({k:receipt[k] for k in ('status','bytes','sha256','md5','whole_archive_checksum_verified')}))
