"""Original-timeline human cue proximity observations, never accuracy scores."""
import hashlib
import json
import math
from pathlib import Path

MAX_EVENTS=64
MAX_ANNOTATORS=8
MAX_CUES=1024

def _hash(value):
 return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
def _number(x):return not isinstance(x,bool) and isinstance(x,(int,float)) and math.isfinite(x)

def observe_cue_proximity(track_record,events,*,timeline='original',tolerance_seconds=.5):
 """Distances are proposal minus cue; ties choose earliest time then cue index."""
 if timeline!='original':raise ValueError('Only original annotation timeline is supported')
 if not _number(tolerance_seconds) or not 0<=tolerance_seconds<=10:raise ValueError('Invalid tolerance')
 if not isinstance(track_record,dict) or not isinstance(events,list) or not 1<=len(events)<=MAX_EVENTS:raise ValueError('Invalid track/events shape')
 try: duration=track_record['metadata']['duration']
 except (KeyError,TypeError):raise ValueError('Missing original duration') from None
 if not _number(duration) or not 0<duration<=86400:raise ValueError('Invalid duration')
 reference={}
 for key,limit in [('id',128),('publisher_path',1024),('annotation_sha256',64)]:
  if key in track_record:
   value=track_record[key]
   if not isinstance(value,str) or not 1<=len(value)<=limit:raise ValueError('Invalid reference identity')
   if key=='annotation_sha256' and (len(value)!=64 or any(c not in '0123456789abcdef' for c in value)):raise ValueError('Invalid annotation SHA256')
   reference[key]=value
 reference['status']='provided' if reference else 'unavailable'
 annotators=track_record.get('annotators')
 if annotators is not None and (not isinstance(annotators,list) or len(annotators)>MAX_ANNOTATORS):raise ValueError('Invalid annotator list')
 ids=set()
 for event in events:
  if not isinstance(event,dict) or set(event)!={'id','label','time_seconds','semantic_basis'}:raise ValueError('Invalid event fields')
  identifier=event.get('id');basis=event.get('semantic_basis');t=event.get('time_seconds')
  if not isinstance(identifier,str) or not 1<=len(identifier)<=128 or identifier in ids:raise ValueError('Invalid or duplicate event id')
  ids.add(identifier)
  if event.get('label') not in ('IN','OUT') or not _number(t) or not 0<=t<=duration:raise ValueError('Invalid event label/time')
  if not isinstance(basis,str) or not basis.strip() or len(basis)>1024:raise ValueError('Explicit bounded semantic_basis required')
 clean=[];seen=set();total=0
 for ordinal,a in enumerate(annotators or []):
  if not isinstance(a,dict):raise ValueError('Invalid annotator record')
  author=a.get('annotator')
  if author is not None and (not isinstance(author,dict) or any(not isinstance(k,str) or not isinstance(v,str) or len(k)>128 or len(v)>1024 for k,v in author.items()) or len(author)>8):raise ValueError('Invalid annotator identity')
  index=a.get('annotation_index',ordinal)
  if isinstance(index,bool) or not isinstance(index,int) or index<0 or index in seen:raise ValueError('Invalid annotation index')
  seen.add(index);cues=a.get('cues');valid=[];excluded=[]
  if cues is not None and not isinstance(cues,list):raise ValueError('Invalid cue list')
  total+=len(cues or [])
  if total>MAX_CUES:raise ValueError('Cue budget exceeded')
  cueids=set()
  for ci,c in enumerate(cues or []):
   reasons=[]
   if not isinstance(c,dict):excluded.append({'cue_position':ci,'reasons':['invalid_shape']});continue
   source_index=c.get('cue_index')
   if source_index is not None:
    if isinstance(source_index,bool) or not isinstance(source_index,int) or not 0<=source_index<=1000000 or source_index in cueids:raise ValueError('Invalid or duplicate cue_index')
    cueids.add(source_index)
   t=c.get('time_seconds');d=c.get('duration_seconds');label=c.get('label')
   if label not in ('IN','OUT'):reasons.append('invalid_label')
   if not _number(t) or not 0<=t<=duration:reasons.append('invalid_time')
   if d is not None and (not _number(d) or d<0 or _number(t) and t+d>duration):reasons.append('invalid_duration')
   if label=='IN' and d not in (None,0):reasons.append('nonzero_IN_duration')
   if reasons:excluded.append({'cue_position':ci,'cue_index':source_index,'label':label if label in ('IN','OUT') else None,'reasons':reasons});continue
   valid.append({'cue_position':ci,'cue_index':source_index,'time_seconds':t,'duration_seconds':d,'label':label})
  clean.append({'annotation_index':index,'annotator':author,'reference_status':'missing_cues' if cues is None else 'empty_annotation' if not cues else 'present','valid':valid,'excluded':excluded})
 # Hash only bounded semantic inputs; arbitrary inventory comments/metadata cannot inflate output.
 identity={'reference_identity':reference,'annotator_list_missing':annotators is None,'duration_seconds':duration,'annotators':clean,'events':events,'timeline':timeline,'tolerance_seconds':tolerance_seconds}
 if len(json.dumps(events,ensure_ascii=False,default=str))>128*1024:raise ValueError('Event byte budget exceeded')
 try:input_hash=_hash(identity)
 except (ValueError,TypeError):raise ValueError('Inputs must contain finite JSON values') from None
 rows=[]
 for e in events:
  observations=[]
  for a in clean:
   same=[c for c in a['valid'] if c['label']==e['label']]
   obs={'annotation_index':a['annotation_index'],'valid_same_label_count':len(same),'status':a['reference_status'] if a['reference_status']!='present' else 'no_reference_for_label'}
   if not same and any(c.get('label')==e['label'] for c in a['excluded']):obs['status']='invalid_only_reference_for_label'
   if same:
    nearest=min(same,key=lambda c:(abs(e['time_seconds']-c['time_seconds']),c['time_seconds'],c['cue_position']))
    delta=e['time_seconds']-nearest['time_seconds']
    obs.update(status='observed',nearest_cue_position=nearest['cue_position'],nearest_cue_index=nearest['cue_index'],cue_time_seconds=nearest['time_seconds'],signed_distance_seconds=delta,within_display_tolerance=abs(delta)<=tolerance_seconds)
    intervals=[]
    if e['label']=='OUT':
     for c in same:
      d=c['duration_seconds']
      if d is not None and d>0:
       end=c['time_seconds']+d;t=e['time_seconds'];distance=t-c['time_seconds'] if t<c['time_seconds'] else t-end if t>end else 0.
       intervals.append((abs(distance),c['time_seconds'],c['cue_position'],distance,end))
    if intervals:
     _,start,pos,distance,end=min(intervals)
     obs['OUT_interval_relation']={'cue_position':pos,'cue_index':next(c['cue_index'] for c in same if c['cue_position']==pos),'start_seconds':start,'end_seconds':end,'signed_distance_to_interval_seconds':distance,'relation':'before' if distance<0 else 'after' if distance>0 else 'within_inclusive_bounds'}
    else:obs['OUT_interval_relation']=None
   observations.append(obs)
  rows.append({'event':{k:e[k] for k in ('id','label','time_seconds','semantic_basis')},'status':'observed_references' if clean else 'missing_annotators' if annotators is None else 'empty_annotator_list','annotators':observations})
 result={'status':'annotation_timeline_observations','input_sha256':input_hash,'reference_identity':reference,'implementation_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'timeline':'original','duration_seconds':duration,'tolerance_seconds':tolerance_seconds,'tie_policy':'minimum absolute distance, earliest cue time, earliest original cue position','reference_audit':[{k:a[k] for k in ('annotation_index','annotator','reference_status','excluded')} for a in clean],'events':rows,'limitations':['No audio identity, engine accuracy or rendered quality established.','Unmarked proposals are unknown, never false positives.','Explicit semantic basis is caller supplied, not verified perceived prevalence.','Tolerance is display convention; OUT interval relation is separate from cue proximity.']}
 if len(json.dumps(result,ensure_ascii=False,allow_nan=False).encode())>2*1024*1024:raise ValueError('Output budget exceeded')
 return result
