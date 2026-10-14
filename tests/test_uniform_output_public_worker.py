"""Connected public request -> supervised renderer -> saved gain-equivalent body."""
import hashlib
from pathlib import Path
import numpy as np
import pytest
import soundfile as sf
from test_uniform_output_headroom import _packet
from djai.intro_preparation import prepare_intro


def test_public_uniform_policy_uses_supervised_worker_and_preserves_body_transform(tmp_path):
    source,separation,grid=_packet(tmp_path,hot=True)
    original,rate=sf.read(source,dtype='float32',always_2d=True)
    identity=hashlib.sha256(source.read_bytes()).hexdigest()
    result=prepare_intro(source,tmp_path/'public-output',separation_path=separation,
                         grid_path=grid,cue_policy='opening',headroom_policy='uniform_output_gain')
    assert result['preparation_status']=='prepared_experimental'
    assert result['supervision']['cleanup_complete'] is True
    assert result['headroom_policy']=='uniform_output_gain'
    gain=result['verification']['body_gain_linear']
    assert 0<gain<1
    with sf.SoundFile(result['audio']['full']) as saved:
        saved.seek(result['cue_output_frame'])
        body=saved.read(dtype='float32',always_2d=True)
    expected=(original[result['cue_source_frame']:].astype(np.float64)*gain).astype(np.float32)
    np.testing.assert_array_equal(body,expected)
    assert result['verification']['body_uniform_gain_equivalence'] is True
    assert result['output_loudness']['true_peak_dbfs']<=-1.15
    assert hashlib.sha256(source.read_bytes()).hexdigest()==identity


def test_public_unknown_headroom_policy_refuses_before_creating_job(tmp_path):
    source,separation,grid=_packet(tmp_path,hot=False)
    output=tmp_path/'should-not-exist'
    with pytest.raises(ValueError,match='headroom policy'):
        prepare_intro(source,output,separation_path=separation,grid_path=grid,
                      cue_policy='opening',headroom_policy='unbounded_boost')
    assert not output.exists()
