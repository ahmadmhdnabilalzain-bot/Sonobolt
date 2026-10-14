"""One guarded, source-bound view and backend; no labels, downloads or cue rule."""
import argparse
import csv
import hashlib
import importlib
import importlib.metadata
import json
from pathlib import Path
import sys
import types
import zipfile
import numpy as np
import soundfile as sf
import torch
import torchaudio
ROOT=Path(__file__).resolve().parent
V4=Path('/tmp/djai-acoustic-first-voice-benchmark-v4-20261014')
sys.path.insert(0,str(V4))
import common as parent
from functional import strict_state,forward

def pcm_sha(array):return hashlib.sha256(np.ascontiguousarray(array).tobytes()).hexdigest()

def bind(view):
    identity=parent.load(ROOT/'SOURCE-ID.json');protocol=parent.load(ROOT/'PROTOCOL.json')
    for name,digest in identity['source_files_sha256'].items():assert parent.sha(ROOT/name)==digest
    assert parent.sha(ROOT/'PROTOCOL.json')==identity['protocol_sha256']
    assert parent.sha(V4/'SOURCE-FREEZE-V4.json')==identity['parent_runtime_source_freeze_sha256']
    for name,version in identity['dependency_versions'].items():assert importlib.metadata.version(name)==version
    assert parent.sha(ROOT/'SMALL-ASSET-MANIFEST.json')==identity['small_asset_manifest_sha256']
    assets=parent.load(ROOT/'SMALL-ASSET-MANIFEST.json')
    for name,item in assets['assets'].items():assert parent.sha(ROOT/'assets'/name)==item['sha256']
    assert parent.sha(V4/'PREDICTION-FREEZE.json')==protocol['parent_prediction_freeze_sha256']
    parent.verify_freeze()
    case=V4/'cases/jamendo-964542'
    separation=parent.admitted_artifact(case,'SEPARATION-STAGE.json','separate')
    assert separation['source_sha256']==protocol['original_recording_sha256']
    assert parent.sha(Path(separation['source']))==protocol['original_recording_sha256']
    evidence=parent.admitted_artifact(case,'ACOUSTIC-EVIDENCE.json','panns')
    clock=parent.admitted_artifact(case,'SOURCE-CLOCK.json','svd')['source_timeline']
    spec=next(x for x in evidence['observations'] if x['view']==view and x['role']=='before_first_svd')
    expected=protocol['views'][view]
    assert spec['start_frame']==337050 and spec['end_frame']==778050
    assert {key:spec[key] for key in expected if key!='path'}=={key:value for key,value in expected.items() if key!='path'}
    path=Path(separation['canonical_path'] if view=='original' else next(x['path'] for x in separation['stems'] if x['name']=='vocals'))
    assert str(path)==expected['path'] and parent.sha(path)==expected['decoded_input_sha256']
    with sf.SoundFile(path) as reader:
        assert reader.format in ('WAV','WAVEX') and reader.subtype=='FLOAT'
        assert reader.samplerate==clock['sample_rate_hz']==44100 and reader.channels==clock['channels']==2
        assert reader.frames==clock['frames']==9934527
        reader.seek(337050);native=reader.read(441000,dtype='float32',always_2d=True)
    assert native.shape==(441000,2) and np.isfinite(native).all() and pcm_sha(native)==expected['native_pcm_sha256']
    mono=native.mean(axis=1,dtype=np.float32)
    model_input=torchaudio.functional.resample(torch.from_numpy(mono),44100,32000).numpy()
    assert model_input.shape==(320000,) and pcm_sha(model_input)==expected['model_input_pcm_sha256']
    return identity,protocol,assets,model_input

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--view',choices=('original','separated_vocals'),required=True)
    parser.add_argument('--backend',choices=('functional','official'),required=True);args=parser.parse_args()
    torch.set_num_threads(2)
    identity,protocol,assets,pcm=bind(args.view)
    authority=parent.load(ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json')
    assert authority['source_identity_sha256']==parent.sha(ROOT/'SOURCE-ID.json')
    assert authority['protocol_sha256']==parent.sha(ROOT/'PROTOCOL.json')
    assert authority['runtime_asset_manifest_sha256']==parent.sha(ROOT/'ASSET-MANIFEST.json')
    runtime_assets=parent.load(ROOT/'ASSET-MANIFEST.json')
    assert runtime_assets['status']=='explicit_assets_acquired_no_inference'
    assert runtime_assets['assets']['checkpoint.pth']['sha256']==authority['checkpoint_sha256']
    commit=authority['published_github_commit'];assert len(commit)==40 and all(x in '0123456789abcdef' for x in commit)
    checkpoint=ROOT/'assets/checkpoint.pth'
    assert checkpoint.stat().st_size==327428481
    assert parent.sha(checkpoint)==authority['checkpoint_sha256']
    with checkpoint.open('rb') as stream:assert hashlib.file_digest(stream,'md5').hexdigest()=='70539c43c18b6a289b3199c503a82c5a'
    zipped=zipfile.is_zipfile(checkpoint)
    loaded=torch.load(checkpoint,map_location='cpu',weights_only=True,mmap=zipped)
    if not isinstance(loaded,dict) or 'model' not in loaded:raise ValueError('Missing tensor model state.')
    state=loaded['model'];strict_state(state)
    if args.backend=='functional':
        result=forward(state,pcm)
    else:
        wheel=ROOT/'assets/torchlibrosa-0.1.0-py3-none-any.whl';sys.path.insert(0,str(wheel))
        package=types.ModuleType('frozen_panns_official');package.__path__=[str(ROOT/'assets/official')]
        sys.modules['frozen_panns_official']=package
        module=importlib.import_module('frozen_panns_official.models')
        model=module.Cnn14_DecisionLevelMax(32000,1024,320,64,50,14000,527,interpolate_mode='nearest')
        model.load_state_dict(state,strict=True);model.eval()
        with torch.inference_mode():raw=model(torch.from_numpy(pcm).unsqueeze(0))
        frame=raw['framewise_output'][0].numpy();clip=raw['clipwise_output'][0].numpy()
        assert frame.shape==(1001,527) and clip.shape==(527,)
        result={'framewise':frame,'clipwise':clip,'segmentwise':frame[::32][:31],
                'geometry':{'spectrogram_frames':1001,'coarse_frames':31,'repeat_ratio':32,
                            'repeated_frames':992,'tail_padding_frames':9,'coarse_step_seconds':.32,
                            'reported_frame_step_seconds':.01,'reported_rows_are_not_10ms_onset_accuracy':True}}
    assert all(np.isfinite(result[key]).all() for key in ('framewise','clipwise','segmentwise'))
    folder=ROOT/'outputs'/(args.view+'-'+args.backend);folder.mkdir(parents=True,exist_ok=False)
    np.savez(folder/'raw.npz',**{key:result[key] for key in ('framewise','clipwise','segmentwise')})
    labels_path=Path('/workspaces/djai-engine/models/panns-cnn6/labels.csv')
    with labels_path.open() as stream:labels=list(csv.DictReader(stream))
    assert [int(row['index']) for row in labels]==list(range(527))
    receipt={'status':'complete_diagnostic_not_cue_approval','view':args.view,'backend':args.backend,
             'source_identity_sha256':parent.sha(ROOT/'SOURCE-ID.json'),'protocol_sha256':parent.sha(ROOT/'PROTOCOL.json'),
             'source_native_start_frame':337050,'source_native_end_frame':778050,'source_native_rate_hz':44100,
             'model_input_pcm_sha256':pcm_sha(pcm),'checkpoint_sha256':authority['checkpoint_sha256'],
             'checkpoint_mmap_used':zipped,'restricted_weights_only':True,'raw_output_sha256':parent.sha(folder/'raw.npz'),
             'labels_sha256':parent.sha(labels_path),'class_order':[row['display_name'] for row in labels],
             'geometry':result['geometry'],'context_and_boundary_padding_limit':True,'threshold_applied':False,
             'manual_ground_truth_read':False,'professional_qualified':False,'production_ready':False}
    parent.save(folder/'RESULT.json',receipt)
    assert bind(args.view)[0]==identity
    assert parent.sha(checkpoint)==authority['checkpoint_sha256']
    print(json.dumps({'status':receipt['status'],'view':args.view,'backend':args.backend,
                     'result_sha256':parent.sha(folder/'RESULT.json'),'raw_output_sha256':receipt['raw_output_sha256']}))

if __name__=='__main__':main()
