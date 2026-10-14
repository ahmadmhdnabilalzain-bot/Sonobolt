"""Independent saved-PCM check against retained earlier original-body reference."""
import hashlib
import json
from pathlib import Path
import numpy as np
import soundfile as sf

ROOT=Path('C:/Users/Opera/Projects/DJAI')
OUT=ROOT/'demo-output/right-now-intro-original-v5'
HERE=Path(__file__).resolve().parent
V1=ROOT/'demo-output/right-now-intro'
V4=ROOT/'demo-output/right-now-original-kick-v4'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while chunk:=f.read(1048576):
            h.update(chunk)
    return h.hexdigest()

def local(reference):
    return OUT/Path(reference['path']).name

def equal_spans(a,a_start,b,b_start,count):
    checked=0
    with sf.SoundFile(a) as fa,sf.SoundFile(b) as fb:
        assert fa.samplerate==fb.samplerate==44100
        assert fa.channels==fb.channels==2 and fa.subtype==fb.subtype=='FLOAT'
        fa.seek(a_start);fb.seek(b_start)
        while checked<count:
            size=min(65536,count-checked)
            x=fa.read(size,dtype='float32',always_2d=True)
            y=fb.read(size,dtype='float32',always_2d=True)
            assert len(x)==len(y)==size
            assert np.isfinite(x).all() and np.isfinite(y).all()
            assert np.array_equal(x,y), f'PCM differs near offset {checked}'
            checked+=size
    return checked

def pcm_sha(path,start,count):
    h=hashlib.sha256();done=0
    with sf.SoundFile(path) as f:
        f.seek(start)
        while done<count:
            x=f.read(min(65536,count-done),dtype='float32',always_2d=True)
            assert len(x)>0 and np.isfinite(x).all()
            h.update(x.astype('<f4',copy=False).tobytes());done+=len(x)
    return h.hexdigest()

def main():
    receipt=json.loads((OUT/'RECEIPT.json').read_text())
    old=json.loads((V1/'RECEIPT.json').read_text())
    assert receipt['schema']=='djai.intro-plus-original-v5'
    assert receipt['global_gain']==1
    assert receipt['post_intro_added_kick'] is False
    assert receipt['post_intro_added_bass'] is False
    assert receipt['post_intro_eq'] is False
    assert receipt['post_intro_tempo_warp'] is False
    verified=[]
    for e in receipt['exports']:
        for kind in ('wav','mp3'):
            ref=e[kind];p=local(ref)
            assert p.stat().st_size==ref['bytes'] and sha(p)==ref['sha256']
            verified.append({'name':p.name,'sha256':ref['sha256']})
        info=sf.info(local(e['wav']))
        assert info.frames==e['frames'] and info.samplerate==44100 and info.channels==2 and info.subtype=='FLOAT'
    original_first=local(receipt['first_second_reference'])
    assert sha(original_first)==receipt['first_second_reference']['sha256']
    assert sf.info(original_first).frames==44100
    verified.append({'name':original_first.name,'sha256':sha(original_first)})
    main_audio=local(receipt['exports'][0]['wav'])
    preview=local(receipt['exports'][1]['wav'])
    accepted=local(receipt['exports'][2]['wav'])
    old_intro=V4/'Right Now (Na Na Na) - Original Groove Intro v4.wav'
    assert sha(old_intro)==receipt['source_intro_reference']['sha256']==sha(accepted)
    prefix=receipt['intro_frames'];original_frames=receipt['original_frames']
    assert receipt['original_start_output_frame']==prefix
    assert sf.info(main_audio).frames==prefix+original_frames==receipt['full_frames']
    intro_checked=equal_spans(main_audio,0,old_intro,0,prefix)
    preview_checked=equal_spans(main_audio,0,preview,0,sf.info(preview).frames)
    first_checked=equal_spans(main_audio,prefix,original_first,0,44100)
    old_full=V1/Path(old['exports'][0]['wav']['path']).name
    assert sha(old_full)==old['exports'][0]['wav']['sha256']
    prior_comparison=old['full_body_identity_check']
    source_skip=prior_comparison['comparison_source_start_frame']
    old_body_start=round(old['intro_seconds']*44100)
    count=original_frames-source_skip
    assert count==prior_comparison['compared_frames']
    assert sf.info(old_full).frames==old_body_start+count
    suffix_checked=equal_spans(main_audio,prefix+source_skip,old_full,old_body_start,count)
    body_hash=pcm_sha(main_audio,prefix,original_frames)
    assert body_hash==receipt['source_body_float32_pcm_sha256']==receipt['delivered_body_float32_pcm_sha256']
    report={'status':'passed','files_verified':verified,'intro_pcm_compared_frames':intro_checked,
        'preview_pcm_compared_frames':preview_checked,'first_second_pcm_compared_frames':first_checked,
        'independent_v1_suffix_compared_frames':suffix_checked,'v1_reference_sha256':sha(old_full),
        'original_body_pcm_sha256':body_hash,'intro_frames':prefix,'original_frames':original_frames,
        'full_frames':receipt['full_frames'],'source_and_intro_gain':1,
        'boundaries':['Earlier v1 body serves as independent retained PCM reference after source0.28 seconds.',
            'First second is verified against cloud-retained canonical reference, not independently re-decoded locally.',
            'Hashes and PCM identity do not certify musical junction smoothness or vocal absence in intro.',
            'MP3 payload hashes are checked here; full MP3 decoding is a separate root check.']}
    (HERE/'INDEPENDENT-INTRO-ONLY-REVIEW.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
