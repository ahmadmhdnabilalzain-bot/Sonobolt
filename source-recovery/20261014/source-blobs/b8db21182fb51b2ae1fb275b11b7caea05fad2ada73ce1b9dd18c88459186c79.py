"""Retained QA/export JSON/text only. Does not decode audio or import engine."""
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
BASE=ROOT/'.runtime/three-song-second-chorus-demo/evidence-final1'
REMOTE=PurePosixPath('/tmp/djai-three-song-demo-20261013')
OUT=ROOT/'.runtime/three-song-second-chorus-demo/analysis_driver/review'


def local(ref):return BASE/Path(*PurePosixPath(ref['path']).relative_to(REMOTE).parts)


def bound(ref,decode=False):
    body=local(ref).read_bytes()
    assert len(body)==ref['bytes'] and hashlib.sha256(body).hexdigest()==ref['sha256']
    return json.loads(body) if decode else body


def ref(path):
    body=path.read_bytes()
    return {'path':str(path.relative_to(ROOT)),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}


render_path=BASE/'demo/run-v1/result.json';render=json.loads(render_path.read_bytes())
assert ref(render_path)['sha256']=='43469f764fa3861f1d45d37d2df816343fa0388279ba13f9af576251adc9fd19'
qa_rows=[]
for track in ('rebound','already-there','the-vagabond'):
    path=BASE/'demo/run-v1/intro-qa'/track/'result.json';qa=json.loads(path.read_bytes())
    assert qa['status']=='complete_experimental_intro_signal_qa' and qa['track_id']==track
    assert qa['render_result_reference']['sha256']==ref(render_path)['sha256']
    pack=qa['original_pack_reference']
    pack_manifest_path=pack['path']+'.components.json'
    original_manifests=[p for p in qa['original_dependency_proofs'] if p['path']==pack_manifest_path]
    assert len(original_manifests)==1
    original_manifest=original_manifests[0]
    manifest=bound(original_manifest,True)
    held=[p for p in render['retained_dependencies'] if p['path']==pack_manifest_path]
    assert len(held)==1 and original_manifest==held[0]
    assert manifest['path']==pack['path'] and manifest['sha256']==pack['sha256']
    assert qa['component_manifest_reference']['path']!=original_manifest['path']
    mapping=qa['clip_to_original_canonical_mapping'];window=manifest['window']
    assert mapping['original_start_frame']==window['source_start_frame']
    assert mapping['original_end_frame']==window['source_end_frame']
    assert mapping['frames']==manifest['frames']==window['source_end_frame']-window['source_start_frame']
    assert mapping['normalization_applied'] is False and mapping['channels']==2 and mapping['sample_rate_hz']==44100
    assert 0<mapping['frames']<=30*44100
    cue=bound(manifest['lineage_reference'],True)
    assert mapping['canonical_source_reference']==cue['canonical_source_reference']
    vocal=qa['classifier_report'];lyrics=qa['ASR_report']
    assert vocal['status']==lyrics['status']=='complete'
    assert vocal['source_sha256']==lyrics['source_sha256']==qa['clip_reference']['sha256']
    assert vocal['supervision']['cleanup_complete'] is True and lyrics['supervision']['cleanup_complete'] is True
    for report in (vocal,lyrics):
        report_file=local({'path':report['result_path']})
        assert json.loads(report_file.read_bytes())==report
    authority=lyrics['supervised_worker_artifact']
    raw_path=local({'path':authority['path']});raw_body=raw_path.read_bytes();raw=json.loads(raw_body)
    assert hashlib.sha256(raw_body).hexdigest()==authority['sha256']
    journal_path=local({'path':authority['status_path']});journal_body=journal_path.read_bytes();journal=json.loads(journal_body)
    assert hashlib.sha256(journal_body).hexdigest()==authority['status_sha256']
    assert journal['status']=='complete' and journal['cleanup_complete'] is True and journal['result_sha256']==authority['sha256']
    assert all(lyrics.get(key)==value for key,value in raw.items() if key!='result_path')
    windows=lyrics['windows'];assert len(windows)==1 and windows[0]['status']=='not_attempted_low_vocal_evidence'
    assert windows[0]['segments']==[] and lyrics['configuration']['runtime_reported_compute_type'] is None
    observation=qa['voice_observation']
    assert observation['vocal_residual_status']=='unknown' and observation['voice_clean_verified'] is False and observation['blockers']==[]
    assert observation['accepted_ASR_candidates']==[] and observation['original_lyric_recurrence_matches']==[]
    scores=[row['vocal_score'] for row in vocal['analysis']['intervals']]
    assert scores and max(scores)<.2 and max(scores)<vocal['analysis']['decision_policy']['presence']
    guards=[]
    for guard_path in (BASE/'.runtime').rglob('result.json'):
        guard=json.loads(guard_path.read_bytes());command=guard.get('command',[])
        if any('intro-qa' in arg for arg in command) and track in command:
            guards.append((guard_path,guard))
    assert len(guards)==1
    guard_path,guard=guards[0]
    assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
    assert guard['elapsed_seconds']<=guard['limits']['deadline_seconds']<=600
    assert guard['peak_process_tree_rss_mib']<=guard['limits']['process_tree_mib']==3072
    qa_rows.append({'track':track,'original_QA_reference':ref(path),'complete_native_eight_bar_clip_seconds':mapping['frames']/44100,
                    'correct_component_manifest_original_proof_recovered':original_manifest,
                    'reported_component_manifest_field_is_incorrect_model_reference':qa['component_manifest_reference'],
                    'max_CNN6_vocal_score':max(scores),'CNN6_positive_blockers':[],
                    'ASR_gate_status':'not_attempted_low_vocal_evidence','Whisper_decoder_inference_ran':False,
                    'voice_clean_verified':False,'vocal_residual_status':'unknown',
                    'native_transient_observation':qa['native_drum_transient_drift_observation'],
                    'guard_reference':ref(guard_path),'elapsed_seconds':guard['elapsed_seconds'],
                    'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib']})
qa_receipt={'status':'QUALIFIED_ACTUAL_NATIVE_INTRO_SIGNAL_QA_WITH_REPORTED_REFERENCE_DEFECT',
            'rows':qa_rows,'scope':'Full selected native eight-bar drums+bass+other sums received genuine CNN6. Low vocal evidence prevented Whisper decoding; completion is not ASR absence proof.',
            'original_reports_unchanged':True,'reporting_defect':'component_manifest_reference shadows selected Turbo manifest path; correct original render-held pack manifest recovered separately without recapturing media or rewriting the actual QA report.',
            'reviewer_target_audio_model_or_cloud_execution':0,
            'unverified':['Complete vocal absence','Executed stretched mix phase/pitch or listening quality','General semantics, engine/CI/merge readiness']}
qa_out=OUT/'ACTUAL-QA-QUALIFIED.json';qa_out.write_text(json.dumps(qa_receipt,indent=2)+'\n',encoding='utf-8')
export_path=BASE/'demo/run-v1/listening-mp3/EXPORT-RECEIPT.json';exports=json.loads(export_path.read_bytes())
assert exports['status']=='complete_experimental_listening_exports' and len(exports['exports'])==6
export_rows=[]
missing_export_diagnostics=[]
def export_diagnostic(proof):
    if local(proof).is_file():return bound(proof)
    missing_export_diagnostics.append(proof)
    if proof['bytes']==0:
        assert proof['sha256']==hashlib.sha256(b'').hexdigest()
        return b''
    return None
for entry in exports['exports']:
    assert entry['encoder_returncode']==entry['full_decoder_returncode']==0 and entry['no_t_pad_trim_filter'] is True
    assert -.001<=entry['duration_difference_seconds']<=.2
    audio=[stream for stream in entry['export_probe']['streams'] if stream['codec_type']=='audio']
    assert len(audio)==1 and audio[0]['codec_name']=='mp3' and int(audio[0]['channels'])==2
    for proof in entry['native_diagnostic_references']:
        body=export_diagnostic(proof)
        if proof['path'].endswith('.stderr'):assert body==b''
    for observation in (entry['source_probe_command'],entry['export_probe_command']):
        assert observation['returncode']==0
        export_diagnostic(observation['stdout']);assert export_diagnostic(observation['stderr'])==b''
    assert '-t' not in entry['command'] and '-af' not in entry['command']
    assert '320k' in entry['command'] and entry['command'][entry['command'].index('-threads')+1]=='2'
    export_rows.append({'MP3_reference':entry['mp3'],'source_WAV_reference':entry['source'],
                        'source_duration_seconds':entry['source_duration_seconds'],'container_duration_seconds':entry['mp3_container_duration_seconds'],
                        'encoder_padding_difference_seconds':entry['duration_difference_seconds'],
                        'encoder_and_complete_decoder_returncode':0,'recorded_error_diagnostic_proofs_empty':True})
export_guards=[]
for guard_path in (BASE/'.runtime').rglob('result.json'):
    guard=json.loads(guard_path.read_bytes())
    if '/tmp/djai-three-song-export-20261013.py' in guard.get('command',[]):export_guards.append((guard_path,guard))
assert len(export_guards)==1
guard_path,guard=export_guards[0]
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
assert guard['elapsed_seconds']<=600 and guard['peak_process_tree_rss_mib']<=3072
export_receipt={'status':'QUALIFIED_SAVED_LISTENING_EXPORT_METADATA','original_receipt':ref(export_path),'exports':export_rows,
                'recorded_native_diagnostics_not_retained_in_metadata_archive':missing_export_diagnostics,
                'guard':{'reference':ref(guard_path),'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],'returncode':0},
                'reviewer_target_audio_model_or_cloud_execution':0,
                'unverified':['Native stdout/stderr byte rehash where export receipt references were not included in the retained metadata archive','Local delivered MP3 bytes until extracted and hash-checked','MP3 reconstructed true peak or lossy waveform fidelity','Perceptual quality, voice absence, engine/CI/merge readiness']}
export_out=OUT/'ACTUAL-EXPORTS-QUALIFIED.json';export_out.write_text(json.dumps(export_receipt,indent=2)+'\n',encoding='utf-8')
for path in (qa_out,export_out):print(json.dumps(ref(path)))
