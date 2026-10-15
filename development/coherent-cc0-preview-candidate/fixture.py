"""Two fixed public CC0 preview kits; no originals, authentication or model calls."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
import math
from pathlib import Path
import stat
import subprocess
import time
from urllib.parse import urlsplit
import urllib.request

HERE=Path(__file__).resolve().parent
RATE=44100
FRAMES=1323000
ROLES=('kick','bass','snare','percussion','main_synth')

def pin():return json.loads((HERE/'SOURCES.json').read_bytes())
def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def pcm_sha(value):return hashlib.sha256(value.astype('<f4',copy=False).tobytes(order='C')).hexdigest()
def physical(path):
    s=Path(path).stat();return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns,s.st_nlink,s.st_mode]
def hold(path):
    path=Path(path).resolve(strict=True);stamp=physical(path)
    if not stat.S_ISREG(stamp[-1]):raise ValueError('An owned regular file is required')
    value=digest(path)
    if physical(path)!=stamp:raise ValueError('File changed while held')
    return path,stamp,value
def reprove(proof):
    path,stamp,value=proof
    if physical(path)!=stamp or digest(path)!=value or physical(path)!=stamp:raise ValueError('Owned file changed')
def proof_row(proof):return {'path':str(proof[0]),'physical':proof[1],'sha256':proof[2]}
def budget(started,seconds):
    remaining=seconds-(time.monotonic()-started)
    if remaining<=0:raise TimeoutError('Fixed whole-operation deadline exhausted')
    return remaining
def atomic(path,value):
    path=Path(path);tmp=path.with_name(path.name+'.tmp')
    if path.exists() or tmp.exists():raise ValueError('Exclusive publication path already exists')
    tmp.write_bytes((json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n').encode());tmp.replace(path)
    return hold(path)
def publish(path,value,proofs,started,seconds,memory_check=lambda:None):
    for proof in proofs:reprove(proof)
    memory_check();budget(started,seconds);owned=None
    try:
        owned=atomic(path,value)
        print(json.dumps({'status':value['status'],'report':str(path),'sha256':owned[2]}),flush=True)
        for proof in [*proofs,owned]:reprove(proof)
        memory_check();budget(started,seconds)
    except BaseException:
        if owned is not None and Path(path).exists() and physical(path)==owned[1]:Path(path).unlink()
        raise
    return owned

class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.ids=set();self.titles=set();self.links=set();self.previews=set();self.licenses=set()
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if 'data-sound-id' in attrs:self.ids.add(attrs['data-sound-id'])
        if 'data-title' in attrs:self.titles.add(attrs['data-title'])
        if 'href' in attrs:self.links.add(attrs['href'])
        if 'data-static-file-url' in attrs:self.previews.add(attrs['data-static-file-url'])
        if tag=='a' and attrs.get('title')=='Go to the full license text':self.licenses.add(attrs.get('href'))

def validate_page(body,member,kit):
    page=Page();page.feed(body.decode('utf8'))
    expected_license={'http://creativecommons.org/publicdomain/zero/1.0/','https://creativecommons.org/publicdomain/zero/1.0/'}
    if (str(member['sound_id']) not in page.ids or member['title'] not in page.titles
            or '/people/deadrobotmusic/packs/'+str(kit['pack_id'])+'/' not in page.links
            or member['public_hq_preview_mp3_url'] not in page.previews
            or not page.licenses or not page.licenses<=expected_license):
        raise ValueError('Current public sound/title/pack/HQ-preview/CC0 witness differs')
    return {'sound_id':member['sound_id'],'title':member['title'],'pack_id':kit['pack_id'],
            'license_links':sorted(page.licenses),'preview_url':member['public_hq_preview_mp3_url'],
            'historical_page_sha256':member['page_html_sha256'],'current_page_sha256':hashlib.sha256(body).hexdigest()}

def validate_pack(body,kit):
    page=Page();page.feed(body.decode('utf8'))
    wanted={'/people/deadrobotmusic/sounds/'+str(m['sound_id'])+'/' for m in kit['members'].values()}
    if not wanted<=page.links:raise ValueError('Current pack lacks exact fixed sound members')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError('No authenticated, redirected or alternate route is permitted')

def fetch(url,destination,*,media,started):
    """Single public request, bounded bytes/read deadlines; partial evidence survives refusal."""
    limits=pin()['limits'];parts=urlsplit(url)
    allowed='cdn.freesound.org' if media else 'freesound.org'
    if parts.scheme!='https' or parts.hostname!=allowed or parts.username or parts.password or parts.port not in (None,443):raise ValueError('Exact public HTTPS host required')
    if media and (not parts.path.startswith('/previews/') or not parts.path.endswith('-hq.mp3')):raise ValueError('Only explicit public HQ MP3 previews are permitted')
    if not media and ('/download/' in parts.path or '/login' in parts.path):raise ValueError('Original/login routes prohibited')
    destination=Path(destination);partial=destination.with_name(destination.name+'.part')
    if destination.exists() or partial.exists():raise ValueError('Acquisition file already exists')
    cap=limits['media_per_request_bytes' if media else 'metadata_per_request_bytes'];began=time.monotonic();received=0;response=None
    def remaining():return min(budget(started,limits['whole_acquire_seconds']),budget(began,limits['request_seconds']))
    try:
        request=urllib.request.Request(url,headers={'User-Agent':'DJAI-public-preview-research/1','Accept-Encoding':'identity'})
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=remaining()) as response,partial.open('xb') as stream:
            if response.status!=200 or response.geturl()!=url or response.headers.get('Content-Encoding','identity')!='identity':raise ValueError('Exact unencoded public200 response required')
            declared=response.headers.get('Content-Length');declared=None if declared is None else int(declared)
            if declared is not None and not 0<declared<=cap:raise ValueError('Declared body exceeds fixed bound')
            while True:
                if response.isclosed() or declared is not None and received==declared:break
                sock=getattr(getattr(getattr(response,'fp',None),'raw',None),'_sock',None)
                if sock is None:raise ValueError('Bounded socket read unavailable')
                sock.settimeout(remaining());chunk=response.read1(min(65536,cap-received+1))
                if not chunk:break
                stream.write(chunk);received+=len(chunk)
                if received>cap:raise ValueError('Actual response exceeds fixed bound')
                remaining()
            if received==0 or declared is not None and received!=declared:raise ValueError('Empty or truncated response refused')
        remaining();partial.replace(destination)
        return {'path':str(destination.resolve()),'url':url,'bytes':received,'sha256':digest(destination),'elapsed_seconds':time.monotonic()-began,'declared_content_length':declared,'observed_not_publisher_media_sha256':media}
    except BaseException as exc:
        failure=destination.with_name(destination.name+'.failure.json')
        if not failure.exists():failure.write_bytes((json.dumps({'url':url,'received_bytes':received,'elapsed_seconds':time.monotonic()-began,'error_type':type(exc).__name__,'retry':False})+'\n').encode())
        raise

def acquire(destination,case_id):
    source=pin()
    if case_id not in source['case_order']:raise ValueError('Only two fixed kits permitted')
    started=time.monotonic();destination=Path(destination).resolve();destination.mkdir(parents=True,exist_ok=False)
    kit=source['cases'][case_id];proofs=[hold(Path(__file__)),hold(HERE/'SOURCES.json')];witnesses=[];assets=[]
    pack=fetch(kit['pack_url'],destination/'pack.html',media=False,started=started);validate_pack(Path(pack['path']).read_bytes(),kit);proofs.append(hold(pack['path']));witnesses.append(pack)
    for role in ROLES:
        member=kit['members'][role];page=fetch(member['page_url'],destination/(role+'.html'),media=False,started=started)
        evidence=validate_page(Path(page['path']).read_bytes(),member,kit);proofs.append(hold(page['path']));witnesses.append(page)
        media=fetch(member['public_hq_preview_mp3_url'],destination/(role+'.mp3'),media=True,started=started);proofs.append(hold(media['path']))
        assets.append({'role':role,'member':member,'media':media,'public_page_evidence':evidence,'page':page})
    if sum(r['bytes'] for r in witnesses)>source['limits']['metadata_total_bytes'] or sum(a['media']['bytes'] for a in assets)>source['limits']['media_total_bytes']:raise ValueError('Fixed total acquisition bound exceeded')
    result={'schema':'coherent-public-cc0-preview-acquisition-v1','status':'acquired','case':case_id,'sources_json_sha256':digest(HERE/'SOURCES.json'),'pack':kit,'assets':assets,'rights_witnesses':witnesses,'no_auth_or_original_route':True,'media_decoded':False,'model_inference_performed':False}
    publish(destination/'ACQUISITION.json',result,proofs,started,source['limits']['whole_acquire_seconds'])
    return result

def bind_acquisition(path,case_id):
    path=Path(path).resolve(strict=True);source=pin();proofs=[hold(path)];data=json.loads(path.read_bytes());kit=source['cases'].get(case_id)
    if kit is None or data.get('case')!=case_id or data.get('status')!='acquired' or data.get('sources_json_sha256')!=digest(HERE/'SOURCES.json') or data.get('pack')!=kit:raise ValueError('Fixed case/catalogue acquisition association differs')
    if len(data.get('assets',[]))!=5 or {a['role'] for a in data['assets']}!=set(ROLES):raise ValueError('Exact five role members required')
    base=path.parent
    def filecheck(row):
        p=Path(row['path']).resolve(strict=True)
        if p.parent!=base or p.stat().st_size!=row['bytes'] or digest(p)!=row['sha256']:raise ValueError('Acquisition file identity/owner differs')
        proof=hold(p);proofs.append(proof);return p
    if len(data['rights_witnesses'])!=6:raise ValueError('Pack plus five rights pages required')
    for witness in data['rights_witnesses']:filecheck(witness)
    pack=[r for r in data['rights_witnesses'] if r['url']==kit['pack_url']]
    if len(pack)!=1:raise ValueError('Unique fixed pack witness required')
    validate_pack(Path(pack[0]['path']).read_bytes(),kit)
    for asset in data['assets']:
        role=asset['role'];member=kit['members'][role]
        if asset['member']!=member or asset['media']['url']!=member['public_hq_preview_mp3_url'] or asset['page']['url']!=member['page_url']:raise ValueError('Forged member/role/URL refused')
        if asset['page'] not in data['rights_witnesses']:raise ValueError('Sound rights witness disconnected')
        page=filecheck(asset['page']);filecheck(asset['media'])
        if validate_page(page.read_bytes(),member,kit)!=asset['public_page_evidence']:raise ValueError('Saved rights projection changed')
    return data,tuple(proofs)

def decode_full(media,destination,started):
    limits=pin()['limits'];sourceproof=hold(media['path'])
    def run(command):return subprocess.run(command,check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=min(limits['decode_process_seconds'],budget(started,limits['whole_build_seconds'])))
    probe=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',media['path']]).stdout)
    streams=probe.get('streams',[])
    if len(streams)!=1 or streams[0].get('codec_type')!='audio' or streams[0].get('codec_name')!='mp3' or int(streams[0].get('sample_rate',0))!=RATE or streams[0].get('channels')!=2:raise ValueError('Native stereo44100 one-audio-stream MP3 required')
    duration=float(probe.get('format',{}).get('duration','nan'))
    if not math.isfinite(duration) or not 0<duration<=pin()['native_admission']['max_full_preview_seconds']:raise ValueError('Unbounded declared preview extent refused before decode')
    destination=Path(destination)
    if destination.exists():raise ValueError('Decoded destination exists')
    run(['ffmpeg','-v','error','-nostdin','-i',media['path'],'-map','0:a:0','-vn','-sn','-dn','-c:a','pcm_f32le',str(destination)])
    reprove(sourceproof)
    if destination.stat().st_size>RATE*2*4*pin()['native_admission']['max_full_preview_seconds']+65536:raise ValueError('Decoded file exceeds full native extent bound before allocation')
    import soundfile as sf
    import numpy as np
    audio,rate=sf.read(destination,dtype='float32',always_2d=True)
    if rate!=RATE or audio.ndim!=2 or audio.shape[1]!=2 or len(audio)<FRAMES or len(audio)>RATE*pin()['native_admission']['max_full_preview_seconds'] or not np.isfinite(audio).all():raise ValueError('Measured full native coverage does not admit genuine first30s')
    record={'path':str(destination.resolve()),'bytes':destination.stat().st_size,'sha256':digest(destination),'decoded_pcm_sha256':pcm_sha(audio),'frames':len(audio),'sample_rate_hz':rate,'channels':2,'decoded_seconds':len(audio)/rate,'ffprobe':probe,'decoder':'ffmpeg pcm_f32le full stream; no -ar/-ac/-ss/-t','source_sha256':media['sha256']}
    return audio,record,hold(destination)

def compose(lanes):
    import numpy as np
    if set(lanes)!=set(ROLES):raise ValueError('Exact five decoded lanes required')
    for value in lanes.values():
        if not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32') or value.ndim!=2 or value.shape[1]!=2 or len(value)<FRAMES or not np.isfinite(value).all():raise ValueError('No padding, mono conversion, resampling or nonfinite source accepted')
    spans={role:lanes[role][:FRAMES].copy() for role in ROLES}
    groups={'kick':spans['kick'],'bass':spans['bass'],'nonkick_percussion':(spans['snare'].astype(np.float64)+spans['percussion'].astype(np.float64)).astype(np.float32),'melodic':spans['main_synth'],'vocals':np.zeros((FRAMES,2),np.float32)}
    total=sum((spans[r].astype(np.float64) for r in ROLES),np.zeros((FRAMES,2),np.float64));original=total.astype(np.float32)
    if not np.isfinite(original).all():raise ValueError('Unmodified sum exceeds FLOAT32 finite range')
    rebuilt=sum((v.astype(np.float64) for v in groups.values()),np.zeros_like(total));error=float(np.max(np.abs(rebuilt-original.astype(np.float64))))
    eps=np.finfo(np.float32).eps;bound=float(eps*4*max(1.0,float(np.max(sum((np.abs(v.astype(np.float64)) for v in spans.values()),np.zeros_like(total))))))
    if error>bound:raise ValueError('Unexpected source/group summation error')
    return original,groups,{'measured_max_absolute_group_sum_error':error,'conservative_float32_roundoff_bound':bound,'no_near_zero_ULP_claim':True}

def save_float(path,audio):
    import numpy as np
    import soundfile as sf
    path=Path(path)
    if path.exists():raise ValueError('Exclusive PCM output exists')
    sf.write(path,audio,RATE,subtype='FLOAT');saved,rate=sf.read(path,dtype='float32',always_2d=True)
    if rate!=RATE or saved.shape!=audio.shape or pcm_sha(saved)!=pcm_sha(audio):raise ValueError('Saved PCM differs including signed zero')
    record={'path':str(path.resolve()),'bytes':path.stat().st_size,'sha256':digest(path),'decoded_pcm_sha256':pcm_sha(saved),'frames':len(saved),'channels':2,'sample_rate_hz':RATE,'energy':float(np.sum(saved.astype(np.float64)**2))}
    return saved,record,hold(path)

def build_fixture(work,case_id,*,acquisition_path):
    import numpy as np
    source=pin();started=time.monotonic();work=Path(work).resolve();work.mkdir(parents=True,exist_ok=False)
    acquisition,held=bind_acquisition(acquisition_path,case_id);proofs=[*held,hold(Path(__file__)),hold(HERE/'SOURCES.json')];lanes={};records={}
    for asset in acquisition['assets']:
        role=asset['role'];audio,record,proof=decode_full(asset['media'],work/(role+'-full-native.wav'),started)
        lanes[role]=audio;records[role]=record;proofs.append(proof)
    original,groups,rounding=compose(lanes);original,input_record,input_proof=save_float(work/'original-constructed-first30.wav',original);proofs.append(input_proof)
    refs={};refrecords={}
    for name,audio in groups.items():refs[name],refrecords[name],proof=save_float(work/('reference-'+name+'.wav'),audio);proofs.append(proof)
    array_pins={name:pcm_sha(value) for name,value in refs.items()};original_pin=pcm_sha(original)
    def memory_check():
        for value in [original,*refs.values(),*lanes.values()]:
            if not isinstance(value,np.ndarray) or value.dtype!=np.dtype('float32') or value.ndim!=2 or value.shape[1]!=2 or not np.isfinite(value).all():raise ValueError('Native array dtype/geometry changed')
        if original.shape!=(FRAMES,2) or set(refs)!=set(array_pins) or any(refs[n].shape!=(FRAMES,2) for n in refs):raise ValueError('Native mixture/reference frame geometry changed')
        if pcm_sha(original)!=original_pin or any(pcm_sha(refs[n])!=v for n,v in array_pins.items()) or any(len(lanes[n])!=records[n]['frames'] or pcm_sha(lanes[n])!=records[n]['decoded_pcm_sha256'] for n in lanes):raise ValueError('Owned source/mixture/reference memory changed')
    supports={name:([[0,FRAMES]] if name!='vocals' else []) for name in refs}
    frozen={'schema':'coherent-public-preview-five-lane-fixture-v1','status':'fixture_sealed_before_model','case':case_id,'sources_json_sha256':digest(HERE/'SOURCES.json'),'acquisition_sha256':digest(acquisition_path),'full_native_decoded_sources':records,'original':input_record,'group_references':refrecords,'group_support':supports,'support_semantics':source['support_semantics'],'native_slice':{'source_start_frame':0,'source_end_frame':FRAMES,'sample_rate_hz':RATE,'channels':2,'max_seconds':30,'common_actual_full_coverage_frames':min(len(a) for a in lanes.values())},'gains':{r:1.0 for r in ROLES},'source_roles':source['cases'][case_id]['members'],'input_mix_energy':input_record['energy'],'roundoff':rounding,'input_peak_sample':float(np.max(np.abs(original))),'input_clipping_or_limiter_applied':False,'model_inference_performed':False,'criteria':source['criteria'],'metric_applicability':{'positive_role_reconstruction_SNR':{name:record['energy']>0 for name,record in refrecords.items()},'zero_vocal_allocation_for_this_constructed_mix':input_record['energy']>0,'nonvacuous_off_support':False,'individual_kick_attack_timestamps':False},'original_master':False,'isolated_hat_GT':False,'vocal_positive_GT':False,'professional_or_genre_qualification':False}
    path=work/'FIXTURE-FREEZE.json';freezeproof=publish(path,frozen,proofs,started,source['limits']['whole_build_seconds'],memory_check);proofs.append(freezeproof)
    return {'original':original,'input_record':input_record,'input_proof':input_proof,'group_references':refs,'group_support':supports,'freeze':frozen,'freeze_path':path,'frozen_file_proofs':tuple(proofs)}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('mode',choices=('acquire','build'));parser.add_argument('--case',choices=('ORION','WEB_CRAWLER'),required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--acquisition-path',type=Path)
    args=parser.parse_args()
    if args.mode=='acquire':
        if args.acquisition_path is not None:parser.error('Acquisition never consumes a preexisting media route')
        acquire(args.output,args.case)
    else:
        if args.acquisition_path is None:parser.error('Build requires the exact owned acquisition')
        build_fixture(args.output,args.case,acquisition_path=args.acquisition_path)

if __name__=='__main__':main()
