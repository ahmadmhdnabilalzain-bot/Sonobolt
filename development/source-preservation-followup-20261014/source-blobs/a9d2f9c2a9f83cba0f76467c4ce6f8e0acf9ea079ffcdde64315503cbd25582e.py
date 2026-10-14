"""Posthoc lexical onset comparison: no inference, no relabeling, no musical pass claim."""
from pathlib import Path
import json,hashlib,math
ROOT=Path('/tmp/djai-manual-cue-dev-run-20261014')
SOURCES=Path('/tmp/djai-genre-expansion-20261014/manual-cue-three')
def sha(p):
 with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):return json.loads(Path(p).read_text())
summary=read(ROOT/'SUMMARY.json')
assert summary['completed']==summary['expected']==2 and summary['withheld_run'] is False and summary['ground_truth_read'] is False
freeze=read(ROOT/'BLIND-INPUT-FREEZE.json');assert sha(ROOT/'BLIND-INPUT-FREEZE.json')==summary['blind_freeze_sha256']
assert freeze['ground_truth_read'] is False
# Freeze every existing producer/result/auditor JSON before inspecting any labels.
outcome_hashes={p.relative_to(ROOT).as_posix():sha(p) for row in freeze['tracks'] for p in (ROOT/row['case_id']).rglob('*.json')}
records=[]
for row in freeze['tracks']:
 assert row['split_proposal']=='development'
 case=ROOT/row['case_id'];original=Path(row['source_path'])
 assert sha(original)==row['source_sha256']
 gt_path=SOURCES/row['case_id']/'WITHHELD-MANUAL-ANNOTATION-RESEARCH-ONLY.json'
 gt=read(gt_path);first=gt['words'][0]
 assert type(first['start']) in (int,float) and math.isfinite(first['start'])
 # Text remains inside original research files; report timing/confidence only.
 voices=[]
 for p in (case/'output').rglob('intro.json'):
  report=read(p)
  if report.get('evidence_kind')=='corroborated_vocal_phrase' and report.get('source_sha256')==row['source_sha256']:
   voices.append((p,report))
 record={'case_id':row['case_id'],'source_sha256':row['source_sha256'],'annotation_sha256':sha(gt_path),
  'human_first_lexical_word_seconds':first['start'],'human_first_lexical_word_end_seconds':first['end'],
  'human_flags':{k:gt[k] for k in ('non_lexical','polyphonic','lyric_overlap')},
  'blind_case_status':read(case/'CASE-SUMMARY.json')['status'],'recovered_engineering_status':read(case/'RECOVERED-CASE-SUMMARY.json')['status'] if (case/'RECOVERED-CASE-SUMMARY.json').exists() else None,'vocal_report_count':len(voices),
  'first_bar_ground_truth_available':False,'professional_qualified':False,
  'limitations':['Human labels identify lexical words, not necessarily first phonation, adlibs, or first musical bar.',
  'Native MP3 start time and encoder skip samples are retained; no arbitrary offset correction is applied.',
  'Exact recording bytes match the pinned annotation audio, but annotator/decoder time-origin uncertainty is uncalibrated.',
  'One development comparison does not establish language accuracy, production expertise, or heldout transfer.',
  'Possible pretraining exposure to public dataset recordings has not been audited.']}
 if len(voices)==1:
  p,report=voices[0];rate=report['sample_rate_hz'];words=report['transcription']['words']
  assert report['time_origin_seconds']==0
  record.update(vocal_report_path=str(p),vocal_report_sha256=sha(p),word_count=len(words),reported_clock_sample_rate_hz=rate,
   coverage_start_seconds=report['transcription']['coverage_start_frame']/rate,
   coverage_end_seconds=report['transcription']['coverage_end_frame']/rate)
  if words:
   w=words[0];start=w['start_frame']/rate;end=w['end_frame']/rate
   record.update(raw_first_word_start_seconds=start,raw_first_word_end_seconds=end,
    raw_first_word_score=w.get('score'),raw_first_word_minus_human_seconds=start-first['start'],
    raw_word_window_overlaps_human_first_word=bool(start<=first['end'] and end>=first['start']))
  projection=report['transcription'].get('lexical_projection')
  record['lexical_projection_counts']={'kept_words':len(projection.get('words',[])),'excluded_annotations':len(projection.get('excluded',[]))} if isinstance(projection,dict) else None
  if isinstance(projection,dict) and projection.get('words'):
   lexical=projection['words'][0]
   record.update(projected_first_word_start_seconds=lexical['start_frame']/rate,projected_first_word_minus_human_seconds=lexical['start_frame']/rate-first['start'],projected_first_word_score=lexical.get('score'))
  record['first_three_lexical_words']=[{'text':w['text'],'start_seconds':w['start_frame']/rate,'end_seconds':w['end_frame']/rate,'score':w.get('score')} for w in projection.get('words',[])[:3]] if isinstance(projection,dict) else None
  record['first_voice_interval']={'start_seconds':report['intervals'][0]['start_frame']/rate,'end_seconds':report['intervals'][0]['end_frame']/rate} if report.get('intervals') else None
  grids=[]
  for gp in (case/'output').glob('intro-grid-*/grid.json'):
   grid=read(gp)
   if grid.get('source_sha256')==row['source_sha256']:grids.append((gp,grid))
  if len(grids)==1 and words:
   gp,grid=grids[0];beats=grid['beat_frames'];downs=[beats[i] for i in grid['downbeat_indices']]
   anchor=projection.get('words',words)[0]['start_frame'] if isinstance(projection,dict) and projection.get('words') else words[0]['start_frame']
   preceding=[f for f in downs if f<=anchor];following=[f for f in downs if f>anchor]
   nearest=min(beats,key=lambda f:abs(f-anchor))
   record['model_metrical_context']={'grid_path':str(gp),'grid_sha256':sha(gp),'meter_qualified':grid.get('meter_qualified',False),'beats_per_bar':grid['beats_per_bar'],'preceding_downbeat_seconds':preceding[-1]/rate if preceding else None,'following_downbeat_seconds':following[0]/rate if following else None,'nearest_beat_seconds':nearest/rate,'lexical_anchor_minus_nearest_beat_seconds':(anchor-nearest)/rate,'human_word_not_assumed_downbeat':True,'cue_chosen_from_gt':False}
  # No acceptance changes or word removal even if a later timestamp matches better.
  result_path=case/'RESULT.json'
  result=read(result_path)['result']
  if result and result.get('preparation_status')=='prepared_experimental':
   record.update(prepared_source_cue_seconds=result['cue_source_frame']/result['sample_rate_hz'],
    intro_seconds=result['construction']['intro_frames']/result['sample_rate_hz'],
    human_first_word_delay_from_prepared_body_seconds=first['start']-result['cue_source_frame']/result['sample_rate_hz'])
 records.append(record)
assert all(sha(ROOT/path)==identity for path,identity in outcome_hashes.items())
report={'status':'completed_independent_posthoc_timing_comparison_only','ground_truth_used_for_inference':False,
 'withheld_processed':False,'producer_results_unchanged':True,'pre_label_outcome_json_sha256':outcome_hashes,
 'source_freeze_sha256':summary['blind_freeze_sha256'],'records':records,'professional_qualified':False}
p=ROOT/'POSTHOC-MANUAL-CUE-COMPARISON.json'
with p.open('x') as f:json.dump(report,f,indent=2,ensure_ascii=False,allow_nan=False);f.write('\n')
print(json.dumps({'cases':len(records),'path':str(p),'sha256':sha(p),'professional_qualified':False}))