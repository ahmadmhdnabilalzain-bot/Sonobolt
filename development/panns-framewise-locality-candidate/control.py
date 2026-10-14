"""Prepare/freeze the two fixed inputs, then run only with publication authority."""
import argparse
import ast
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile
ROOT=Path(__file__).resolve().parent
V4=Path('/tmp/djai-acoustic-first-voice-benchmark-v4-20261014')
REPO=Path('/tmp/djai-manual-cue-dev-run-20261014/repository')
sys.path.insert(0,str(V4));import common as parent
PYTHON='/workspaces/djai-engine/.venv/bin/python'

def prepare():
    assert not (ROOT/'SOURCE-ID.json').exists() and not (ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json').exists()
    assets=parent.load(ROOT/'SMALL-ASSET-MANIFEST.json')
    parent.verify_freeze();case=V4/'cases/jamendo-964542'
    sep=parent.admitted_artifact(case,'SEPARATION-STAGE.json','separate')
    evidence=parent.admitted_artifact(case,'ACOUSTIC-EVIDENCE.json','panns')
    views={}
    for view in ('original','separated_vocals'):
        row=next(x for x in evidence['observations'] if x['view']==view and x['role']=='before_first_svd')
        assert row['start_frame']==337050 and row['end_frame']==778050 and row['model_input_frames']==320000
        item={key:row[key] for key in ('start_frame','end_frame','decoded_input_sha256','native_pcm_sha256',
                                      'model_input_pcm_sha256','model_input_frames')}
        item['path']=sep['canonical_path'] if view=='original' else next(x['path'] for x in sep['stems'] if x['name']=='vocals')
        views[view]=item
    protocol={'schema':'djai.panns_framewise.law_preceding_two_views.v4','purpose':'posthoc locality diagnostic, not independent heldout qualification',
              'parent_prediction_freeze_sha256':'f00998c8d08aa98d5c723e1dcc71fc84bc6fcd1a8b98e4afb3d832358f2a9e51',
              'recording_family_id':'jamendo:964542','original_recording_sha256':'6ecdd11c9405e24a3340aaa97e3bfa6a05470a2a1c9ed34fe8e7e56f50d05a51',
              'native_rate_hz':44100,'native_full_frames':9934527,'views':views,
              'backends':['functional','official'],'equivalence_atol':1e-6,'equivalence_rtol':1e-5,
              'threads':2,'batch_size':1,'cpu_only':True,'no_grad':True,
              'checkpoint_publisher_md5':'70539c43c18b6a289b3199c503a82c5a','checkpoint_bytes':327428481,
              'runtime_actual_sha256_requires_root_authority':True,
              'acquisition_etag_absent':True,'range_date_headers_support_only_final_md5_binds_bytes':True,
              'limits':{'process_tree_mib':3072,'deadline_seconds':600,'minimum_launch_mib':1536},
              'coarse_step_seconds':.32,'nearest_repeat_ratio':32,'expected_rows':1001,'expected_coarse_rows':31,
              'expected_tail_padding_rows':9,'ten_ms_rows_do_not_establish_ten_ms_onset_accuracy':True,
              'pooling_convolution_context_and_window_boundary_ambiguity':True,
              'classification_threshold':None,'onset_search':False,'manual_labels_used':False,
              'professional_qualified':False,'production_ready':False,'publication_required_before_inference':True}
    parent.save(ROOT/'PROTOCOL.json',protocol)
    names=['acquire_cloud.py','functional.py','worker.py','control.py']
    for name in names:ast.parse((ROOT/name).read_bytes(),filename=name)
    identity={'schema':'djai.panns_framewise.source_identity.v4','status':'frozen_before_inference_requires_publication',
              'source_files_sha256':{name:parent.sha(ROOT/name) for name in names},
              'protocol_sha256':parent.sha(ROOT/'PROTOCOL.json'),'small_asset_manifest_sha256':parent.sha(ROOT/'SMALL-ASSET-MANIFEST.json'),
              'expected_checkpoint_bytes':327428481,'expected_checkpoint_publisher_md5':'70539c43c18b6a289b3199c503a82c5a',
              'parent_runtime_source_freeze_sha256':parent.sha(V4/'SOURCE-FREEZE-V4.json'),
              'dependency_versions':{name:importlib.metadata.version(name) for name in ('torch','torchaudio','numpy','soundfile','librosa','matplotlib')},
              'torchlibrosa_wheel_sha256':assets['assets']['torchlibrosa-0.1.0-py3-none-any.whl']['sha256'],
              'base_environment_changed':False,'model_inference':False}
    parent.save(ROOT/'SOURCE-ID.json',identity)
    from worker import bind
    for view in views:bind(view)
    print(json.dumps({'status':identity['status'],'source_identity_sha256':parent.sha(ROOT/'SOURCE-ID.json'),
                      'protocol_sha256':parent.sha(ROOT/'PROTOCOL.json'),'input_views_verified':2,'model_inference':False},indent=2))

def run():
    identity=parent.load(ROOT/'SOURCE-ID.json');authority=parent.load(ROOT/'ROOT-PUBLICATION-AUTHORIZATION.json')
    assert authority['source_identity_sha256']==parent.sha(ROOT/'SOURCE-ID.json') and authority['protocol_sha256']==parent.sha(ROOT/'PROTOCOL.json')
    assert authority['runtime_asset_manifest_sha256']==parent.sha(ROOT/'ASSET-MANIFEST.json')
    env=dict(os.environ,PYTHONPATH=str(ROOT)+':'+str(REPO/'src'),PYTHONDONTWRITEBYTECODE='1',
             MPLCONFIGDIR=str(ROOT/'matplotlib-cache'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
             OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
    records=[]
    for view in ('original','separated_vocals'):
        for backend in ('functional','official'):
            for name,digest in identity['source_files_sha256'].items():assert parent.sha(ROOT/name)==digest
            folder=ROOT/'execution'/(view+'-'+backend);folder.mkdir(parents=True,exist_ok=False)
            child=[PYTHON,'-B',str(ROOT/'worker.py'),'--view',view,'--backend',backend]
            command=[PYTHON,'-B',str(REPO/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',*child]
            actual=subprocess.run(command,cwd=REPO,env=env,capture_output=True,timeout=650,check=False)
            (folder/'stdout.txt').write_bytes(actual.stdout);(folder/'stderr.txt').write_bytes(actual.stderr)
            receipt=Path(actual.stdout.decode().strip());assert receipt.is_relative_to(REPO/'.runtime/verification') and receipt.name=='result.json'
            guard=parent.load(receipt)
            print(json.dumps({'view':view,'backend':backend,'exit_code':actual.returncode,'guard':str(receipt)}),flush=True)
            assert actual.returncode==0 and guard['status']=='complete' and guard['source_inventory_unchanged'] is True
            assert guard['limits']['deadline_seconds']==600 and guard['limits']['process_tree_mib']==3072
            assert guard['limits']['minimum_launch_mib']==1536
            assert guard['command']==child
            stdout=receipt.parent/'stdout.txt';assert parent.sha(stdout)==guard['stdout_sha256']
            produced=json.loads(stdout.read_text().splitlines()[-1]);output=ROOT/'outputs'/(view+'-'+backend)
            assert produced['result_sha256']==parent.sha(output/'RESULT.json') and produced['raw_output_sha256']==parent.sha(output/'raw.npz')
            record={'view':view,'backend':backend,'guard_receipt_sha256':parent.sha(receipt),
                    'guard_id':receipt.parent.name,'elapsed_seconds':guard['elapsed_seconds'],
                    'peak_rss_mib':guard['peak_process_tree_rss_mib'],'result_sha256':produced['result_sha256'],
                    'raw_output_sha256':produced['raw_output_sha256']}
            parent.save(folder/'RECEIPT.json',record);records.append(record)
    import numpy as np
    comparisons=[];protocol=parent.load(ROOT/'PROTOCOL.json')
    for view in ('original','separated_vocals'):
        with np.load(ROOT/'outputs'/(view+'-functional')/'raw.npz',allow_pickle=False) as first,np.load(ROOT/'outputs'/(view+'-official')/'raw.npz',allow_pickle=False) as second:
            diffs={key:float(np.max(np.abs(first[key]-second[key]))) for key in ('framewise','clipwise','segmentwise')}
            assert all(np.allclose(first[key],second[key],atol=protocol['equivalence_atol'],rtol=protocol['equivalence_rtol']) for key in diffs)
            assert np.array_equal(first['framewise'][:992],np.repeat(first['segmentwise'],32,axis=0))
            assert np.array_equal(first['framewise'][992:],np.repeat(first['segmentwise'][-1:],9,axis=0))
            comparisons.append({'view':view,'max_absolute_differences':diffs,'equivalence_passed':True,
                                'coarse_and_tail_mapping_verified':True})
    parent.save(ROOT/'EQUIVALENCE.json',{'status':'passed_numerical_equivalence_not_detector_qualification',
                'records':records,'comparisons':comparisons,'source_identity_sha256':parent.sha(ROOT/'SOURCE-ID.json'),
                'no_manual_labels_read':True,'no_threshold_or_onset_selected':True,'professional_qualified':False,'production_ready':False})
    print(json.dumps({'status':'passed_numerical_equivalence_not_detector_qualification','sha256':parent.sha(ROOT/'EQUIVALENCE.json')}))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=('prepare','run'));args=parser.parse_args()
    {'prepare':prepare,'run':run}[args.action]()
