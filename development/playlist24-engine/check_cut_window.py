"""Validate actual saved entry/outro bindings without decoding audio."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import generic_lyrics as G
import labelled_entry as D
import propose_cut as P
import runner as R

def check(alignment,metric,normalization,reference,baseline,output):
    G.require(baseline is None or re.fullmatch('[0-9a-f]{40}',baseline) is not None)
    paths={k:Path(v) for k,v in [('alignment',alignment),('metric',metric),('normalization',normalization),('reference',reference)]}
    watched=[*paths.values(),Path(__file__),Path(P.__file__),Path(D.__file__),Path(R.__file__)]
    before={str(p):G.identity(p) for p in watched}
    a,m,n,reference_doc=(G.read(paths[k]) for k in ('alignment','metric','normalization','reference'))
    inputs={role:n['files'][role]['output_identity'] for role in R.ROLES}
    choice=D.select_main_section(a)
    spec={'policy':'labelled_main_section_entry_v2','section_id':choice['section_id'],**{k:{'path':str(paths[k]),'sha256':before[str(paths[k])]['sha256']} for k in ('alignment','metric','normalization')}}
    grid,cue,entry=D.prepare(spec,inputs,n['common_frames'],grid_builder=R.load_local_grid().build_local_grid)
    baseline_raw=None;old_cut=None;old_proposal=None
    if baseline is not None:
        baseline_raw=subprocess.check_output(['git','show',baseline+':development/playlist24-engine/propose_cut.py'])
        namespace={};exec(compile(baseline_raw,'published_baseline_propose_cut.py','exec'),namespace)
        old_cut,old_proposal=namespace['propose'](a,reference_doc,m)
    new_cut,new_proposal=P.propose(a,reference_doc,m)
    sections=[s for s in a['sections'] if s['label']=='chorus' and s['occurrence']==3];G.require(len(sections)==1)
    section=sections[0];upper=section['unique_neighbor_bounds_frames'][1]
    alignment_pin={'path':str(paths['alignment']),'sha256':before[str(paths['alignment'])]['sha256']}
    if baseline is not None:
        G.require(old_proposal['latest_matched_word_end_frame']>upper and old_cut['cut_frame']>upper)
        try:R.prepare_labelled_outro(dict(old_cut,alignment=alignment_pin),entry,grid,inputs,n['common_frames'])
        except ValueError as error:G.require(str(error)=='labelled_outro_binding_invalid')
        else:raise ValueError('old_outro_window_mismatch_not_reproduced')
    accepted=R.prepare_labelled_outro(dict(new_cut,alignment=alignment_pin),entry,grid,inputs,n['common_frames'])
    last=new_proposal['latest_matched_word_end_frame']
    G.require(new_cut['previous_bar_frame']<last<=new_cut['cut_frame']<upper and accepted['entry_frame']==new_cut['cut_frame'])
    G.require(accepted['last_matched_word_end_frame']==last and all(G.identity(p)==pin for p,pin in before.items()))
    result={'status':'actual_cut_window_old_refused_new_accepted' if baseline is not None else 'actual_render_bindings_validated','baseline':baseline,'baseline_proposer_sha256':hashlib.sha256(baseline_raw).hexdigest() if baseline_raw is not None else None,
        'old_cut':old_cut,'old_proposal':old_proposal,'new_cut':new_cut,'new_proposal':new_proposal,'selected_chorus_upper_frame':upper,
        'entry_cue':cue,'new_consumer_validation':accepted,'input_identities':before,'all_inputs_unchanged':True,
        'audio_decoded':False,'normalization_PCM_replayed':False,'source_section_end_verified':False,'physical_vocal_tail_verified':False,'musical_acceptance':False,'professional_audio_review_passed':False}
    G.save(output,result);return result

def main():
    p=argparse.ArgumentParser()
    for k in ('alignment','metric','normalization','reference','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--baseline');a=p.parse_args();q=check(a.alignment,a.metric,a.normalization,a.reference,a.baseline,a.output)
    print(__import__('json').dumps({'status':q['status']}));return 0
if __name__=='__main__':raise SystemExit(main())
