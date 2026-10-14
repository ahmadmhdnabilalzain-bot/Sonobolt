"""Represent exact ten-second native windows without a float-duration overshoot."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path

ROOT=Path('/tmp/djai-odaq-quality-reference-20261014')
PREP=ROOT/'audio-prepared-v1'
OUT=ROOT/'request-clock-successor-v3'
SCORER=Path('/tmp/djai-odaq-blind-score.py')
assert not OUT.exists();OUT.mkdir();(OUT/'requests').mkdir()
digest=lambda path:hashlib.file_digest(path.open('rb'),'sha256').hexdigest()
assert digest(SCORER)=='ea82ec4141c39d4a935ea907b8e47e2d169cbd7defdbb0e30075e4b7b0df0150'
spec=importlib.util.spec_from_file_location('unchanged_odaq_request_contract',SCORER)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
preparation=json.loads((PREP/'PREPARATION.json').read_bytes())
assert digest(PREP/'PREPARATION.json')=='c92ffd2556268abdf4abdc9a11611c0ee67269a9e7ddb7cb8ff648d6f60c4cf7'
packs=[];changes=[]
for original in preparation['packs']:
    request=json.loads(Path(original['request']).read_bytes())
    assert digest(Path(original['request']))==original['request_sha256']
    rate=original['sample_rate_hz']
    altered=[]
    for segment in request['segments']:
        before_start=segment['start_seconds'];before_end=segment['end_seconds']
        start_frame=round(before_start*rate);end_frame=round(before_end*rate)
        assert 0<end_frame-start_frame<=10*rate
        attempts=0
        while segment['end_seconds']-segment['start_seconds']>10:
            segment['end_seconds']=math.nextafter(segment['end_seconds'],segment['start_seconds'])
            attempts+=1;assert attempts<=4
        assert round(segment['start_seconds']*rate)==start_frame
        assert round(segment['end_seconds']*rate)==end_frame
        if attempts:
            altered.append({'id':segment['id'],'before_start_seconds':before_start,'before_end_seconds':before_end,
                'before_float_duration_seconds':before_end-before_start,'after_end_seconds':segment['end_seconds'],
                'after_float_duration_seconds':segment['end_seconds']-segment['start_seconds'],
                'start_frame':start_frame,'end_frame':end_frame,'nextafter_steps':attempts,
                'native_frames_unchanged':True})
    module.validate_request(request)
    path=OUT/'requests'/(original['id']+'.json')
    path.write_text(json.dumps(request,indent=2,sort_keys=True,allow_nan=False)+'\n')
    pack={**original,'request':str(path),'request_sha256':digest(path),
        'predecessor_request':original['request'],'predecessor_request_sha256':original['request_sha256']}
    packs.append(pack)
    if altered:changes.append({'pack_id':original['id'],'segments':altered})
assert 1<=len(changes)<=len(packs)
record={'status':'exact_native_frame_request_clock_successor',
    'preparation_sha256':digest(PREP/'PREPARATION.json'),'scorer_sha256':digest(SCORER),
    'protocol_sha256':'3753d1892a84d992f841b84309420011c7a27c21b1f2f5a774d40f7c7a0035da',
    'packs':packs,'changed_clock_metadata':changes,'audio_modified':False,'native_frames_changed':False,
    'guard_or_scorer_bound_weakened':False,'model_changed':False,'human_labels_read':False,
    'implementation_sha256':digest(Path(__file__)),'professional_qualified':False,
    'scope':'Smallest float64 end-point adjustment that keeps exactly the same rounded native end frame and satisfies the unchanged<=10second request validator. Preserve old requests/failures; fresh guards for repaired requests.'}
(OUT/'REQUEST-CLOCK-SUCCESSOR.json').write_text(json.dumps(record,indent=2,sort_keys=True)+'\n')
print(json.dumps({'status':record['status'],'changed_packs':[item['pack_id'] for item in changes],
    'metadata_sha256':digest(OUT/'REQUEST-CLOCK-SUCCESSOR.json'),'audio_modified':False},indent=2))
