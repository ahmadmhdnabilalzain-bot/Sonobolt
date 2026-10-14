"""Frozen source/model/caller bindings shared by bounded experimental stages."""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
REPO = Path('/tmp/djai-manual-cue-dev-run-20261014/repository')
COMMIT = '40f9399db8844d3a1d04e94c8c5c821d0df8d49e'
PROTOCOL_SHA = '5bff1080b6a6e5bf07036f37c6727d55c780a7e8c0d3a1429aeff47237abc28d'
ADMISSION_SHA = 'bc60330e52e4c3b7eb9e286c33c4e7e9218ebe8a986fbf14325cdca289133868'
CATALOGUE_SHA = 'cae2f76f0f42b91aefb5cef2d48bdd61dce2fee7c9a2cb2a76977aa1e848b651'
POLICY_V2_SHA = '72dbab405603620f9a6e2c8b878064d0f388eaacf51dfa2998a4e4f9aa922ef0'

def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(path):
    path = Path(path)
    if path.stat().st_size > 32*1024**2:
        raise ValueError('JSON evidence exceeds original bounded size.')
    return json.loads(path.read_bytes())

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')

def verify_freeze():
    assert sha(ROOT / 'PROTOCOL-FREEZE.json') == PROTOCOL_SHA
    assert sha(ROOT / 'PROTOCOL-ADMISSION-FREEZE.json') == ADMISSION_SHA
    assert sha(ROOT / 'BOUND-SOURCE-CATALOGUE.json') == CATALOGUE_SHA
    assert sha(ROOT / 'PROTOCOL-POLICY-V2.json') == POLICY_V2_SHA
    successor=load(ROOT/'PROTOCOL-POLICY-V2.json')
    assert sha(ROOT/'policy.py')==successor['policy_source_sha256']
    freeze = load(ROOT / 'SOURCE-FREEZE-V4.json')
    assert sha(ROOT/'PROTOCOL-RUNNER-V4.json') == freeze['runner_v4_sha256']
    assert sha(ROOT/'SOURCE-FREEZE-V3.json') == freeze['predecessor_runtime_freeze_sha256']
    assert freeze['status'] == 'runtime_frozen_requires_exact_publication_authorization'
    for name, expected in freeze['experiment_source_sha256'].items():
        assert sha(ROOT / name) == expected
    assert subprocess.check_output(['git', '-C', str(REPO), 'rev-parse', 'HEAD'], text=True).strip() == COMMIT
    for name, expected in freeze['engine_source_sha256'].items():
        assert sha(REPO / name) == expected
    for path, expected in freeze['installed_model_file_sha256'].items():
        assert sha(Path(path)) == expected
    return freeze

def authorized_case(family):
    freeze = verify_freeze()
    authority = load(ROOT / 'ROOT-PUBLICATION-AUTHORIZATION.json')
    assert authority['protocol_sha256'] == PROTOCOL_SHA and authority['admission_sha256'] == ADMISSION_SHA
    assert authority['policy_v2_sha256'] == POLICY_V2_SHA
    assert authority['source_freeze_sha256'] == sha(ROOT / 'SOURCE-FREEZE-V4.json')
    assert authority['runner_v4_sha256'] == sha(ROOT/'PROTOCOL-RUNNER-V4.json')
    commit = authority['published_github_commit']
    assert type(commit) is str and len(commit) == 40 and all(char in '0123456789abcdef' for char in commit)
    if family not in authority['authorized_family_ids']:
        raise PermissionError('Family remains closed; root exact-publication authorization required.')
    catalogue = load(ROOT / 'BOUND-SOURCE-CATALOGUE.json'); assert catalogue['ground_truth_included'] is False
    row = next(row for row in catalogue['tracks'] if row['recording_family_id'] == family)
    source = Path(row['source_path'])
    assert source.is_file() and source.stat().st_size == row['source_bytes'] and sha(source) == row['source_sha256']
    assert row['source_clock_retimed'] is False and row['ground_truth_included'] is False
    for path_key, sha_key in (('admission_result_path', 'admission_result_sha256'), ('native_probe_path', 'native_probe_sha256'), ('packet_delay_path', 'packet_delay_sha256')):
        assert sha(row[path_key]) == row[sha_key]
    admission = load(row['admission_result_path'])
    assert admission['source_sha256'] == row['source_sha256'] and admission.get('source_clock_retimed') is False
    assert admission.get('ground_truth_included', False) is False
    output = ROOT / 'cases' / family.replace(':', '-')
    output.mkdir(parents=True, exist_ok=True)
    return row, output, freeze

def complete_binding(row, freeze):
    assert sha(row['source_path']) == row['source_sha256']
    assert verify_freeze() == freeze

def native_clock(source):
    from djai.audio import native_decoded_timeline
    info = native_decoded_timeline(Path(source), expected_sha256=sha(source))
    clock = info['source_timeline']
    if clock['sample_rate_hz'] != 44100 or clock['channels'] != 2:
        raise ValueError('This frozen experiment requires unretimed native44100Hz stereo inputs.')
    return info

def admitted_artifact(case, name, stage):
    """Bind cached data to fresh producer stdout inside the actual guard receipt.

    Hash chains detect drift; they are not cryptographic authentication of JSON.
    The trusted root owns the actual recorded supervised executions.
    """
    record=load(case/('execution-'+stage)/'STAGE.json')
    assert record['exit_code']==0 and record['guard_status']=='complete'
    receipt=Path(record['guard_receipt'])
    assert receipt.is_relative_to(REPO/'.runtime/verification') and sha(receipt)==record['guard_receipt_sha256']
    guard=load(receipt)
    assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
    assert guard['command']==['/workspaces/djai-engine/.venv/bin/python','-B',str(ROOT/'run_case_cloud.py'),
        '--family','jamendo:'+case.name.split('-')[-1],'--stage',stage]
    stdout=receipt.parent/'stdout.txt';assert sha(stdout)==guard['stdout_sha256']
    produced=json.loads(stdout.read_text().splitlines()[-1])
    assert produced['status']=='complete' and produced['stage']==stage
    assert name in produced['artifacts_sha256'] and sha(case/name)==produced['artifacts_sha256'][name]
    return load(case/name)
