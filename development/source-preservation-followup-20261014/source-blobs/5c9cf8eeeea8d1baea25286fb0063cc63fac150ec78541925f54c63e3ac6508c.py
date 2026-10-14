"""Acquire remaining10 pinned manual-cue recordings; labels separate; no models."""
from pathlib import Path,PurePosixPath
import json,hashlib,re,signal,time,urllib.request,urllib.parse,subprocess
ROOT=Path('/tmp/djai-genre-expansion-20261014/followup-20261014/manual-cue-remaining');ROOT.mkdir(exist_ok=False)
PARENT=Path('/tmp/djai-genre-expansion-20261014/manual-cue-three')
ROSTER=ROOT.parent/'MANUAL-THIRTEEN-BLIND-METADATA-ROSTER.json'
META=PARENT/'PINNED-METADATA-RESEARCH-ONLY.jsonl';REV='de188c963fd4539bc769b3feb83582e5a9595e36'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(META)=='a214dbc7ca88fee4e41effa559502777365f5798e28ef585812e8413330be73b'
rows=[r for r in json.loads(ROSTER.read_text())['tracks'] if not r['previous_known_case']]
assert len(rows)==10 and len({r['recording_family_id'] for r in rows})==10
(ROOT/'BLIND-INPUT-ROSTER.json').write_bytes(ROSTER.read_bytes());input_sha=sha(ROSTER)
metadata=[json.loads(line) for line in META.read_text().splitlines()];trees={};results=[];source_hashes={}
def deadline(signum,frame):raise TimeoutError('Absolute public request deadline exceeded')
signal.signal(signal.SIGALRM,deadline)
def fetch(url,p,limit,seconds):
 signal.alarm(seconds)
 try:
  assert urllib.parse.urlsplit(url).scheme=='https'
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'DJAI-pinned-source-acquisition/1.0'}),timeout=25) as r:
   assert urllib.parse.urlsplit(r.url).scheme=='https'
   declared=r.headers.get('Content-Length');declared=int(declared) if declared is not None else None
   if declared is not None and declared>limit:raise ValueError('Declared publisher response exceeds limit')
   count=0
   with p.open('xb') as f:
    while True:
     b=r.read1(min(1024**2,limit-count+1))
     if not b:break
     count+=len(b)
     if count>limit:raise ValueError('Actual publisher response exceeds limit')
     f.write(b)
   if declared is not None and count!=declared:raise ValueError('Truncated publisher response')
   return {'url':url,'final_url_host':urllib.parse.urlsplit(r.url).hostname,'status':r.status,'bytes':count,'retries':0}
 finally:signal.alarm(0)
for row in rows:
 case=ROOT/row['recording_family_id'].replace(':','-');case.mkdir()
 result={'recording_family_id':row['recording_family_id'],'name':row['name'],'artist':row['artist'],'title':row['title'],
  'language':row['language'],'publisher_genre':row['publisher_genre'],'dataset_revision':REV,'dataset_metadata_sha256':sha(META),
  'status':'pending','source_selection_before_acquisition':True,'model_runs':0,'engine_runs':0,'ground_truth_included':False,'professional_qualified':False}
 try:
  found=[r for r in metadata if r['name']==row['name']];assert len(found)==1;original=found[0]
  relative=original['file_name'];assert relative==row['pinned_audio_relative_path']
  path=PurePosixPath(relative);assert not path.is_absolute() and '..' not in path.parts and path.suffix=='.mp3'
  assert original['artist']==row['artist'] and original['title']==row['title']
  kind=re.sub(r'^CC\s+','',original['license_type'].strip());assert kind in ('BY','BY-SA')
  parent=str(path.parent)
  if parent not in trees:
   treefile=ROOT/(parent.replace('/','-')+'-PUBLISHER-TREE.json')
   url='https://huggingface.co/api/datasets/jamendolyrics/jamendolyrics/tree/'+REV+'/'+urllib.parse.quote(parent,safe='/')+'?expand=true&recursive=false'
   transfer=fetch(url,treefile,4*1024**2,45)
   trees[parent]={'tree':json.loads(treefile.read_text()),'path':str(treefile),'sha256':sha(treefile),'transfer':transfer}
  tree=trees[parent];matches=[x for x in tree['tree'] if x.get('path')==relative];assert len(matches)==1
  file=matches[0];expected=file.get('lfs',{}).get('oid') or file.get('lfs',{}).get('sha256');size=file.get('lfs',{}).get('size',file.get('size'))
  assert isinstance(expected,str) and re.fullmatch('[0-9a-f]{64}',expected) and type(size) is int and 0<size<=40*1024**2
  (case/'PINNED-PUBLISHER-FILE.json').write_text(json.dumps({'tree_path':tree['path'],'tree_sha256':tree['sha256'],'file':file},indent=2)+'\n')
  source=case/'source.mp3';transfer=fetch(row['source_url'],source,40*1024**2,120)
  assert sha(source)==expected and source.stat().st_size==size
  if expected in source_hashes:raise ValueError('Duplicate exact recording bytes across selected cases')
  source_hashes[expected]=row['recording_family_id']
  probe=json.loads(subprocess.run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(source)],capture_output=True,text=True,check=True,timeout=20).stdout)
  duration=float(probe['format']['duration']);assert 90<=duration<=600
  packets=json.loads(subprocess.run(['ffprobe','-v','error','-select_streams','a:0','-read_intervals','0%+0.1','-show_packets','-of','json',str(source)],capture_output=True,text=True,check=True,timeout=20).stdout)
  (case/'NATIVE-FFPROBE.json').write_text(json.dumps(probe,indent=2,ensure_ascii=False)+'\n')
  (case/'INITIAL-PACKET-ENCODER-DELAY.json').write_text(json.dumps(packets,indent=2)+'\n')
  tags=dict(probe.get('format',{}).get('tags',{}))
  for stream in probe.get('streams',[]):tags.update(stream.get('tags',{}))
  urls=set()
  for value in tags.values():
   urls.update(re.findall(r'https?://creativecommons\.org/licenses/[^\s<>"\']+',str(value)))
  compatible=[]
  for url in urls:
   m=re.fullmatch(r'https?://creativecommons\.org/licenses/(by|by-sa)/(\d\.\d)(/[a-z]{2})?/?',url)
   if m and m[1]==kind.lower():compatible.append(url)
  (case/'EMBEDDED-RIGHTS-DECLARATION.json').write_text(json.dumps({'declared_dataset_type':kind,'urls':sorted(urls),'compatible_versioned_urls':sorted(compatible),'source_sha256':expected},indent=2)+'\n')
  if len(compatible)!=1:raise ValueError('Exact pinned full source lacks one consistent embedded versioned individual license declaration')
  license_url=compatible[0]
  # Reviewer-only original labels stay separate from every blind source descriptor.
  annotation=case/'WITHHELD-MANUAL-ANNOTATION-RESEARCH-ONLY.json'
  annotation.write_text(json.dumps(original,indent=2,ensure_ascii=False)+'\n')
  result.update(status='pinned_full_source_and_individual_rights_declarations_closed_not_audio_qualified',source_path=str(source),source_sha256=expected,source_bytes=size,
   source_url=row['source_url'],source_page_url=row['source_page_url'],license_url=license_url,publisher_tree_path=tree['path'],publisher_tree_sha256=tree['sha256'],
   original_lfs_verified=True,measured_duration_seconds=duration,transfer=transfer,native_probe_sha256=sha(case/'NATIVE-FFPROBE.json'),
   native_start_time_seconds=probe['format'].get('start_time'),initial_packet_sha256=sha(case/'INITIAL-PACKET-ENCODER-DELAY.json'),source_clock_retimed=False,
   reviewer_annotation_sha256=sha(annotation),reviewer_annotation_excluded_from_engine_manifest=True)
 except Exception as e:result.update(status='source_or_rights_closure_failure',error_type=type(e).__name__,error=str(e),partial_outputs_preserved=True)
 result['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
 (case/'SOURCE-ONLY-RESULT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');results.append(result)
 (ROOT/'BLIND-SOURCE-ADMISSION-SUMMARY.json').write_text(json.dumps({'schema_version':1,'input_roster_sha256':input_sha,'tracks':results,'model_runs':0,'engine_runs':0,'ground_truth_included':False,'withheld_inference':False,'replacements':0,'professional_qualified':False},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'recording':row['recording_family_id'],'status':result['status'],'error':result.get('error')},ensure_ascii=False),flush=True)
assert sha(ROSTER)==input_sha and sha(META)=='a214dbc7ca88fee4e41effa559502777365f5798e28ef585812e8413330be73b'