"""Publisher-configured inferred decoder hypotheses from fixed retained P arrays."""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import io
import json
import math
import os
import time

RATE=44100
HOP=1024
FPS=RATE/HOP
COMMON={'min_bpm':55.,'max_bpm':215.,'fps':FPS,'transition_lambda':100,'observation_lambda':6,'num_tempi':None,'threshold':.2}
CLAIMS={'inferred_tempo_and_meter_constrained':True,'observed_events':False,'renderer_admission_authority':False,
        'musical_acceptance':False,'professional_qualified':False,'activation':False}

def identity(data):
    return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}

def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n') as f:
        json.dump(value,f,sort_keys=True,indent=2,allow_nan=False);f.write('\n')

def require(value):
    if not value:raise ValueError('official_decoder_binding_invalid')

def local(name):
    path=Path(__file__).with_name(name+'.py');spec=importlib.util.spec_from_file_location('official_retained_'+name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

def joint_probabilities(probabilities):
    """Publisher arithmetic on already-sigmoid P; no epsilon/second sigmoid."""
    import numpy as np
    p=np.asarray(probabilities)
    require(p.dtype==np.float32 and p.ndim==2 and p.shape[1]==2 and len(p)>0)
    require(np.isfinite(p).all() and np.all((p>=0)&(p<=1)))
    # np.zeros default float64 is also the publisher's actual joint-array path.
    return np.concatenate((np.maximum(p[:,0]-p[:,1],np.zeros(p[:,0].shape))[:,None],p[:,1,None]),axis=-1)

def decoder_dependency(DB,config):
    evidence=DB.dependency_evidence()
    from madmom_infer.features import beats
    path=Path(beats.__file__);expected=config['additional_decoder_code']
    require(identity(path.read_bytes())=={k:expected[k] for k in ('bytes','sha256')})
    evidence['pinned_code'][expected['file']]=identity(path.read_bytes())
    evidence['official_publisher_parameters']=dict(COMMON,beats_per_bar=[3,4])
    evidence['original_madmom_binary_equivalence_established']=False
    return evidence

def decode_pair(probabilities):
    from madmom_infer.features.beats import DBNBeatTrackingProcessor
    from madmom_infer.features.downbeats import DBNDownBeatTrackingProcessor
    beat=DBNBeatTrackingProcessor(**COMMON)
    down=DBNDownBeatTrackingProcessor(beats_per_bar=[3,4],**COMMON)
    return beat(probabilities[:,0]),down(joint_probabilities(probabilities))

def decoded_hypotheses(beat_output,down_output,probabilities,frames):
    import numpy as np
    beats=np.asarray(beat_output,dtype=np.float64);rows=np.asarray(down_output,dtype=np.float64)
    require(beats.ndim==1 and np.isfinite(beats).all() and np.all(np.diff(beats)>0))
    require(rows.ndim==2 and rows.shape[1]==2 and np.isfinite(rows).all() and np.all(np.diff(rows[:,0])>0))
    require(np.all(np.isin(rows[:,1],[1,2,3,4])))
    end=frames/RATE
    b=beats[(beats>=0)&(beats<end)];r=rows[(rows[:,0]>=0)&(rows[:,0]<end)]
    down=r[r[:,1]==1,0]
    def support(times,channel):
        result=[]
        for t in times:
            k=int(round(float(t)*FPS));lo=max(0,k-2);hi=min(len(probabilities),k+3)
            result.append({'time_seconds':float(t),'activation_index':k,
                'nearest_retained_probability':float(probabilities[k,channel]) if 0<=k<len(probabilities) else None,
                'maximum_within_two_activation_frames':float(probabilities[lo:hi,channel].max()) if hi>lo else None})
        return result
    return {'schema':'publisher_configured_inferred_decoder_hypotheses_v1',**CLAIMS,
        'sample_rate_hz':RATE,'native_frames':frames,'activation_fps':FPS,'activation_time_origin_seconds':0,
        'STFT_feature_center_clock_used_for_event_output':False,'output_offset_seconds':0,
        'beat_only_decoder':{'parameters':COMMON,'all_returned_seconds':beats.tolist(),'native_seconds':b.tolist(),
            'native_out_of_range_count':int(len(beats)-len(b)),'support':support(b,0)},
        'joint_downbeat_decoder':{'parameters':dict(COMMON,beats_per_bar=[3,4]),'all_returned_time_position_rows':rows.tolist(),
            'native_time_position_rows':r.tolist(),'native_out_of_range_count':int(len(rows)-len(r)),
            'native_downbeats_seconds':down.tolist(),'downbeat_support':support(down,1)},
        'separate_decoders_forced_equal':False,'support_is_uncalibrated_and_not_phase_accuracy':True,
        'regularity_is_imposed_not_independent_accuracy':True}

def hypothetical_replay(hypothesis,mask,rate,frames,strongest,threshold,renderer,replay,source_sha,safe):
    """Mechanistic old predicate continuation; no published renderer grid."""
    outputs=[]
    down=hypothesis['joint_downbeat_decoder']['native_downbeats_seconds']
    associations=(('independent_publisher_beat_and_downbeat_decoders',hypothesis['beat_only_decoder']['native_seconds']),
                  ('joint_decoder_inferred_bar_positions', [row[0] for row in hypothesis['joint_downbeat_decoder']['native_time_position_rows']]))
    for association,beats in associations:
        row={'schema':'nonadmitting_mechanistic_cue_replay_v1','association':association,**CLAIMS,
            'status':'mechanistic_grid_refused','activity_mask_recomputed_from_audio':False,
            'independent_musical_phase_verification':False,'original_failures_waived':False}
        diagnostics=[]
        try:
            report={'status':'complete','source_sha256':source_sha,'analysis':{'rhythm':{'status':'estimated',
                'beats_seconds':beats,'downbeats_seconds':down,'method':'Publisher-configured DBN inferred events; hypothetical only'}}}
            grid=renderer.grid_from_rhythm(report,source_sha,frames,rate,grid_policy='local_observed')
            row['mechanistic_local_observed_function_result']=grid
            row['status']='mechanistic_cue_refused'
            row['mechanistic_cue']=replay(mask,grid,rate,strongest,threshold,frames,diagnostics.append)
            row['status']='mechanistic_cue_returned_nonadmitting'
        except ValueError as error:
            code=error.args[0] if len(error.args)==1 and type(error.args[0]) is str else None
            row['reason_code']=code if code in safe else None;row['exception_type']='ValueError'
        row['refusal_diagnostics']=diagnostics;outputs.append(row)
    return outputs

def original_guard(archive,config,order,W,repo):
    spec=config['original_guards'][str(order)];raw=archive.read(spec['member'])
    require(identity(raw)=={k:spec[k] for k in ('bytes','sha256')});g=json.loads(raw)
    require(g['status']=='complete' and type(g['returncode']) is int and g['returncode']==0 and g['source_inventory_unchanged'] is True)
    require(g['limits']=={'process_tree_mib':3072,'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536})
    command=g['command'];require(command[:3]==['python','-B','development/playlist24-engine/diagnose_demixed.py']
        and command.count('--order')==1 and command[command.index('--order')+1:command.index('--order')+2]==[str(order)])
    require(W.guard_inventory(g['source_hashes_at_launch'])==W.canonical_inventory(repo))
    values=[g.get(k) for k in ('elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib')]
    require(all(type(x) in (int,float) and math.isfinite(x) for x in values)
        and 0<values[0]<=600 and 0<values[1]<=3072 and values[2]>=256)
    directory=spec['member'].rsplit('/',1)[0]
    for side in ('stdout','stderr'):require(identity(archive.read(directory+'/'+side+'.txt'))['sha256']==g[side+'_sha256'])
    return {'guard_identity':identity(raw),'guard_complete_zero_exit':True,'original_canonical_context_bound':True,
        'streams_bound':True,'limits':g['limits']}

def diagnose_retained_decoder(archive_path,work_root,*,order):
    started=time.monotonic();phase='admission';root=Path(work_root).absolute();owned_root=None
    def remaining():
        if time.monotonic()-started>=600:raise ValueError('official_decoder_shared_deadline')
    require(type(order) is int and order in (12,17))
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    require(not root.exists() and not root.is_symlink());root.mkdir(parents=True);owned_root=root.stat().st_dev,root.stat().st_ino
    try:
        import numpy as np
        repo=Path(__file__).resolve().parents[2];config_path=Path(__file__).with_name('OFFICIAL-DECODER-SOURCE.json')
        config=json.loads(config_path.read_bytes());require(config['schema']=='retained_demixed_official_decoder_source_v1' and config['orders']==[12,17])
        code_before={n:identity((repo/n).read_bytes()) for n in config['reused_files']}
        require(code_before==config['reused_files']);config_pin=identity(config_path.read_bytes());self_pin=identity(Path(__file__).read_bytes())
        T,DB,W=(local(n) for n in ('diagnose_demixed_threshold','diagnose_dbn','render_demixed_retained'))
        with DB.offline():
            remaining();archive=T.retained_archive(archive_path,config['diagnostic_actual']);archive_pin=identity(Path(archive_path).read_bytes())
            base=f'_temp/demixed-comparisons/{order}/'
            def read(name):return json.loads(archive.read(base+name))
            inputs,post=read('INPUTS.json'),read('POSTERIOR.json');reference=read('REFERENCE-CUE.json');original=read('DEMIXED-local_observed-CUE.json')
            modules={n:repo/'development/playlist24-engine'/f'{n}.py' for n in ('launch','normalize','diagnose_demixed','runner','batch_render')}
            compatibility=W.renderer_compatibility(post['code_provenance'],{n:identity(p.read_bytes()) for n,p in modules.items()})
            guard=original_guard(archive,config,order,W,repo)
            diagnostic=reference['refusal_diagnostics'][0];mask,rate,frames,strongest,threshold=T.active_mask(diagnostic,inputs)
            require(post['native_frames']==frames and post['native_rate_hz']==rate and post['source_identity']==inputs['files']['source'])
            require(set(inputs['files'])==set(inputs['whole_PCM'])=={'source','vocals','drums','bass','piano','guitar','other'})
            for row in inputs['whole_PCM'].values():
                require(type(row['frames']) is int and row['frames']==frames and type(row['sample_rate_hz']) is int
                    and row['sample_rate_hz']==rate and type(row['channels']) is int and row['channels']==2)
            if original['refusal_diagnostics']:require(original['refusal_diagnostics'][0]['active_window_runs']==diagnostic['active_window_runs'])
            raw=archive.read(base+'PROBABILITIES.npy');require(identity(raw)==post['probabilities_identity'])
            probabilities=np.load(io.BytesIO(raw),allow_pickle=False)
            require(probabilities.dtype==np.float32 and probabilities.shape==((frames+4096)//HOP+1,2))
            joint=joint_probabilities(probabilities)
            renderer=T.load_renderer(repo);replay,cue_ast,continuation_ast=T.mask_cue_function(renderer,modules['runner'].read_bytes())
            phase='dependency';dependency=decoder_dependency(DB,config);remaining()
            provenance={'schema':'retained_publisher_decoder_provenance_v1','order':order,**CLAIMS,
                'actual':config['diagnostic_actual'],'archive_identity':archive_pin,'source_identity':inputs['files']['source'],
                'native_frames':frames,'sample_rate_hz':rate,'all_seven_native_PCM':inputs['whole_PCM'],
                'posterior_identity':identity(archive.read(base+'POSTERIOR.json')),'probabilities_identity':identity(raw),
                'probabilities_float32_sha256':identity(np.asarray(probabilities,dtype='<f4').tobytes())['sha256'],
                'probabilities_already_sigmoid':True,'second_sigmoid_or_epsilon_applied':False,
                'joint_array_dtype':str(joint.dtype),'activation_fps':FPS,'dependency':dependency,'original_guard':guard,
                'original_reference_cue_status':reference['status'],'original_local_cue_status':original['status'],
                'original_local_cue_reason':original.get('reason_code'),'original_reference_cue_reason':reference.get('reason_code'),
                'activity_mask_identity':identity(mask.tobytes()),'activity_mask_from_original_native_vocal_report':True,
                'cue_function_AST':cue_ast,'cue_continuation_AST':continuation_ast,'renderer_compatibility':compatibility,
                'editing_code':code_before,'original_context':post['code_provenance'],'publisher':config['official_publisher']}
            save(root/'DECODER-PROVENANCE.json',provenance);phase='decode';remaining()
            beat_output,down_output=decode_pair(probabilities);remaining()
            hypothesis=decoded_hypotheses(beat_output,down_output,probabilities,frames);save(root/'INFERRED-HYPOTHESES.json',hypothesis)
            phase='hypothetical_replay';outcomes=hypothetical_replay(hypothesis,mask,rate,frames,strongest,threshold,renderer,replay,inputs['files']['source']['sha256'],T.SAFE)
            save(root/'NONADMITTING-CUE-REPLAYS.json',{'order':order,**CLAIMS,'outcomes':outcomes});remaining()
            phase='readback'
            require(identity(Path(archive_path).read_bytes())==archive_pin and identity(config_path.read_bytes())==config_pin and identity(Path(__file__).read_bytes())==self_pin)
            require({n:identity((repo/n).read_bytes()) for n in config['reused_files']}==code_before)
            require(decoder_dependency(DB,config)==dependency)
            require(W.renderer_compatibility(post['code_provenance'],{n:identity(p.read_bytes()) for n,p in modules.items()})==compatibility)
            remaining();result={'schema':'retained_publisher_decoder_diagnostic_v1','status':'official_decoder_diagnostic_complete','order':order,**CLAIMS,
                'provenance_identity':identity((root/'DECODER-PROVENANCE.json').read_bytes()),
                'hypotheses_identity':identity((root/'INFERRED-HYPOTHESES.json').read_bytes()),
                'replays_identity':identity((root/'NONADMITTING-CUE-REPLAYS.json').read_bytes()),
                'outcomes':[{k:x[k] for k in ('association','status')} for x in outcomes],
                'elapsed_seconds':time.monotonic()-started,'audio_reads':0,'inference_calls':0,'provider_requests':0,'model_downloads':0,
                'decoder_mathematics_reimplemented_dependency_not_original_madmom_binary':True}
            save(root/'OFFICIAL-DECODER-RESULT.json',result);archive.close();return result
    except Exception as error:
        failure={'status':'official_decoder_diagnostic_refused','order':order,'phase':phase,'exception_type':type(error).__name__,**CLAIMS,
            'private_exception_content_copied':False}
        if owned_root is not None and root.is_dir() and not root.is_symlink() and (root.stat().st_dev,root.stat().st_ino)==owned_root:
            save(root/'OFFICIAL-DECODER-FAILED.json',failure)
        return failure

def main():
    p=argparse.ArgumentParser();p.add_argument('--archive',required=True,type=Path);p.add_argument('--work-root',required=True,type=Path);p.add_argument('--order',required=True,type=int);a=p.parse_args()
    try:result=diagnose_retained_decoder(a.archive,a.work_root,order=a.order)
    except Exception as error:result={'status':'official_decoder_diagnostic_refused','phase':'admission','exception_type':type(error).__name__,'private_exception_content_copied':False,**CLAIMS}
    print(json.dumps(result,sort_keys=True,allow_nan=False));return 0 if result['status']=='official_decoder_diagnostic_complete' else 1

if __name__=='__main__':raise SystemExit(main())
