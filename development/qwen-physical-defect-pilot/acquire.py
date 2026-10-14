"""Pinned public assets only; no inference, silent downloads or raw-body fallback."""
import csv,hashlib,io,json,struct,time,urllib.request,zlib
from pathlib import Path
from supervise import sha,save

ZIP_URL='https://zenodo.org/records/10405774/files/ODAQ.zip?download=1'
ZIP_BYTES=1048071792
SOURCES=[
 {'name':'choral','member':'ODAQ/ODAQ_listening_test/SH_04_choral/reference.wav','offset':498628655,'compressed':2692959,'bytes':2880198,'crc32':1200270864,'sha256':'bdf60bc5ac20b8084ea48cb72cf689a286f28ecdf36217c96a44d0d65db6d98e','pcm_sha256':'67d0ac3469a14b819af80230ee02351164e673b49fde9d650f2805e30976eb11','frames':479994,'license':'CC-BY-4.0','creator':'klankbeeld'},
 {'name':'jazz','member':'ODAQ/ODAQ_listening_test/LP_23_jazz/reference.wav','offset':618065970,'compressed':2700341,'bytes':2880234,'crc32':3680559478,'sha256':'d78d171be762b97caff709b637c12024586ef5a37beb3fa74ecd07cf17b54480','pcm_sha256':'afdd203a92ee09bcb4102adfbf77ddf31a6f86913120b5563420cf30875632db','frames':480000,'license':'CC-BY-3.0','creator':'Scott D. Hampton'}]
def source_members(out):
    out=Path(out);out.mkdir(parents=True,exist_ok=False);started=time.monotonic()
    def part(start,length):
        assert 0<=start<ZIP_BYTES and 0<length<=4*1024**2 and start+length<=ZIP_BYTES
        if time.monotonic()-started>600:raise TimeoutError('Public source acquisition deadline')
        request=urllib.request.Request(ZIP_URL,headers={'Range':f'bytes={start}-{start+length-1}'})
        with urllib.request.urlopen(request,timeout=60) as r:
            assert r.status==206 and r.headers.get('Content-Range')==f'bytes {start}-{start+length-1}/{ZIP_BYTES}'
            data=r.read(length+1);assert len(data)==length
            return data
    # Obtain only the central directory and two metadata witnesses, never ratings.
    tail=part(ZIP_BYTES-65557,65557);position=tail.rfind(b'PK\x05\x06');assert position>=0
    eocd=struct.unpack_from('<IHHHHIIH',tail,position);assert eocd[1]==eocd[2]==0 and eocd[3]==eocd[4]
    assert position+22+eocd[7]==len(tail) and 0<eocd[5]<=4*1024**2 and eocd[6]+eocd[5]<=ZIP_BYTES-22
    central=part(eocd[6],eocd[5]);entries={};cursor=0
    while cursor<len(central):
        values=struct.unpack_from('<IHHHHHHIIIHHHHHII',central,cursor);assert values[0]==0x02014b50
        name=central[cursor+46:cursor+46+values[10]].decode()
        assert name not in entries
        entries[name]={'name':name,'offset':values[16],'compressed':values[8],'bytes':values[9],'crc':values[7],'method':values[4],'flags':values[3]}
        cursor+=46+values[10]+values[11]+values[12]
    assert cursor==len(central) and len(entries)==eocd[4]
    expected_notices={'ODAQ_detailed_license.csv':'b5092654bd141993f4209853c2378d67bac1bc67443ad2e5d5db19d653ec4608','ODAQ_license_disclaimer.txt':'15ec5b9ef55238eb137c61de1f45e1408f064a4cfb4adfbbd625848e166bfdb0'}
    notices={}
    for name,digest in expected_notices.items():
        publisher_name={'ODAQ_detailed_license.csv':'_detailed_license.csv','ODAQ_license_disclaimer.txt':'_license_disclaimer.txt'}[name]
        matches=[r for full,r in entries.items() if Path(full).name==publisher_name];assert len(matches)==1
        row=matches[0];assert row['bytes']<100000 and not row['flags']&1
        fixed=part(row['offset'],30);fields=struct.unpack('<IHHHHHIIIHH',fixed)
        assert fields[0]==0x04034b50 and fields[3]==row['method'] and not fields[2]&1
        assert fields[2]==row['flags']
        if not fields[2]&8:assert (fields[6],fields[7],fields[8])==(row['crc'],row['compressed'],row['bytes'])
        named=part(row['offset']+30,fields[9]+fields[10]);assert named[:fields[9]].decode()==row['name']
        packed=part(row['offset']+30+fields[9]+fields[10],row['compressed'])
        if row['method']==8:
            decoder=zlib.decompressobj(-15);data=decoder.decompress(packed,row['bytes']+1);assert decoder.eof and not decoder.unused_data
        else:assert row['method']==0;data=packed
        assert len(data)==row['bytes'] and zlib.crc32(data)==row['crc'] and hashlib.sha256(data).hexdigest()==digest
        (out/name).write_bytes(data);notices[name]=digest
    licenses=list(csv.DictReader(io.StringIO((out/'ODAQ_detailed_license.csv').read_text()),delimiter=';'))
    for filename,license in [('04_choral.wav','https://creativecommons.org/licenses/by/4.0/'),('23_jazz.wav','https://creativecommons.org/licenses/by/3.0/')]:
        assert any(r['']==filename and r['license']==license for r in licenses)
    for row in SOURCES:
        actual=entries[row['member']]
        assert (actual['offset'],actual['compressed'],actual['bytes'],actual['crc'],actual['method'])==(row['offset'],row['compressed'],row['bytes'],row['crc32'],8)
        assert not actual['flags']&1
        fixed=part(row['offset'],30);fields=struct.unpack('<IHHHHHIIIHH',fixed)
        assert fields[0]==0x04034b50 and fields[3]==8 and not fields[2]&1
        assert fields[2]==actual['flags']
        if not fields[2]&8:assert (fields[6],fields[7],fields[8])==(row['crc32'],row['compressed'],row['bytes'])
        name_extra=part(row['offset']+30,fields[9]+fields[10]);assert name_extra[:fields[9]].decode()==row['member']
        compressed=part(row['offset']+30+fields[9]+fields[10],row['compressed'])
        decoder=zlib.decompressobj(-15);data=decoder.decompress(compressed,row['bytes']+1)
        assert decoder.eof and not decoder.unused_data and len(data)==row['bytes']
        assert zlib.crc32(data)==row['crc32'] and hashlib.sha256(data).hexdigest()==row['sha256']
        (out/(row['name']+'.wav')).write_bytes(data)
    save(out/'acquisition.json',{'method':'exact ZIP member HTTP206+header+decompression+CRC+rawSHA; no full ZIP MD5 claim','sources':SOURCES,'rights_witnesses_sha256':notices,'archive_historical_sha256':'ef9004e2bce5876c6c8b1f44e211d9d9f9400fb736b17ddc7a649b40a50cd025','archive_historical_md5':'9b4c1eba479ea698995798523eb80999'})
def model_assets(expected,out):
    expected=json.loads(Path(expected).read_bytes());out=Path(out);out.mkdir(parents=True,exist_ok=False)
    assert expected['revision']=='0a095220c30b7b31434169c3086508ef3ea5bf0a'
    started=time.monotonic()
    for row in expected['files']:
        assert Path(row['name']).name==row['name'] and not row['name'].endswith(('.py','.bin','.pt','.pth'))
        target=out/row['name'];count=0
        with urllib.request.urlopen(row['url'],timeout=60) as source,target.open('xb') as sink:
            while True:
                if time.monotonic()-started>1200:raise TimeoutError('Whole model acquisition deadline')
                block=source.read(8*1024*1024)
                if not block:break
                count+=len(block);assert count<=row['bytes'];sink.write(block)
        assert count==row['bytes'] and sha(target)==row['sha256']
    save(out.parent/'MODEL-ACTUAL.json',{'status':'complete','expected_sha256':sha(expected_path:=Path(__file__).parent/'MODEL-EXPECTED.json'),'revision':expected['revision'],'files':{r['name']:sha(out/r['name']) for r in expected['files']},'elapsed_seconds':time.monotonic()-started,'restricted_safetensors_only':True})
