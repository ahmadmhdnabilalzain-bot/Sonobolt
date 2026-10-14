"""Stage three pinned public audio versions and separate manual reviewer labels."""
import hashlib,json,re,signal,subprocess,time,urllib.parse,urllib.request
from pathlib import Path,PurePosixPath
ROOT=Path('/tmp/djai-genre-expansion-20261014/manual-cue-three')
ROOT.mkdir(exist_ok=False)
REV='de188c963fd4539bc769b3feb83582e5a9595e36'
REPO='jamendolyrics/jamendolyrics'
EXPECTED_METADATA='a214dbc7ca88fee4e41effa559502777365f5798e28ef585812e8413330be73b'
CASES=[('Rxbyn_-_Bad_Side','development','HipHopRnB'),("Le_musée_d'air_contemporain_-_KPTN",'development','JazzSoul'),('Keine_Lust_-_Jonny_M','holdout','ReggaeDancehall')]
def deadline(signum,frame):
    raise TimeoutError('Absolute request deadline exceeded')
signal.signal(signal.SIGALRM,deadline)
def download(url,path,limit,seconds):
    signal.alarm(seconds)
    try:
        if urllib.parse.urlparse(url).scheme!='https':raise ValueError('HTTPS required')
        with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'DJAI-source-research/1.0'}),timeout=25) as r:
            size=r.headers.get('Content-Length')
            if size is not None and int(size)>limit:raise ValueError('Declared response exceeds bound')
            count=0
            with path.open('xb') as output:
                while True:
                    block=r.read1(min(1024*1024,limit-count+1))
                    if not block:break
                    count+=len(block)
                    if count>limit:raise ValueError('Byte bound exceeded')
                    output.write(block)
            if size is not None and count!=int(size):raise ValueError('Truncated response')
            return {'bytes':count,'status':r.status,'final_https_host':urllib.parse.urlparse(r.url).hostname}
    finally:signal.alarm(0)
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
metadata_url=f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/metadata.jsonl'
meta_path=ROOT/'PINNED-METADATA-RESEARCH-ONLY.jsonl'
download(metadata_url,meta_path,4194304,45)
if sha(meta_path)!=EXPECTED_METADATA:raise ValueError('Pinned metadata differs from inspected human annotation record')
rows=[json.loads(line) for line in meta_path.read_text(encoding='utf-8').splitlines()]
license_path=ROOT/'DATASET-LICENSE.txt'
download(f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/LICENSE',license_path,4194304,35)
results=[]
for name,split,family in CASES:
    case_id=re.sub(r'[^a-z0-9]+','-',name.casefold()).strip('-')
    case=ROOT/case_id;case.mkdir()
    result={'case_id':case_id,'name':name,'split_proposal':split,'assigned_genre':family,'status':'pending','models_executed':False,'engine_executed':False,'dataset_repository':REPO,'dataset_revision':REV,'dataset_metadata_sha256':sha(meta_path),'labels_withheld_from_engine':True,'attempt_started_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
    try:
        found=[row for row in rows if row['name']==name]
        if len(found)!=1:raise ValueError('Manual metadata recording name not unique')
        row=found[0]
        kind=re.sub(r'^CC\s+','',row['license_type'].strip())
        if kind not in ['BY','BY-SA']:raise ValueError('Audio declaration does not permit adaptation')
        audio_relative=row['file_name']
        path=PurePosixPath(audio_relative)
        if path.is_absolute() or '..' in path.parts or path.suffix!='.mp3' or len(path.parts)!=4:
            raise ValueError('Unexpected publisher audio path')
        # Full words/lyrics stay outside any engine input manifest and are not for GitHub publication.
        gt=case/'WITHHELD-MANUAL-ANNOTATION-RESEARCH-ONLY.json'
        gt.write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf-8')
        parent=str(path.parent)
        tree_url=f'https://huggingface.co/api/datasets/{REPO}/tree/{REV}/'+urllib.parse.quote(parent,safe='/')+'?expand=true&recursive=false'
        tree_path=case/'PINNED-PUBLISHER-TREE.json'
        download(tree_url,tree_path,4194304,35)
        tree=json.loads(tree_path.read_bytes())
        matching=[f for f in tree if f.get('path')==audio_relative]
        if len(matching)!=1:raise ValueError('Exact pinned publisher audio file not unique')
        info=matching[0]
        expected_sha=info.get('lfs',{}).get('oid') or info.get('lfs',{}).get('sha256')
        expected_size=info.get('lfs',{}).get('size',info.get('size'))
        if not isinstance(expected_sha,str) or not re.fullmatch('[0-9a-f]{64}',expected_sha):
            raise ValueError('Publisher LFS SHA256 absent')
        if not isinstance(expected_size,int) or not 0<expected_size<=41943040:raise ValueError('Full source exceeds40MiBbound')
        source_url=f'https://huggingface.co/datasets/{REPO}/resolve/{REV}/'+urllib.parse.quote(audio_relative,safe='/')
        source=case/'source.mp3';transfer=download(source_url,source,41943040,120)
        if sha(source)!=expected_sha or source.stat().st_size!=expected_size:raise ValueError('Actual source differs from pinned LFS identity')
        probe_cmd=['ffprobe','-v','error','-show_format','-show_streams','-of','json',str(source)]
        probe=json.loads(subprocess.run(probe_cmd,capture_output=True,text=True,check=True,timeout=20).stdout)
        duration=float(probe['format']['duration'])
        if not 90<=duration<=600:raise ValueError('Actual full source outside90-600seconds')
        packet_cmd=['ffprobe','-v','error','-select_streams','a:0','-read_intervals','0%+0.1','-show_packets','-of','json',str(source)]
        packets=json.loads(subprocess.run(packet_cmd,capture_output=True,text=True,check=True,timeout=20).stdout)
        (case/'NATIVE-FFPROBE.json').write_text(json.dumps(probe,ensure_ascii=False,indent=2),encoding='utf-8')
        (case/'INITIAL-PACKET-ENCODER-DELAY.json').write_text(json.dumps(packets,ensure_ascii=False,indent=2),encoding='utf-8')
        all_tags=dict(probe.get('format',{}).get('tags',{}))
        for stream in probe.get('streams',[]):all_tags.update(stream.get('tags',{}))
        licence_urls=set()
        for value in all_tags.values():
            for match in re.findall(r'https?://creativecommons\.org/licenses/[^\s<>"\']+',str(value)):licence_urls.add(match)
        compatible=[]
        for url in licence_urls:
            match=re.fullmatch(r'https?://creativecommons\.org/licenses/(by|by-sa)/(\d\.\d)(/[a-z]{2})?/?',url)
            if match and match[1]==kind.lower():compatible.append(url)
        result.update(status='official_audio_staged_licence_version_pending',source_path=str(source),source_sha256=expected_sha,source_bytes=expected_size,source_url=source_url,transfer=transfer,measured_duration_seconds=duration,manual_annotation_path=str(gt),manual_annotation_sha256=sha(gt),publisher_file_metadata=info,publisher_tree_sha256=sha(tree_path),publisher_genre=row['genre'],language=row['language'],artist=row['artist'],title=row['title'],audio_license_type_declared=row['license_type'],audio_license_version_closed=False,embedded_license_urls=sorted(licence_urls),compatible_embedded_license_urls=compatible,source_byte_identical_to_pinned_dataset=True,decoder_start_time_seconds=probe['format'].get('start_time'),initial_packet_delay_evidence_path=str(case/'INITIAL-PACKET-ENCODER-DELAY.json'),initial_packet_delay_evidence_sha256=sha(case/'INITIAL-PACKET-ENCODER-DELAY.json'),native_probe_path=str(case/'NATIVE-FFPROBE.json'),native_probe_sha256=sha(case/'NATIVE-FFPROBE.json'),manual_first_word_start=row['words'][0]['start'],manual_first_word_end=row['words'][0]['end'],manual_non_lexical_flag=row['non_lexical'],manual_polyphonic_flag=row['polyphonic'],manual_lyric_overlap_flag=row['lyric_overlap'],source_clock_retimed=False,first_vocal_bar_ground_truth=None,first_word_vs_first_phonation_uncertainty=True,training_contamination_audit_pending=True,dataset_license_sha256=sha(license_path),full_lyrics_git_publication_permitted_by_this_script=False)
    except Exception as error:
        result.update(status='staging_failure',error_type=type(error).__name__,error=str(error),partial_outputs_preserved=True)
    result['finished_utc']=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
    (case/'RESEARCH-RESULT-WITH-GT.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    blind={k:result.get(k) for k in ['case_id','artist','title','assigned_genre','split_proposal','source_path','source_sha256','source_bytes','source_url','language','audio_license_type_declared','audio_license_version_closed','status','dataset_revision']}
    (case/'BLIND-SOURCE-INPUT.json').write_text(json.dumps(blind,ensure_ascii=False,indent=2),encoding='utf-8')
    results.append(result)
    (ROOT/'RESEARCH-SUMMARY-WITH-GT.json').write_text(json.dumps({'schema_version':1,'maximum_case_batch':3,'models_executed':False,'results':results,'must_not_be_engine_input':True,'no_professional_judgement_claim':True},ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'case_id':case_id,'status':result['status'],'error':result.get('error'),'embedded_license_urls':result.get('embedded_license_urls')},ensure_ascii=False),flush=True)
