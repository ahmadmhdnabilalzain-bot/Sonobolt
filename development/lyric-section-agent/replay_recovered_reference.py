"""Replay one researched opening-reference change on retained full and clip ASR."""
import argparse
import copy
import os
from pathlib import Path
import generic_lyrics as G
import labelled_match as M
import labelled_entry as D

FALSE={k:False for k in ('renderer_activation','physical_cue_activation','verified_lyric_recovery','musical_acceptance','professional_audio_review_passed')}
MAIN=('verse','chorus','prechorus','refrain')


def owned(path,root):
    p=Path(path);root=Path(root).absolute();G.require(p.is_file() and not p.is_symlink() and p.resolve(strict=True).is_relative_to(root.resolve(strict=True)))
    G.require(all(not a.is_symlink() for a in (p,*p.parents) if a.is_relative_to(root)));return p


def replay(asr_case,rescan_case,old_reference,reference,expected_sources,output):
    G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    case=Path(asr_case).absolute();rescan=Path(rescan_case).absolute();root=Path(output).absolute()
    G.require(case!=rescan and not root.exists() and not root.is_symlink() and all(not root.resolve().is_relative_to(p.resolve()) for p in (case,rescan)));root.mkdir(parents=True)
    paths={'original_result':case/'GENERIC-LYRICS-RESULT.json','original_alignment':case/'SECTION-ALIGNMENT.json','normalization':case/'analysis/common/NORMALIZATION-RESULT.json','rescan_result':rescan/'LABELLED-RESCAN-RESULT.json','rescan_alignment':rescan/'SECTION-ALIGNMENT.json','fresh_normalization':rescan/'analysis/common/NORMALIZATION-RESULT.json','old_reference':Path(old_reference),'reference':Path(reference),'expected_sources':Path(expected_sources),'replay_code':Path(__file__),'matcher_code':Path(M.__file__),'word_contract_code':Path(M.E.__file__),'selector_code':Path(D.__file__),'identity_helper_code':Path(G.__file__)}
    before={};phase='admission';alignment=None
    def remember(name,path,owner=None):
        if owner is not None:path=owned(path,owner)
        paths[name]=path;before[name]=G.identity(path);return G.read(path)
    def public_report(name,path,owner,pin,source,frames):
        d=remember(name,path,owner);G.require(before[name]==pin and d['status']=='complete' and d['source_sha256']==source['sha256'] and d['supervision']['cleanup_complete'] is True)
        clock=d['source_timeline'];G.require(all(type(clock[k]) is int for k in ('frames','sample_rate_hz','channels')) and clock['frames']==frames and clock['sample_rate_hz']==44100 and clock['channels']==2)
        M.E.accepted_tokens(d,source['sha256'],frames);bind=d['supervised_worker_artifact']
        for field,digest,label in (('path','sha256','worker'),('status_path','status_sha256','journal')):
            filename=Path(bind[field]).name;candidates=[owned(p,owner) for p in Path(owner).rglob(filename)];candidates=[p for p in candidates if G.identity(p)['sha256']==bind[digest]];G.require(len(candidates)==1);remember(name+'_'+label,candidates[0],owner)
        worker=G.read(paths[name+'_worker']);journal=G.read(paths[name+'_journal'])
        G.require(journal['status']=='complete' and journal['cleanup_complete'] is True and journal['source_sha256']==source['sha256'] and journal['result_sha256']==before[name+'_worker']['sha256'])
        G.require(all(d[k]==value for k,value in worker.items() if k!='result_path'));return d
    try:
        for name,path in list(paths.items()):
            if name.startswith('original_') or name=='normalization':owned(path,case)
            elif name.startswith('rescan_') or name=='fresh_normalization':owned(path,rescan)
            before[name]=G.identity(path)
        q,a,n,rq,ra,fresh,old,new,pins=(G.read(paths[name]) for name in ('original_result','original_alignment','normalization','rescan_result','rescan_alignment','fresh_normalization','old_reference','reference','expected_sources'))
        G.require(pins['schema']=='playlist24-original-source-pins-v1' and type(q['order']) is int);rows=[p for p in pins['files'] if type(p['order']) is int and p['order']==q['order']];G.require(len(rows)==1);original={k:rows[0][k] for k in ('bytes','sha256')}
        G.require(q['status']=='full_song_ASR_complete_labelled_candidates' and q['original_source']==original and q['genuine_public_vocal_gate_used'] is True and q['ASR_prompt_supplied'] is False and q['all_observed_inputs_unchanged_before_cleanup'] is True)
        G.require(before['original_alignment']==q['section_alignment_identity'] and before['normalization']==q['normalization_identity'] and before['old_reference']==q['descriptor_identity'])
        frames=q['shared_native_frames'];native=q['original_native_geometry'];vocal=q['vocal_stem_source'];G.require(type(frames) is int and 0<frames<=600*44100 and q['sample_rate_hz']==44100)
        for value in (n,fresh):
            G.require(value['schema']=='playlist24-common-rate-admission-v1' and value['status']=='seven_common_rate_files_equal_length' and type(value['common_frames']) is int and value['common_frames']==frames and value['sample_rate_hz']==44100 and value['channels']==2 and set(value['files'])==set(G.ROLES))
            for role in G.ROLES:
                row=value['files'][role];G.require(row['output_identity']==q['seven_common_identities'][role] and all(type(row['common_geometry'][k]) is int and row['common_geometry'][k]==v for k,v in (('frames',frames),('sample_rate_hz',44100),('channels',2))))
                G.require(all(row[k]==n['files'][role][k] for k in ('input_identity','output_identity','native_geometry','common_geometry')))
        G.require(n['files']['source']['input_identity']==original and n['files']['vocals']['output_identity']==vocal and all(type(native[k]) is int and native[k]>0 and native[k]==n['files']['source']['native_geometry'][k] for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
        original_clock=dict(original,native_frames=native['frames'],sample_rate_hz=native['sample_rate_hz']);vocal_clock=dict(vocal,frames=frames,sample_rate_hz=44100)
        G.require(a['original_source']==ra['original_source']==original_clock and a['vocal_source']==ra['vocal_source']==vocal_clock and a['reference']['descriptor_canonical_sha256']==ra['reference']['descriptor_canonical_sha256']==M.canonical(old))
        G.require(rq['status']=='labelled_rescan_complete' and rq['order']==q['order'] and rq['original_source']==original and rq['vocal_stem_source']==vocal and rq['full_ASR_identity']==q['transcription_identity'] and rq['reference_identity']==before['old_reference'])
        G.require(rq['retained_normalization_identity']==before['normalization'] and rq['fresh_normalization_identity']==before['fresh_normalization'] and rq['section_alignment_identity']==before['rescan_alignment'] and rq['original_full_ASR_unchanged'] is True and all(rq.get(k) is False for k in FALSE))
        matches=[owned(p,case) for p in (case/'transcription').rglob('*.json')];matches=[p for p in matches if G.identity(p)==q['transcription_identity']];G.require(len(matches)==1)
        full=public_report('full_ASR',matches[0],case/'transcription',q['transcription_identity'],vocal,frames);config=full['configuration'];G.require(config['backend']=='turbo-int8' and config['language'] is None and config['window_seconds']==30 and config['word_timestamps'] is True and config['vocal_gate']==.2)
        analyses=[{'id':'full','kind':'full','raw_bytes':paths['full_ASR'].read_bytes(),'raw_identity':before['full_ASR'],'source_identity':vocal,'frames':frames,'offset_frames':0}]
        alternatives=rq['alternatives'];G.require(type(alternatives) is list and 0<len(alternatives)<=5 and rq['analysis_count']==1+len(alternatives) and rq['owned_clips_removed']==len(alternatives) and rq['selection']['first_main_already_selected'] is False)
        spans=[]
        for i,alt in enumerate(alternatives,1):
            start,end=alt['source_offset_frames'],alt['source_end_frame_exclusive'];G.require(type(start) is int and type(end) is int and 0<=start<end<=frames and 5*44100<=end-start<=30*44100 and alt['source_pcm_clip_exact'] is True);spans.append([start,end])
            name=f'clip_{i:02d}';snapshot=rescan/f'CLIP-{i:02d}-ASR.json';d=remember(name,snapshot,rescan);G.require(before[name]==alt['raw_report_identity'])
            folder=rescan/f'transcription-{i:02d}';candidates=[owned(p,folder) for p in folder.rglob(Path(d['result_path']).name)];G.require(len(candidates)==1 and G.read(candidates[0])==d)
            public=public_report(name+'_public',candidates[0],folder,G.identity(candidates[0]),alt['clip_identity'],end-start);G.require(public==d and d['configuration']==config and d['model']==full['model'] and d['vocal_model']==full['vocal_model'])
            analyses.append({'id':f'context-{i:02d}','kind':'clip','raw_bytes':snapshot.read_bytes(),'raw_identity':before[name],'source_identity':alt['clip_identity'],'frames':end-start,'offset_frames':start})
        G.require(len({tuple(s) for s in spans})==len(spans) and rq['selection']['contexts_frames']==spans)
        mains=[s for s in old['sections'] if s['label'] in MAIN];G.require(mains);si=old['sections'].index(mains[0]);first=mains[0]
        phase='reference_delta';reverted=copy.deepcopy(new);line=reverted['sections'][si]['lines'][0];fields=[key for key in ('word_boundary_alias','opening_prefix') if key in line and key not in first['lines'][0]];G.require(len(fields)==1);changed_field=fields[0];change=line.pop(changed_field);G.require(type(change) is dict and reverted==old)
        phase='old_replay';prior=M.match_labelled(old,analyses,original_source=original_clock,vocal_source=vocal_clock);G.require(M.canonical(prior)==M.canonical(ra) and prior['sections'][si]['selected_candidate'] is None and prior['sections'][si]['status']=='unresolved')
        phase='new_replay';alignment=M.match_labelled(new,analyses,original_source=original_clock,vocal_source=vocal_clock);selection=D.select_main_section(alignment);G.require(selection['section_id']==first['section_id'])
        chosen=alignment['sections'][si]['selected_candidate'];G.require(chosen in alignment['sections'][si]['candidates']);opening=chosen['ordered_line_matches'][0];G.require(opening['match_kind']==changed_field)
        phase='preserved_Chorus3';previous=[s for s in prior['sections'] if s['label']=='chorus' and s['occurrence']==3 and s['selected_candidate'] is not None]
        for s in previous:
            current=[v for v in alignment['sections'] if v['section_id']==s['section_id']];G.require(len(current)==1 and current[0]['selected_candidate'] is not None and current[0]['selected_candidate']['start_word_interval_frames']==s['selected_candidate']['start_word_interval_frames'])
        result={'status':'recovered_reference_replay_complete','order':q['order'],'original_source':original_clock,'vocal_stem_source':vocal_clock,'reference_change_field':changed_field,'analysis_count':len(analyses),'selected_main_section':selection,'selected_opening_proofs':chosen['proofs'],'prior_selected_Chorus3_preserved':True,'prior_selected_Chorus3_count':len(previous),'old_reference_identity':before['old_reference'],'reference_identity':before['reference'],'input_identities':before,**FALSE}
    except Exception as error:result={'status':'recovered_reference_replay_refused','phase':phase,'exception_type':type(error).__name__,**FALSE}
    try:G.require(all(G.identity(paths[name])==pin for name,pin in before.items()));unchanged=True
    except Exception:unchanged=False;result={'status':'recovered_reference_replay_refused','phase':'input_readback',**FALSE}
    if result['status']=='recovered_reference_replay_complete':G.save(root/'SECTION-ALIGNMENT.json',alignment);result['section_alignment_identity']=G.identity(root/'SECTION-ALIGNMENT.json')
    result['all_inputs_unchanged']=unchanged;G.save(root/'REPLAY-RESULT.json',result);return result


def main():
    p=argparse.ArgumentParser()
    for name in ('asr-case','rescan-case','old-reference','reference','expected-sources','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();q=replay(a.asr_case,a.rescan_case,a.old_reference,a.reference,a.expected_sources,a.output);print(__import__('json').dumps({'status':q['status']}));return 0 if q['status']=='recovered_reference_replay_complete' else 2
if __name__=='__main__':raise SystemExit(main())
