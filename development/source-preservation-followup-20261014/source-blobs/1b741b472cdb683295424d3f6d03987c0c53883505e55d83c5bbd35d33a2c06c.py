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

"""Cloud-only six-source research acquisition; no engine, models or label leakage."""
import hashlib
import json
import re
import signal
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path('/tmp/djai-genre-expansion-20261014/sdd-erizo-compatible-grants-recovery')
ROOT.mkdir(parents=True, exist_ok=False)
INPUT = Path('/tmp/djai-genre-expansion-20261014/SDD-ERIZO-MAPPING-PROPOSAL.json')
input_bytes = INPUT.read_bytes()
rows = json.loads(input_bytes)['tracks']
if not 1 <= len(rows) <= 10 or len({r['track_id'] for r in rows}) != len(rows):
    raise ValueError('Batch must have one to ten distinct recording IDs')
(ROOT / 'INPUT.json').write_bytes(input_bytes)
def alarm_handler(signum, frame):
    raise TimeoutError('Absolute acquisition request deadline exceeded')
signal.signal(signal.SIGALRM, alarm_handler)

def request(url, target, limit, seconds):
    signal.alarm(seconds)
    try:
        if urllib.parse.urlparse(url).scheme != 'https':
            raise ValueError('Only public HTTPS retrieval permitted')
        req = urllib.request.Request(url, headers={'User-Agent':'DJAI-source-research/1.0'})
        with urllib.request.urlopen(req, timeout=min(seconds, 25)) as response:
            declared = response.headers.get('Content-Length')
            expected = None if declared is None else int(declared)
            if expected is not None and expected > limit:
                raise ValueError('Publisher response exceeds acquisition limit')
            count = 0
            with target.open('xb') as output:
                while True:
                    block = response.read1(min(1024*1024, limit-count+1))
                    if not block:
                        break
                    count += len(block)
                    if count > limit:
                        raise ValueError('Response exceeds acquisition byte limit')
                    output.write(block)
            if expected is not None and count != expected:
                raise ValueError('Truncated publisher response')
            return {'bytes':count,'final_url':response.url,'status':response.status}
    finally:
        signal.alarm(0)

results=[]
allocations={'1078392':'Pop','1138691':'JazzSoul','1336433':'House','172015':'HipHopRnB','617335':'ReggaeDancehall','7257':'Techno'}
for row in rows:
    tid=row['track_id']
    case=ROOT/tid
    case.mkdir()
    result={'track_id':tid,'research_genre_assignment':'Pop','split_proposal':row.get('split_proposal'),'status':'acquisition_pending','model_execution':False,'labels_withheld_from_engine':True,'started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    # This file belongs to independent benchmark research only, never engine input.
    (case/'INDEPENDENT-HUMAN-CAPTION-WITNESS.json').write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
    try:
        album_suffix=row['identity']['album_id'].removeprefix('album_')
        item='jamendo-'+album_suffix
        meta_path=case/'ARCHIVE-METADATA.json'
        request('https://archive.org/metadata/'+item,meta_path,4194304,35)
        meta=json.loads(meta_path.read_bytes())
        if 'files' not in meta or 'metadata' not in meta:
            raise ValueError('Exact publisher album identity absent from Archive; no title substitute')
        original,ordinal,identity_binding=select_original(meta,row)
        result['identity_binding']=identity_binding
        license_path=case/'License.txt'
        request('https://archive.org/download/'+item+'/License.txt',license_path,4194304,35)
        matching=[]
        for line in license_path.read_text(encoding='utf-8-sig').splitlines():
            match=re.fullmatch(r'\s*(\d+)\s*\|\s*(https?://\S+)\s*',line)
            if match and int(match[1])==ordinal:
                matching.append((line.strip(),match[2]))
        if len(matching)!=1:
            raise ValueError('Missing or duplicate exact track license ordinal')
        raw_line, license_url=matching[0]
        pattern=r'https?://creativecommons\.org/licenses/(by|by-sa)/(\d\.\d)(/[a-z]{2})?/?'
        if not re.fullmatch(pattern,license_url):
            raise ValueError('Actual original track license excludes adaptation-compatible BY/BY-SA')
        if not re.fullmatch(pattern,row['rights']['license_url']):
            raise ValueError('Independent excerpt licence is not adaptation-compatible BY/BY-SA')
        result['rights_witnesses']={'full_original_license_url':license_url,'caption_corpus_audio_excerpt_license_url':row['rights']['license_url'],'same_grant_url':license_url.replace('http:','https:').rstrip('/') == row['rights']['license_url'].replace('http:','https:').rstrip('/'),'both_explicitly_adaptation_compatible':True,'full_source_authority':'exact original per-track License.txt ordinal, no corpus override','caption_annotation_license_url':'https://creativecommons.org/licenses/by-sa/4.0/'}
        duration=float(original['length'])
        size=int(original['size'])
        if not 90 <= duration <= 600 or not 0 < size <= 41943040 or not original.get('sha1'):
            raise ValueError('Source duration, size or declared original SHA1 outside admission contract')
        url='https://archive.org/download/'+item+'/'+urllib.parse.quote(original['name'],safe='')
        source=case/'source.mp3'
        transfer=request(url,source,41943040,120)
        source_bytes=source.read_bytes()
        sha1=hashlib.sha1(source_bytes).hexdigest()
        if sha1!=original['sha1'] or len(source_bytes)!=size:
            raise ValueError('Acquired original differs from publisher SHA1/size')
        probe=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration:stream=codec_name,sample_rate,channels','-of','json',str(source)],capture_output=True,text=True,timeout=20,check=True)
        probe_json=json.loads(probe.stdout)
        measured=float(probe_json['format']['duration'])
        if not 90 <= measured <= 600:
            raise ValueError('Actual full source duration outside contract')
        result.update(status='source_acquired_not_audio_qualified',source_path=str(source),source_sha256=hashlib.sha256(source_bytes).hexdigest(),source_sha1=sha1,actual_bytes=len(source_bytes),publisher_duration_seconds=duration,ffprobe=probe_json,declared_caption_source_duration_seconds=row['genre_metadata']['duration_seconds'],source_url=url,transfer=transfer,source_metadata_sha256=hashlib.sha256(meta_path.read_bytes()).hexdigest(),license_sha256=hashlib.sha256(license_path.read_bytes()).hexdigest(),track_license_ordinal=ordinal,track_license_line=raw_line,license_url=license_url,annotation_sha256=hashlib.sha256((case/'INDEPENDENT-HUMAN-CAPTION-WITNESS.json').read_bytes()).hexdigest(),first_vocal_timestamp_ground_truth=None,cohort_split_frozen=False)
    except Exception as error:
        result.update(status='source_acquisition_or_rights_failure',error_type=type(error).__name__,error=str(error),failed_outputs_preserved=True)
    result['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    (case/'RESULT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    results.append(result)
    (ROOT/'SUMMARY.json').write_text(json.dumps({'schema_version':1,'input_sha256':hashlib.sha256(input_bytes).hexdigest(),'results':results,'max_case_batch':10,'model_execution':False,'professional_judgement_qualified':False},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'track_id':tid,'status':result['status'],'error':result.get('error')},ensure_ascii=False),flush=True)
