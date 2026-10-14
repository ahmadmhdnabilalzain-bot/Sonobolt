"""Independent saved PCM preservation and placement checks for the v6 delivery."""
from pathlib import Path
import json,hashlib
import numpy as np
import soundfile as sf
HERE=Path(__file__).resolve().parent
ROOT=Path('C:/Users/Opera/Projects/DJAI/demo-output')
FOLDER=ROOT/'right-now-cue-aligned-v6'
receipt=json.loads((FOLDER/'RECEIPT.json').read_text())
verified=[]
for row in receipt['exports']:
    for kind in ('wav','mp3'):
        ref=row[kind]; p=FOLDER/Path(ref['path']).name
        assert p.stat().st_size==ref['bytes']
        assert hashlib.sha256(p.read_bytes()).hexdigest()==ref['sha256']
        verified.append(p.name)
    info=sf.info(FOLDER/Path(row['wav']['path']).name)
    assert info.samplerate==44100 and info.channels==2 and info.subtype=='FLOAT'
    assert info.frames==row['frames']
full,rate=sf.read(FOLDER/'Right Now (Na Na Na) - Cue Aligned Intro v6.wav',dtype='float32',always_2d=True)
v5,_=sf.read(ROOT/'right-now-intro-original-v5'/'Right Now (Na Na Na) - Accepted Intro and Original Song v5.wav',dtype='float32',always_2d=True)
intro,_=sf.read(ROOT/'right-now-intro-original-v5'/'Right Now (Na Na Na) - Accepted Intro.wav',dtype='float32',always_2d=True)
accepted_v4,_=sf.read(ROOT/'right-now-original-kick-v4'/'Right Now (Na Na Na) - Original Groove Intro v4.wav',dtype='float32',always_2d=True)
v1,_=sf.read(ROOT/'right-now-intro'/'Right Now (Na Na Na) - DJAI 8 Bar Intro Edit.wav',dtype='float32',always_2d=True)
v1r=json.loads((ROOT/'right-now-intro'/'RECEIPT.json').read_text())
original=v5[len(intro):]
cue=receipt['cue_output_frame']; sourcecue=receipt['cue_source_frame']; finalbar=receipt['final_bar_start_frame']
assert cue==613872 and sourcecue==73206 and finalbar==537138
assert cue-sourcecue==receipt['original_start_output_frame']==540666
assert finalbar<receipt['original_start_output_frame']<cue
assert len(full)==cue+len(original)-sourcecue==receipt['full_frames']
assert np.array_equal(full[:finalbar],intro[:finalbar])
assert np.array_equal(full[:finalbar],accepted_v4[:finalbar])
assert np.array_equal(full[cue:],original[sourcecue:])
v1first=round(v1r['intro_seconds']*rate)
v1source=v1r['full_body_identity_check']['comparison_source_start_frame']
v1tail=v1[v1first+sourcecue-v1source:]
assert np.array_equal(full[cue:],v1tail)
tailsha=hashlib.sha256(full[cue:].astype('<f4',copy=False).tobytes()).hexdigest()
assert tailsha==receipt['delivered_body_float32_pcm_sha256']
preview,_=sf.read(FOLDER/'Right Now (Na Na Na) - Opening Preview v6.wav',dtype='float32',always_2d=True)
prepared,_=sf.read(FOLDER/'Right Now (Na Na Na) - Prepared Intro v6.wav',dtype='float32',always_2d=True)
assert np.array_equal(preview,full[:80*rate]) and np.array_equal(prepared,full[:cue])
levels=[]
for start in np.arange(13.4,14.8,.1):
    a,b=round(start*rate),round((start+.1)*rate)
    data={'output_start_seconds':round(float(start),3)}
    for label,audio in [('v5',v5),('v6',full)]:
        x=audio[a:b].astype(float)
        data[label+'_rms_dbfs']=float(20*np.log10(max(1e-12,np.sqrt(np.mean(x*x)))))
        data[label+'_peak']=float(np.max(abs(x)))
    levels.append(data)
v6step=float(np.max(abs(full[cue].astype(float)-full[cue-1].astype(float))))
native_step=float(np.max(abs(original[sourcecue].astype(float)-original[sourcecue-1].astype(float))))
result={'schema':'djai.independent-saved-v6-boundary-review','status':'pass','files_verified':verified,
 'wav_headers_verified':3,'first_seven_bars_exact':True,'first_seven_bars_equal_accepted_v4':True,'prepared_intro_equals_full_prefix':True,'preview_equals_full_first80s':True,
 'entire_postcue_tail_equals_v5_original':True,'entire_postcue_tail_equals_retained_v1_original':True,'postcue_source_frame':sourcecue,
 'postcue_tail_pcm_sha256':tailsha,'source_start_preroll_output_frame':540666,'original_startup_is_before_cue':True,
 'cue_output_seconds':cue/rate,'sourcecue_seconds':sourcecue/rate,'v6_adjacent_cue_sample_jump':v6step,'original_adjacent_cue_sample_jump':native_step,
 'boundary_rms_100ms':levels,'limits':['No subjective audition or certified semantic downbeat.','No independent MP3 full decode; file identities and prior encoder logs are checked here.','No production readiness, generalization, or complete CI claim.']}
(HERE/'DELIVERY-REVIEW.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
