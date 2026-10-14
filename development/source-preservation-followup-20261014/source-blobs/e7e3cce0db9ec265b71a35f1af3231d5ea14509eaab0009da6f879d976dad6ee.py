"""Read back the original fixed-cohort render against the published opening veto."""
from pathlib import Path
import hashlib, json, subprocess
import soundfile as sf
from djai.intro_selection import _bound_vocal_phrase
from djai.intro_preparation import verify_vocal_entry_evidence_publication

REPO=Path('/tmp/djai-tamil-first-voice-fresh-20261014/repository')
CASE=Path('/tmp/djai-intro-corpus-candidate-development-20261014/cases/jamendo-157912-track-01')
OUT=Path('/tmp/djai-welcome-opening-readback-20261014')
def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
assert subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip()=='4be4c2f3f1dde6381b10dd7e5b79ee1b38e35787'
assert sha(REPO/'src/djai/intro_selection.py')=='a2deb75bf77f14288d15f34f74733495982ebef96b02b793f909612da7f32cf9'
assert sha(CASE/'source.mp3')=='7f317d8003c9b286f0d5001c263cb311991b490423b6cc1139e3e7cbcd50cac9'
evidence_paths=[]
for path in (CASE/'output/analysis').glob('*/intro.json'):
    data=json.loads(path.read_bytes())
    if data.get('evidence_kind')=='corroborated_vocal_phrase':evidence_paths.append(path)
assert len(evidence_paths)==1
path=evidence_paths[0]; evidence=json.loads(path.read_bytes()); before=sha(path)
verify_vocal_entry_evidence_publication(evidence,path.parent,CASE/'source.mp3')
separation_paths=list((CASE/'output/analysis').glob('*/separation.json'));assert len(separation_paths)==1
separation=json.loads(separation_paths[0].read_bytes())
rows=separation['stems'];assert len(rows)==4 and {row['name'] for row in rows}=={'drums','bass','other','vocals'}
row=next(row for row in rows if row['name']=='vocals')
stem=Path(row['path']).resolve(strict=True);assert stem.is_relative_to(CASE) and sha(stem)==row['sha256']
info=sf.info(stem)
assert (info.frames,info.channels,info.samplerate)==(row['frames'],row['channels'],row['sample_rate_hz'])
try:
    selected=_bound_vocal_phrase(evidence,stem,info.frames,info.samplerate,.5)
    status='opening_evidence_admitted_experimental_only'; refusal=None
except ValueError as error:
    selected=None;status='opening_evidence_refused';refusal=str(error)
assert sha(path)==before and sha(CASE/'source.mp3')=='7f317d8003c9b286f0d5001c263cb311991b490423b6cc1139e3e7cbcd50cac9'
summary={'status':status,'refusal':refusal,'first_word_seconds':None if selected is None else selected['onset_frame']/info.samplerate,
         'evidence_sha256':before,'producer_original_cohort_unchanged':True,'no_new_inference':True,
         'professional_qualified':False,'human_first_voice_ground_truth':'unavailable'}
assert not OUT.exists();OUT.mkdir()
(OUT/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
