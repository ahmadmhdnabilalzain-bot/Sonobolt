"""Authorized private media transfer only. No decoding or audio processing.

Upload the exact frozen playlist inventory as assets of one private draft release.
Never commit recordings, replace assets, publish a release, or replay an uncertain
upload. The account token comes from the user's existing authenticated gh session.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request

REPOSITORY = 'ahmadmhdnabilalzain-bot/djai-engine'
TAG = 'djai-private-playlist24-inputs-20261015'
INVENTORY_SHA256 = '1a750c382f2ffa253e20c04bfd7ef144ef1ec8b9b5e1f275f508386eec67a3c0'
SOURCE_COMMIT = '7c65a9b5b8ff9b6fd94de4e866e95f794afdf484'
SOURCE_DIRECTORY = Path('C:/Users/Opera/Downloads/My Playlist #24')


class TransferRefused(Exception):
    """Only fixed, sanitized reason tags are exposed to the terminal."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def asset_name(order, sha):
    if (type(order) is not int or not 1 <= order <= 30 or type(sha) is not str
            or not re.fullmatch('[0-9a-f]{64}', sha)):
        raise TransferRefused('invalid_frozen_asset_identity')
    return f'{order:02d}-{sha}.mp3'


def read_inventory(path):
    raw = Path(path).read_bytes()
    if digest(raw) != INVENTORY_SHA256:
        raise TransferRefused('inventory_changed')
    report = json.loads(raw)
    rows = report['files']
    if (report['counts']['MP3_files'] != 30 or report['counts']['unique_content'] != 30
            or [r['order'] for r in rows] != list(range(1,31))
            or len({r['sha256'] for r in rows}) != 30
            or sum(r['bytes'] for r in rows) != 153308278):
        raise TransferRefused('frozen_inventory_contract_changed')
    base = SOURCE_DIRECTORY.resolve(strict=True)
    for row in rows:
        path = Path(row['absolute_path'])
        if (path.resolve(strict=True).parent != base or path.name != row['filename']
                or path.suffix.lower() != '.mp3' or type(row['bytes']) is not int
                or not 0 < row['bytes'] <= 20*1024**2):
            raise TransferRefused('source_not_exact_authorized_file')
        asset_name(row['order'], row['sha256'])
    return rows


def read_original(row):
    path = Path(row['absolute_path'])
    before = path.stat()
    if before.st_size != row['bytes'] or before.st_mtime_ns != row['mtime_ns']:
        raise TransferRefused('original_changed_before_transfer')
    data = path.read_bytes()
    after = path.stat()
    if ((before.st_size,before.st_mtime_ns,before.st_ino) !=
            (after.st_size,after.st_mtime_ns,after.st_ino)
            or len(data) != row['bytes'] or digest(data) != row['sha256']):
        raise TransferRefused('original_not_stable_or_hash_changed')
    return data


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class GitHub:
    def __init__(self):
        self.token = subprocess.check_output(['gh','auth','token'],stderr=subprocess.DEVNULL).decode().strip()
        if not self.token:
            raise TransferRefused('existing_github_auth_unavailable')
        self.opener = urllib.request.build_opener(NoRedirect())

    def call(self, path, *, data=None, upload=False, allow_404=False):
        host = 'uploads.github.com' if upload else 'api.github.com'
        prefix='/repos/'+REPOSITORY
        if type(path) is not str or not (path == prefix or path.startswith(prefix+'/')):
            raise TransferRefused('github_target_outside_authorized_repository')
        parsed = urllib.parse.urlsplit(path)
        if (parsed.scheme or parsed.netloc or parsed.fragment or '%' in parsed.path
                or '\\' in parsed.path or any(part in ('.','..') for part in parsed.path.split('/'))):
            raise TransferRefused('github_target_outside_authorized_repository')
        url = 'https://'+host+path
        headers = {'Authorization':'Bearer '+self.token,'Accept':'application/vnd.github+json',
                   'X-GitHub-Api-Version':'2022-11-28','User-Agent':'DJAI-private-playlist-intake'}
        if upload:
            if not isinstance(data,bytes) or not 0 < len(data) <= 20*1024**2:
                raise TransferRefused('invalid_bounded_asset_payload')
            headers['Content-Type'] = 'application/octet-stream'
        elif data is not None:
            data = json.dumps(data).encode(); headers['Content-Type'] = 'application/json'
        try:
            with self.opener.open(urllib.request.Request(url,data=data,headers=headers),timeout=120) as response:
                raw = response.read(2*1024**2+1)
                if len(raw)>2*1024**2:
                    raise TransferRefused('github_response_limit')
                return json.loads(raw)
        except urllib.error.HTTPError as error:
            if allow_404 and error.code == 404:
                return None
            raise TransferRefused('github_HTTP_'+str(error.code)) from None
        except (urllib.error.URLError,TimeoutError):
            raise TransferRefused('github_transport_outcome_unknown_no_replay') from None


def append_event(path, event):
    with Path(path).open('a',encoding='utf8',newline='\n') as stream:
        stream.write(json.dumps(event,ensure_ascii=False)+'\n');stream.flush();os.fsync(stream.fileno())


def verify_asset(asset, name, data):
    if (not isinstance(asset,dict) or not isinstance(data,bytes)
            or asset.get('name') != name or type(asset.get('size')) is not int
            or asset.get('size') != len(data)
            or type(asset.get('id')) is not int
            or asset.get('digest') != 'sha256:'+digest(data)):
        raise TransferRefused('uploaded_asset_identity_not_verified')
    return {k:asset[k] for k in ('id','name','size','digest')}


def verify_private_draft(api, release_id):
    repository = api.call('/repos/'+REPOSITORY)
    release = api.call('/repos/'+REPOSITORY+'/releases/'+str(release_id))
    if (repository.get('private') is not True or repository.get('full_name') != REPOSITORY
            or release.get('draft') is not True or release.get('published_at') is not None
            or release.get('tag_name') != TAG or release.get('id') != release_id):
        raise TransferRefused('private_draft_destination_changed')


def transfer(inventory, destination, *, upload=False):
    rows = read_inventory(inventory)
    destination = Path(destination);destination.mkdir(parents=True,exist_ok=False)
    # Verify every original before any cloud mutation, without decoding it.
    for row in rows:
        read_original(row)
    if not upload:
        result = {'status':'all_30_original_identities_checked_no_upload','files':30,
                  'bytes':153308278,'inventory_sha256':INVENTORY_SHA256,'audio_processing':False}
        (destination/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
        return result
    api = GitHub()
    repository = api.call('/repos/'+REPOSITORY)
    if repository.get('private') is not True or repository.get('full_name') != REPOSITORY:
        raise TransferRefused('repository_is_not_exact_private_destination')
    release = api.call('/repos/'+REPOSITORY+'/releases/tags/'+TAG,allow_404=True)
    if release is not None:
        raise TransferRefused('release_already_exists_requires_explicit_resume_audit')
    ledger = destination/'TRANSFER.jsonl'
    append_event(ledger,{'phase':'CREATE_DRAFT_INTENT','tag':TAG,'source_commit':SOURCE_COMMIT})
    release = api.call('/repos/'+REPOSITORY+'/releases',data={
        'tag_name':TAG,'target_commitish':SOURCE_COMMIT,'name':'Temporary private DJAI playlist 24 inputs',
        'body':'Authorized private transfer of30 playlist originals to Ubicloud. Media is not in Git. Remove only after batch-output and original-preservation verification.',
        'draft':True,'prerelease':True,'generate_release_notes':False})
    if (release.get('draft') is not True or release.get('published_at') is not None
            or release.get('target_commitish') != SOURCE_COMMIT or release.get('assets') != []
            or release.get('tag_name') != TAG or type(release.get('id')) is not int):
        raise TransferRefused('draft_release_identity_not_confirmed')
    release_id = release['id']
    append_event(ledger,{'phase':'DRAFT_CREATED','release_id':release_id,'tag':TAG})
    manifest = {'schema':'playlist24-private-input-assets-v1','repository':REPOSITORY,
                'release_id':release_id,'release_tag':TAG,'files':[]}
    for row in rows:
        data = read_original(row);name = asset_name(row['order'],row['sha256'])
        verify_private_draft(api,release_id)
        append_event(ledger,{'phase':'UPLOAD_INTENT','order':row['order'],'name':name,'sha256':row['sha256']})
        asset = api.call('/repos/'+REPOSITORY+'/releases/'+str(release_id)+'/assets?name='+urllib.parse.quote(name,safe=''),data=data,upload=True)
        saved = verify_asset(asset,name,data)
        entry = {'order':row['order'],'filename':row['filename'],'bytes':row['bytes'],
                 'sha256':row['sha256'],'asset':saved}
        manifest['files'].append(entry);append_event(ledger,{'phase':'UPLOAD_RESPONSE_VERIFIED',**entry})
        print(json.dumps({'uploaded':row['order'],'total':30,'bytes':row['bytes']}),flush=True)
    manifest_bytes = (json.dumps(manifest,indent=2,ensure_ascii=False)+'\n').encode()
    name='playlist24-inputs.json'
    verify_private_draft(api,release_id)
    append_event(ledger,{'phase':'MANIFEST_UPLOAD_INTENT','sha256':digest(manifest_bytes)})
    asset = api.call('/repos/'+REPOSITORY+'/releases/'+str(release_id)+'/assets?name='+name,data=manifest_bytes,upload=True)
    saved_manifest = verify_asset(asset,name,manifest_bytes)
    for row in rows:
        read_original(row)
    result = {'status':'private_transfer_uploaded_cloud_intake_verification_pending','repository':REPOSITORY,
              'release_id':release_id,'release_tag':TAG,'manifest_asset':saved_manifest,
              'files':30,'bytes':153308278,'originals_unchanged':True,'media_committed_to_git':False,
              'audio_processing':False,'cleanup_performed':False,'cloud_intake_verified':False}
    (destination/'CLOUD-MANIFEST.json').write_bytes(manifest_bytes)
    (destination/'RESULT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--inventory',type=Path,required=True)
    parser.add_argument('--destination',type=Path,required=True)
    parser.add_argument('--upload',action='store_true')
    args=parser.parse_args()
    try:
        print(json.dumps(transfer(args.inventory,args.destination,upload=args.upload)));return 0
    except TransferRefused as error:
        print(json.dumps({'status':'transfer_refused','reason':str(error),'automatic_replay':False}));return 2
    except Exception as error:
        print(json.dumps({'status':'transfer_failed','exception_type':type(error).__name__,'automatic_replay':False}));return 2


if __name__=='__main__':
    raise SystemExit(main())
