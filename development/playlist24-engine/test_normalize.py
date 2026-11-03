"""Cloud-only controls. Synthetic sources and command seams are not audio proof."""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf


loader=importlib.util.spec_from_file_location('common_rate_controls',Path(__file__).with_name('normalize.py'))
N=importlib.util.module_from_spec(loader)
loader.loader.exec_module(N)


def manifest_fixture(root):
    root.mkdir()
    files={}
    for role in N.ROLES:
        path=root/(role+'.mp3')
        path.write_bytes(('explicit synthetic native file '+role).encode())
        files[role]={'path':str(path),**N.identity(path)}
    original=root.parent/(root.name+'-original.mp3')
    original.write_bytes(Path(files['source']['path']).read_bytes())
    value=dict(schema='playlist24-private-saved-stems-v1',order=1,files=files,
        original_source={'path':str(original),**N.identity(original)},
        source_bytes_verified_before_stems=True,sample_clock_decoded_alignment_verified=False)
    path=root/'PRIVATE-SAVED-STEMS.json'
    path.write_text(json.dumps(value),encoding='utf-8')
    return path,value,original


def test_admission_binds_all_seven_native_files_and_separate_preserved_original(tmp_path):
    path,value,original=manifest_fixture(tmp_path/'saved')
    admitted,files,preserved=N.admit(path)
    assert set(files)==set(N.ROLES) and len(set(files.values()))==7
    assert admitted==value and preserved==original.resolve()
    assert all(N.identity(files[role])=={key:value['files'][role][key] for key in ('bytes','sha256')}
               for role in N.ROLES)
    assert N.identity(preserved)==N.identity(files['source'])


def test_admission_refuses_missing_role_unsafe_identity_path_and_changed_original(tmp_path):
    path,value,original=manifest_fixture(tmp_path/'saved')
    variants=[]
    bad=json.loads(json.dumps(value));bad['files'].pop('guitar');variants.append(bad)
    bad=json.loads(json.dumps(value));bad['order']=True;variants.append(bad)
    bad=json.loads(json.dumps(value));bad['files']['bass']['bytes']=True;variants.append(bad)
    bad=json.loads(json.dumps(value));bad['files']['bass']['sha256']='0'*64;variants.append(bad)
    bad=json.loads(json.dumps(value));bad['files']['bass']=dict(bad['files']['drums']);variants.append(bad)
    bad=json.loads(json.dumps(value));bad['sample_clock_decoded_alignment_verified']=True;variants.append(bad)
    for changed in variants:
        path.write_text(json.dumps(changed),encoding='utf-8')
        with pytest.raises(N.NormalizationRefused):N.admit(path)
    path.write_text(json.dumps(value),encoding='utf-8')
    original.write_bytes(b'changed preserved original')
    with pytest.raises(N.NormalizationRefused,match='preserved_original_changed'):N.admit(path)


def decoder_seam(monkeypatch,*,info=None,blocks=None):
    import djai.audio as A
    commands=[]
    monkeypatch.setattr(A,'executable',lambda name:'owned-'+name)
    monkeypatch.setattr(A,'_hidden',lambda:{})
    monkeypatch.setattr(N.subprocess,'run',lambda command,**kwargs:commands.append((command,kwargs)))
    header=info or SimpleNamespace(samplerate=44100,channels=2,subtype='FLOAT',frames=12)
    monkeypatch.setattr(N.sf,'info',lambda path:header)
    values=[np.full((12,2),.125,np.float32)] if blocks is None else blocks
    class Reader:
        def __enter__(self):return self
        def __exit__(self,*args):return False
        def blocks(self,**kwargs):
            assert kwargs==dict(blocksize=65536,dtype='float32',always_2d=True)
            yield from values
    monkeypatch.setattr(N.sf,'SoundFile',lambda path:Reader())
    return commands,values


def test_whole_decode_command_is_entire_first_audio_stereo44100_FLOAT_without_edits(monkeypatch):
    commands,blocks=decoder_seam(monkeypatch)
    result=N.whole_decode(Path('synthetic-native.mp3'),Path('synthetic-common.wav'))
    command,options=commands[0]
    assert command[0]=='owned-ffmpeg' and command[command.index('-i')+1]=='synthetic-native.mp3'
    assert command[command.index('-ar')+1]=='44100' and command[command.index('-ac')+1]=='2'
    assert command[command.index('-c:a')+1]=='pcm_f32le' and command[command.index('-map')+1]=='0:a:0'
    assert command[command.index('-protocol_whitelist')+1]=='file,pipe'
    assert '-n' in command and '-xerror' in command
    for forbidden in ('-t','-to','-ss','-sseof','-af','-filter:a','-filter_complex','-vol','-async'):
        assert forbidden not in command
    assert not any(word in ' '.join(command) for word in ('atrim','apad','loudnorm','acompressor','alimiter','atempo'))
    assert options==dict(capture_output=True,timeout=180,check=True,umask=0o077)
    assert result['PCM_sha256']==hashlib.sha256(np.asarray(blocks[0],dtype='<f4').tobytes()).hexdigest()
    assert result['frames']==12 and result['sample_peak']==.125


def test_whole_decode_refuses_wrong_saved_geometry_and_nonfinite_or_excessive_PCM(monkeypatch):
    for field,value in [('samplerate',48000),('channels',1),('subtype','PCM_16'),('frames',0),('frames',600*44100+1)]:
        fields=dict(samplerate=44100,channels=2,subtype='FLOAT',frames=12);fields[field]=value
        decoder_seam(monkeypatch,info=SimpleNamespace(**fields))
        with pytest.raises(N.NormalizationRefused,match='common_rate_output_geometry_invalid'):
            N.whole_decode(Path('synthetic-native.mp3'),Path('synthetic-common.wav'))
    for value in (float('nan'),float('inf'),1e7):
        decoder_seam(monkeypatch,blocks=[np.full((12,2),value,np.float32)])
        with pytest.raises(N.NormalizationRefused,match='common_rate_output_PCM_invalid'):
            N.whole_decode(Path('synthetic-native.mp3'),Path('synthetic-common.wav'))


def normalization_seam(tmp_path,monkeypatch,*,common_frames=44100,unequal_role=None,native_channels=2,
                       corrupt_native=False,corrupt_original=False):
    # Pure wiring seam: bytes are not MP3 recordings, native decoding and offset
    # estimates are explicitly stubbed, whole outputs are synthetic saved WAVs.
    import djai.audio as A
    manifest,value,original=manifest_fixture(tmp_path/'saved')
    executables={}
    for name in ('ffmpeg','ffprobe'):
        path=tmp_path/('controlled-'+name);path.write_bytes(b'explicit executable identity seam')
        executables[name]=str(path)
    monkeypatch.setattr(A,'executable',lambda name:executables[name])
    native_calls=[];decode_calls=[]
    def native(path,*,expected_sha256):
        native_calls.append((Path(path).stem,expected_sha256))
        assert N.identity(path)['sha256']==expected_sha256
        return dict(source_timeline=dict(method='synthetic native timeline seam',frames=48000,
            sample_rate_hz=48000,channels=native_channels,duration_seconds=1.,container_duration_seconds=1.))
    monkeypatch.setattr(A,'native_decoded_timeline',native)
    def common(path,destination):
        role=Path(path).stem;decode_calls.append(role)
        frames=common_frames+1 if role==unequal_role else common_frames
        samples=np.full((frames,2),.125,np.float32)
        sf.write(destination,samples,44100,subtype='FLOAT')
        if corrupt_native:Path(path).write_bytes(b'changed synthetic native source')
        return dict(frames=frames,sample_rate_hz=44100,channels=2,subtype='FLOAT',
            PCM_sha256=hashlib.sha256(np.asarray(samples,dtype='<f4').tobytes()).hexdigest(),sample_peak=.125)
    monkeypatch.setattr(N,'whole_decode',common)
    def diagnostics(*args):
        if corrupt_original:original.write_bytes(b'changed synthetic preserved original')
        return dict(automatic_shift_applied=False,alignment_established=False,windows=[],software_seam=True)
    monkeypatch.setattr(N,'offset_diagnostics',diagnostics)
    monkeypatch.setattr(N.shutil,'disk_usage',lambda path:SimpleNamespace(free=10**12))
    return manifest,value,original,native_calls,decode_calls


def test_normalize_checks_all_native_hashes_and_emits_exact_five_role_job_without_alignment_claim(tmp_path,monkeypatch):
    manifest,value,original,native_calls,decode_calls=normalization_seam(tmp_path,monkeypatch)
    before={role:N.identity(Path(row['path'])) for role,row in value['files'].items()}
    result=N.normalize(manifest,tmp_path/'common')
    assert [role for role,sha in native_calls]==list(N.ROLES)==decode_calls
    assert all(sha==value['files'][role]['sha256'] for role,sha in native_calls)
    assert result['common_frames']==44100 and result['sample_rate_hz']==44100
    assert result['equal_frame_geometry_verified'] is True and result['sample_alignment_established'] is False
    assert result['gain_compression_limiting_applied'] is False and result['musical_acceptance'] is False
    job=json.loads((tmp_path/'common/PRIVATE-RENDER-JOB.json').read_text())
    assert set(job['inputs'])=={'source','drums','bass','other','vocals'}
    assert all(Path(row['path']).parent==tmp_path/'common' and N.identity(Path(row['path']))['sha256']==row['sha256']
               for row in job['inputs'].values())
    common=json.loads((tmp_path/'common/PRIVATE-COMMON-STEMS.json').read_text())
    assert set(common['files'])==set(N.ROLES) and common['sample_alignment_established'] is False
    assert before=={role:N.identity(Path(row['path'])) for role,row in value['files'].items()}
    assert N.identity(original)==before['source']


def test_rational_48k_to44100_duration_allows_only_one_common_frame_rounding(tmp_path,monkeypatch):
    for index,error in enumerate((-1,1)):
        root=tmp_path/f'rounding-{index}';root.mkdir()
        manifest,value,original,native,decoded=normalization_seam(root,monkeypatch,common_frames=44100+error)
        result=N.normalize(manifest,root/'common')
        for row in result['files'].values():
            assert row['rational_expected_common_frames']==dict(numerator=48000*44100,denominator=48000)
            assert row['rounding_error_common_frames']==error and row['resampling_applied'] is True
    root=tmp_path/'overrun';root.mkdir()
    manifest,*_=normalization_seam(root,monkeypatch,common_frames=44102)
    with pytest.raises(N.NormalizationRefused,match='whole_file_resampled_duration_not_preserved'):
        N.normalize(manifest,root/'common')
    assert not (root/'common/PRIVATE-RENDER-JOB.json').exists()
    assert not (root/'common/NORMALIZATION-RESULT.json').exists()


def test_unequal_common_lengths_refuse_without_cropping_padding_and_retain_actual_role_geometry(tmp_path,monkeypatch):
    manifest,*_=normalization_seam(tmp_path,monkeypatch,unequal_role='vocals')
    with pytest.raises(N.NormalizationRefused,match='unequal_decoded_common_lengths_no_crop_or_padding'):
        N.normalize(manifest,tmp_path/'common')
    source=json.loads((tmp_path/'common/source-GEOMETRY.json').read_text())
    vocals=json.loads((tmp_path/'common/vocals-GEOMETRY.json').read_text())
    assert source['common_geometry']['frames']==44100 and vocals['common_geometry']['frames']==44101
    assert sf.info(tmp_path/'common/source.wav').frames==44100
    assert sf.info(tmp_path/'common/vocals.wav').frames==44101
    assert not (tmp_path/'common/PRIVATE-RENDER-JOB.json').exists()


def test_native_mono_is_not_silently_upmixed_into_accepted_common_stems(tmp_path,monkeypatch):
    manifest,value,original,native,decoded=normalization_seam(tmp_path,monkeypatch,native_channels=1)
    with pytest.raises(N.NormalizationRefused,match='native_source_geometry_unsupported'):
        N.normalize(manifest,tmp_path/'common')
    assert len(native)==1 and decoded==[]
    assert not (tmp_path/'common/NORMALIZATION-RESULT.json').exists()


def test_native_input_change_during_conversion_refuses_before_job_or_acceptance(tmp_path,monkeypatch):
    manifest,*_=normalization_seam(tmp_path,monkeypatch,corrupt_native=True)
    with pytest.raises(N.NormalizationRefused,match='saved_native_input_changed'):
        N.normalize(manifest,tmp_path/'common')
    assert (tmp_path/'common/source-GEOMETRY.json').is_file()
    assert not (tmp_path/'common/PRIVATE-RENDER-JOB.json').exists()
    assert not (tmp_path/'common/NORMALIZATION-RESULT.json').exists()


def test_preserved_original_change_after_all_conversions_refuses_before_job(tmp_path,monkeypatch):
    manifest,value,original,native,decoded=normalization_seam(tmp_path,monkeypatch,corrupt_original=True)
    with pytest.raises(N.NormalizationRefused,match='original_changed_during_normalization'):
        N.normalize(manifest,tmp_path/'common')
    assert decoded==list(N.ROLES)
    assert not (tmp_path/'common/PRIVATE-RENDER-JOB.json').exists()
    assert not (tmp_path/'common/NORMALIZATION-RESULT.json').exists()


def diagnostic_files(root,*,silent=False):
    frames=4000;lag=8
    source=np.zeros((frames,2),np.float32)
    if not silent:
        for index,value in ((40,.125),(200,.25),(777,.0625),(1801,.375),(3100,.1875)):
            source[index]=value
    shifted=np.concatenate((np.zeros((lag,2),np.float32),source[:-lag]))
    paths={}
    for role in N.ROLES:
        path=root/(role+'.wav')
        samples=source if role=='source' else shifted if role=='drums' else np.zeros_like(source)
        sf.write(path,samples,8000,subtype='FLOAT');paths[role]=path
    return paths,frames,lag


def test_lag_is_diagnostic_only_even_when_nonzero_and_all_saved_PCM_remains_unchanged(tmp_path):
    paths,frames,lag=diagnostic_files(tmp_path)
    before={role:N.identity(path) for role,path in paths.items()}
    result=N.offset_diagnostics(paths,frames,8000)
    assert result['automatic_shift_applied'] is result['alignment_established'] is False
    assert len(result['windows'])==1 and result['maximum_windows']==3
    row=result['windows'][0]
    assert row['status']=='measured_heuristic' and row['best_lag_frames']==lag
    assert row['best_correlation']>.99 and row['best_correlation']>row['zero_lag_correlation']
    assert before=={role:N.identity(path) for role,path in paths.items()}


def test_low_energy_lag_is_unavailable_and_never_alignment_acceptance(tmp_path):
    paths,frames,lag=diagnostic_files(tmp_path,silent=True)
    result=N.offset_diagnostics(paths,frames,8000)
    assert result['automatic_shift_applied'] is result['alignment_established'] is False
    assert all(row['status']=='unavailable_low_or_cancelled_mono_energy'
               and row['best_lag_frames'] is row['best_correlation'] is row['zero_lag_correlation'] is None
               for row in result['windows'])
