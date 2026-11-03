"""Replay one explicitly researched opening alias on unchanged retained ASR."""
import argparse
import copy
import os
from pathlib import Path
import labelled_match as M
import generic_lyrics as G
from generic_lyrics import identity,read,save,require

FALSE={'renderer_activation':False,'physical_cue_activation':False,'verified_lyric_recovery':False,'musical_acceptance':False,'professional_audio_review_passed':False}
def replay(asr_case,old_reference,reference,output,expected_sources):
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    case=Path(asr_case).absolute();root=Path(output).absolute();require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(case.resolve()));root.mkdir(parents=True)
    paths={'old_result':case/'GENERIC-LYRICS-RESULT.json','old_alignment':case/'SECTION-ALIGNMENT.json','normalization':case/'analysis/common/NORMALIZATION-RESULT.json','old_reference':Path(old_reference),'reference':Path(reference),'expected_sources':Path(expected_sources),'replay_source':Path(__file__),'matcher_source':Path(M.__file__),'word_contract_source':Path(M.E.__file__),'identity_helpers_source':Path(G.__file__)};before={};phase='admission';alignment=None
    try:
        before={k:identity(p) for k,p in paths.items()};q,a,n,old,new,pins=(read(paths[k]) for k in ('old_result','old_alignment','normalization','old_reference','reference','expected_sources'))
        require(pins['schema']=='playlist24-original-source-pins-v1' and type(q['order']) is int);rows=[r for r in pins['files'] if r['order']==q['order']];require(len(rows)==1);original={k:rows[0][k] for k in ('bytes','sha256')}
        require(q['status']=='full_song_ASR_complete_labelled_candidates' and q['original_source']==original and q['genuine_public_vocal_gate_used'] is True and q['ASR_prompt_supplied'] is False and q['all_observed_inputs_unchanged_before_cleanup'] is True)
        require(before['old_alignment']==q['section_alignment_identity'] and before['normalization']==q['normalization_identity'] and before['old_reference']==q['descriptor_identity'])
        require(n['schema']=='playlist24-common-rate-admission-v1' and n['status']=='seven_common_rate_files_equal_length' and n['files']['source']['input_identity']==original)
        frames=q['shared_native_frames'];native=q['original_native_geometry'];vocal=q['vocal_stem_source'];require(type(frames) is int and 0<frames<=600*44100 and n['common_frames']==frames and q['sample_rate_hz']==n['sample_rate_hz']==44100 and n['channels']==2)
        require(n['files']['vocals']['output_identity']==vocal and all(type(native[k]) is int and native[k]>0 and native[k]==n['files']['source']['native_geometry'][k] for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
        original_clock=dict(original,native_frames=native['frames'],sample_rate_hz=native['sample_rate_hz']);vocal_clock=dict(vocal,frames=frames,sample_rate_hz=44100)
        require(a['original_source']==original_clock and a['vocal_source']==vocal_clock and a['reference']['descriptor_canonical_sha256']==M.canonical(old))
        raw_paths=[p for p in (case/'transcription').rglob('*.json') if not p.is_symlink() and p.resolve(strict=True).is_relative_to(case.resolve()) and identity(p)==q['transcription_identity']];require(len(raw_paths)==1);paths['raw_ASR']=raw_paths[0];before['raw_ASR']=identity(raw_paths[0]);body=raw_paths[0].read_bytes()
        main=[s for s in old['sections'] if s['label'] in ('verse','chorus','prechorus','refrain')];require(main and main[0]['label']=='verse');first=main[0];si=old['sections'].index(first)
        phase='descriptor_delta';reverted=copy.deepcopy(new);alias=reverted['sections'][si]['lines'][0].pop('word_boundary_alias');require(reverted==old and type(alias) is dict and 'word_boundary_alias' not in first['lines'][0])
        analyses=[{'id':'full','kind':'full','raw_bytes':body,'raw_identity':before['raw_ASR'],'source_identity':vocal,'frames':frames,'offset_frames':0}]
        phase='old_replay';prior=M.match_labelled(old,analyses,original_source=original_clock,vocal_source=vocal_clock);require(M.canonical(prior)==M.canonical(a));old_first=prior['sections'][si];require(old_first['section_id']==first['section_id'] and old_first['status']=='unresolved' and old_first['selected_candidate'] is None)
        phase='alias_replay';alignment=M.match_labelled(new,analyses,original_source=original_clock,vocal_source=vocal_clock);section=alignment['sections'][si];chosen=section['selected_candidate'];require(section['section_id']==first['section_id'] and section['status']=='estimated' and chosen in section['candidates'])
        require(chosen['opening_uses_word_boundary_alias'] is True and chosen['alias_opening_has_later_canonical_full_line_support'] is True)
        start=chosen['start_word_interval_frames'];require(all(s is section or s['selected_candidate'] is None or s['selected_candidate']['start_word_interval_frames'][0]>start[0] for s in alignment['sections'] if s['label'] in ('verse','chorus','prechorus','refrain')))
        words=M.E.accepted_tokens(read(paths['raw_ASR']),vocal['sha256'],frames)
        for proof in chosen['proofs']:
            lo,hi=proof['accepted_token_range'];require(proof['raw_report_identity']==before['raw_ASR'] and 0<=lo<hi<=len(words) and start==[round(words[lo][1]*44100),round(words[lo][2]*44100)])
        result={'status':'word_boundary_replay_complete','order':q['order'],'original_source':original_clock,'vocal_stem_source':vocal_clock,'old_first_main_status':'unresolved','selected_main_section':{'section_id':section['section_id'],'label':section['label'],'occurrence':section['occurrence'],'start_word_interval_frames':start,'ordered_line_matches':chosen['ordered_line_matches']},'old_reference_identity':before['old_reference'],'reference_identity':before['reference'],'input_identities':before,**FALSE}
    except Exception as error:result={'status':'word_boundary_replay_refused','phase':phase,'exception_type':type(error).__name__,**FALSE}
    try:require(all(identity(paths[k])==pin for k,pin in before.items()));unchanged=True
    except Exception:unchanged=False;result={'status':'word_boundary_replay_refused','phase':'input_readback',**FALSE}
    if result['status']=='word_boundary_replay_complete':save(root/'SECTION-ALIGNMENT.json',alignment);result['section_alignment_identity']=identity(root/'SECTION-ALIGNMENT.json')
    result['all_inputs_unchanged']=unchanged;save(root/'REPLAY-RESULT.json',result);return result
def main():
    p=argparse.ArgumentParser()
    for name in ('asr-case','old-reference','reference','output','expected-sources'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();q=replay(a.asr_case,a.old_reference,a.reference,a.output,a.expected_sources);print(__import__('json').dumps({'status':q['status']}));return 0 if q['status']=='word_boundary_replay_complete' else 2
if __name__=='__main__':raise SystemExit(main())
