import datetime, hashlib, json, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
def ref(name):
    path = root / name
    content = path.read_bytes()
    return {'path':name, 'bytes':len(content), 'sha256':hashlib.sha256(content).hexdigest()}
path = root / '.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json'
data = json.loads(path.read_bytes())
data['fine_phase_measurement_next'].update(
    independent_qualification=ref('.runtime/original-fine-phase277-controls-actual/QUALIFIED-FAILED.json'),
    parent_transport_association=ref('.runtime/original-fine-phase277-controls-actual/PARENT-TRANSPORT-ASSOCIATION.json'),
    elapsed_seconds=4.622415359000115, peak_mib=143.43359375,
    passed=6, failed=2, errors=0, skipped=0, clock_activation=False,
    status='actual277_failure_independently_metadata_qualified',
    next='Original saved candidate metadata diagnosis; bounded actual-original companion observation carries failed precision; no replacement beat grid or merge.')
data['local_tempo335_recent_peer_completion'] = {
    'distant':ref('.runtime/original-local-tempo335-distant-actual/REVIEW-INDEPENDENT.json'),
    'cancellation':ref('.runtime/original-local-tempo335-cancel-actual/QUALIFIED.json')}
data['tracked_doc_mutation']['last_diff_check_exit'] = 0
data['updated_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
path.write_text(json.dumps(data, indent=2, sort_keys=True)+'\n', encoding='utf-8')
print(json.dumps({'checkpoint':str(path), 'target_imports':False, 'whole_product_accepted':False}))
