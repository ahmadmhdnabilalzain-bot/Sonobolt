"""Audit actual fresh Tamil files and create the separate constant-gain delivery."""
from pathlib import Path
from types import SimpleNamespace
import hashlib, importlib.util, json, os, subprocess

ROOT = Path('/tmp/djai-tamil-first-voice-fresh-20261014')
REPO = ROOT/'repository'
COMMIT = '4be4c2f3f1dde6381b10dd7e5b79ee1b38e35787'
GUARD = REPO/'.runtime/verification/guarded-a08f881a50724f6c82d3763866a5576d'
DRIVER = Path('/tmp/djai-intro-combined-candidate-20261014/run_cloud_candidate.py')
AUDITOR = Path('/tmp/djai-intro-combined-candidate-20261014/independent_audit.py')
ORIGINAL_SOURCE = Path('/tmp/djai-intro-corpus-results-development-20261014-v3/cases/archive-uyirinvali/source.mp3')

def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def load(name, path):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

def git(*args):
    return subprocess.check_output(['git','-C',str(REPO),*args], text=True).strip()

assert git('rev-parse','HEAD') == COMMIT and not git('diff','--name-only')
freeze = json.loads((ROOT/'INPUT-FREEZE.json').read_text())
assert {p.relative_to(REPO).as_posix():sha(p) for p in sorted((REPO/'src').rglob('*.py'))} == freeze['source_files_sha256']
guard = json.loads((GUARD/'result.json').read_text())
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged']
assert all(sha(GUARD/(name+'.txt')) == guard[name+'_sha256'] for name in ('stdout','stderr'))
result = json.loads((GUARD/'stdout.txt').read_text())
assert result['preparation_status'] == 'prepared_experimental' and result['professional_qualified'] is False
assert result['source_sha256'] == freeze['source_file_sha256']
assert sha(DRIVER) == 'd0db3a200025aa020e7e4a0d0381d55f03e3a654480562534360b4af84965679'
assert sha(AUDITOR) == '686be7ddfc570891d42346e8282e93fc62ff8eada0c6e4b592d18bd8c63fde69'
os.environ['DJAI_CORPUS_REPOSITORY'] = str(REPO)
driver = load('frozen_tamil_driver', DRIVER); observer = load('frozen_tamil_auditor', AUDITOR)
destination = ROOT/'postprocess-v2'; destination.mkdir(exist_ok=False)
driver.atomic(destination/'public-result.json', result)
full,intro,preview = [driver.within(result['audio'][name],ROOT) for name in ('full','intro','preview')]
assert all(sha(path) == result['output_sha256'][path.name] for path in (full,intro,preview))
dependencies = dict(result['dependencies_sha256'])
# This preflight declared an existing immutable input outside the new output
# root. Admit only that exact guarded command input; retain the original closed
# ownership check for every remaining dependency and installed model asset.
assert guard['command'][:5] == ['/workspaces/djai-engine/.venv/bin/python','-B','-m','djai','prepare-intro']
assert Path(guard['command'][5]).resolve(strict=True) == ORIGINAL_SOURCE.resolve(strict=True)
assert sha(ORIGINAL_SOURCE) == freeze['source_file_sha256']
if str(ORIGINAL_SOURCE) in dependencies:
    assert dependencies.pop(str(ORIGINAL_SOURCE)) == freeze['source_file_sha256']
driver.atomic(destination/'declared-original-source-admission.json', {
    'source_path':str(ORIGINAL_SOURCE),'sha256':sha(ORIGINAL_SOURCE),
    'preflight_sha256':sha(ROOT/'INPUT-FREEZE.json'),'guard_receipt_sha256':sha(GUARD/'result.json'),
    'guard_command_input_matched':True,'arbitrary_external_paths_allowed':False})
driver.atomic(destination/'used-model-dependencies.json', driver.verify_dependencies(dependencies,ROOT,(REPO/'models').resolve(strict=True)))
separations = list((ROOT/'output').rglob('separation.json')); assert len(separations) == 1
separation = json.loads(separations[0].read_text()); assert separation['source_sha256'] == result['source_sha256']
canonical = driver.within(separation['canonical_path'],ROOT)
args = SimpleNamespace(headroom_policy='uniform_output_gain',vocal_pickup_policy='preserve_half_beat_pickup',source_status='published')
gain = driver.verify_output_policy(result,args,full)
construction = result['construction']
audit = observer.audit_intro(full,intro,canonical,result['cue_source_frame'],construction['phrase_frames'],construction['final_bar_start_frame'],body_gain_linear=gain)
driver.verify_audit_association(audit,result,full,intro,canonical,gain,uniform=True)
driver.atomic(destination/'independent-pcm-audit.json',audit)
geometry = driver.eight_geometry(result,intro); driver.atomic(destination/'eight-bar-geometry.json',geometry)
from djai.quality import loudness, master_peak_copy
from djai.intro_preparation import audit_intro_handoff
handoff = audit_intro_handoff(full,result['cue_output_frame'])
driver.atomic(destination/'fresh-parent-handoff.json',handoff)
assert handoff['status'] == 'passed_engineering_policy'
native = driver.probe(full,minimum=.4,maximum=1200)
levels = loudness(full,native['duration_seconds']); driver.atomic(destination/'fresh-parent-full-levels.json',levels)
assert levels['status'] == 'measured' and levels['true_peak_dbfs'] <= -1.15
master = master_peak_copy(full,ROOT/'delivery-master',ceiling_dbfs=-3.,export_mp3=True)
assert master['wav_levels']['true_peak_dbfs'] <= -3.1 and master['mp3_levels']['true_peak_dbfs'] <= -3.1
driver.atomic(destination/'delivery-master-result.json',master)
cue = result['selection']['cue_selection']
summary = {'status':'rendered_independently_audited_and_peak_mastered_not_musically_qualified',
           'github_commit':COMMIT,'source_sha256':result['source_sha256'],
           'intro_seconds':geometry['intro_seconds'],'estimated_bars':geometry['bar_count'],
           'source_cue_seconds':result['cue_source_frame']/result['sample_rate_hz'],
           'first_word_seconds':cue['vocal_onset_frame']/result['sample_rate_hz'],
           'body_gain_linear':gain,'master_gain_linear':master['applied_gain_linear'],
           'wav_true_peak_dbfs':master['wav_levels']['true_peak_dbfs'],
           'mp3_true_peak_dbfs':master['mp3_levels']['true_peak_dbfs'],
           'master_output_sha256':master['output_sha256'],'independent_pcm_contract':True,
           'professional_qualified':False,'first_vocal_ground_truth':'unavailable','merge_clearance':False}
driver.atomic(destination/'SUMMARY.json',summary)
assert git('rev-parse','HEAD') == COMMIT and not git('diff','--name-only')
assert {p.relative_to(REPO).as_posix():sha(p) for p in sorted((REPO/'src').rglob('*.py'))} == freeze['source_files_sha256']
assert sha(ORIGINAL_SOURCE) == freeze['source_file_sha256']
print(json.dumps(summary))
