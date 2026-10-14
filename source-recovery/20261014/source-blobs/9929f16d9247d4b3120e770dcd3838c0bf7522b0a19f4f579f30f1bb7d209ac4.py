"""Preserve terminal metadata without publishing full reference-derived observations."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
src=ROOT/'.runtime/cloud-reports'
dest=ROOT/'evidence/cloud/2026-10-08/postf05890c/authentic-sixth'
registry_path=ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'
registry=json.loads(registry_path.read_bytes())
old=deepcopy(registry['files'])
assert len(old)==1091 and 'authentic_sixth_local_pulse_epoch' not in registry
assert not dest.exists()
def identity(raw): return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
prefix='jam-local-pulse-authentic-sixth-'
guard=json.loads((src/(prefix+'guard.json')).read_bytes())
assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
for kind in ('stdout','stderr'):
    assert identity((src/(prefix+kind+'.txt')).read_bytes())['sha256']==guard[kind+'_sha256']
raw=(src/(prefix+'summary.json')).read_bytes()
summary=json.loads(raw)
assert summary['status']=='complete_technical_diagnostic' and summary['evaluated_transitions']==1
assert summary['evidence_of_artistic_improvement'] is False
plans={}
renders={}
for label in ('baseline','candidate'):
    prediction_raw=(src/(prefix+label+'-prediction.json')).read_bytes()
    assert identity(prediction_raw)=={k:summary['prediction_references'][label][k] for k in ('bytes','sha256')}
    prediction=json.loads(prediction_raw)
    render=json.loads((src/(prefix+label+'-render-status.json')).read_bytes())
    assert render==prediction['rendered'] and render['status']=='complete'
    assert render['frames']==2646000 and render['sample_rate_hz']==44100
    assert render['plan_sha256']==prediction['plan_sha256']
    encoded=json.dumps(prediction['plan'],sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    assert hashlib.sha256(encoded).hexdigest()==prediction['plan_sha256']
    plans[label]=prediction['plan']
    renders[label]={k:render[k] for k in ('status','frames','sample_rate_hz','path','output_sha256','plan_sha256')}
score_summary={}
for label,value in summary['scores'].items():
    assert value['artistic_quality_established'] is value['evidence_of_artistic_improvement'] is False
    score_summary[label]={
        'artistic_quality_established':False,'evidence_of_artistic_improvement':False,
        'coverage':value['coverage'],'reference_scope':value['reference_scope'],
        'dry_event_count':len(value['dry_events']),
        'strict_interior_entry_events':sum(e['kind']=='passage_entry' and any(o['strict_interior'] for o in e['line_observations']) for e in value['dry_events']),
        'strict_interior_exit_events':sum(e['kind']=='passage_exit' and any(o['strict_interior'] for o in e['line_observations']) for e in value['dry_events']),
        'effect_read_count':len(value['effect_reads']),
        'zero_gain_exposure_count':len(value['zero_gain_exposures']),
        'potential_line_overlap_seconds':value['potential_line_overlap']['seconds'],
        'audible_clash_established':value['potential_line_overlap']['audible_clash_established'],
        'prediction_sha256':value['prediction_sha256']}
branches={}
for label in ('first','second'):
    value=json.loads((src/(prefix+label+'-analysis-status.json')).read_bytes())
    branches[label]={'status':value['status'],'branches':{r['name']:r['status'] for r in value['branches']}}
derived={'status':'derived_scoped_summary_from_complete_technical_diagnostic',
    'derivation_policy':'exclude_full_gold_line_observations_transcripts_maps_and_media-v1',
    'original_ignored_summary':{'local_path':str(src/(prefix+'summary.json')),**identity(raw)},
    'original_cloud_summary':summary['summary_path'],'source_rows':summary['source_rows'],
    'evaluated_transitions':1,'target_frames':2646000,'duration_seconds':60,
    'planning_status':summary['planning']['status'],'planner_policy':summary['planning']['planner_policy'],
    'render_metadata':renders,'prediction_references':summary['prediction_references'],
    'analysis_branch_statuses':branches,'score_aggregates':score_summary,
    'reference_scope':summary['reference_scope'],'evidence_of_artistic_improvement':False,
    'baseline_and_candidate_execution_controls_equal':all(plans['baseline'].get(k)==plans['candidate'].get(k) for k in
        ('tracks','transitions','effect_automation','master_fade_in_frames','master_fade_out_frames')),
    'scope':'One reused English/French pair diagnostic. Two actual sixty-second renders, not public create_mix or full-set acceptance. No independent beat, lyric, voice, instrument, Arabic, chorus or expert-artistic accuracy. Waveform hashes differ; equality of execution controls is not an audio-byte equality claim.'}
review_dir=ROOT/'.runtime/authentic-sixth-terminal-review'
assert (review_dir/'REVIEW.json').is_file() and (review_dir/'REVIEW.md').is_file()
dest.mkdir()
names=[prefix+s for s in ('guard.json','stdout.txt','stderr.txt','protocol.json','first-analysis-status.json','second-analysis-status.json','baseline-render-status.json','candidate-render-status.json')]
new=[]
for name in names:
    value=(src/name).read_bytes()
    with (dest/name).open('xb') as stream: stream.write(value)
    assert (dest/name).read_bytes()==value
    new.append((dest/name,src/name))
for name in ('REVIEW.json','REVIEW.md'):
    value=(review_dir/name).read_bytes()
    with (dest/name).open('xb') as stream: stream.write(value)
    new.append((dest/name,review_dir/name))
target=dest/'SCOPED-SUMMARY.json'
target.write_text(json.dumps(derived,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
new.append((target,src/(prefix+'summary.json')))
ci=sorted(p for p in (dest.parent/'ci').rglob('*') if p.is_file())
assert len(ci)==6
for platform in ('ubuntu-24.04','windows-2022'):
    cases=list(ET.parse(dest.parent/'ci'/platform/'verification/base-tests.xml').iter('testcase'))
    assert len(cases)==1523 and sum(c.find('skipped') is not None for c in cases)==12
    assert all(c.find('failure') is None and c.find('error') is None for c in cases)
new += [(p,p) for p in ci]
prior={r['tracked_path'] for r in old}
for target,original in new:
    rel=target.relative_to(ROOT).as_posix()
    assert rel not in prior
    registry['files'].append({'tracked_path':rel,'original_local_path':str(original),**identity(target.read_bytes()),
        **({'copy_kind':'explicitly_scoped_derivative_not_literal_original'} if target.name=='SCOPED-SUMMARY.json' else {})})
assert len(new)==17 and registry['files'][:len(old)]==old
registry['authentic_sixth_local_pulse_epoch']={
    'guard':{k:guard[k] for k in ('status','returncode','source_inventory_unchanged','elapsed_seconds','peak_process_tree_rss_mib','limits')},
    'diagnostic_status':summary['status'],'evaluated_transitions':1,'render_count':2,'frames_each':2646000,
    'evidence_of_artistic_improvement':False,'source_packet_postflight_identities':197,
    'published_summary_is_derivative':True,'original_summary_not_published':identity(raw),
    'scope':derived['scope']}
registry['postf058_ci']={'commit':'f05890cffb55c1850bc6d6029793d196257a92d5','run':37801454197,
    'linux':{'collected':1523,'passed':1511,'skipped':12,'xml_seconds':133.326},
    'windows':{'collected':1523,'passed':1511,'skipped':12,'xml_seconds':210.436},
    'native_public_model_gates_selected':False,'optional_jobs_skipped':5}
registry_path.write_text(json.dumps(registry,ensure_ascii=False,indent=2,sort_keys=True)+'\n',encoding='utf-8')
text='''
## First completed retained-song technical diagnostic

Original absolute-parent guardaa51f13390a24103a5aa3775ca137948 completed0/source inventory unchanged in389.170351161s at1353.59375MiB. The same English/French source pair produced both genuine60-second baseline/candidate renders, each2,646,000frames at44.1kHz. Predictions were frozen before the publisher reference was read. All197 packet identities matched afterward. Both analyses remain partial: voice/sound/lyrics/pitch/notes completed; stems unavailable and sections dependent-unavailable.

This is a reused one-transition technical diagnostic, not public create_mix or expert quality. Baseline and candidate executed the same bass exchange controls; no artistic improvement is established. Each line-envelope comparison records one strict-interior exit and unknown scheduled coverage. Zero mapped potential line overlap does not establish absence of vocal clashes. Full reference-derived observations/transcripts/maps/audio remain unpublished; SCOPED-SUMMARY is explicitly a derivative bound to the original ignored summary hash.

Exactf058 CI37801454197 succeeded: both1523collected/1511pass/12skip/0failerror; XML133.326s Linux/210.436s Windows. Five optional jobs and native/public/model gates were unselected. Seventeen scoped/literal metadata files extend the registry1091 to1108, retaining every prior row. Chorus, Arabic, comprehensive understanding and expert performance remain unfinished.
'''
for path in (ROOT/'docs/PROGRESS.md',ROOT/'evidence/cloud/2026-10-07/README.md'):
    with path.open('a',encoding='utf-8',newline='') as stream: stream.write(text)
print(json.dumps({'previous':len(old),'current':len(registry['files']),'new_files':len(new),'authentic_status':summary['status'],'scoped_derivative':True}))
