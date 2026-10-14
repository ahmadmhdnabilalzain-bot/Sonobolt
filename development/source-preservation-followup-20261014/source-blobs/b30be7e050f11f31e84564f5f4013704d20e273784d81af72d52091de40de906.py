"""Fresh complete saved-file review; existing immutable observers, no regeneration."""
from pathlib import Path
import hashlib, json, os, subprocess

ROOT = Path('/tmp/djai-tamil-master-chain-review-20261014')
PARENT = Path('/tmp/djai-tamil-first-voice-fresh-20261014')
ENGINE = Path('/tmp/djai-peak-source-20261014')
REVIEWER = Path('/tmp/djai-intro-review-candidates-git-20261014')
IMPLEMENTATION = Path('/tmp/djai-intro-review-evidence-git-20261014/development/mastered-review-chain-candidate/review_mastered_chain.py')
SUPERVISOR = Path('/tmp/djai-ci-current134-successor-20261014/scripts/run_guarded_check.py')
PYTHON = '/workspaces/djai-engine/.venv/bin/python'

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def write(path, data):
    with path.open('x') as stream:
        json.dump(data, stream, indent=2, allow_nan=False); stream.write('\n')

assert not ROOT.exists()
ROOT.mkdir()
assert sha(IMPLEMENTATION) == '6fce7ec32217bfed0e3d55a2803077c527bfbeb5775077b7c22336c45e2acca6'
result = json.loads((PARENT/'postprocess-v2/public-result.json').read_bytes())
separations = list((PARENT/'output').rglob('separation.json')); assert len(separations) == 1
separation = json.loads(separations[0].read_bytes())
paths = {name:Path(result['audio'][name]).resolve(strict=True) for name in ('full','intro')}
paths['canonical'] = Path(separation['canonical_path']).resolve(strict=True)
assert all(path.is_relative_to(PARENT) for path in paths.values())
assert all(sha(path) == result['output_sha256'][path.name] for name,path in paths.items() if name != 'canonical')
paths['encoded'] = ROOT/'parent-encoded.mp3'
# A diagnostic parent encoding is distinct from the already-mastered delivery.
encode = subprocess.run(['ffmpeg','-hide_banner','-nostdin','-v','error','-i',str(paths['full']),
                         '-map','0:a:0','-c:a','libmp3lame','-b:a','320k',str(paths['encoded'])],
                        capture_output=True, check=False, timeout=120)
(ROOT/'encode-stderr.txt').write_bytes(encode.stderr)
assert encode.returncode == 0
gain = json.loads((PARENT/'postprocess-v2/SUMMARY.json').read_bytes())['body_gain_linear']
request = {**{name:str(paths[name]) for name in ('full','intro','canonical')},
           'encoded_path':str(paths['encoded']), 'expected_file_sha256':{name:sha(path) for name,path in paths.items()},
           'cue_source_frame':result['cue_source_frame'], 'phrase_frames':result['construction']['phrase_frames'],
           'final_bar_start_frame':result['construction']['final_bar_start_frame'],
           'body_gain_linear':gain, 'true_peak_ceiling_dbfs':-1.15}
write(ROOT/'PARENT-REQUEST.json',request)
master_paths = {'parent_request':ROOT/'PARENT-REQUEST.json','master':PARENT/'delivery-master/mastered.wav',
                'encoded':PARENT/'delivery-master/mastered.mp3','mastering_receipt':PARENT/'delivery-master/mastering.json'}
chain = {**{name:str(path) for name,path in master_paths.items()},
         'expected_sha256':{name:sha(path) for name,path in master_paths.items()},
         'reviewer_repository':str(REVIEWER),'engine_repository':str(ENGINE)}
write(ROOT/'REQUEST.json',chain)
env = dict(os.environ, PYTHONPATH=str(ENGINE/'src'), PYTHONDONTWRITEBYTECODE='1',
           OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')
actual = subprocess.run([PYTHON,'-B',str(SUPERVISOR),'--minimum-launch-mib','1536','--',
                         PYTHON,'-B',str(IMPLEMENTATION),'--request',str(ROOT/'REQUEST.json'),
                         '--output',str(ROOT/'REVIEW.json')],cwd=ENGINE,env=env,capture_output=True,timeout=650)
(ROOT/'wrapper-stdout.txt').write_bytes(actual.stdout); (ROOT/'wrapper-stderr.txt').write_bytes(actual.stderr)
guard_path = Path(actual.stdout.decode().strip()); assert guard_path.name == 'result.json'
guard = json.loads(guard_path.read_bytes())
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged']
assert all(sha(guard_path.parent/(name+'.txt')) == guard[name+'_sha256'] for name in ('stdout','stderr'))
review = json.loads((ROOT/'REVIEW.json').read_bytes())
summary = {'status':'fresh_saved_chain_review_complete', 'technical_contract_passed':review['technical_contract_passed'],
           'technical_classification':review['technical_classification'],'hard_fail_reasons':review['hard_fail_reasons'],
           'release_decision':review['release_decision'],'professional_qualified':False,
           'review_sha256':sha(ROOT/'REVIEW.json'),'guard_receipt':str(guard_path),'guard_sha256':sha(guard_path),
           'request_sha256':sha(ROOT/'REQUEST.json'),'implementation_sha256':sha(IMPLEMENTATION),
           'input_and_master_hashes_unchanged':all(sha(path)==chain['expected_sha256'][name] for name,path in master_paths.items())}
write(ROOT/'SUMMARY.json',summary)
print(json.dumps(summary))
assert summary['input_and_master_hashes_unchanged'] and review['professional_qualified'] is False
