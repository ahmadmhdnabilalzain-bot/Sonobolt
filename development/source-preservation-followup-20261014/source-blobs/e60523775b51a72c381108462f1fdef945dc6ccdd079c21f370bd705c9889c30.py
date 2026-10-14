"""Peak-only derivative of the retained experimental Welcome render; never musical approval."""
from pathlib import Path
import hashlib, json
from djai.quality import master_peak_copy

CASE=Path('/tmp/djai-intro-corpus-candidate-development-20261014/cases/jamendo-157912-track-01')
OUT=Path('/tmp/djai-welcome-peak-minus3-20261014')
def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()
opening=json.loads(Path('/tmp/djai-welcome-opening-readback-20261014/SUMMARY.json').read_bytes())
assert opening['status']=='opening_evidence_admitted_experimental_only' and opening['professional_qualified'] is False
result=json.loads((CASE/'public-result.json').read_bytes())
assert result['source_sha256']=='7f317d8003c9b286f0d5001c263cb311991b490423b6cc1139e3e7cbcd50cac9'
full=Path(result['audio']['full']).resolve(strict=True)
assert full.is_relative_to(CASE) and sha(full)==result['output_sha256'][full.name]
before=sha(full)
master=master_peak_copy(full,OUT,ceiling_dbfs=-3.,export_mp3=True)
assert master['status']=='passed_engineering_peak_copy' and master['wav_levels']['true_peak_dbfs']<=-3.1 and master['mp3_levels']['true_peak_dbfs']<=-3.1
assert sha(full)==before and master['source_sha256']==before
summary={'status':'saved_experimental_render_peak_copy_passed_musical_hold',
         'parent_sha256':before,'output_sha256':master['output_sha256'],
         'wav_true_peak_dbfs':master['wav_levels']['true_peak_dbfs'],
         'mp3_true_peak_dbfs':master['mp3_levels']['true_peak_dbfs'],
         'applied_gain_linear':master['applied_gain_linear'],
         'pcm_audit':master['pcm_audit'],'professional_qualified':False,
         'human_first_voice_ground_truth':'unavailable','dynamic_processing_applied':False}
(OUT/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary))
