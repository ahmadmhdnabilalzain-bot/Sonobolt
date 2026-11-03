"""Thin serial caller of the original per-order 600s/3072MiB supervisor."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import generic_lyrics as G

def guarded(arguments,repo):
    return subprocess.run([sys.executable,'-B','scripts/run_guarded_check.py','--minimum-launch-mib','1536','--',sys.executable,'-B',*arguments],cwd=repo,check=False).returncode
def cleanup(case):return G.local('batch_render').cleanup_owned_intermediates(case)
def run_batch(artifact_root,expected_sources,references,work_root,*,orders):
    G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    G.require(type(orders) in (list,tuple) and 0<len(orders)<=30 and all(type(n) is int and 1<=n<=30 for n in orders) and list(orders)==sorted(set(orders)))
    expected_sources=Path(expected_sources).absolute();references=Path(references).absolute();pins=G.read(expected_sources);index=G.read(references)
    G.require(pins.get('schema')=='playlist24-original-source-pins-v1' and index.get('schema')=='playlist24-labelled-reference-index-v1')
    rows=pins['files'];G.require(all(type(r.get('order')) is int and r['order']>0 for r in rows));sources={r['order']:r for r in rows};G.require(len(sources)==len(rows))
    entries=index['files'];G.require(all(type(r.get('order')) is int and r['order']>0 for r in entries));lookup={r['order']:r for r in entries};G.require(len(lookup)==len(entries))
    descriptors={};before={p:G.identity(p) for p in (expected_sources,references,Path(__file__),Path(G.__file__))}
    for order in orders:
        G.require(order in sources and order in lookup);row=lookup[order];G.require(set(row)=={'order','original_sha256','descriptor_path','descriptor_sha256'} and row['original_sha256']==sources[order]['sha256'])
        name=row['descriptor_path'];digest=row['descriptor_sha256']
        if name is None:G.require(digest is None);descriptors[order]=None;continue
        G.require(type(name) is str and '\\' not in name and ':' not in name and not PurePosixPath(name).is_absolute() and all(part not in ('','.','..') for part in name.split('/')))
        p=references.parent/name;G.require(not p.is_symlink() and p.resolve(strict=True).is_relative_to(references.parent.resolve()))
        before[p]=G.identity(p);G.require(before[p]['sha256']==digest);descriptors[order]=p
    root=Path(work_root).absolute();G.require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(Path(artifact_root).resolve()));root.mkdir(parents=True)
    repo=Path(__file__).resolve().parents[2];cases=[]
    for order in orders:
        case=root/f'{order:02d}';original={k:sources[order][k] for k in ('bytes','sha256')};result={'order':order,'expected_original_source':original,'status':'refused','render_authorized':False}
        try:
            args=['development/playlist24-engine/generic_lyrics.py','--artifact-root',str(artifact_root),'--expected-sources',str(expected_sources),'--work-root',str(case),'--order',str(order)]
            if descriptors[order] is not None:args+=['--reference',str(descriptors[order])]
            result['guard_exit']=guarded(args,repo);G.require(result['guard_exit']==0)
            path=case/'GENERIC-LYRICS-RESULT.json';q=G.read(path)
            G.require(q['status'] in ('full_song_ASR_complete_alignment_unavailable','full_song_ASR_complete_labelled_candidates') and q['order']==order and q['original_source']==original)
            G.require(all(q.get(k) is False for k in ('analysis_complete','render_authorized','musical_acceptance','professional_audio_review_passed')))
            raw=Path(q['transcription_result_path']);G.require(not raw.is_symlink() and raw.resolve(strict=True).is_relative_to((case/'transcription').resolve()) and G.identity(raw)==q['transcription_identity'])
            result.update(status='ASR_completed',result_identity=G.identity(path),transcription_identity=q['transcription_identity'],alignment_available=q['status']=='full_song_ASR_complete_labelled_candidates')
            if result['alignment_available']:
                G.require(G.identity(case/'SECTION-ALIGNMENT.json')==q['section_alignment_identity']);result['section_alignment_identity']=q['section_alignment_identity']
        except Exception as error:result.update(status='refused',exception_type=type(error).__name__)
        finally:
            try:
                case.mkdir(exist_ok=True);result['removed_replayable_intermediates']=cleanup(case)
            except Exception as error:result.update(status='refused',cleanup_exception_type=type(error).__name__)
        G.save(case/'CASE-LYRICS-RESULT.json',result);cases.append(result);print(json.dumps({'order':order,'status':result['status']}),flush=True)
    try:unchanged=all(G.identity(p)==pin for p,pin in before.items())
    except Exception:unchanged=False
    completed=sum(r['status']=='ASR_completed' for r in cases)
    result={'schema':'playlist24-full-ASR-batch-v1','status':'completed' if completed==len(orders) else 'completed_with_refusals','selected_orders':list(orders),
        'ASR_completed':completed,'refused':len(orders)-completed,'cases':cases,'inputs_unchanged':unchanged,'expected_sources_identity':before[expected_sources],
        'reference_index_identity':before[references],'provider_submissions':0,'model_acquisition_performed':False,'render_authorized':False,'musical_acceptance':False,'professional_audio_review_passed':False}
    if not unchanged:result['status']='batch_input_changed'
    G.save(root/'BATCH-LYRICS-RESULT.json',result);return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--expected-sources',type=Path,required=True)
    p.add_argument('--references',type=Path,required=True);p.add_argument('--work-root',type=Path,required=True);p.add_argument('--orders',required=True);a=p.parse_args()
    q=run_batch(a.artifact_root,a.expected_sources,a.references,a.work_root,orders=[int(n) for n in a.orders.split(',')]);return 0 if q['status']=='completed' else 2
if __name__=='__main__':raise SystemExit(main())
