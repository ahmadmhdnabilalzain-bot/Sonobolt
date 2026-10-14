"""Physical source/canonical clock faults; no media, models or human labels."""
import copy
import numpy as np
import pytest
import soundfile as sf
import subprocess
from native_view import original_view, file_sha, coverage_note


def fixture(tmp_path):
    source = tmp_path/'recording.bin'; source.write_bytes(b'opaque-original-byte-identity')
    canonical = tmp_path/'canonical.wav'
    sf.write(canonical, np.zeros((441,2), dtype=np.float32), 44100, subtype='FLOAT')
    row = {'source_path':str(source),'source_sha256':file_sha(source)}
    sep = {'source_sha256':row['source_sha256'],'canonical_path':str(canonical),'canonical_sha256':file_sha(canonical)}
    clock = {'sample_rate_hz':44100,'channels':2,'frames':441}
    return row, sep, clock


def test_saved_canonical_original_accepted(tmp_path):
    row, sep, clock = fixture(tmp_path)
    view = original_view(row,sep,clock)
    assert view['decoded_input_sha256'] == sep['canonical_sha256']
    assert view['original_recording_sha256'] == row['source_sha256']
    assert view['decoded_input_sha256'] != view['original_recording_sha256']


def test_actual_ffmpeg_float_wave_extensible_matches_native_clock(tmp_path):
    row, sep, clock = fixture(tmp_path)
    ffmpeg_wav = tmp_path/'ffmpeg-canonical.wav'
    subprocess.run(['ffmpeg','-nostdin','-v','error','-i',sep['canonical_path'],
                    '-c:a','pcm_f32le',str(ffmpeg_wav)],check=True,capture_output=True,timeout=10)
    assert sf.info(ffmpeg_wav).format == 'WAVEX' and sf.info(ffmpeg_wav).subtype == 'FLOAT'
    sep['canonical_path']=str(ffmpeg_wav);sep['canonical_sha256']=file_sha(ffmpeg_wav)
    view=original_view(row,sep,clock)
    assert view['native_full_frames']==441 and view['decoded_input_sha256']==file_sha(ffmpeg_wav)


def test_non_wave_container_still_refused(tmp_path):
    row, sep, clock = fixture(tmp_path)
    path=tmp_path/'other.aiff';sf.write(path,np.zeros((441,2)),44100,subtype='FLOAT',format='AIFF')
    sep['canonical_path']=str(path);sep['canonical_sha256']=file_sha(path)
    with pytest.raises(ValueError):original_view(row,sep,clock)


@pytest.mark.parametrize('fault', ['recording_bytes','source_binding','canonical_bytes','canonical_binding',
                                  'rate','channels','frames','subtype'])
def test_physical_and_declared_clock_faults_refused(tmp_path, fault):
    row, sep, clock = fixture(tmp_path)
    if fault == 'recording_bytes':
        with open(row['source_path'],'ab') as stream:stream.write(b'changed')
    elif fault == 'source_binding':sep['source_sha256']='0'*64
    elif fault == 'canonical_bytes':
        with sf.SoundFile(sep['canonical_path'],'r+') as stream:
            stream.seek(440);stream.write(np.array([[.2,.1]],dtype=np.float32))
    elif fault == 'canonical_binding':sep['canonical_sha256']='0'*64
    else:
        sf.write(sep['canonical_path'], np.zeros((440 if fault=='frames' else 441,1 if fault=='channels' else 2)),
                 48000 if fault=='rate' else 44100, subtype='PCM_16' if fault=='subtype' else 'FLOAT')
        sep['canonical_sha256']=file_sha(sep['canonical_path'])
    with pytest.raises(ValueError):original_view(row,sep,clock)


def test_boundary_short_prefix_is_not_claimed_short_full_event():
    full=[{'start_frame':959500,'end_frame':961500}]
    prefix=[{'start_frame':959500,'end_frame':960000}]
    note=coverage_note(full,prefix,rate=8000,frames=1000000)
    assert note['insufficient_in_scope_persistence_of_sustained_full_interval'] is True


def test_real_short_event_retains_transient_status():
    full=[{'start_frame':200,'end_frame':1399}]
    assert coverage_note(full,copy.deepcopy(full),rate=8000,frames=1000000)['insufficient_in_scope_persistence_of_sustained_full_interval'] is False
