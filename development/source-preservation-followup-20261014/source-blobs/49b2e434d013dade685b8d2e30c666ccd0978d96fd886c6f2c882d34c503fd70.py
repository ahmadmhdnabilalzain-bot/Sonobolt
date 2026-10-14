"""Nine fixed human-caption vocal sources, artist-disjoint holdouts; no models."""
import hashlib,json,re,signal,subprocess,time,urllib.request,urllib.parse,shutil
from pathlib import Path
ROOT=Path('/tmp/djai-genre-expansion-20261014/followup-20261014/hiphop-nine');ROOT.mkdir(exist_ok=False)
INPUT=Path('/tmp/djai-genre-expansion-20261014/followup-20261014/SDD-HIPHOP-NINE-PROPOSAL.json')
expected_input='dd02d34d6a8f2927e6fa0366522504556f0164e50513ea74dd5487b947a7f528'
def sha(p,kind='sha256'):return hashlib.new(kind,p.read_bytes()).hexdigest()
assert sha(INPUT)==expected_input
rows=json.loads(INPUT.read_text())['tracks'];assert len(rows)==9
(ROOT/'INPUT.json').write_bytes(INPUT.read_bytes())
cache=ROOT/'publisher-albums';cache.mkdir();albums={}
def deadline(signum,frame):raise TimeoutError('Absolute request deadline exceeded')
signal.signal(signal.SIGALRM,deadline)
def fetch(url,target,limit,seconds):
 signal.alarm(seconds)
 try:
  assert urllib.parse.urlsplit(url).scheme=='https'
  with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'DJAI-vocal-source-research/1.0'}),timeout=25) as r:
   final=urllib.parse.urlsplit(r.url)
   assert final.scheme=='https' and (final.hostname=='archive.org' or final.hostname.endswith('.archive.org'))
   declared=r.headers.get('Content-Length');declared=int(declared) if declared is not None else None
   if declared is not None and declared>limit:raise ValueError('Declared response exceeds limit')
   count=0
   with target.open('xb') as f:
    while True:
     b=r.read1(min(1024**2,limit-count+1))
     if not b:break
     count+=len(b)
     if count>limit:raise ValueError('Actual response exceeds limit')
     f.write(b)
   if declared is not None and count!=declared:raise ValueError('Truncated publisher body')
   return {'url':url,'final_url':r.url,'status':r.status,'bytes':count,'retry_count':0}
 finally:signal.alarm(0)
"""Pure strict publisher metadata mapping; no title search or audio inference."""
import re
import unicodedata

def exact_text(value):
    if not isinstance(value,str) or not value.strip():
        raise ValueError('Required publisher identity text missing')
    return ' '.join(unicodedata.normalize('NFC',value).casefold().split())

def select_original(meta, row):
    tid=row['track_id']
    modern=[f for f in meta['files'] if f.get('source')=='original' and re.fullmatch(r'\d+-'+re.escape(tid)+r'-.+\.mp3',f['name'])]
    if len(modern)==1:
        file=modern[0]
        return file,int(file['name'].split('-')[0]),{'method':'publisher_original_filename_exact_track_id','track_id':tid}
    if modern:
        raise ValueError('Ambiguous original exact-track filename')
    expected=row['identity']
    album_suffix=expected['album_id'].removeprefix('album_')
    expected_item='jamendo-'+album_suffix
    release=meta.get('metadata',{})
    release_artist_prefix=exact_text(expected['artist'])+' - '
    actual_release_title=exact_text(release.get('title'))
    link_pattern=r'https?://(?:www\.)?jamendo\.com/(?:en/)?album/'+re.escape(album_suffix)+r'(?:["/\s<]|$)'
    exact_release_album=(release.get('identifier')==expected_item
                         and actual_release_title.startswith(release_artist_prefix)
                         and bool(actual_release_title[len(release_artist_prefix):].strip())
                         and re.search(link_pattern,release.get('description','')) is not None)
    matches=[]
    for file in meta['files']:
        match=re.fullmatch(r'(\d+)\.mp3',file['name'])
        if file.get('source')!='original' or not match:
            continue
        try:
            if exact_text(file.get('title'))!=exact_text(expected['title']):
                continue
            if exact_text(file.get('artist'))!=exact_text(expected['artist']):
                continue
            exact_file_album=exact_text(file.get('album'))==exact_text(expected['album'])
            if not exact_file_album and not exact_release_album:
                continue
            duration=float(file['length'])
            difference=abs(duration-float(row['genre_metadata']['duration_seconds']))
            if difference>0.75:
                continue
            ordinal=int(match[1])
            tagtrack=re.fullmatch(r'(\d+)(?:/(\d+))?',str(file.get('track','')))
            if not tagtrack or int(tagtrack[1])!=ordinal:
                continue
            if not file.get('sha1') or not file.get('external-identifier'):
                continue
            matches.append((file,ordinal,{'method':'publisher_original_legacy_exact_album_id_artist_title_duration_ordinal','track_id_from_independent_caption_record':tid,'title':file['title'],'artist':file['artist'],'raw_file_album':file['album'],'expected_album':expected['album'],'file_album_tag_exact':exact_file_album,'publisher_release_album_id_artist_and_link_exact':exact_release_album,'album_display_names_not_identity_authority':True,'publisher_release_title':release.get('title'),'publisher_release_id':release.get('identifier'),'duration_difference_seconds':difference,'maximum_duration_difference_seconds':0.75,'ordinal':ordinal,'track_tag':file['track'],'external_identifiers':file['external-identifier'],'not_same_file_hash_as_caption_excerpt':True}))
        except (ValueError,KeyError,TypeError):
            continue
    if len(matches)!=1:
        raise ValueError('No unique legacy original bound by exact album/artist/title, close full duration, ordinal and external recording identity')
    return matches[0]

results=[]
for row in rows:
 tid=row['track_id'];case=ROOT/tid;case.mkdir()
 result={'track_id':tid,'recording_family_id':row['recording_family_id'],'assigned_genre':'HipHopRnB','split_proposal':row['split_proposal'],
         'status':'pending','source_selection_frozen_before_acquisition':True,'model_runs':0,'engine_runs':0,'professional_qualified':False}
 (case/'INDEPENDENT-HUMAN-CAPTION-WITNESS.json').write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n')
 try:
  item='jamendo-'+row['identity']['album_id'].removeprefix('album_')
  if item not in albums:
   folder=cache/item;folder.mkdir()
   try:
    meta_transfer=fetch('https://archive.org/metadata/'+item,folder/'metadata.json',4*1024**2,35)
    meta=json.loads((folder/'metadata.json').read_text());assert meta['metadata']['identifier']==item
    license_transfer=fetch('https://archive.org/download/'+item+'/License.txt',folder/'License.txt',4*1024**2,35)
    lic_file=[f for f in meta['files'] if f['name']=='License.txt' and f.get('source')=='original']
    assert len(lic_file)==1 and sha(folder/'License.txt','sha1')==lic_file[0]['sha1'] and (folder/'License.txt').stat().st_size==int(lic_file[0]['size'])
    albums[item]={'status':'metadata_and_track_license_bytes_verified','metadata_path':str(folder/'metadata.json'),'license_path':str(folder/'License.txt'),'metadata_sha256':sha(folder/'metadata.json'),'license_sha256':sha(folder/'License.txt'),'metadata_transfer':meta_transfer,'license_transfer':license_transfer}
   except Exception as e:
    albums[item]={'status':'publisher_album_unavailable_or_invalid','error_type':type(e).__name__,'error':str(e),'no_more_requests_for_this_album_in_batch':True}
   (folder/'RESULT.json').write_text(json.dumps(albums[item],indent=2)+'\n')
  album=albums[item];result['shared_publisher_album_receipt']=album
  if album['status']!='metadata_and_track_license_bytes_verified':raise ValueError('Frozen album acquisition unavailable; cached failure retained without retry')
  mp,lp=Path(album['metadata_path']),Path(album['license_path'])
  assert sha(mp)==album['metadata_sha256'] and sha(lp)==album['license_sha256']
  meta=json.loads(mp.read_text());original,ordinal,binding=select_original(meta,row)
  result['identity_binding']=binding;result['publisher_original']=original
  licenses=[]
  for line in lp.read_text(encoding='utf-8-sig').splitlines():
   m=re.fullmatch(r'\s*(\d+)\s*\|\s*(https?://\S+)\s*',line)
   if m and int(m[1])==ordinal:licenses.append((line.strip(),m[2]))
  if len(licenses)!=1:raise ValueError('Missing or duplicate track license ordinal')
  line,license_url=licenses[0]
  if not re.fullmatch(r'https?://creativecommons\.org/licenses/(by|by-sa)/\d\.\d(/[a-z]{2})?/?',license_url):raise ValueError('Individual original license does not permit required adaptation')
  seconds,size=float(original['length']),int(original['size'])
  if not 90<=seconds<=600 or not 0<size<=40*1024**2 or not re.fullmatch('[0-9a-f]{40}',original['sha1']):raise ValueError('Original declared duration/bytes/hash outside limits')
  shutil.copyfile(mp,case/'PUBLISHER-METADATA.json');shutil.copyfile(lp,case/'License.txt')
  url='https://archive.org/download/'+item+'/'+urllib.parse.quote(original['name'],safe='')
  source=case/'source.mp3';transfer=fetch(url,source,40*1024**2,120)
  if source.stat().st_size!=size or sha(source,'sha1')!=original['sha1']:raise ValueError('Actual source differs from publisher size/SHA1')
  probe=json.loads(subprocess.run(['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(source)],capture_output=True,text=True,timeout=20,check=True).stdout)
  duration=float(probe['format']['duration'])
  if not 90<=duration<=600 or abs(duration-seconds)>.75:raise ValueError('Actual source duration contradicts declared full recording')
  (case/'NATIVE-FFPROBE.json').write_text(json.dumps(probe,indent=2)+'\n')
  result.update(status='source_acquired_rights_declared_not_audio_qualified',source_path=str(source),source_sha256=sha(source),source_sha1=sha(source,'sha1'),source_bytes=size,
   duration_seconds=duration,source_url=url,transfer=transfer,license_url=license_url,track_license_line=line,track_license_ordinal=ordinal,
   license_sha256=sha(lp),metadata_sha256=sha(mp),genre_publisher_metadata=row['genre_metadata'],caption_vocal_witness_ids=[x['caption_id'] for x in row['independent_human_voice_witness']],
   original_full_source_grant_authority=True,caption_excerpt_grant_identical=(row['rights']['license_url'].replace('http:','https:').rstrip('/')==license_url.replace('http:','https:').rstrip('/')),
   full_source_and_excerpt_both_adaptation_compatible=True,first_vocal_ground_truth=None,attribution=row['identity'])
 except Exception as e:result.update(status='source_acquisition_or_rights_failure',error_type=type(e).__name__,error=str(e),failed_outputs_preserved=True)
 result['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
 (case/'RESULT.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n');results.append(result)
 (ROOT/'SUMMARY.json').write_text(json.dumps({'schema_version':1,'input_sha256':expected_input,'max_source_case_batch':9,'source_results':results,'models_executed':False,'engine_runs':0,'new_case_substitutions':0,'holdout_inference':False,'professional_qualified':False},indent=2,ensure_ascii=False)+'\n')
 print(json.dumps({'track_id':tid,'split':row['split_proposal'],'status':result['status'],'error':result.get('error')},ensure_ascii=False),flush=True)
assert sha(INPUT)==expected_input