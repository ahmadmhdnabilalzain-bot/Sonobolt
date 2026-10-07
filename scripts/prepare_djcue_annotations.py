"""Acquire pinned annotation-only M-DJCUE, preserve raw data and audit issues."""
import hashlib,json,math,time,urllib.request,urllib.parse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'benchmarks/djcue-annotations'
REV='7fd692c793a4a4744ab61e409854302269b0974c';REPO='MZehren/M-DJCUE';CAP=2*1024*1024

def digest(data):return hashlib.sha256(data).hexdigest()
def gitblob(data):return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
def put(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():
  if path.read_bytes()!=data:raise ValueError('Preserve changed existing artifact: '+str(path))
 else:
  with path.open('xb') as f:f.write(data)
def encoded(data):return (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
def finite(x):return not isinstance(x,bool) and isinstance(x,(int,float)) and math.isfinite(x)
def main():
 started=time.monotonic();downloaded=0
 def fetch(url,limit):
  nonlocal downloaded
  request=urllib.request.Request(url,headers={'User-Agent':'DJAI-annotation-audit'})
  with urllib.request.urlopen(request,timeout=30) as response:
   chunks=[];size=0
   while True:
    if time.monotonic()-started>600:raise TimeoutError('600-second acquisition deadline')
    b=response.read(65536)
    if not b:break
    size+=len(b);downloaded+=len(b)
    if size>limit or downloaded>CAP:raise ValueError('Annotation download budget exceeded')
    chunks.append(b)
  return b''.join(chunks)
 treepath=OUT/'publisher-tree.json'
 treebytes=treepath.read_bytes() if treepath.exists() else fetch(f'https://api.github.com/repos/{REPO}/git/trees/{REV}?recursive=1',256*1024)
 tree=json.loads(treebytes)
 if tree.get('sha')!=REV or tree.get('truncated'):raise ValueError('Unexpected publisher tree')
 selected=[x for x in tree['tree'] if x['type']=='blob' and (x['path'].startswith('annotations/') and x['path'].endswith('.jams') or x['path'] in {'LICENSE','README.md','scripts/cue_point.json'})]
 annotations=[x for x in selected if x['path'].endswith('.jams')]
 if len(annotations)!=134 or sum(x['size'] for x in annotations)!=616826:raise ValueError('Pinned annotation inventory mismatch')
 put(treepath,treebytes);inventory=[];tracks=[]
 for index,item in enumerate(selected):
  name=item['path'];parts=Path(name).parts
  if '..' in parts or Path(name).is_absolute() or '\\' in name or item['mode']!='100644':raise ValueError('Unsafe publisher path/mode')
  url=f'https://raw.githubusercontent.com/{REPO}/{REV}/'+urllib.parse.quote(name,safe='/')
  path=OUT/'original'/name
  data=path.read_bytes() if path.exists() else fetch(url,item['size'])
  if len(data)!=item['size'] or gitblob(data)!=item['sha']:raise ValueError('Publisher Git blob identity mismatch: '+name)
  put(path,data);inventory.append({'path':str(path),'publisher_path':name,'url':url,'bytes':len(data),'git_blob_sha1':item['sha'],'sha256':digest(data)})
  if not name.endswith('.jams'):continue
  raw=json.loads(data);meta=raw['file_metadata'];duration=meta['duration'];issues=[]
  if not finite(duration) or duration<=0:raise ValueError('Invalid track duration')
  annotators=[]
  for ai,a in enumerate(raw['annotations']):
   if a['namespace']!='cue_point':raise ValueError('Unexpected namespace')
   author=a['annotation_metadata']['annotator'];cues=[];previous=-1
   for ci,cue in enumerate(a['data']):
    t=cue['time'];d=cue.get('duration');label=cue['value']['label'];problems=[]
    if not finite(t) or t<0 or t>duration:problems.append('time_outside_track_or_nonfinite')
    if d is not None and (not finite(d) or d<0 or finite(t) and t+d>duration+1e-6):problems.append('duration_outside_track_or_invalid')
    if label not in ('IN','OUT'):problems.append('unsupported_label')
    if label=='IN' and d not in (None,0):problems.append('nonzero_IN_duration')
    if finite(t) and t<previous:problems.append('not_time_sorted')
    if finite(t):previous=t
    if problems:issues.append({'annotation_index':ai,'cue_index':ci,'issues':problems})
    cues.append({'cue_index':ci,'time_seconds':t,'duration_seconds':d,'label':label,'comment':cue['value'].get('comment'),'publisher_confidence':cue.get('confidence'),'validation_issues':problems})
   annotators.append({'annotation_index':ai,'annotator':author,'cues':cues})
  if len(annotators)!=3:issues.append({'issues':['annotator_count_not_three']})
  # Agreement is described per original cue, never a collapsed consensus label.
  for a in annotators:
   for cue in a['cues']:
    peers=[]
    if not cue['validation_issues']:
     for other in annotators:
      hits=[c['cue_index'] for c in other['cues'] if not c['validation_issues'] and c['label']==cue['label'] and abs(c['time_seconds']-cue['time_seconds'])<=.5+1e-12]
      if hits:peers.append({'annotation_index':other['annotation_index'],'cue_indices':hits})
    cue['same_label_annotator_neighbors_within_0_5_seconds']=peers
    cue['supporting_annotator_count']=len(peers)
  tracks.append({'id':digest(name.encode())[:20],'publisher_path':name,'annotation_sha256':digest(data),'metadata':meta,'annotators':annotators,'validation_issues':issues,'coverage':{'IN':'intro through first core beat only','OUT':'not before core','core_start_seconds':None,'core_boundary_status':'not separately annotated; do not infer from maximum IN or minimum OUT','unmarked_regions':'unknown, not negative labels'}})
  if len(tracks)%25==0:print('Validated',len(tracks),flush=True)
 report={'status':'annotation_only_inventory_with_explicit_issues','repository':REPO,'revision':REV,'license':'GPL-3.0 repository license retained; no audio license conveyed','attribution':'M-DJCUE authors and individual annotator metadata preserved; cite retained publisher README/poster reference.','publisher_tree_sha256':digest(treebytes),'files':inventory,'tracks':tracks,'summary':{'tracks':len(tracks),'annotation_bytes':sum(x['size'] for x in annotations),'annotation_sets':sum(len(t['annotators']) for t in tracks),'cues':sum(len(a['cues']) for t in tracks for a in t['annotators']),'tracks_with_validation_issues':sum(bool(t['validation_issues']) for t in tracks),'tracks_with_mirrors':sum(bool(t['metadata'].get('identifiers',{}).get('mirrors')) for t in tracks)},'agreement_method':'Per-cue same-label radius0.5seconds, count each annotator at most once; includes self. Neighborhoods need not form transitive clusters; no consensus truth or quality probability.','limitations':['No audio acquired or mapped.','Core boundary absent: exact eligible evaluation windows require separate evidence.','No missing-cue negative truth; no rendered-transition quality ratings.','Duration metadata and mirror affine mapping are publisher claims, not verified audio alignment.']}
 put(OUT/'inventory.json',encoded(report));print(json.dumps(report['summary']));print('Downloaded bytes this run',downloaded)
if __name__=='__main__':main()
