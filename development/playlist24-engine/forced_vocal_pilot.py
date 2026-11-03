"""One source-bound case05 diagnostic; never activates a production cue."""
import argparse
import json
import os
from pathlib import Path
import generic_lyrics as G
import forced_vocal_alignment as F

ORDER=5
PRIVATE_SHA='439e98a6c2bec3f69e51b4a79f287e74f4cc7af9ebada71e910ad97d75fa10e6'
NORMALIZATION_SHA='efcbd7244714a694301c95d30d7167f2d866bcf785b24e639492e82227c521b0'

def work(artifact_root,expected_sources,normalization,reference,private_packet,model_root,output):
    G.require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY','HF_TOKEN','HUGGING_FACE_HUB_TOKEN')))
    archive=Path(artifact_root).absolute();root=Path(output).absolute()
    G.require(not root.exists() and not root.is_symlink() and not root.resolve().is_relative_to(archive.resolve()))
    root.mkdir(parents=True,mode=0o700);L,N,B=(G.local(k) for k in ('launch','normalize','batch_render'))
    paths={k:Path(v) for k,v in (('expected_sources',expected_sources),('normalization',normalization),('reference',reference),('private_packet',private_packet))}
    paths['selected_admission']=archive.parent/'SELECTED-ARTIFACT-ADMISSION.json';paths['driver']=Path(__file__)
    paths.update({k:Path(m.__file__) for k,m in (('identity_code',G),('alignment_code',F),('restore_code',L),('normalizer_code',N),('cleanup_code',B))})
    before={};phase='admission';unchanged=False;removed=[];result=None
    def observe(name,path):paths[name]=Path(path);before[name]=G.identity(path);return G.read(path)
    try:
        before={k:G.identity(v) for k,v in paths.items()};G.require(before['private_packet']['sha256']==PRIVATE_SHA and before['normalization']['sha256']==NORMALIZATION_SHA)
        packet=G.read(private_packet);old=G.read(normalization);admission=G.read(paths['selected_admission'])
        G.require(admission['schema']=='playlist24-selected-native-content-admission-v1' and admission['status']=='selected_native_content_verified' and type(admission['order']) is int and admission['order']==ORDER)
        G.require(admission['selected_files_CRC_and_SHA_verified'] is True and admission['full_archive_SHA_computed'] is False and admission['all_members_CRC_verified'] is False)
        rows=[r for r in G.read(expected_sources)['files'] if type(r['order']) is int and r['order']==ORDER];G.require(len(rows)==1)
        original={k:rows[0][k] for k in ('bytes','sha256')}
        G.require(packet['order']==ORDER and packet['not_for_git'] is True and packet['original_source_identity']==old['files']['source']['input_identity']==original)
        G.require(packet['reference_identity']==before['reference'] and packet['normalization_identity']==before['normalization'] and packet['vocal_identity']==old['files']['vocals']['output_identity'])
        for i,(name,pin) in enumerate(admission['selected_file_identities'].items()):
            path=archive/name;G.require(path.resolve().is_relative_to(archive.resolve()) and G.identity(path)==pin);paths['selected_'+str(i)]=path;before['selected_'+str(i)]=pin
        phase='restore';saved,_=L.restore_saved_stems(archive,root/'analysis',order=ORDER,expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        native=observe('native_manifest',saved);G.require(native['order']==ORDER and set(native['files'])==set(G.ROLES))
        for role,row in native['files'].items():
            path=Path(row['path']);G.require(path.resolve()==(root/'analysis'/(role+'.mp3')).resolve())
            paths['native_'+role]=path;before['native_'+role]=G.identity(path);G.require(before['native_'+role]==old['files'][role]['input_identity'])
        phase='normalize';fresh=N.normalize(saved,root/'analysis/common');common=root/'analysis/common'
        observe('fresh_normalization',common/'NORMALIZATION-RESULT.json');observe('fresh_common_manifest',common/'PRIVATE-COMMON-STEMS.json')
        G.require(fresh['schema']=='playlist24-common-rate-admission-v1' and fresh['status']=='seven_common_rate_files_equal_length')
        G.require(all(fresh[k]==old[k] for k in ('schema','status','sample_rate_hz','channels','common_frames')) and set(fresh['files'])==set(old['files'])==set(G.ROLES))
        for role,row in fresh['files'].items():
            G.require(all(row[k]==old['files'][role][k] for k in ('input_identity','output_identity','native_geometry','common_geometry')))
            path=common/(role+'.wav');paths['common_'+role]=path;before['common_'+role]=G.identity(path);G.require(before['common_'+role]==row['output_identity'])
        phase='forced_alignment';q=F.probe(common/'vocals.wav',reference,normalization,private_packet,PRIVATE_SHA,NORMALIZATION_SHA,model_root,root/'probe')
        G.require(q['status']=='forced_alignment_diagnostic_complete' and q['emission_calls']==1 and q['all_text_hypotheses_share_exact_emissions'] is True and q['all_inputs_unchanged'] is True)
        G.require(all(q[k] is False for k in F.FALSE) and q['known_line3_clock_crosscheck'] is not None)
        saved_q=observe('alignment_result',root/'probe/FORCED-ALIGNMENT-RESULT.json');G.require(saved_q==q)
        paths['emissions']=root/'probe/LOG-PROBABILITIES.npy';before['emissions']=G.identity(paths['emissions']);G.require(before['emissions']==q['emission_identity'])
        phase='readback';G.require(all(G.identity(paths[k])==pin for k,pin in before.items()));unchanged=True
        result={'status':'case05_forced_vocal_pilot_complete','order':ORDER,'original_source':original,'input_identities':before,
            'fresh_seven_PCM_match_retained_normalization':True,'source_span_frames':packet['source_span_frames'],'source_vocal_rate_hz':44100,
            'acoustic_evidence_status':q['distinction']['status'],'supported_against_fixed_decoys':q['distinction']['supported_against_decoys'],
            'alignment_result_identity':before['alignment_result'],'emission_identity':before['emissions'],'full_archive_SHA_computed':False}
    except Exception as error:result={'status':'case05_forced_vocal_pilot_refused','order':ORDER,'phase':phase,'exception_type':type(error).__name__}
    finally:
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:result={'status':'case05_forced_vocal_pilot_refused','order':ORDER,'phase':'cleanup'}
    result.update(all_inputs_unchanged_before_cleanup=unchanged,cleanup_removed_replayable_PCM=removed,**F.FALSE)
    G.save(root/'FORCED-VOCAL-PILOT-RESULT.json',result);return result

def main():
    p=argparse.ArgumentParser()
    for k in ('artifact-root','expected-sources','normalization','reference','private-packet','model-root','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();q=work(a.artifact_root,a.expected_sources,a.normalization,a.reference,a.private_packet,a.model_root,a.output)
    print(json.dumps({'status':q['status'],'order':ORDER}));return 0 if q['status']=='case05_forced_vocal_pilot_complete' else 2
if __name__=='__main__':raise SystemExit(main())
