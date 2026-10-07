from copy import deepcopy
import numpy as np
import pytest
import soundfile as sf
from djai.cache import file_hash
from djai.fusion import attach_derived
from djai.contracts import validate_report
from djai.loop_regions import analyze_loop_regions


@pytest.fixture
def evidence(tmp_path,monkeypatch):
    source=tmp_path/'source.wav'
    t=np.arange(88200)/44100
    sf.write(source,np.column_stack([.2*np.sin(2*np.pi*220*t),.1*np.cos(2*np.pi*330*t)]),44100,subtype='FLOAT')
    report={'schema_version':'0.2.0','source':{'sha256':file_hash(source),'duration_seconds':2.},
        'analysis':{'rhythm':{'beats_seconds':[0.,.5,1.,1.5,2.],'bpm':120,'status':'estimated'},
            'structure':{'boundary_candidates':[]},'timbre':{'frames':[]}},'capabilities':[],'evidence':[]}
    monkeypatch.setattr('djai.loop_regions.fingerprint',lambda config:'f'*64)
    return report,analyze_loop_regions(source,report)


def test_loop_attachment_preserves_provenance_and_replaces_same_branch(evidence):
    report,loops=evidence
    attached=attach_derived(report,loop_regions=loops)
    validate_report(attached)
    assert 'loop_regions' not in report['analysis']
    assert attached['evidence'][0]['configuration']['analysis_inputs_sha256']==loops['configuration']['analysis_inputs_sha256']
    assert attached['evidence'][0]['uncertainty_kind']=='uncalibrated_heuristic'
    assert len(attach_derived(attached,loop_regions=loops)['evidence'])==1


@pytest.mark.parametrize('change',['beat','note_branch','lyric_branch'])
def test_loops_cannot_attach_after_analysis_inputs_change(evidence,change):
    report,loops=evidence
    report=deepcopy(report)
    if change=='beat':
        report['analysis']['rhythm']['beats_seconds'][1]=.51
    else:
        key='polyphonic_notes' if change=='note_branch' else 'lyrics'
        report['analysis'][key]={'status':'complete','source_sha256':report['source']['sha256'],
            'duration_seconds':2.,'note_events':[],'windows':[]}
    with pytest.raises(ValueError,match='different analysis inputs'):
        attach_derived(report,loop_regions=loops)


def test_loop_contract_rejects_tampered_sample_endpoint(evidence):
    report,loops=evidence
    loops['candidates'][0]['end_frame']+=1
    with pytest.raises(ValueError,match='samples'):
        attach_derived(report,loop_regions=loops)
