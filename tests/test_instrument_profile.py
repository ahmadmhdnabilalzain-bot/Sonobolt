from copy import deepcopy
import json
from pathlib import Path
import pytest
from djai.audio import ROOT
from djai.instrument_profile import apply_instrument_profile,profile_identity

@pytest.fixture
def profile():return json.loads((ROOT/'profiles/openmic20-experimental.json').read_text(encoding='utf-8'))
def worker(p,duration=10):
    windows=[];start=0
    while start<duration:
        windows.append({'start_seconds':start,'end_seconds':min(start+10,duration),'class_scores':[.2]*527});start+=10
    return {'status':'complete','source_sha256':'a'*64,'duration_seconds':duration,'analysis':{'model':deepcopy(p['model']),'vocabulary':deepcopy(p['vocabulary']),'window_seconds':10,'intervals':windows}}

@pytest.mark.parametrize('name',[None,'',42])
def test_invalid_profile_name_is_a_validation_error(profile,name):
    w=worker(profile)
    profile['name']=name
    profile['profile_sha256']=profile_identity(profile)
    with pytest.raises(ValueError,match='name'):apply_instrument_profile(w,profile)

def test_exact_boundary_and_unknown_tail(profile):
    w=worker(profile,12);before=deepcopy(w)
    i=profile['mapping']['accordion'][0]['index'];w['analysis']['intervals'][0]['class_scores'][i]=profile['thresholds']['accordion']
    before=deepcopy(w);r=apply_instrument_profile(w,profile)
    assert r['windows'][0]['classes']['accordion']['decision']=='above_threshold'
    assert r['windows'][1]['status']=='unsupported_duration'
    assert all(c['decision']=='unknown' for c in r['windows'][1]['classes'].values())
    assert w==before


def test_duration_bounds_and_below_not_absence(profile):
    w=worker(profile,1200)
    for row in w['analysis']['intervals']:row['class_scores']=[0.]*527
    r=apply_instrument_profile(w,profile)
    assert len(r['windows'])==120 and r['windows'][0]['classes']['voice']['decision']=='below_threshold'
    w['duration_seconds']=1200.1
    with pytest.raises(ValueError):apply_instrument_profile(w,profile)

@pytest.mark.parametrize('change',['gap','nan','short','context','model','vocab','source','incomplete'])
def test_reject_malformed_worker(profile,change):
    w=worker(profile)
    if change=='gap':w['analysis']['intervals'][0]['start_seconds']=.1
    elif change=='nan':w['analysis']['intervals'][0]['class_scores'][0]=float('nan')
    elif change=='short':w['analysis']['intervals'][0]['class_scores']=[0.]*526
    elif change=='context':w['analysis']['window_seconds']=2
    elif change=='model':w['analysis']['model']['assets']['checkpoint.pth']['sha256']='b'*64
    elif change=='vocab':w['analysis']['vocabulary'][0]['label']='other'
    elif change=='source':w['source_sha256']='bad'
    elif change=='incomplete':w['status']='failed'
    with pytest.raises(ValueError):apply_instrument_profile(w,profile)


def test_profile_mutation_and_bad_mapping(profile):
    w=worker(profile);profile['thresholds']['voice']=.99
    with pytest.raises(ValueError,match='identity'):apply_instrument_profile(w,profile)
    profile['mapping']['voice'][0]['index']=999;profile['profile_sha256']=profile_identity(profile)
    with pytest.raises(ValueError,match='Mapping'):apply_instrument_profile(w,profile)


def test_unknown_short_only(profile):
    r=apply_instrument_profile(worker(profile,.5),profile)
    assert r['windows'][0]['status']=='unsupported_duration'
    with pytest.raises(ValueError):apply_instrument_profile({},None)
