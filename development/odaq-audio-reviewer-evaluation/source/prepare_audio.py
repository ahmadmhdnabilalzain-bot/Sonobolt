"""License-filtered full-coverage ODAQ audio preparation on the existing cloud."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile
import numpy as np
import soundfile as sf

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
FROZEN=ROOT/'benchmark-frozen-v2'
OUT=ROOT/'audio-prepared-v1'
ARCHIVE=ROOT/'ODAQ-complete-v2.zip'
ARCHIVE_SHA='ef9004e2bce5876c6c8b1f44e211d9d9f9400fb736b17ddc7a649b40a50cd025'
PROTOCOL_SHA='3753d1892a84d992f841b84309420011c7a27c21b1f2f5a774d40f7c7a0035da'
SCORER=Path('/tmp/djai-audiobox-score-20261014.py')

def digest(path,algorithm='sha256'):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,algorithm).hexdigest()

def load(path):return json.loads(path.read_bytes())
def save(path,value):path.write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')

assert not OUT.exists() and shutil.disk_usage('/tmp').free>=500*1024**2
receipt=load(ROOT/'ACQUISITION-V2.json')
assert receipt['status']=='passed_complete_official_archive_checksum_item_rights_pending'
assert receipt['whole_archive_checksum_verified'] is True
assert receipt['archive']==str(ARCHIVE) and receipt['bytes']==1048071792
assert receipt['sha256']==ARCHIVE_SHA and receipt['md5']=='9b4c1eba479ea698995798523eb80999'
assert ARCHIVE.stat().st_size==1048071792 and digest(ARCHIVE)==ARCHIVE_SHA
assert digest(ARCHIVE,'md5')==receipt['md5']
assert digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA
protocol=load(FROZEN/'PROTOCOL-FREEZE.json')
assert protocol['status']=='frozen_before_predictions_requires_root_audio_admission'
assert protocol['predictions_seen'] is False
for name,key in [('ITEM-RIGHTS.json','rights_sha256'),('HUMAN-LABELS.json','human_labels_sha256'),('BLIND-CLIP-INVENTORY.json','blind_inventory_sha256')]:
    assert digest(FROZEN/name)==protocol[key]
rights=load(FROZEN/'ITEM-RIGHTS.json')
eligible={item['trial'] for item in rights['trials'] if item['eligible_for_this_commercial_project_benchmark']}
assert len(eligible)==17 and rights['included_conditions']==136 and rights['excluded_conditions']==104
clips=load(FROZEN/'BLIND-CLIP-INVENTORY.json')['clips']
assert len(clips)==136 and len({item['id'] for item in clips})==136
OUT.mkdir();(OUT/'audio').mkdir();(OUT/'packs').mkdir();(OUT/'requests').mkdir()
source_rows=[];windows=[]
with zipfile.ZipFile(ARCHIVE) as archive:
    for name,expected in [('_license_disclaimer.txt',rights['license_disclaimer_sha256']),('_detailed_license.csv',rights['detailed_license_sha256']),('ODAQ_results.csv',protocol['human_labels_sha256'])]:
        if name=='ODAQ_results.csv':
            continue # Human vote bytes are never read by this preparation/scoring path.
        matches=[item for item in archive.infolist() if Path(item.filename).name==name]
        assert len(matches)==1
        raw=archive.read(matches[0]);assert hashlib.sha256(raw).hexdigest()==expected
        (OUT/name).write_bytes(raw)
    for clip in sorted(clips,key=lambda item:item['id']):
        name=clip['archive_name'];parts=Path(name).parts
        assert len(parts)==4 and parts[:2]==('ODAQ','ODAQ_listening_test') and parts[2] in eligible
        expected=clip['archive_entry'];entry=archive.getinfo(name)
        assert entry.file_size==expected['bytes'] and entry.CRC==expected['crc32']
        assert 0<entry.file_size<=64*1024**2 and not entry.flag_bits&1
        raw=archive.read(entry) # ZIP CRC is checked by the standard reader.
        audio_path=OUT/'audio'/(clip['id']+'.wav');audio_path.write_bytes(raw)
        with sf.SoundFile(io.BytesIO(raw)) as reader:
            assert reader.samplerate in (44100,48000) and reader.channels in (1,2)
            rate,channels,frames=reader.samplerate,reader.channels,reader.frames
            assert .25<=frames/rate<=80
            pcm=reader.read(dtype='float32',always_2d=True)
        assert len(pcm)==frames and np.isfinite(pcm).all()
        if frames<=10*rate:
            starts=[0];length=frames
        else:
            length=10*rate
            starts=list(range(0,frames-length+1,length))
            if starts[-1]!=frames-length:starts.append(frames-length)
        assert 1<=len(starts)<=8
        end=0;covered=0
        for index,start in enumerate(starts):
            last=start+length
            assert start<=end and last<=frames
            covered+=max(0,last-max(end,start));end=max(end,last)
            piece=np.ascontiguousarray(pcm[start:last])
            windows.append({'id':clip['id']+'-w'+str(index),'clip_id':clip['id'],
                'source_path':str(audio_path),'source_sha256':hashlib.sha256(raw).hexdigest(),
                'source_start_frame':start,'source_end_frame':last,'sample_rate_hz':rate,'channels':channels,
                'native_pcm_sha256':hashlib.sha256(piece.tobytes()).hexdigest()})
        assert covered==frames and end==frames
        source_rows.append({'id':clip['id'],'path':str(audio_path),'sha256':hashlib.sha256(raw).hexdigest(),
            'archive_name':name,'crc32':entry.CRC,'sample_rate_hz':rate,'channels':channels,'frames':frames,
            'window_count':len(starts),'covered_frames':covered,'duplicated_window_frames':len(starts)*length-frames,
            'native_pcm_sha256':hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()})
        del pcm,raw
groups={}
for window in windows:groups.setdefault((window['sample_rate_hz'],window['channels']),[]).append(window)
packs=[];mapping=[]
for geometry,group in sorted(groups.items()):
    rate,channels=geometry
    for first in range(0,len(group),8):
        chosen=group[first:first+8]
        pack_id=f'blind-pack-{len(packs):03d}'
        pack_path=OUT/'packs'/(pack_id+'.wav')
        position=0;segments=[]
        with sf.SoundFile(pack_path,'w',samplerate=rate,channels=channels,subtype='FLOAT',format='WAV') as writer:
            for item in chosen:
                with sf.SoundFile(item['source_path']) as reader:
                    reader.seek(item['source_start_frame'])
                    pcm=reader.read(item['source_end_frame']-item['source_start_frame'],dtype='float32',always_2d=True)
                assert hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()==item['native_pcm_sha256']
                writer.write(pcm)
                last=position+len(pcm)
                segments.append({'id':item['id'],'start_seconds':position/rate,'end_seconds':last/rate})
                mapping.append({**item,'pack_id':pack_id,'pack_start_frame':position,'pack_end_frame':last})
                position=last
        with sf.SoundFile(pack_path) as reader:
            assert reader.frames==position and reader.samplerate==rate and reader.channels==channels
            for item in mapping:
                if item['pack_id']!=pack_id:continue
                reader.seek(item['pack_start_frame'])
                pcm=reader.read(item['pack_end_frame']-item['pack_start_frame'],dtype='float32',always_2d=True)
                assert hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()==item['native_pcm_sha256']
        request={'source':str(pack_path),'source_sha256':digest(pack_path),'segments':segments}
        request_path=OUT/'requests'/(pack_id+'.json');save(request_path,request)
        packs.append({'id':pack_id,'path':str(pack_path),'sha256':digest(pack_path),
            'request':str(request_path),'request_sha256':digest(request_path),'frames':position,
            'sample_rate_hz':rate,'channels':channels,'windows':len(chosen)})
assert len({item['id'] for item in mapping})==len(mapping)==len(windows)
assert {item['clip_id'] for item in mapping}=={item['id'] for item in clips}
save(OUT/'WINDOW-MAP.json',{'scope':'Opaque clip/window ids and native clock/PCM identity only; no human labels','windows':mapping})
save(OUT/'PREPARATION.json',{'status':'prepared_license_filtered_full_coverage_blind_audio',
    'archive_sha256':ARCHIVE_SHA,'archive_md5':receipt['md5'],'protocol_sha256':PROTOCOL_SHA,
    'rights_sha256':protocol['rights_sha256'],'whole_archive_checksum_verified':True,
    'excluded_noncommercial_conditions':104,'sources':source_rows,'packs':packs,
    'window_map_sha256':digest(OUT/'WINDOW-MAP.json'),'implementation_sha256':digest(Path(__file__)),
    'inference_performed':False,'professional_qualified':False,
    'pooling':'Equal mean of fixed full10second/end-aligned windows; original short clips use current unpadded loader',
    'changes':'Only FLOAT WAV packaging of exact float32 decoded native windows; no normalization, rate conversion, padding, stem separation or effects'})
assert digest(ARCHIVE)==ARCHIVE_SHA and digest(FROZEN/'PROTOCOL-FREEZE.json')==PROTOCOL_SHA
print(json.dumps({'status':'prepared_license_filtered_full_coverage_blind_audio','clips':len(source_rows),
    'windows':len(windows),'packs':len(packs),'output':str(OUT),'manifest_sha256':digest(OUT/'PREPARATION.json')},indent=2))
