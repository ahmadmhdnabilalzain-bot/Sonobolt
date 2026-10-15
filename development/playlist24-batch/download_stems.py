"""Acquire one completed MVSEP job, independently binding returned source bytes.

Cloud-only acquisition, separate from analysis. No credential, provider POST,
redirect, decoder, transcode, model or fabricated stem is used here.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

ROLES=('vocals','bass','drums','guitar','piano','other')
CAP=20*1024**2
TOTAL_CAP=7*CAP
JSON_CAP=2*1024**2


class DownloadRefused(Exception):
    pass


def sha_valid(value):
    return type(value) is str and re.fullmatch('[0-9a-f]{64}',value) is not None


def identity(path):
    path=Path(path)
    with path.open('rb') as stream:
        result=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':path.stat().st_size,'sha256':result}


def read_done(path):
    path=Path(path)
    if path.stat().st_size>JSON_CAP:
        raise DownloadRefused('completed_response_byte_limit')
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise DownloadRefused('duplicate_completed_JSON_field')
            result[key]=value
        return result
    def invalid(_):
        raise DownloadRefused('nonfinite_completed_JSON')
    try:
        return json.loads(path.read_bytes(),object_pairs_hook=unique,parse_constant=invalid)
    except (ValueError,UnicodeError,RecursionError):
        raise DownloadRefused('invalid_completed_JSON') from None


def approved_url(url):
    if (type(url) is not str or len(url)>2048 or any(ord(c)<=32 or ord(c)==127 for c in url)):
        raise DownloadRefused('unapproved_storage_URL')
    parsed=urllib.parse.urlsplit(url)
    if (parsed.scheme!='https' or parsed.netloc!='de2.mvsep.com' or parsed.query
            or parsed.fragment or '%' in parsed.path or '\\' in parsed.path):
        raise DownloadRefused('unapproved_storage_URL')
    return parsed


def completed_files(value,original_bytes,*,original_sha256=None,order=None):
    """Consume the provider's private DONE projection or a known raw fixture."""
    if type(value) is dict and 'outputs' in value:
        outputs=value.get('outputs')
        if (value.get('status')!='done' or not sha_valid(original_sha256)
                or type(value.get('order')) is not int or value['order']!=order
                or value.get('source_sha256')!=original_sha256
                or type(value.get('source_bytes')) is not int or value['source_bytes']!=original_bytes
                or type(value.get('source_header')) is not dict
                or value.get('media_bytes_downloaded') is not False
                or value.get('output_native_clock_verified') is not False
                or type(outputs) is not dict or set(outputs)!=set(ROLES)|{'instrum'}):
            raise DownloadRefused('private_DONE_source_binding_mismatch')
        rows=[]
        for role,row in outputs.items():
            if (type(row) is not dict or set(row)!={'url','bytes','format'}
                    or row.get('format')!='mp3'):
                raise DownloadRefused('private_DONE_output_schema_mismatch')
            rows.append({'type':role,'url':row['url'],'bytes':row['bytes']})
        original_url=value.get('input_url')
        parsed=approved_url(original_url)
        # The concrete provider projection intentionally excludes raw job hash,
        # tags and provider body. Derive the private basename solely to apply
        # the same one-job path validation, not as musical or source evidence.
        value={'success':True,'status':'done','data':{
            'input_file':{'url':original_url},'hash':parsed.path.rsplit('/',1)[-1],
            'files':rows}}
    if (type(value) is not dict or value.get('success') is not True
            or value.get('status')!='done' or type(value.get('data')) is not dict
            or type(original_bytes) is not int or not 0<original_bytes<=CAP):
        raise DownloadRefused('source_bound_completed_job_required')
    data=value['data'];source=data.get('input_file')
    if type(source) is not dict:
        raise DownloadRefused('returned_original_descriptor_required')
    url=source.get('url');parsed=approved_url(url)
    match=re.fullmatch(r'/storage/temp/([0-9a-f]{2})/([0-9]{14}-([0-9a-f]{10})-[A-Za-z0-9][A-Za-z0-9_.-]*\.mp3)',parsed.path)
    if not match or match[1]!=match[3][:2] or data.get('hash')!=match[2]:
        raise DownloadRefused('returned_original_job_path_mismatch')
    prefix='/storage/processed/'+match[1]+'/'+match[2][:-4]+'_bs6stem_mt_0_'
    rows=data.get('files')
    if type(rows) is not list or len(rows) not in (6,7):
        raise DownloadRefused('six_provider_stems_required')
    mapped={};seen=set()
    for row in rows:
        if type(row) is not dict or type(row.get('type')) is not str:
            raise DownloadRefused('invalid_provider_stem_descriptor')
        role=row['type'].lower()
        if role not in (*ROLES,'instrum') or role in seen:
            raise DownloadRefused('unknown_or_duplicate_provider_stem_role')
        seen.add(role)
        stem_url=row.get('url');item=approved_url(stem_url)
        if item.path!=prefix+role+'.mp3':
            raise DownloadRefused('provider_stem_job_or_role_path_mismatch')
        size=row.get('bytes')
        if type(size) is not int or not 0<size<=CAP:
            raise DownloadRefused('provider_stem_byte_limit')
        if role in ROLES:
            mapped[role]={'url':stem_url,'bytes':size}
    if set(mapped)!=set(ROLES) or original_bytes+sum(row['bytes'] for row in mapped.values())>TOTAL_CAP:
        raise DownloadRefused('incomplete_or_oversized_provider_stem_set')
    return {'source':{'url':url,'bytes':original_bytes},**mapped}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def download(url,path,expected_bytes,*,expected_sha256=None,opener=None,deadline=None):
    approved_url(url)
    if (type(expected_bytes) is not int or not 0<expected_bytes<=CAP
            or expected_sha256 is not None and not sha_valid(expected_sha256)):
        raise DownloadRefused('download_expected_identity_invalid')
    opener=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    request=urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'DJAI-saved-stem-acquisition'})
    count=0;digest=hashlib.sha256()
    try:
        with opener.open(request,timeout=60) as response:
            if response.status!=200 or response.headers.get('Content-Encoding','identity')!='identity':
                raise DownloadRefused('provider_download_status_or_encoding')
            length=response.headers.get('Content-Length')
            if length is not None and (not length.isdecimal() or int(length)!=expected_bytes):
                raise DownloadRefused('provider_download_length_mismatch')
            descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(descriptor,'wb') as stream:
                while block:=response.read(65536):
                    count+=len(block)
                    if count>expected_bytes or count>CAP or deadline is not None and time.monotonic()>deadline:
                        raise DownloadRefused('provider_download_byte_or_time_limit')
                    stream.write(block);digest.update(block)
                stream.flush();os.fsync(stream.fileno())
    except (urllib.error.URLError,TimeoutError):
        raise DownloadRefused('provider_download_failed_no_redirect_or_retry') from None
    if count!=expected_bytes or expected_sha256 is not None and digest.hexdigest()!=expected_sha256:
        raise DownloadRefused('provider_returned_original_or_stem_identity_mismatch')
    return {'bytes':count,'sha256':digest.hexdigest()}


def native_header(path):
    # Reuse the already reviewed bounded cloud header probe without importing
    # the general DSP/model analysis path. Same-folder module is source-pinned
    # by the caller workflow alongside this acquisition adapter.
    import importlib.util
    spec=importlib.util.spec_from_file_location('playlist24_cloud_header',Path(__file__).with_name('intake.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    try:
        return module.probe_media(path)
    except Exception:
        raise DownloadRefused('saved_native_MP3_header_unsupported') from None


def save_json(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def acquire(done_path,original,original_sha256,original_bytes,root,*,order):
    if (type(order) is not int or not 1<=order<=30 or not sha_valid(original_sha256)
            or type(original_bytes) is not int or not 0<original_bytes<=CAP):
        raise DownloadRefused('original_manifest_row_invalid')
    expected={'bytes':original_bytes,'sha256':original_sha256}
    original=Path(original).resolve(strict=True)
    if not original.is_file() or identity(original)!=expected:
        raise DownloadRefused('local_original_identity_mismatch')
    done=read_done(done_path)
    urls=completed_files(done,original_bytes,original_sha256=original_sha256,order=order)
    root=Path(root).absolute();root.mkdir(parents=True,mode=0o700,exist_ok=False)
    deadline=time.monotonic()+300
    files={};headers={}
    # Returned original identity is verified before any stem is acquired. A
    # wrong provider job cannot silently masquerade as this playlist source.
    for role in ('source',*ROLES):
        row=urls[role];path=root/(role+'.mp3')
        saved=download(row['url'],path,row['bytes'],deadline=deadline,
            expected_sha256=original_sha256 if role=='source' else None)
        headers[role]=native_header(path)
        if role=='source' and 'outputs' in done and headers[role]!=done['source_header']:
            raise DownloadRefused('returned_original_header_changed_from_private_DONE')
        if role!='source':
            source=headers['source'];header=headers[role]
            # A provider can return44.1kHz stems for an unchanged48kHz source.
            # Acquisition preserves both clocks; common-clock normalization and
            # decoded alignment belong to the downstream analysis admission.
            if (header['channels']!=source['channels']
                    or abs(header['duration_seconds']-source['duration_seconds'])>.1):
                raise DownloadRefused('saved_stem_native_header_clock_mismatch')
        files[role]={'path':str(path),**saved,'native_header':headers[role]}
    if identity(original)!=expected:
        raise DownloadRefused('local_original_changed_during_acquisition')
    private={'schema':'playlist24-private-saved-stems-v1','order':order,'files':files,
        'original_source':{'path':str(original),**expected},'source_bytes_verified_before_stems':True,
        'native_sample_rates_preserved':True,'common_sample_clock_established':False,
        'sample_clock_decoded_alignment_verified':False}
    save_json(root/'PRIVATE-LOCAL-STEMS.json',private)
    report={'schema':'playlist24-saved-stem-acquisition-v1','status':'seven_saved_files_content_verified',
        'order':order,'roles':['source',*ROLES],
        'files':{role:{k:v for k,v in row.items() if k!='path'} for role,row in files.items()},
        'returned_original_matches_authorized_source':True,'original_preserved':True,
        'native_sample_rates_preserved':True,'source_sample_rate_hz':headers['source']['sample_rate_hz'],
        'stem_sample_rates_hz':{role:headers[role]['sample_rate_hz'] for role in ROLES},
        'sample_rate_mismatch_observed':any(headers[role]['sample_rate_hz']!=headers['source']['sample_rate_hz'] for role in ROLES),
        'common_sample_clock_established':False,
        'credentials_used':False,'redirects_followed':0,'separation_POST_count':0,
        'transcoding_or_analysis':False,'sample_clock_decoded_alignment_verified':False,
        'musical_acceptance':False,'limitations':['Provider bytes are MP3, not lossless stems.',
            'Different native source/stem rates are retained unchanged, not represented as aligned or normalized.',
            'Header timing permits100ms encoder metadata variation; decoded frame alignment remains an independent gate.',
            'No stem purity, silence, vocal cue, donor, intro/outro or listening judgment is established.']}
    save_json(root/'STEMS-RESULT.json',report)
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--done',type=Path,required=True)
    parser.add_argument('--original',type=Path,required=True)
    parser.add_argument('--original-sha256',required=True)
    parser.add_argument('--original-bytes',type=int,required=True)
    parser.add_argument('--order',type=int,required=True)
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    try:
        acquire(args.done,args.original,args.original_sha256,args.original_bytes,args.work_root,order=args.order)
        print(json.dumps({'status':'seven_saved_files_content_verified','order':args.order}));return 0
    except DownloadRefused as error:
        print(json.dumps({'status':'stem_acquisition_refused','reason':str(error)}));return 2
    except Exception as error:
        print(json.dumps({'status':'stem_acquisition_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':
    raise SystemExit(main())
