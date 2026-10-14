"""Hash delivered bytes and inspect RIFF metadata without decoding audio."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
DIR=ROOT/'demo-output/three-song-second-chorus'
OUT=ROOT/'.runtime/three-song-second-chorus-demo/analysis_driver/review'
export=json.loads((DIR/'EXPORT-RECEIPT.json').read_bytes())
assert export['status']=='complete_experimental_listening_exports'
def ref(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return {'path':str(path),'bytes':path.stat().st_size,'sha256':digest.hexdigest()}
mp3=[]
for item in export['exports']:
    declared=item['mp3'];path=DIR/PurePosixPath(declared['path']).name;row=ref(path)
    assert row['bytes']==declared['bytes'] and row['sha256']==declared['sha256']
    mp3.append(row)
assert len(mp3)==6
wav=DIR/'DJAI-three-song-demo.wav';wav_ref=ref(wav)
assert wav_ref['bytes']==160441256 and wav_ref['sha256']=='0fa3136f12fa3ee62cd50da7099d24593aaddf0494378fb4868385e6b31a5525'
chunks=[];fmt=None;data_bytes=None;fact_frames=None
with wav.open('rb') as stream:
    header=stream.read(12)
    assert header[:4]==b'RIFF' and header[8:]==b'WAVE'
    assert struct.unpack('<I',header[4:8])[0]+8==wav_ref['bytes']
    while stream.tell()<wav_ref['bytes']:
        tag=stream.read(4);length_body=stream.read(4)
        assert len(tag)==len(length_body)==4
        length=struct.unpack('<I',length_body)[0];chunks.append({'tag':tag.decode('ascii'),'bytes':length})
        if tag==b'fmt ':
            body=stream.read(length);fmt=struct.unpack('<HHIIHH',body[:16])
        elif tag==b'fact':
            body=stream.read(length);fact_frames=struct.unpack('<I',body[:4])[0]
        else:
            if tag==b'data':data_bytes=length
            stream.seek(length,1)
        if length%2:stream.seek(1,1)
    assert stream.tell()==wav_ref['bytes']
assert fmt==(3,2,44100,352800,8,32)
assert data_bytes==20055146*8 and fact_frames==20055146
receipt={'status':'QUALIFIED_LOCAL_DELIVERY_BYTES_AND_RIFF_METADATA',
         'WAV':wav_ref,'RIFF':{'format':'IEEE_FLOAT','bits_per_sample':32,'channels':2,'sample_rate_hz':44100,
                              'data_frames':data_bytes//8,'fact_frames':fact_frames,'duration_seconds':data_bytes/8/44100,'chunks':chunks},
         'MP3':mp3,'checks':'All six local listening MP3 hashes match genuine export receipt; main WAV exact bytes/SHA match original rendered output and RIFF fmt/fact/data metadata agree.',
         'reviewer_audio_decode_model_target_or_cloud_execution':0,
         'unverified':['Decoded MP3 waveform or reconstructed true peak','Perceptual phase/pitch/quality and complete vocal absence','Full engine/CI/merge readiness']}
path=OUT/'LOCAL-DELIVERY-QUALIFIED.json';path.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
print(json.dumps(ref(path)));print(json.dumps(receipt['RIFF']))
