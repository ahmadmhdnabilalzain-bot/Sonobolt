"""One installed-small0/official-decoder computation on a genuine normalized source."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import time
import generic_lyrics as G

FALSE={'analysis_complete':False,'render_authorized':False,'renderer_activation':False,'musical_acceptance':False,'professional_audio_review_passed':False}
def installed():
    from djai.models import installed_model
    return installed_model(profile='small0')
def metric():
    p=Path(__file__).with_name('metric_decoder.py');s=importlib.util.spec_from_file_location('generic_official_metric',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def analyze_saved_metric(artifact_root,expected_sources_path,work_root,*,order):
    started=time.monotonic();G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    G.require(type(order) is int and 1<=order<=30);pins=G.read(expected_sources_path);G.require(pins.get('schema')=='playlist24-original-source-pins-v1')
    rows=pins['files'];orders=[r['order'] for r in rows];G.require(all(type(n) is int and n>0 for n in orders) and len(set(orders))==len(orders))
    selected=[r for r in rows if r['order']==order];G.require(len(selected)==1);original={k:selected[0][k] for k in ('bytes','sha256')}
    L,N,B=(G.local(name) for name in ('launch','normalize','batch_render'));M=metric();model=installed();G.require(model is not None)
    checkpoint,manifest=model;checkpoint=Path(checkpoint);G.require(not checkpoint.is_symlink() and checkpoint.is_file())
    checkpoint_identity=G.identity(checkpoint);G.require(checkpoint_identity['sha256']==manifest['sha256']==M.CHECKPOINT_SHA and manifest.get('checkpoint_profile','small0')=='small0')
    root=Path(work_root).absolute();G.require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(Path(artifact_root).resolve()))
    before={p:G.identity(p) for p in (Path(expected_sources_path),Path(__file__),Path(G.__file__),checkpoint,*(Path(m.__file__) for m in (L,N,B,M)))}
    root.mkdir(parents=True);phase='restore';outcome=None;unchanged=False;removed=[]
    def remaining():G.require(time.monotonic()-started<600)
    def refusal(where,error=None):return {'status':'generic_metric_refused','order':order,'expected_original_source':original,'phase':where,'exception_type':None if error is None else type(error).__name__,**FALSE}
    try:
        remaining();saved,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        before[saved]=G.identity(saved);native=G.read(saved);G.require(native.get('schema')=='playlist24-private-saved-stems-v1' and native.get('order')==order and set(native['files'])==set(G.ROLES))
        for role,row in native['files'].items():
            p=Path(row['path']);G.require(not p.is_symlink() and p.resolve()==(root/'analysis'/(role+'.mp3')).resolve())
            before[p]=G.identity(p);G.require(before[p]=={k:row[k] for k in ('bytes','sha256')})
        phase='normalize';remaining();n=N.normalize(saved,root/'analysis/common');common=root/'analysis/common';frames=n['common_frames'];data=G.read(common/'PRIVATE-COMMON-STEMS.json')
        G.require(n.get('schema')=='playlist24-common-rate-admission-v1' and n.get('status')=='seven_common_rate_files_equal_length' and n['files']['source']['input_identity']==original)
        G.require(type(frames) is int and 0<frames<=600*44100 and type(n['sample_rate_hz']) is int and n['sample_rate_hz']==44100 and type(n['channels']) is int and n['channels']==2)
        G.require(data.get('schema')=='playlist24-private-common-stems-v1' and set(data['files'])==set(n['files'])==set(G.ROLES));seven={}
        for role,row in data['files'].items():
            p=common/(role+'.wav');G.require(not p.is_symlink() and Path(row['path']).resolve()==p.resolve())
            seven[role]=G.identity(p);G.require(seven[role]=={k:row[k] for k in ('bytes','sha256')}==n['files'][role]['output_identity']);before[p]=seven[role]
            geo=n['files'][role]['common_geometry'];G.require(all(type(geo[k]) is int for k in ('frames','sample_rate_hz','channels')) and {k:geo[k] for k in ('frames','sample_rate_hz','channels')}=={'frames':frames,'sample_rate_hz':44100,'channels':2})
        normalization=common/'NORMALIZATION-RESULT.json';before[normalization]=G.identity(normalization);before[common/'PRIVATE-COMMON-STEMS.json']=G.identity(common/'PRIVATE-COMMON-STEMS.json')
        phase='official_metric';remaining();q=M.work(common/'source.wav',checkpoint,normalization,root/'metric',expected_source_sha256=seven['source']['sha256']);remaining()
        path=root/'metric/METRIC-ANALYSIS.json';raw=root/'metric/RAW-LOGITS.npz';G.require(G.read(path)==q)
        G.require(q.get('schema')=='official_beatthis_metric_comparison_v1' and q.get('status')=='comparison_complete' and q.get('source_identity')==seven['source'] and q.get('source_sha256')==seven['source']['sha256'])
        G.require(q.get('original_source_identity')==original and q.get('normalization_identity')==before[normalization] and q.get('checkpoint')==dict(checkpoint_identity,profile='small0'))
        G.require(type(q.get('source_frames')) is int and q['source_frames']==frames and type(q.get('sample_rate_hz')) is int and q['sample_rate_hz']==44100 and type(q.get('channels')) is int and q['channels']==2 and q.get('all_observed_inputs_unchanged') is True)
        G.require(all(q.get(k) is False for k in ('source_hash_relabelled','renderer_activation','musical_acceptance')) and not raw.is_symlink() and G.identity(raw)==q['raw_logits_identity'])
        before[path]=G.identity(path);before[raw]=G.identity(raw)
        outcome={'status':'generic_metric_complete','order':order,'original_source':original,'original_native_geometry':n['files']['source']['native_geometry'],
            'normalized_source_identity':seven['source'],'sample_rate_hz':44100,'source_frames':frames,'normalization_result_path':str(normalization),'normalization_identity':before[normalization],
            'metric_analysis_path':str(path),'metric_analysis_identity':before[path],'raw_logits_path':str(raw),'raw_logits_identity':before[raw],
            'checkpoint_identity':checkpoint_identity,'checkpoint_profile':'small0','metric_resolution':q['metric_resolution'],**FALSE}
    except Exception as error:outcome=refusal(phase,error)
    finally:
        try:G.require(all(G.identity(p)==pin for p,pin in before.items()));unchanged=True
        except Exception:outcome=refusal('input_readback')
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:outcome=refusal('cleanup')
    if time.monotonic()-started>=600:outcome=refusal('shared_deadline')
    outcome.update(all_observed_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed)
    G.save(root/'GENERIC-METRIC-RESULT.json',outcome);return outcome
def main():
    p=argparse.ArgumentParser();p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--expected-sources',type=Path,required=True)
    p.add_argument('--work-root',type=Path,required=True);p.add_argument('--order',type=int,required=True);a=p.parse_args()
    q=analyze_saved_metric(a.artifact_root,a.expected_sources,a.work_root,order=a.order);print(json.dumps({'order':q['order'],'status':q['status']}));return 0 if q['status']=='generic_metric_complete' else 2
if __name__=='__main__':raise SystemExit(main())
