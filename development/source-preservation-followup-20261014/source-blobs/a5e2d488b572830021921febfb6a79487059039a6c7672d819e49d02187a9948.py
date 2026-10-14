"""One publisher-declared-host attempt for each preserved missing Pop recording."""
from pathlib import Path
import json,hashlib,urllib.request,urllib.parse,re,signal,time,subprocess,shutil
R=Path('/tmp/djai-genre-expansion-20261014/followup-20261014');R.mkdir(exist_ok=False)
OLD=Path('/tmp/djai-genre-expansion-20261014/POP-TEN-SOURCE-ADMISSION.json')
def sha(p,kind='sha256'):return hashlib.new(kind,p.read_bytes()).hexdigest()
assert sha(OLD)=='1c0e66f1e08daa8adcd09088c241829dfac1c264713552071542282de933e17a'
catalog=json.loads(OLD.read_text());rows=[r for r in catalog['tracks'] if r['id'] in ('jamendo-track-135661','jamendo-track-309861')]
assert len(rows)==2
(R/'PRESERVED-POP-TEN-INPUT.json').write_bytes(OLD.read_bytes())
def stop(signum,frame):raise TimeoutError('Absolute retrieval deadline reached')
signal.signal(signal.SIGALRM,stop)
def fetch(url,target,limit,seconds):
 signal.alarm(seconds)
 try:
  parsed=urllib.parse.urlsplit(url)
  assert parsed.scheme=='https' and parsed.hostname.endswith('.archive.org')
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'DJAI-bounded-source-admission/1.0'}),timeout=25) as response:
   last=urllib.parse.urlsplit(response.url);assert last.scheme=='https' and (last.hostname=='archive.org' or last.hostname.endswith('.archive.org'))
   declared=response.headers.get('Content-Length');declared=int(declared) if declared is not None else None
   if declared is not None and declared>limit:raise ValueError('Declared byte limit exceeded')
   count=0
   with target.open('xb') as f:
    while True:
     block=response.read1(min(1024**2,limit-count+1))
     if not block:break
     count+=len(block)
     if count>limit:raise ValueError('Actual byte limit exceeded')
     f.write(block)
   if declared is not None and declared!=count:raise ValueError('Truncated body')
   return {'requested_url':url,'final_url':response.url,'status':response.status,'bytes':count,'retries':0,'deadline_seconds':seconds}
 finally:signal.alarm(0)
results=[]
for row in rows:
 tid=row['id'].removeprefix('jamendo-track-');case=R/tid;case.mkdir()
 result={'track_id':tid,'recording_family_id':row['recording_family_id'],'assigned_genre':'Pop','split_proposal':row['split_proposal'],
 'status':'pending','same_selected_recording':True,'previous_attempts_preserved':True,'model_runs':0,'engine_runs':0,'professional_qualified':False}
 try:
  p=Path('/tmp/djai-genre-expansion-20261014/sdd-pop-four-recovery')/tid/'ARCHIVE-METADATA.json';meta=json.loads(p.read_text())
  expected=row['source_identity_witness'];item='jamendo-'+expected['album_id'].removeprefix('album_')
  assert meta['metadata']['identifier']==item
  host=meta['d1'];assert host in meta['workable_servers'] and host.endswith('.archive.org')
  directory=meta['dir'];assert directory.endswith('/items/'+item)
  originals=[f for f in meta['files'] if f.get('source')=='original' and f.get('artist')==expected['artist'] and f.get('title')==expected['title'] and f.get('album')==expected['album'] and re.fullmatch(r'\d+\.mp3',f['name'])]
  assert len(originals)==1;original=originals[0];ordinal=int(original['name'].split('.')[0])
  assert int(original['track'].split('/')[0])==ordinal
  assert abs(float(original['length'])-row['genre_publisher_metadata']['duration_seconds'])<=.75
  license_original=[f for f in meta['files'] if f.get('source')=='original' and f['name']=='License.txt'];assert len(license_original)==1
  (case/'PINNED-ARCHIVE-METADATA.json').write_bytes(p.read_bytes())
  result.update(metadata_sha256=sha(p),publisher_declared_workable_host=host,publisher_original=original,license_original=license_original[0],
   alternate_method='direct publisher-declared HTTPS workable storage server, zero retries')
  license_path=case/'License.txt';licurl='https://'+host+directory+'/License.txt'
  result['license_transfer']=fetch(licurl,license_path,4*1024**2,45)
  assert license_path.stat().st_size==int(license_original[0]['size']) and sha(license_path,'sha1')==license_original[0]['sha1']
  lines=[]
  for line in license_path.read_text(encoding='utf-8-sig').splitlines():
   m=re.fullmatch(r'\s*(\d+)\s*\|\s*(https?://\S+)\s*',line)
   if m and int(m[1])==ordinal:lines.append((line.strip(),m[2]))
  assert len(lines)==1;line,url=lines[0]
  assert re.fullmatch(r'https?://creativecommons\.org/licenses/(by|by-sa)/\d\.\d(/[a-z]{2})?/?',url)
  result.update(license_url=url,track_license_ordinal=ordinal,track_license_line=line,license_sha256=sha(license_path))
  source_url='https://'+host+directory+'/'+urllib.parse.quote(original['name'])
  source=case/'source.mp3';result['source_transfer']=fetch(source_url,source,40*1024**2,120)
  assert source.stat().st_size==int(original['size']) and sha(source,'sha1')==original['sha1']
  probe=json.loads(subprocess.run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(source)],capture_output=True,text=True,check=True,timeout=20).stdout)
  duration=float(probe['format']['duration']);assert 90<=duration<=600 and abs(duration-float(original['length']))<=.75
  (case/'NATIVE-FFPROBE.json').write_text(json.dumps(probe,indent=2))
  result.update(status='source_acquired_rights_declaration_closed_not_audio_qualified',source_path=str(source),source_sha256=sha(source),source_sha1=sha(source,'sha1'),source_bytes=source.stat().st_size,measured_duration_seconds=duration,source_url=source_url,
   human_vocal_witness=row['human_caption_voice_witness'],publisher_genre_metadata=row['genre_publisher_metadata'],attribution={'artist':row['artist'],'title':row['title'],'source_page_url':expected['source_url'],'license_url':url})
 except Exception as e:result.update(status='source_unavailable_or_rights_refused',error_type=type(e).__name__,error=str(e),partial_outputs_preserved=True)
 result['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
 (case/'RESULT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 results.append(result);(R/'POP-TWO-RECOVERY-RESULTS.json').write_text(json.dumps({'original_pop_catalogue_sha256':sha(OLD),'selected_case_count':2,'results':results,'recording_substitutions':0,'engine_runs':0},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'track_id':tid,'status':result['status'],'error':result.get('error')}),flush=True)
assert sha(OLD)=='1c0e66f1e08daa8adcd09088c241829dfac1c264713552071542282de933e17a'