"""Generic explicit labelled-main/third-chorus candidate renderer, no EOF fallback."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import time
import generic_lyrics as G

FALSE={'musical_acceptance':False,'professional_audio_review_passed':False,'source_section_end_verified':False,'physical_vocal_tail_verified':False}
def canonical(q):return hashlib.sha256(json.dumps(q,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def local(name):
    G.require(name in ('launch','normalize','batch_render','runner','labelled_entry','propose_cut','render_labelled'))
    p=Path(__file__).with_name(name+'.py');s=importlib.util.spec_from_file_location('generic_render_'+name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def render_saved_order(artifact_root,expected_sources_path,alignment_path,metric_path,normalization_path,reference_path,work_root,*,order,pickup_release=False):
    started=time.monotonic();G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    G.require(type(pickup_release) is bool);G.require(type(order) is int and 1<=order<=30);pins=G.read(expected_sources_path);G.require(pins.get('schema')=='playlist24-original-source-pins-v1')
    rows=pins['files'];orders=[r['order'] for r in rows];G.require(all(type(n) is int and n>0 for n in orders) and len(set(orders))==len(orders))
    selected=[r for r in rows if r['order']==order];G.require(len(selected)==1);original={k:selected[0][k] for k in ('bytes','sha256')}
    paths={k:Path(v).absolute() for k,v in [('alignment',alignment_path),('metric',metric_path),('normalization',normalization_path),('reference',reference_path)]}
    docs={k:G.read(p) for k,p in paths.items()};a,m,n,reference=(docs[k] for k in ('alignment','metric','normalization','reference'))
    L,N,B,R,D,P,T=(local(name) for name in ('launch','normalize','batch_render','runner','labelled_entry','propose_cut','render_labelled'))
    before={p:G.identity(p) for p in (Path(expected_sources_path),Path(__file__),Path(G.__file__),*paths.values(),*(Path(module.__file__) for module in (L,N,B,R,D,P,T)))}
    root=Path(work_root).absolute();G.require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(Path(artifact_root).resolve()));root.mkdir(parents=True)
    outcome=None;phase='source_binding';unchanged=False;removed=[];exports={}
    def remaining():G.require(time.monotonic()-started<600)
    def refusal(where,error=None):return {'status':'generic_render_refused','order':order,'expected_original_source':original,'phase':where,'exception_type':None if error is None else type(error).__name__,**FALSE}
    try:
        G.require({k:a['original_source'][k] for k in ('bytes','sha256')}==original and m['original_source_identity']==original and n['files']['source']['input_identity']==original)
        G.require(a['reference']['descriptor_canonical_sha256']==canonical(reference) and m['normalization_identity']==before[paths['normalization']])
        phase='select_main_section';remaining();choice=D.select_main_section(a)
        phase='third_chorus_cut_proposal';cut,proposal=P.propose(a,reference,m);G.save(root/'CUT-PROPOSAL.json',proposal);before[root/'CUT-PROPOSAL.json']=G.identity(root/'CUT-PROPOSAL.json')
        phase='restore';remaining();saved,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        before[saved]=G.identity(saved);native=G.read(saved);G.require(set(native['files'])==set(G.ROLES))
        for role,row in native['files'].items():
            p=Path(row['path']);G.require(not p.is_symlink() and p.resolve()==(root/'analysis'/(role+'.mp3')).resolve());before[p]=G.identity(p)
            G.require(before[p]=={k:row[k] for k in ('bytes','sha256')})
        phase='normalize';remaining();fresh=N.normalize(saved,root/'analysis/common');common=root/'analysis/common';data=G.read(common/'PRIVATE-COMMON-STEMS.json')
        G.require(fresh.get('status')=='seven_common_rate_files_equal_length' and fresh['files']['source']['input_identity']==original)
        G.require(type(fresh['common_frames']) is int and fresh['common_frames']==n['common_frames'] and fresh['sample_rate_hz']==n['sample_rate_hz']==44100 and fresh['channels']==n['channels']==2)
        G.require(set(fresh['files'])==set(n['files'])==set(data['files'])==set(G.ROLES))
        for role,row in data['files'].items():
            p=common/(role+'.wav');G.require(not p.is_symlink() and Path(row['path']).resolve()==p.resolve());before[p]=G.identity(p)
            G.require(before[p]=={k:row[k] for k in ('bytes','sha256')}==fresh['files'][role]['output_identity']==n['files'][role]['output_identity'])
            G.require(fresh['files'][role]['input_identity']==n['files'][role]['input_identity'])
            for kind in ('native_geometry','common_geometry'):
                G.require(all(type(fresh['files'][role][kind][k]) is int and fresh['files'][role][kind][k]==n['files'][role][kind][k] for k in ('frames','sample_rate_hz','channels')))
        for p in (common/'NORMALIZATION-RESULT.json',common/'PRIVATE-COMMON-STEMS.json'):before[p]=G.identity(p)
        job={'inputs':{role:{'path':str(common/(role+'.wav')),'sha256':fresh['files'][role]['output_identity']['sha256']} for role in ('source','drums','bass','other','vocals')}}
        job['labelled_entry']={'policy':'labelled_main_section_entry_v2','section_id':choice['section_id'],
            **{name:{'path':str(paths[name]),'sha256':before[paths[name]]['sha256']} for name in ('alignment','metric','normalization')}}
        job['labelled_outro']=dict(cut,alignment=job['labelled_entry']['alignment'])
        if pickup_release:job['labelled_outro']['vocal_release']='measured_next_context_pickup_release_v1'
        phase='boundary_measurement';remaining();G.save(root/'VOCAL-BOUNDARY.json',T.boundary_measurement(job['inputs']['vocals']['path'],cut['cut_frame']))
        G.save(root/'PRIVATE-LABELLED-JOB.json',job)
        for p in (root/'PRIVATE-LABELLED-JOB.json',root/'VOCAL-BOUNDARY.json'):before[p]=G.identity(p)
        phase='render';remaining();q=R.render_saved(job,root/'render',review_policy='reference_engineering',tail_policy='legacy',grid_policy='local_observed');remaining()
        export=root/'render/export';report=export/'RESULT.json';G.require(G.read(report)==q)
        G.require(q.get('status')=='rendered_engineering_candidate' and q.get('single_uniform_gain_no_compression') is True and all(q.get(k) is False for k in ('musical_acceptance','professional_audio_review_passed')))
        G.require(q['labelled_entry']['policy']=='labelled_main_section_entry_v2' and q['labelled_entry']['selected_section_id']==choice['section_id'])
        if pickup_release:
            G.require(q['labelled_outro']['vocal_release']['policy']=='measured_next_context_pickup_release_v1' and q.get('original_vocals_unity_through_cut') is False)
        G.require(q['reference_handoff']['accepted'] is True and q['reference_handoff']['policy']=='declared_labelled_cut_eight_bar_reference_v1' and q['reference_handoff']['status']=='passed_declared_cut_construction')
        for name in ('full.wav','full.mp3'):
            p=export/name;G.require(not p.is_symlink() and G.identity(p)=={k:q['exports'][name][k] for k in ('bytes','sha256')})
            peak=q['exports'][name]['meter']['true_peak_dbfs'];G.require(type(peak) in (int,float) and math.isfinite(peak) and peak<=-3.)
            exports[p]=G.identity(p);before[p]=exports[p]
        before[report]=G.identity(report)
        outcome={'status':'rendered_engineering_candidate','order':order,'original_source':original,'normalization_identity':before[common/'NORMALIZATION-RESULT.json'],
            'retained_input_identities':{k:before[p] for k,p in paths.items()},'export_result_identity':before[report],'cue':q['cue'],'donor':q['donor'],'exports':q['exports'],
            'selected_main_section':choice,'third_chorus_outro_candidate':True,'single_uniform_gain_no_compression':True,**FALSE}
        if pickup_release:outcome.update(vocal_release=q['labelled_outro']['vocal_release'],original_vocals_unity_through_cut=False)
    except Exception as error:outcome=refusal(phase,error)
    finally:
        try:G.require(all(G.identity(p)==pin for p,pin in before.items()));unchanged=True
        except Exception:outcome=refusal('input_readback')
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:outcome=refusal('cleanup')
    try:G.require(all(G.identity(p)==pin for p,pin in exports.items()))
    except Exception:outcome=refusal('export_readback_after_cleanup')
    if time.monotonic()-started>=600:outcome=refusal('shared_deadline')
    outcome.update(all_observed_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed)
    if pickup_release:outcome['pickup_release_requested']=True
    G.save(root/'RENDER-RESULT.json',outcome);return outcome
def main():
    p=argparse.ArgumentParser()
    for name in ('artifact-root','expected-sources','alignment','metric','normalization','reference','work-root'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--order',type=int,required=True);p.add_argument('--pickup-release',action='store_true');a=p.parse_args();q=render_saved_order(a.artifact_root,a.expected_sources,a.alignment,a.metric,a.normalization,a.reference,a.work_root,order=a.order,pickup_release=a.pickup_release)
    print(json.dumps({'order':q['order'],'status':q['status']}));return 0 if q['status']=='rendered_engineering_candidate' else 2
if __name__=='__main__':raise SystemExit(main())
