"""Explicit generated-copy controls; synthetic construction, cloud execution only."""
from types import SimpleNamespace

import numpy as np
import pytest

import test_reference_handoff as H
import test_runner as B

R=H.R
D=B.D


def spec(db):
    return {'policy':'generated_outro_copy_gain_v1','gain_db':db}


def construct(db):
    source,vocals,bed,default,effect,rate,kwargs=H.fixture()
    original=bed.copy()
    gained=(bed.astype(np.float64)*10**(db/20)).astype(np.float32)
    actual,_=H.D.assemble_outro(source,vocals,gained,effect,rate,**kwargs)
    return source,vocals,original,gained,actual,default,effect,rate,kwargs


def test_real_construction_gain_binds_original_copy_and_preserves_source_vocal_fx():
    source,vocals,original,bed,actual,default,effect,rate,kwargs=construct(3.)
    before=[x.tobytes() for x in (source,vocals,original,bed,actual,effect)]
    result=R.review_outro(source,vocals,bed,actual,effect,rate,original_bed=original,
        generated_outro_gain=spec(3.),**kwargs)
    assert result['accepted'] is True and result['inputs_unchanged'] is True
    relation=result['generated_outro_gain']
    assert relation['original_bed_identity']==R._identity(original)
    assert relation['gained_bed_identity']==R._identity(bed)
    assert relation['exact_stereo_linked_transform'] is True
    assert relation['maximum_gain_db_engineering_bound']==12.
    assert result['preservation']['vocal_component_gain_before_global']==1.
    assert np.array_equal(actual[:kwargs['previous_bar_frame']],source[:kwargs['previous_bar_frame']])
    entry=kwargs['entry_frame'];overlap=len(source)-entry
    recovered=(actual[entry:entry+overlap].astype(np.float64)-bed[:overlap]).astype(np.float32)
    assert np.allclose(recovered,vocals[entry:],atol=2e-8,rtol=0.)
    assert before==[x.tobytes() for x in (source,vocals,original,bed,actual,effect)]
    assert result['musical_acceptance'] is result['professional_qualified'] is False


@pytest.mark.parametrize('db',[0,1.5,3.,4.5,6.,12])
def test_admitted_gain_boundaries_and_pilot_steps_are_reconstructed(db):
    source,vocals,original,bed,actual,default,effect,rate,kwargs=construct(db)
    result=R.review_outro(source,vocals,bed,actual,effect,rate,original_bed=original,
        generated_outro_gain=spec(db),**kwargs)
    assert result['accepted'] is True
    assert result['generated_outro_gain']['gain_db']==db
    assert result['generated_outro_gain']['bed_bar_offsets_frames']==kwargs['bed_bar_offsets_frames']
    assert result['generated_outro_gain']['reviewed_generated_range_frames']==[kwargs['previous_bar_frame'],len(actual)]


def test_zero_gain_and_absent_option_preserve_default_pcm_and_default_receipt():
    source,vocals,original,bed,actual,default,effect,rate,kwargs=construct(0.)
    assert np.array_equal(bed,original) and np.array_equal(actual,default)
    baseline=R.review_outro(source,vocals,original,default,effect,rate,**kwargs)
    assert baseline['accepted'] is True and 'generated_outro_gain' not in baseline
    assert 'original_bed' not in baseline['identities']
    explicit=R.review_outro(source,vocals,bed,actual,effect,rate,original_bed=original,
        generated_outro_gain=spec(0.),**kwargs)
    assert explicit['accepted'] is True
    assert explicit['reference_PCM_sha256']==baseline['reference_PCM_sha256']


def test_exact_output_from_tampered_or_channel_scaled_bed_cannot_buy_gain_binding():
    source,vocals,original,bed,actual,default,effect,rate,kwargs=construct(3.)
    for wrong in (np.roll(bed,1,axis=0),bed*np.array([1.,.5],np.float32)):
        produced,_=H.D.assemble_outro(source,vocals,wrong,effect,rate,**kwargs)
        # An exact output/bed pair alone passes the old construction oracle.
        assert R.review_outro(source,vocals,wrong,produced,effect,rate,**kwargs)['accepted'] is True
        result=R.review_outro(source,vocals,wrong,produced,effect,rate,original_bed=original,
            generated_outro_gain=spec(3.),**kwargs)
        assert result['accepted'] is False
        assert result['reasons']==['generated_outro_bed_transform_mismatch']


def test_invalid_schema_bounds_and_unpaired_reference_inputs_are_refused_before_work(tmp_path,monkeypatch):
    values=construct(0.)
    source,vocals,original,bed,actual,default,effect,rate,kwargs=values
    bad=[None,{},spec(True),spec(-.01),spec(12.01),spec(float('nan')),
        spec(float('inf')),spec(10**1000),spec('3'),{**spec(3.),'extra':0},
        {'policy':'unknown','gain_db':3.}]
    for index,value in enumerate(bad):
        result=R.review_outro(source,vocals,bed,actual,effect,rate,original_bed=original,
            generated_outro_gain=value,**kwargs)
        assert result['accepted'] is False
        output=tmp_path/f'bad-{index}'
        with pytest.raises(ValueError,match='generated_outro_gain_invalid'):
            D.render_saved({'generated_outro_gain':value},output,review_policy='reference_engineering')
        assert not output.exists()
    for change in ({'original_bed':original},{'generated_outro_gain':spec(0.)}):
        assert R.review_outro(source,vocals,bed,actual,effect,rate,**kwargs,**change)['accepted'] is False
    for extra in ({'labelled_outro':{}},{}):
        output=tmp_path/('labelled' if extra else 'legacy')
        with pytest.raises(ValueError,match='generated_outro_gain_invalid'):
            D.render_saved({'generated_outro_gain':spec(1.5),**extra},output,
                review_policy='reference_engineering' if extra else 'legacy')
        assert not output.exists()


def test_connected_renderer_changes_only_generated_copy_before_one_master(tmp_path,monkeypatch):
    job,arrays,state=B.render_seam(tmp_path,monkeypatch)
    monkeypatch.setattr(D,'load_reference',lambda repo:R)
    before={key:value.tobytes() for key,value in arrays.items()}
    default=D.render_saved(job,tmp_path/'default',review_policy='reference_engineering')
    assert 'generated_outro_gain' not in default
    raw_default=state['masters'][-1]['raw']
    job['generated_outro_gain']=spec(0.)
    zero=D.render_saved(job,tmp_path/'zero',review_policy='reference_engineering')
    assert np.array_equal(raw_default,state['masters'][-1]['raw'])
    job['generated_outro_gain']=spec(3.)
    gained=D.render_saved(job,tmp_path/'gained',review_policy='reference_engineering')
    raw_gained=state['masters'][-1]['raw']
    transition=705600+793800-176400
    entry=705600+882000-176400
    assert np.array_equal(raw_gained[:transition],raw_default[:transition])
    assert np.array_equal(raw_gained[705600:transition],arrays['source'][176400:793800])
    assert not np.array_equal(raw_gained[entry:entry+88200],raw_default[entry:entry+88200])
    assert len(state['masters'])==3
    assert all(x['kwargs']==dict(ceiling_dbfs=-3.,export_mp3=True,normalize_peak=True) for x in state['masters'])
    assert gained['single_uniform_gain_no_compression'] is True
    assert gained['generated_outro_gain']==gained['reference_handoff']['generated_outro_gain']
    assert gained['generated_outro_gain']['source_body_gain_before_global']==1.
    assert gained['cue']==default['cue'] and gained['donor']==default['donor']
    assert gained['outro_effect']==default['outro_effect'] and gained['effect']==default['effect']
    assert gained['outro_selection']==default['outro_selection']
    assert gained['original_body_verified_frames']==default['original_body_verified_frames']==617400
    assert before=={key:value.tobytes() for key,value in arrays.items()}
    # A producer output can be internally correct for the wrong gained copy;
    # the independent original-copy relation must refuse it before any master.
    adapter=D.load_adapter
    def wrong_adapter(repo,name):
        module=adapter(repo,name)
        if name!='mvsep-outro-loop':return module
        def wrong_copy(source,vocals,bed,effect,rate,**kwargs):
            return module.assemble_outro(source,vocals,bed*.5,effect,rate,**kwargs)
        return SimpleNamespace(analyze_tail=module.analyze_tail,
            select_tail_entry=module.select_tail_entry,assemble_outro=wrong_copy)
    monkeypatch.setattr(D,'load_adapter',wrong_adapter)
    with pytest.raises(ValueError,match='pre_master_reference'):
        D.render_saved(job,tmp_path/'tampered',review_policy='reference_engineering')
    assert len(state['masters'])==3
