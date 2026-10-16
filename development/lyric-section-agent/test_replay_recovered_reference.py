"""Connected retained-evidence controls; cloud execution only, no models or audio."""
import copy
import json
from pathlib import Path
import pytest
import test_labelled_match as T
import replay_recovered_reference as C


def setup(tmp_path,kind='word_boundary_alias'):
    case=tmp_path/'old';rescan=tmp_path/'rescan';(case/'analysis/common').mkdir(parents=True);(case/'transcription/job').mkdir(parents=True);rescan.mkdir()
    opening='sunrise skyline' if kind=='word_boundary_alias' else 'silver dawn lights beyond'
    old=T.descriptor([('chorus' if kind=='word_boundary_alias' else 'verse',1,[opening,'gentle rain follows','another morning opens']),('bridge',1,['bridge anchor']),('chorus',3,['final bright day','last evening'])]);new=copy.deepcopy(old)
    if kind=='word_boundary_alias':T.with_alias(new)
    else:
        line=new['sections'][0]['lines'][0];chunk={'token_start':0,'token_end':3,'token_count':3,'normalized_tokens_sha256':T.digest('silver dawn lights')}
        line['partial_ngrams']=[chunk];old['sections'][0]['lines'][0]['partial_ngrams']=[chunk.copy()]
        line['opening_prefix']={'normalization':'canonical_lyric_tokens_v1','token_count':3,'normalized_tokens_sha256':chunk['normalized_tokens_sha256'],'minimum_later_full_lines':2}
    original={'bytes':99,'sha256':'a'*64};vocal={'bytes':100,'sha256':'b'*64};frames=4410000
    config={'backend':'turbo-int8','language':None,'task':'transcribe','window_seconds':30,'word_timestamps':True,'temperature':0,'beam_size':3,'vocal_gate':.2}
    def write_pipeline(row,folder):
        folder.mkdir(parents=True,exist_ok=True);d=json.loads(row['raw_bytes']);d['configuration']=config;d['model']={'public_model':'toy'};d['vocal_model']={'public_gate':'toy'}
        worker=folder/'lyrics.json';C.G.save(worker,d);journal=folder/'job-status.json';C.G.save(journal,{'status':'complete','cleanup_complete':True,'source_sha256':d['source_sha256'],'result_sha256':C.G.identity(worker)['sha256']})
        pipeline=folder/'pipeline-controlled.json';d['result_path']='Z:/old-run/pipeline-controlled.json';d['supervised_worker_artifact']={'path':'Z:/old-run/lyrics.json','sha256':C.G.identity(worker)['sha256'],'status_path':'Z:/old-run/job-status.json','status_sha256':C.G.identity(journal)['sha256']};C.G.save(pipeline,d)
        row.update(raw_bytes=pipeline.read_bytes(),raw_identity=C.G.identity(pipeline));return pipeline,d
    full=T.analysis([(60,'bridge anchor'),(70,'final bright day'),(72,'last evening')]);fp,fd=write_pipeline(full,case/'transcription/job')
    phrase='sun rise skyline' if kind=='word_boundary_alias' else 'silver dawn lights'
    clip=T.analysis([(1,phrase),(3,'gentle rain follows'),(5,'another morning opens')],offset=220500,kind='clip',name='context-01');cp,cd=write_pipeline(clip,rescan/'transcription-01/job');C.G.save(rescan/'CLIP-01-ASR.json',cd)
    n={'schema':'playlist24-common-rate-admission-v1','status':'seven_common_rate_files_equal_length','common_frames':frames,'sample_rate_hz':44100,'channels':2,'files':{}}
    for role in C.G.ROLES:n['files'][role]={'input_identity':original,'output_identity':vocal,'native_geometry':{'frames':4800000,'sample_rate_hz':48000,'channels':2},'common_geometry':{'frames':frames,'sample_rate_hz':44100,'channels':2}}
    for root in (case,rescan):
        (root/'analysis/common').mkdir(parents=True,exist_ok=True);C.G.save(root/'analysis/common/NORMALIZATION-RESULT.json',n)
    op=tmp_path/'old-reference.json';np=tmp_path/'reference.json';C.G.save(op,old);C.G.save(np,new);old_a=T.run(old,[full]);recovered=T.run(old,[full,clip]);C.G.save(case/'SECTION-ALIGNMENT.json',old_a);C.G.save(rescan/'SECTION-ALIGNMENT.json',recovered)
    q={'order':29,'status':'full_song_ASR_complete_labelled_candidates','original_source':original,'original_native_geometry':n['files']['source']['native_geometry'],'vocal_stem_source':vocal,'shared_native_frames':frames,'sample_rate_hz':44100,'seven_common_identities':{r:vocal for r in C.G.ROLES},'normalization_identity':C.G.identity(case/'analysis/common/NORMALIZATION-RESULT.json'),'section_alignment_identity':C.G.identity(case/'SECTION-ALIGNMENT.json'),'descriptor_identity':C.G.identity(op),'transcription_identity':C.G.identity(fp),'genuine_public_vocal_gate_used':True,'ASR_prompt_supplied':False,'all_observed_inputs_unchanged_before_cleanup':True};C.G.save(case/'GENERIC-LYRICS-RESULT.json',q)
    rq={'status':'labelled_rescan_complete','order':29,'original_source':original,'vocal_stem_source':vocal,'full_ASR_identity':C.G.identity(fp),'reference_identity':C.G.identity(op),'retained_normalization_identity':q['normalization_identity'],'fresh_normalization_identity':C.G.identity(rescan/'analysis/common/NORMALIZATION-RESULT.json'),'analysis_count':2,'selection':{'contexts_frames':[[220500,1543500]],'first_main_already_selected':False},'alternatives':[{'raw_report_identity':C.G.identity(rescan/'CLIP-01-ASR.json'),'clip_identity':clip['source_identity'],'source_offset_frames':220500,'source_end_frame_exclusive':1543500,'source_pcm_clip_exact':True}],'section_alignment_identity':C.G.identity(rescan/'SECTION-ALIGNMENT.json'),'original_full_ASR_unchanged':True,'owned_clips_removed':1,**C.FALSE};C.G.save(rescan/'LABELLED-RESCAN-RESULT.json',rq)
    pins=tmp_path/'pins.json';C.G.save(pins,{'schema':'playlist24-original-source-pins-v1','files':[dict(original,order=29)]})
    return case,rescan,op,np,pins,fp,lambda name:C.replay(case,rescan,op,np,pins,tmp_path/name)


def test_genuine_matcher_alias_and_prefix_replay_full_plus_clip_and_preserve_chorus(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    for kind in ('word_boundary_alias','opening_prefix'):
        root=tmp_path/kind;root.mkdir();case,rescan,old,new,pins,raw,run=setup(root,kind);before=raw.read_bytes();q=run('out')
        assert q['status']=='recovered_reference_replay_complete' and q['selected_main_section']['start_word_interval_frames']==[264600,273420]
        assert q['prior_selected_Chorus3_preserved'] is True and q['all_inputs_unchanged'] is True and raw.read_bytes()==before
        assert q['analysis_count']==2 and q['renderer_activation'] is q['verified_lyric_recovery'] is False
        out=C.G.read(root/'out/SECTION-ALIGNMENT.json');assert out['sections'][2]['selected_candidate']['start_word_interval_seconds']==[70.,70.2]


def test_wrong_original_clip_clock_reference_and_baseline_refuse(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    for fault in ('source','clip','offset','baseline','reference'):
        root=tmp_path/fault;root.mkdir();case,rescan,old,new,pins,raw,run=setup(root)
        if fault=='source':p=case/'GENERIC-LYRICS-RESULT.json';d=C.G.read(p);d['original_source']['sha256']='f'*64; p.write_text(json.dumps(d))
        elif fault=='clip':(rescan/'CLIP-01-ASR.json').write_text('{}')
        elif fault=='offset':p=rescan/'LABELLED-RESCAN-RESULT.json';d=C.G.read(p);d['alternatives'][0]['source_offset_frames']=True;p.write_text(json.dumps(d))
        elif fault=='baseline':p=rescan/'SECTION-ALIGNMENT.json';d=C.G.read(p);d['sections'][0]['unmatched_reference_lines']=[];p.write_text(json.dumps(d));p=rescan/'LABELLED-RESCAN-RESULT.json';d=C.G.read(p);d['section_alignment_identity']=C.G.identity(rescan/'SECTION-ALIGNMENT.json');p.write_text(json.dumps(d))
        else:d=C.G.read(new);d['sections'][0]['label']='verse';new.write_text(json.dumps(d))
        q=run('out');assert q['status']=='recovered_reference_replay_refused' and not(root/'out/SECTION-ALIGNMENT.json').exists()


def test_actual_matcher_result_or_input_mutation_cannot_erase_existing_chorus(tmp_path,monkeypatch):
    for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY'):monkeypatch.delenv(key,raising=False)
    for fault in ('chorus','input'):
        root=tmp_path/fault;root.mkdir();case,rescan,old,new,pins,raw,run=setup(root);actual=C.M.match_labelled;calls=[0]
        def changed(*args,**kwargs):
            result=actual(*args,**kwargs);calls[0]+=1
            if calls[0]==2:
                if fault=='chorus':result['sections'][2]['selected_candidate']=None;result['sections'][2]['status']='unresolved'
                else:raw.write_bytes(b'changed retained public ASR')
            return result
        with monkeypatch.context() as patch:
            patch.setattr(C.M,'match_labelled',changed);q=run('out')
        assert q['status']=='recovered_reference_replay_refused' and not(root/'out/SECTION-ALIGNMENT.json').exists()
        if fault=='input':assert q['phase']=='input_readback'
