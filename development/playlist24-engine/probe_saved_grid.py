"""Restore one existing corpus recording for a read-only waveform-window probe."""
import argparse
import json
import os
from pathlib import Path
import generic_lyrics as G
import grid_attack_probe as P

def work(artifact_root,expected_sources,metric,normalization,hypotheses,output,*,order):
    G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    G.require(type(order) is int and 1<=order<=30)
    root=Path(output).absolute();archive=Path(artifact_root).absolute()
    G.require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(archive.resolve()))
    root.mkdir(parents=True)
    L,N,B=(G.local(name) for name in ('launch','normalize','batch_render'))
    paths={name:Path(path) for name,path in (('expected_sources',expected_sources),('metric',metric),('normalization',normalization),('hypotheses',hypotheses))}
    paths['driver']=Path(__file__)
    paths.update({name:Path(module.__file__) for name,module in (('identity',G),('probe',P),('restore',L),('normalizer',N),('cleanup',B))})
    before={name:G.identity(path) for name,path in paths.items()};phase='admission';unchanged=False;removed=[];result=None
    def observe(name,path):paths[name]=Path(path);before[name]=G.identity(path);return G.read(path)
    try:
        pins=G.read(expected_sources);G.require(pins['schema']=='playlist24-original-source-pins-v1')
        rows=[row for row in pins['files'] if type(row['order']) is int and row['order']==order];G.require(len(rows)==1)
        original={k:rows[0][k] for k in ('bytes','sha256')};old_n=G.read(normalization);packet=G.read(hypotheses)
        G.require(packet['original_source_identity']==old_n['files']['source']['input_identity']==original)
        phase='restore';saved,recovery=L.restore_saved_stems(archive,root/'analysis',order=order,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        native=observe('native',saved);G.require(native['order']==order and set(native['files'])==set(G.ROLES))
        for role,row in native['files'].items():
            path=Path(row['path']);G.require(path.resolve()==(root/'analysis'/(role+'.mp3')).resolve())
            paths['native_'+role]=path;before['native_'+role]=G.identity(path);G.require(before['native_'+role]=={k:row[k] for k in ('bytes','sha256')})
        phase='normalize';fresh=N.normalize(saved,root/'analysis/common');common=root/'analysis/common'
        observe('fresh_normalization',common/'NORMALIZATION-RESULT.json');observe('fresh_common_manifest',common/'PRIVATE-COMMON-STEMS.json')
        G.require(fresh['schema']=='playlist24-common-rate-admission-v1' and fresh['status']=='seven_common_rate_files_equal_length')
        G.require(all(fresh[k]==old_n[k] for k in ('schema','status','sample_rate_hz','channels','common_frames')) and set(fresh['files'])==set(old_n['files'])==set(G.ROLES))
        for role,row in fresh['files'].items():
            G.require(all(row[k]==old_n['files'][role][k] for k in ('input_identity','output_identity','native_geometry','common_geometry')))
            paths['common_'+role]=common/(role+'.wav');before['common_'+role]=G.identity(paths['common_'+role]);G.require(before['common_'+role]==row['output_identity'])
        phase='waveform_probe';probe=P.probe(common/'source.wav',common/'drums.wav',metric,normalization,hypotheses,root/'probe')
        G.require(probe['status']=='measured_saved_event_hypotheses' and probe['all_inputs_unchanged'] is True and probe['winner_selected'] is False and probe['renderer_activation'] is False)
        phase='input_readback';G.require(all(G.identity(paths[name])==pin for name,pin in before.items()));unchanged=True
        result={'status':'saved_grid_probe_complete','order':order,'original_source':original,'input_identities':before,'probe_identity':G.identity(root/'probe/GRID-ATTACK-PROBE.json'),'fresh_seven_PCM_match_retained_normalization':True}
    except Exception as error:result={'status':'saved_grid_probe_refused','order':order,'phase':phase,'exception_type':type(error).__name__}
    finally:
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:result={'status':'saved_grid_probe_refused','order':order,'phase':'cleanup'}
    result.update(all_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed,renderer_activation=False,metrical_truth_verified=False,musical_acceptance=False,professional_audio_review_passed=False)
    G.save(root/'SAVED-GRID-PROBE-RESULT.json',result);return result

def main():
    p=argparse.ArgumentParser()
    for name in ('artifact-root','expected-sources','metric','normalization','hypotheses','output'):p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--order',type=int,required=True);a=p.parse_args()
    q=work(a.artifact_root,a.expected_sources,a.metric,a.normalization,a.hypotheses,a.output,order=a.order)
    print(json.dumps({k:q[k] for k in ('status','order')}));return 0 if q['status']=='saved_grid_probe_complete' else 2
if __name__=='__main__':raise SystemExit(main())
