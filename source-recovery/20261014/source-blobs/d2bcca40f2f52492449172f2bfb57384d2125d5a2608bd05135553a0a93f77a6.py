"""Close the delivered artifact with explicit bar geometry and recovery status."""
from pathlib import Path
import hashlib
import json
import subprocess
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
RUN = Path(__file__).resolve().parent
FOLDER = ROOT/'demo-output/el-haraka-vocal-entry-corrected-20261014'
report = json.loads((FOLDER/'preparation-rebound.json').read_text(encoding='utf8'))
rate = report['sample_rate_hz']
c = report['construction']
offsets = c['source_bar_offsets_frames']
assert len(offsets) == 5 and offsets[0] == 0 and offsets[-1] == c['phrase_frames']
assert c['intro_frames'] == 2*c['phrase_frames'] == report['cue_output_frame']
assert report['selection']['beats_per_bar'] == 4
seconds = c['intro_frames']/rate
bpm = 32*60/seconds
page = FOLDER/'waveform.html'
text = page.read_text(encoding='utf8')
insert = '<p id="bar-duration">Intro: <strong>8 bars / 32 beats / %.2f seconds</strong>. The selected four-bar phrase is repeated twice. Its average grid tempo is approximately %.2f BPM; effects stay within bar 8.</p>' % (seconds, bpm)
assert 'id="bar-duration"' not in text
text = text.replace('<h2>Actual saved WAV: first 45 seconds</h2>', insert+'<h2>Actual saved WAV: first 45 seconds</h2>')
page.write_text(text, encoding='utf8', newline='\n')
states = json.loads(subprocess.check_output(['gh','codespace','list','--json','name,state'], cwd=ROOT))
assert next(x for x in states if x['name']=='djai-development-6v9g59vpxqjj25jg9')['state'] == 'Shutdown'
closure = {'status':'confirmed_shutdown', 'observed_at':datetime.now(timezone.utc).isoformat(),
           'codespaces':states, 'additional_CI_authorized_usd':1, 'additional_CI_launched':False,
           'publication_blocker':'Automatic approval review rejected publication/new guard/CI dispatch command: blocked by policy.',
           'prior_cost_guard_preserved':True}
(RUN/'CLOUD-CLOSED.json').write_text(json.dumps(closure, indent=2)+'\n', encoding='utf8')
checkpoint = '''# El Haraka correction recovery checkpoint

## Delivered and verified

- Production commit0153f549fd9794feb34e17ad878e98252a030c6b produced the corrected recording on the approved existing cloud machine.
- New delivered folder: demo-output/el-haraka-vocal-entry-corrected-20261014.
- Eight bars,32beats,19.56seconds; average selected-phrase grid98.16BPM. One four-bar phrase repeats twice; gesture occupies the final bar.
- Estimated source cue19.60seconds; estimated first lyric0.06seconds after the intro.
- Fresh independent saved-PCM audit, original decode comparison,121module exact-commit hashes,26returned file hashes, repeated pre-effect identity and unmodified body identity passed. Gap0frames.
- Fresh saved WAV handoff passed engineering policy; momentary−0.6LU,short-term+0.2LU. Cloud-produced320kbpsMP3 freshly remeasured−14.0LUFS,−1.2dBTP.
- Stem artifacts, lead-vocal semantics and professional musical judgment remain unqualified. Numeric checks do not qualify music taste.

## GitHub and pending verification

- PR#1 remains OPEN/BLOCKED at0153f549fd9794feb34e17ad878e98252a030c6b; no merge and auto-merge disabled.
- Latest full selectedCI38481567859: baseLinux1failed1840passed9skipped2deselected; one test fixture mutated raw evidence through shared dictionaries. Remainingjobs canceled by approved budgetguard.
- Deep-copy fixture repair has actual cloud focused3passed62deselected,exit0. Full cloud pre-fix suite1891passed1failed5skipped. Neither is a fresh fullCI pass of pending fix.
- Pending15stagedfiles: fixture+14CIadmission metadata/preparation. Workflow digest updated in workingtree only, not staged. Exact522INDEXauthorityrow proof and staged/unstaged whitespace checks passed.
- Both source-publication/newcostguard/dispatch compound and earliercostguardreplacement were rejected by automatic approval review with only blocked by policy. Do not re-execute through another tool, script or agent to bypass.
- User authorized one additionalCIattempt/US$1; no such attempt launched. Publication and the fresh bounded fullCI remain blocked by tool approval, not by missing user authorization.
- LinuxActions routeUbicloud;GitHubhostedWindows is the user-approved soleexception. Never merge until exactpublishedheadallrequiredCIand independentintegrationverification pass.

## Preservation

- Both existingCodespaces confirmedShutdown; resource guard preserved.
- Originalmedia,rawremoteoriginreceipts,failedcandidateevidence,ignoredunfinishedsource and requiredmodels preserved. No automaticcleanup before verifiedpublication.
- Read DELIVERY-CHECK.json,CLOUD-CLOSED.json,caption-testfix.xml and final stagedproof for exact outcomes before resuming. Fresh current state is mandatory.
'''
(RUN/'CHECKPOINT.md').write_text(checkpoint, encoding='utf8', newline='\n')
data_start = text.index('const d=')+len('const d=')
data_end = text.index(';\nconst ns=', data_start)
data = json.loads(text[data_start:data_end])
assert len(data['bars']) == 9 and data['bars'][0] == 0 and data['bars'][-1] == seconds
assert data['cue'] == seconds
for link in ('independent-audit.json','mp3-export-receipt.json','delivery-evidence.json'):
    assert (FOLDER/link).is_file()
export = json.loads((FOLDER/'mp3-export-receipt.json').read_text(encoding='utf8'))
assert hashlib.sha256(Path(export['path']).read_bytes()).hexdigest() == export['sha256']
result = {'status':'passed_delivery_geometry_and_closure','bars':8,'beats':32,'seconds':seconds,
          'estimated_average_phrase_bpm':bpm, 'waveform_boundary_count':len(data['bars']),
          'cloud_state':'Shutdown','fresh_full_CI_passed':False,'professional_qualified':False}
(RUN/'DELIVERY-CLOSURE-CHECK.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf8')
print(json.dumps(result))
