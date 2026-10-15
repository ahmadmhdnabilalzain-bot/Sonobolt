"""Private release intake for the frozen30-song playlist; cloud execution only.

No provider API, separation, decoding, rendering or Git mutation is performed.
The only media inspection is bounded ffprobe after complete authenticated asset
hash verification. GITHUB_TOKEN never follows a storage redirect.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request

REPOSITORY='ahmadmhdnabilalzain-bot/djai-engine'
TAG='djai-private-playlist24-inputs-20261015'
RELEASE_ID=414007390
MANIFEST_ASSET_ID=644395190
MANIFEST_BYTES=13539
MANIFEST_SHA256='d2039d62fa298a6ec9236ea498c2f5f3ccc70efad4db9ca1037415883708934d'
TOTAL_BYTES=153308278
ASSET_CAP=20*1024**2
MANIFEST_CAP=128*1024
JSON_CAP=2*1024**2
STORAGE_HOSTS=frozenset(('release-assets.githubusercontent.com',
    'objects.githubusercontent.com','github-releases.githubusercontent.com'))


class IntakeRefused(Exception):
    """Only fixed reason tags reach the report and stdout."""


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def integer(value):
    return type(value) is int and value>0


def digest_valid(value):
    return type(value) is str and re.fullmatch(r'[0-9a-f]{64}',value) is not None


def json_decode(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:
                raise IntakeRefused('duplicate_JSON_field')
            result[key]=value
        return result
    def nonfinite(_):
        raise IntakeRefused('nonfinite_JSON')
    try:
        return json.loads(raw,object_pairs_hook=unique,parse_constant=nonfinite)
    except (ValueError,UnicodeError,RecursionError):
        raise IntakeRefused('invalid_bounded_JSON') from None


def asset_name(order,content_sha):
    if not integer(order) or order>30 or not digest_valid(content_sha):
        raise IntakeRefused('invalid_asset_name_identity')
    return f'{order:02d}-{content_sha}.mp3'


def validate_manifest(value,release_id,manifest_asset_id):
    if (type(value) is not dict or set(value)!={'schema','repository','release_id','release_tag','files'}
            or value.get('schema')!='playlist24-private-input-assets-v1'
            or value.get('repository')!=REPOSITORY or type(value.get('release_id')) is not int
            or value['release_id']!=release_id or value.get('release_tag')!=TAG
            or type(value.get('files')) is not list or len(value['files'])!=30):
        raise IntakeRefused('private_manifest_identity_or_schema_mismatch')
    hashes,ids,total=set(),set(),0
    for order,row in enumerate(value['files'],1):
        if (type(row) is not dict or set(row)!={'order','filename','bytes','sha256','asset'}
                or type(row.get('order')) is not int or row['order']!=order
                or not integer(row.get('bytes')) or row['bytes']>ASSET_CAP
                or not digest_valid(row.get('sha256')) or row['sha256'] in hashes):
            raise IntakeRefused('private_manifest_file_contract_mismatch')
        name=row.get('filename')
        if (type(name) is not str or not 1<=len(name)<=255 or not name.lower().endswith('.mp3')
                or any(ord(c)<32 or ord(c)==127 for c in name)
                or any(c in name for c in ('/','\\',':')) or name in ('.','..')):
            raise IntakeRefused('private_manifest_filename_invalid')
        asset=row['asset']
        if (type(asset) is not dict or set(asset)!={'id','name','size','digest'}
                or not integer(asset.get('id')) or asset['id'] in ids
                or asset['id']==manifest_asset_id or type(asset.get('size')) is not int
                or asset['size']!=row['bytes'] or asset.get('name')!=asset_name(order,row['sha256'])
                or asset.get('digest')!='sha256:'+row['sha256']):
            raise IntakeRefused('private_manifest_asset_contract_mismatch')
        hashes.add(row['sha256']);ids.add(asset['id']);total+=row['bytes']
    if total!=TOTAL_BYTES:
        raise IntakeRefused('private_manifest_total_bytes_mismatch')
    return value['files']


def validate_storage_url(url):
    if type(url) is not str or not 1<=len(url)<=16384 or any(ord(c)<=32 or ord(c)==127 for c in url):
        raise IntakeRefused('storage_redirect_not_allowed')
    parsed=urllib.parse.urlsplit(url)
    if (parsed.scheme!='https' or parsed.netloc not in STORAGE_HOSTS or parsed.fragment
            or not parsed.path.startswith('/') or '\\' in parsed.path
            or any(part in ('.','..') for part in urllib.parse.unquote(parsed.path).split('/'))):
        raise IntakeRefused('storage_redirect_not_allowed')
    return url


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class GitHubRead:
    def __init__(self,token):
        if (type(token) is not str or not 1<=len(token)<=512
                or any(ord(c)<=32 or ord(c)==127 for c in token)):
            raise IntakeRefused('github_token_missing_or_invalid')
        self.token=token
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())

    def request(self,path,*,binary=False):
        prefix='/repos/'+REPOSITORY
        if type(path) is not str or not (path==prefix or path.startswith(prefix+'/')):
            raise IntakeRefused('github_target_not_allowed')
        parsed=urllib.parse.urlsplit(path)
        if (parsed.scheme or parsed.netloc or parsed.fragment or '%' in parsed.path
                or any(ord(c)<=32 or ord(c)==127 for c in path)
                or '\\' in parsed.path or any(part in ('.','..') for part in parsed.path.split('/'))):
            raise IntakeRefused('github_target_not_allowed')
        return urllib.request.Request('https://api.github.com'+path,headers={
            'Authorization':'Bearer '+self.token,
            'Accept':'application/octet-stream' if binary else 'application/vnd.github+json',
            'X-GitHub-Api-Version':'2022-11-28','User-Agent':'DJAI-private-playlist-intake'})

    def metadata(self,path):
        try:
            with self.opener.open(self.request(path),timeout=30) as response:
                if response.status!=200:
                    raise IntakeRefused('github_metadata_HTTP_not_200')
                raw=response.read(JSON_CAP+1)
                if len(raw)>JSON_CAP:
                    raise IntakeRefused('github_metadata_body_limit')
                return json_decode(raw)
        except urllib.error.HTTPError as error:
            error.close()
            code=error.code if type(error.code) is int and 100<=error.code<=599 else 0
            raise IntakeRefused('github_metadata_HTTP_failure_'+str(code)) from None
        except (urllib.error.URLError,TimeoutError):
            raise IntakeRefused('github_metadata_transport_failure') from None

    def binary_response(self,asset_id):
        if not integer(asset_id):
            raise IntakeRefused('asset_id_invalid')
        path='/repos/'+REPOSITORY+'/releases/assets/'+str(asset_id)
        try:
            return self.opener.open(self.request(path,binary=True),timeout=60)
        except urllib.error.HTTPError as error:
            if error.code not in (301,302,303,307,308):
                error.close()
                raise IntakeRefused('github_asset_HTTP_failure') from None
            target=error.headers.get('Location')
            error.close()
            validate_storage_url(target)
            # This is a new request, deliberately without the API credential.
            request=urllib.request.Request(target,headers={'Accept':'application/octet-stream',
                'User-Agent':'DJAI-private-playlist-intake'})
            try:
                return self.opener.open(request,timeout=60)
            except (urllib.error.URLError,TimeoutError):
                raise IntakeRefused('storage_download_failed_no_redirect_replay') from None
        except (urllib.error.URLError,TimeoutError):
            raise IntakeRefused('github_asset_transport_failure') from None


def verify_destination(client,release_id):
    if not integer(release_id):
        raise IntakeRefused('release_id_invalid')
    repo=client.metadata('/repos/'+REPOSITORY)
    release=client.metadata('/repos/'+REPOSITORY+'/releases/'+str(release_id))
    if (type(repo) is not dict or repo.get('private') is not True or repo.get('full_name')!=REPOSITORY
            or type(release) is not dict or type(release.get('id')) is not int
            or release.get('id')!=release_id or release.get('draft') is not True
            or release.get('published_at') is not None or release.get('tag_name')!=TAG):
        raise IntakeRefused('private_draft_destination_changed')
    return release


def verify_asset_metadata(asset,*,asset_id,name,size,content_sha):
    if (type(asset) is not dict or type(asset.get('id')) is not int or asset['id']!=asset_id
            or asset.get('name')!=name or type(asset.get('size')) is not int or asset['size']!=size
            or asset.get('digest')!='sha256:'+content_sha):
        raise IntakeRefused('github_asset_metadata_identity_mismatch')


def download_verified(client,asset_id,path,*,size,content_sha,cap):
    if not integer(size) or size>cap or not digest_valid(content_sha):
        raise IntakeRefused('download_identity_invalid')
    path=Path(path)
    count=0;digest=hashlib.sha256()
    try:
        with client.binary_response(asset_id) as response:
            if response.status!=200 or response.headers.get('Content-Encoding','identity')!='identity':
                raise IntakeRefused('asset_HTTP_status_or_encoding_invalid')
            declared=response.headers.get('Content-Length')
            if declared is not None and (not declared.isdecimal() or int(declared)!=size):
                raise IntakeRefused('asset_HTTP_length_mismatch')
            descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(descriptor,'wb') as stream:
                while block:=response.read(65536):
                    count+=len(block)
                    if count>size or count>cap:
                        raise IntakeRefused('asset_download_byte_limit')
                    digest.update(block);stream.write(block)
                stream.flush();os.fsync(stream.fileno())
        if count!=size or digest.hexdigest()!=content_sha:
            raise IntakeRefused('asset_complete_content_hash_mismatch')
    except (urllib.error.URLError,TimeoutError):
        raise IntakeRefused('asset_download_transport_failure') from None
    return {'bytes':count,'sha256':digest.hexdigest()}


def probe_media(path):
    """Header inspection only, on Ubicloud, after whole-file hash admission."""
    try:
        process=subprocess.run(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
            '-select_streams','a','-show_entries','format=duration:stream=codec_name,sample_rate,channels',
            '-of','json',str(path)],capture_output=True,timeout=30,check=True)
        if len(process.stdout)>128*1024 or len(process.stderr)>128*1024:
            raise IntakeRefused('ffprobe_response_limit')
        result=json_decode(process.stdout)
        streams=result.get('streams')
        raw_duration=result.get('format',{}).get('duration')
        if (type(raw_duration) not in (int,float,str)
                or (type(raw_duration) is str and (len(raw_duration)>32
                    or re.fullmatch(r'[0-9]+(?:\.[0-9]+)?',raw_duration) is None))):
            raise IntakeRefused('unsupported_media_duration_type')
        duration=float(raw_duration)
        if (type(streams) is not list or len(streams)!=1 or type(streams[0]) is not dict
                or not math.isfinite(duration) or not 0<duration<=600
                or streams[0].get('codec_name')!='mp3'
                or type(streams[0].get('channels')) is not int or streams[0]['channels'] not in (1,2)):
            raise IntakeRefused('unsupported_media_header_or_duration')
        raw_rate=streams[0].get('sample_rate')
        if (type(raw_rate) not in (int,str)
                or (type(raw_rate) is str and (len(raw_rate)>7
                    or re.fullmatch(r'[0-9]+',raw_rate) is None))):
            raise IntakeRefused('unsupported_media_sample_rate_type')
        rate=int(raw_rate)
        if not 8000<=rate<=192000:
            raise IntakeRefused('unsupported_media_sample_rate')
        return {'duration_seconds':duration,'sample_rate_hz':rate,
            'channels':streams[0]['channels'],'codec':'mp3','duration_authority':'ffprobe_header_not_decoded_frame_count'}
    except (subprocess.SubprocessError,OSError,ValueError,TypeError,AttributeError,OverflowError):
        raise IntakeRefused('bounded_media_probe_failed') from None


def save_json(path,value):
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def run_intake(client,root,*,release_id,manifest_asset_id,manifest_bytes,manifest_sha256):
    if (not integer(release_id) or not integer(manifest_asset_id) or not integer(manifest_bytes)
            or manifest_bytes>MANIFEST_CAP or not digest_valid(manifest_sha256)
            or (release_id,manifest_asset_id,manifest_bytes,manifest_sha256)!=
                (RELEASE_ID,MANIFEST_ASSET_ID,MANIFEST_BYTES,MANIFEST_SHA256)):
        raise IntakeRefused('intake_argument_contract_invalid')
    root=Path(root).absolute()
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    inputs=root/'inputs';inputs.mkdir(mode=0o700)
    if shutil.disk_usage(root).free<TOTAL_BYTES+256*1024**2:
        raise IntakeRefused('private_intake_disk_headroom_insufficient')
    verify_destination(client,release_id)
    assets=client.metadata('/repos/'+REPOSITORY+'/releases/'+str(release_id)+'/assets?per_page=100')
    if type(assets) is not list or len(assets)!=31:
        raise IntakeRefused('private_release_asset_count_mismatch')
    ids=[asset.get('id') for asset in assets if type(asset) is dict]
    if len(ids)!=31 or any(not integer(x) for x in ids) or len(set(ids))!=31:
        raise IntakeRefused('private_release_asset_ids_invalid')
    assets={asset['id']:asset for asset in assets}
    if manifest_asset_id not in assets:
        raise IntakeRefused('private_manifest_asset_missing')
    verify_asset_metadata(assets[manifest_asset_id],asset_id=manifest_asset_id,
        name='playlist24-inputs.json',size=manifest_bytes,content_sha=manifest_sha256)
    manifest_path=root/'PRIVATE-MANIFEST.json'
    download_verified(client,manifest_asset_id,manifest_path,size=manifest_bytes,
        content_sha=manifest_sha256,cap=MANIFEST_CAP)
    rows=validate_manifest(json_decode(manifest_path.read_bytes()),release_id,manifest_asset_id)
    if set(assets)!={manifest_asset_id}|{row['asset']['id'] for row in rows}:
        raise IntakeRefused('private_release_has_unexpected_asset_ids')
    verified=[];local=[]
    for row in rows:
        asset=row['asset'];name=asset_name(row['order'],row['sha256'])
        verify_asset_metadata(assets[asset['id']],asset_id=asset['id'],name=name,
            size=row['bytes'],content_sha=row['sha256'])
        path=inputs/name
        file_identity=download_verified(client,asset['id'],path,size=row['bytes'],
            content_sha=row['sha256'],cap=ASSET_CAP)
        header=probe_media(path)
        verified.append({'order':row['order'],**file_identity,**header,'asset_id':asset['id']})
        local.append({'order':row['order'],'source':{'path':str(path),'sha256':row['sha256']},
            'original_filename':row['filename'],**header})
        print(json.dumps({'intake_verified':row['order'],'total':30,'bytes':row['bytes']}),flush=True)
    verify_destination(client,release_id)
    # The next stage can read this private file, but it is deliberately absent
    # from the public-summary/artifact allowlist. It contains no provider URL.
    save_json(root/'PRIVATE-LOCAL-INPUTS.json',{'schema':'playlist24-private-local-inputs-v1','files':local})
    result={'schema':'playlist24-cloud-private-intake-v1','status':'all30_original_assets_hash_verified',
        'repository':REPOSITORY,'release_id':release_id,'manifest_asset_id':manifest_asset_id,
        'manifest_sha256':manifest_sha256,'files':verified,'file_count':30,'bytes':TOTAL_BYTES,
        'source_media_preserved':True,'media_in_git':False,'provider_requests':0,
        'audio_decoding_or_rendering':False,'musical_acceptance':False,'cleanup_performed':False,
        'limitations':['MP3duration is header-derived, not a decoded sample-clock measurement.',
            'No source separation, vocal cue, intro/outro or listening quality has been tested.',
            'Private media and local-input manifests must not be included in artifacts or Git.']}
    save_json(root/'INTAKE-RESULT.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--work-root',type=Path,required=True)
    parser.add_argument('--release-id',type=int,default=RELEASE_ID)
    parser.add_argument('--manifest-asset-id',type=int,default=MANIFEST_ASSET_ID)
    parser.add_argument('--manifest-bytes',type=int,default=MANIFEST_BYTES)
    parser.add_argument('--manifest-sha256',default=MANIFEST_SHA256)
    args=parser.parse_args()
    try:
        run_intake(GitHubRead(os.environ.get('GITHUB_TOKEN')),args.work_root,
            release_id=args.release_id,manifest_asset_id=args.manifest_asset_id,
            manifest_bytes=args.manifest_bytes,manifest_sha256=args.manifest_sha256)
        print(json.dumps({'status':'all30_original_assets_hash_verified','files':30}))
        return 0
    except IntakeRefused as error:
        result={'status':'intake_refused','reason':str(error),'musical_acceptance':False}
    except Exception as error:
        result={'status':'intake_failed','exception_type':type(error).__name__,'musical_acceptance':False}
    # No paths, tokens, storage URLs, provider bodies or exception strings.
    print(json.dumps(result));return 2


if __name__=='__main__':
    raise SystemExit(main())
