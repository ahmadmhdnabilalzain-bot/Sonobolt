import datetime, hashlib, json, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
folder = root / '.runtime/original-fine-phase277-controls-actual'
record = {
 'schema': 'parent-observed-tool-results-v1',
 'scope': 'Root transcription of original tool outputs; not separately captured cloud stdout/stderr and not producer inventory proof.',
 'unpack': {'exit':0, 'members':278, 'created':34, 'existing_same':244, 'overwrites':0},
 'preflight': {'exit':0, 'checked':277, 'errors':[], 'freeze':'development/original-source-fine-phase-measurement-candidate/SOURCE-PAIR-ORDER-SUCCESSOR-FREEZE.json', 'bytes':51036, 'sha256':'106a7846cb605f100208b3460bc5427c19826d4108cbc5f9f93ea913b0c086d6'},
 'scratch_admission': {'path':'/workspaces/djai-engine/.runtime/verification-workspaces/fine-phase-controls-450740cabbf0457c8f4109619d5d499e', 'leaf_absent':True, 'direct_physical_parent_chain':True, 'one_use':True, 'admission_before_guard_same_shell':True},
 'original_transport': {'pty':38661, 'exit':1, 'footer':'/workspaces/djai-engine/.runtime/verification/guarded-ee4ecc15793340df9a80cb583e7f4986/result.json\nshell closed: exit status 1'},
 'postflight': {'exit':0, 'checked':277, 'errors':[]},
 'raw_copies': {'guard_directory_exit':0, 'junit_copy_exit':0},
 'merge_clearance':False, 'clock_activation':False
}
path = folder / 'ROOT-TRANSPORT.json'
with path.open('x', encoding='utf-8', newline='\n') as f:
    f.write(json.dumps(record, indent=2, sort_keys=True)+'\n')
checkpoint = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
data = json.loads(checkpoint.read_bytes())
data['fine_phase_measurement_next'].update(status='actual277_eight_controls_failed_F1_F2_six_passed_no_activation', source_freeze=record['preflight'], raw_scope=str(folder), original_guard='ee4ecc15793340df9a80cb583e7f4986', returncode=1, postflight=record['postflight'], archive={'bytes':766582,'sha256':'6d1447e24fbf5820d950302133e0af37545d8310aac7ee60932430e31d3d5920','copy_exit':0}, independent_qualification='pending')
data['current_cloud_guarded_job'] = None
data['current_cloud_metadata_job'] = None
data['tracked_doc_mutation'] = {'path':'docs/PROGRESS.md','published':False,'last_diff_check_exit':0}
data['updated_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
checkpoint.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n', encoding='utf-8')
print(json.dumps({'record':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'checkpoint_updated':True,'target_imports':False}))
