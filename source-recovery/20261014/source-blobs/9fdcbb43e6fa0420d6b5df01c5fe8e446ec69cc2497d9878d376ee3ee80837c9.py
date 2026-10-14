import datetime, json, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
folder = root / '.runtime/fine-phase-original-observation22-actual'
record = {'schema':'parent-observed-tool-results-v1','scope':'Root transcription of original tool outputs; separate from producer stream digests and terminal source proof.',
 'pty':6493,'returncode':0,'footer':'/workspaces/djai-engine/.runtime/verification/guarded-3d7dd41c797e40a894de16a4d4f0bc0e/result.json',
 'source22_preflight':{'exit':0,'checked':22,'errors':[]},'source22_postflight':{'exit':0,'checked':22,'errors':[]},'source277_postflight':{'exit':0,'checked':277,'errors':[]},
 'scratch_admission':{'output':'/workspaces/djai-engine/.runtime/fine-phase-original-observations/observe-9b06b22ff10f4e61a72e93d6d0d1e1c8','leaf_absent':True,'direct_physical_parent_chain':True,'one_use':True,'admission_then_exec_same_process':True},
 'raw_copies':{'guard_directory_exit':0,'summary_copy_exit':0},'clock_activation':False,'merge_clearance':False}
with (folder / 'ROOT-TRANSPORT.json').open('x', encoding='utf-8', newline='\n') as f:
    f.write(json.dumps(record,indent=2,sort_keys=True)+'\n')
checkpoint = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
value = json.loads(checkpoint.read_bytes())
value['current_cloud_guarded_job'] = None
value['retained_pair_observation22'].update(last_observed='closed',returncode=0,guard='3d7dd41c797e40a894de16a4d4f0bc0e',elapsed_seconds=160.70198884,peak_mib=334.9765625,source22_postflight=0,source277_postflight=0,raw_scope=str(folder),status='actual_descriptive_observation_complete_precision_failed_metadata_intake_pending')
value['updated_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
checkpoint.write_text(json.dumps(value,indent=2,sort_keys=True)+'\n',encoding='utf-8')
print(json.dumps({'checkpoint_updated':True,'actual_pty6493_closed0':True,'target_imports':False}))
