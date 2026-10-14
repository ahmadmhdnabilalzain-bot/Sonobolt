"""Prospective arithmetic/packing controls, not natural labels or controller acceptance."""
from copy import deepcopy
from fractions import Fraction
import json
import os
from pathlib import Path

import pytest
from prepare_saved_entries import SavedEntryPreparation, entry_geometries
from residual_voice import encoded, parent_identity
from conditional_adapter import _counted_downbeat_windows


def test_variable_observed_cycles_keep_counts_and_exact_nine_endpoints():
    grid=[i/4 for i in range(50)]
    indices=[0,3,8,11,16,19,24,27,32,35]
    observation={'prediction':{'downbeats_seconds':[grid[j] for j in indices]}}
    rows=_counted_downbeat_windows(observation,grid,0)
    result=entry_geometries({'counted_downbeat_alternatives':rows},0)
    selected=result['selected_geometry']
    assert len(result['all_eight_cycle_alternatives'])==2
    assert selected['observed_pulse_intervals_per_cycle']==[3,5,3,5,3,5,3,5]
    assert selected['canonical_boundary_frames']==[round(Fraction(j,4)*44100) for j in indices[:9]]
    assert selected['meter_verified'] is False and selected['render_authorized'] is False
    assert selected['estimated_canonical_boundary_seconds'][-1]==8
    assert observation['prediction']['downbeats_seconds']==[grid[j] for j in indices]


def test_unaligned_or_short_cycles_abstain_without_filling_boundaries():
    grid=[i/4 for i in range(40)]
    downbeats=[0,1,2,3,4,5,6,7,8.01]
    rows=_counted_downbeat_windows({'prediction':{'downbeats_seconds':downbeats}},grid,1)
    result=entry_geometries({'counted_downbeat_alternatives':rows},1)
    assert result['selected_geometry'] is None and len(result['all_eight_cycle_alternatives'])==1
    assert result['all_eight_cycle_alternatives'][0]['estimated_canonical_boundary_seconds']==downbeats
    short=_counted_downbeat_windows({'prediction':{'downbeats_seconds':downbeats[:8]}},grid,1)
    assert entry_geometries({'counted_downbeat_alternatives':short},1)['selected_geometry'] is None


@pytest.fixture
def packing_subject(tmp_path):
    # Controlled writer lifecycle uses genuine canonical original-file identities.
    # This fixture does not replace or exercise the production branch constructor.
    import numpy as np
    import soundfile as sf
    from djai.automatic_analysis import _queue_file_identity
    class Session:
        def __init__(self):
            self.folder=tmp_path/'output';self.folder.mkdir();self.proofs={};self.callback=None
        def retain(self,path,expected=None):
            path=Path(path);proof=_queue_file_identity(path)
            if path in self.proofs:assert proof==self.proofs[path], 'Original owner changed'
            if expected is not None:assert proof[2]==expected['sha256']
            self.proofs[path]=proof
            return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}
        def pure(self):
            for path,proof in self.proofs.items():assert _queue_file_identity(path)==proof, 'Original owner changed'
        def guard(self):
            if self.callback is not None:self.callback();self.callback=None
            self.pure()
    session=Session();stems=[];components=[]
    for i,name in enumerate(('drums','bass','other')):
        samples=np.column_stack((np.arange(10000,dtype=np.float32)/100000+(i+1)/100,
                                 -np.arange(10000,dtype=np.float32)/200000-(i+1)/100))
        path=tmp_path/(name+'.wav');sf.write(path,samples,44100,subtype='FLOAT')
        stems.append({**session.retain(path),'name':name,'frames':10000,'sample_rate_hz':44100,
                      'channels':2,'time_origin_seconds':0,'normalization_applied':False})
        components.append(samples)
    stems.append({'name':'vocals','path':str(tmp_path/'must-never-be-read-vocals.wav')})
    session.separations=[{'canonical_frames':10000,'stems':stems}]
    session.reports=[{'source':{'sha256':'1'*64}}]
    session.original_voice=[{'source_timeline':{'sample_rate_hz':32000}}]
    session.input_copy={'pair':[{'branches':{'stems':{'artifact_reference':{'sha256':'2'*64}}}}]}
    subject=SavedEntryPreparation.__new__(SavedEntryPreparation)
    subject.session=session;subject.documents=[];subject.document_bytes=encoded([])
    subject.planning={};subject.planning_bytes=encoded({});subject.outputs=[];subject.output_bytes=[]
    subject.observations={'observations':[{}, {'voice_artifact':{'sha256':'3'*64}}]}
    geometry={'canonical_boundary_frames':list(range(100,8101,1000)),
              'estimated_canonical_boundary_seconds':[f/44100 for f in range(100,8101,1000)]}
    return subject,session,geometry,components


def test_actual_component_writer_preserves_all_six_channels_and_canonical_slice(packing_subject):
    import numpy as np
    import soundfile as sf
    subject,session,geometry,components=packing_subject
    entry=subject._pack(0,geometry)
    with sf.SoundFile(entry['asset_reference']['path']) as f:
        assert (f.frames,f.channels,f.samplerate,f.subtype)==(8000,6,44100,'FLOAT')
        actual=f.read(dtype='float32',always_2d=True)
    expected=np.concatenate([x[100:8100] for x in components],axis=1)
    assert np.array_equal(actual,expected)
    assert not np.array_equal(actual,np.concatenate([components[0][100:8100],components[2][100:8100],components[1][100:8100]],axis=1))
    assert entry['canonical_start_frame']==100 and entry['canonical_end_frame']==8100
    assert entry['mixing_cycle_prefixes']['5']==geometry['canonical_boundary_frames'][:6]
    assert entry['native_to_canonical_mapping']['native_boundary_frames'] is None
    assert entry['render_authorized'] is False and entry['vocal_absence_certified'] is False
    session.pure()


def test_late_same_byte_component_replacement_refuses_without_adopting_foreign_owner(packing_subject):
    subject,session,geometry,components=packing_subject
    bass=Path(session.separations[0]['stems'][1]['path']);original=session.proofs[bass]
    def replace():
        replacement=bass.with_name('foreign-bass.wav');replacement.write_bytes(bass.read_bytes());os.replace(replacement,bass)
    session.callback=replace
    with pytest.raises(AssertionError,match='Original owner changed'):subject._pack(0,geometry)
    assert session.proofs[bass]==original
    assert bass.exists() and not (session.folder/'entry-0-eight-observed-cycles-six-channel.wav').exists()
