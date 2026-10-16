"""Saved metadata controls, not recognition accuracy or genuine model execution."""
import copy
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import pytest

def load(name):
    s=importlib.util.spec_from_file_location('saved_replay_'+name,Path(__file__).with_name(name+'.py'))
    m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
C=load('replay_entry')
def put(p,q):p.write_text(json.dumps(q),encoding='utf8')
def setup(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    frames=14454273;native=15732541
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length',
        'common_frames':frames,'sample_rate_hz':44100,'channels':2,'files':{}}
    for i,role in enumerate(C.ROLES):
        n['files'][role]={'input_identity':{'bytes':100+i,'sha256':str(i+1)*64},
            'output_identity':{'bytes':200+i,'sha256':str(i+1)*64},
            'common_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2}}
    n['files']['source']['native_geometry']={'frames':native,'sample_rate_hz':48000,'channels':2}
    l={'status':'complete','source_sha256':n['files']['vocals']['output_identity']['sha256'],
        'duration_seconds':frames/44100,'source_timeline':{'frames':frames,'sample_rate_hz':44100,'channels':2,'method':'native_decoded_frame_count'},
        'supervision':{'cleanup_complete':True},'windows':[]}
    for start in range(0,330,30):
        end=min(start+30,frames/44100)
        l['windows'].append({'status':'unintelligible_or_uncertain','start_seconds':float(start),'end_seconds':end})
    for index,segment_start,segment_end,start,end,text in [(5,158.32,159.78,159.56,159.81,'take a walk'),(9,270.,275.5,275.3,275.7,'back to home')]:
        l['windows'][index].update(status='transcribed_candidate',segments=[{'status':'estimated',
            'start_seconds':segment_start,'end_seconds':segment_end,'words':[{'text':text,'start_seconds':start,'end_seconds':end}]}])
    ref={'id':36940115,'artistName':'Craig David','trackName':'7 Days','duration':233.,'plainLyrics':'Take a walk\nBack to home'}
    paths={k:tmp_path/(k+'.json') for k in ('lyrics','normalization','reference')}
    for key,q in [('lyrics',l),('normalization',n),('reference',ref)]:put(paths[key],q)
    entry=load('entry_lyrics');monkeypatch.setattr(entry,'tokens',lambda text:text.casefold().split())
    monkeypatch.setattr(C,'entry',lambda:entry)
    return SimpleNamespace(paths=paths,lyrics=l,n=n,ref=ref,entry=entry,out=tmp_path/'out',
        run=lambda:C.replay(paths['lyrics'],paths['normalization'],paths['reference'],tmp_path/'out'))

def test_saved_window_bounded_words_replay_without_changing_raw_estimates(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);before={p:C.identity(p) for p in x.paths.values()};result=x.run()
    anchors=json.loads((x.out/'ENTRY-LEXICAL-ANCHORS.json').read_bytes())
    assert anchors['accepted_token_count']==6 and len(anchors['anchors'])==1
    assert anchors['anchors'][0]['start_seconds']==159.56 and anchors['anchors'][0]['end_seconds']==275.7
    assert anchors['anchors'][0]['maximum_between_word_gap_seconds']>100
    assert all(C.identity(p)==pin for p,pin in before.items())
    assert result['original_source']['sha256']!=result['vocal_common_source']['sha256']
    assert result['status']=='saved_entry_lyrics_replay_partial' and result['transcription_reused'] is True
    assert result['new_transcription_performed'] is result['physical_cue_activation'] is result['chorus_labels_inferred'] is False
    assert result['catalog_timestamps_used'] is False and result['common_PCM_bytes_reverified'] is False

def test_wrong_stem_clock_and_reference_refuse_before_output(tmp_path,monkeypatch):
    for fault in ('stem','clock','reference','native_duration','cleanup'):
        case=tmp_path/fault;case.mkdir();x=setup(case,monkeypatch)
        if fault=='stem':x.lyrics['source_sha256']='f'*64
        elif fault=='clock':x.lyrics['source_timeline']['frames']-=1
        elif fault=='reference':x.ref['id']=3
        elif fault=='native_duration':x.n['files']['source']['native_geometry']['frames']+=48000
        else:x.lyrics['supervision']['cleanup_complete']=False
        for role,q in [('lyrics',x.lyrics),('normalization',x.n),('reference',x.ref)]:put(x.paths[role],q)
        with pytest.raises(ValueError):x.run()
        assert not x.out.exists()

def test_final_input_readback_refuses_mutation_without_publishing_anchors(tmp_path,monkeypatch):
    x=setup(tmp_path,monkeypatch);real=x.entry.match_words
    def changed(*args):
        result=real(*args);x.paths['normalization'].write_bytes(b'changed metadata after matching');return result
    monkeypatch.setattr(x.entry,'match_words',changed)
    with pytest.raises(ValueError):x.run()
    assert not x.out.exists()
