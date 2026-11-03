"""Explicit source-metadata cleanup audit ZIP, private draft asset and verified readback."""
import argparse
import hashlib
import json
import re
import stat
import subprocess
import zipfile
from pathlib import Path,PurePosixPath

REPO='ahmadmhdnabilalzain-bot/djai-engine'
RELEASE=415087261
TAG='djai-claude-handover-20261016'
NAME='djai-handover-cleanup-audit.zip'
MAX_FILE=32*1024*1024
MAX_TOTAL=64*1024*1024
MAX_FILES=256
SHA=re.compile(r'[0-9a-f]{64}')
EXTENSIONS={'.json','.md','.py','.ps1'}
HARD=[re.compile(p) for p in (
    rb'(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}',
    rb'AIza[0-9A-Za-z_-]{30,}', rb'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})',
    rb'(?:AKIA|ASIA)[A-Z0-9]{16}',rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',
    rb'https?://[^\s/\'\"]{1,80}:[^\s/\'\"]{4,160}@',
    rb'(?i)[?&](?:sig|signature|token|api_key|apikey|access_token|X-Amz-(?:Signature|Security-Token|Credential)|X-Goog-(?:Signature|Credential))=[A-Za-z0-9%_+/=-]{12,}',
    rb'(?i)\bBearer[ \t]+[A-Za-z0-9._~+/=-]{12,}',
    rb'data:audio/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/]{32,}')]


def require(value,reason):
    if not value:raise ValueError(reason)


def no_links(value):
    path=Path(value).absolute()
    for part in [path,*path.parents]:
        try:info=part.lstat()
        except FileNotFoundError:continue
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&1024,'link_or_reparse_refused')
    return path


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def safe_logical(value):
    require(type(value) is str and value and '\\' not in value and ':' not in value,'unsafe_logical_path')
    parts=PurePosixPath(value).parts
    require(not value.startswith('/') and value=='/'.join(parts) and all(p not in ('','..','.') for p in parts),'logical_traversal')
    require(PurePosixPath(value).suffix.lower() in EXTENSIONS and value.casefold() not in ('audit-manifest.json','input-manifest.json'),'unselected_or_reserved_logical_type')
    lower=[p.casefold() for p in parts]
    require(not any(p in ('.git','.venv','venv','node_modules','site-packages','models','weights','credentials','secrets','.secrets') for p in lower),'forbidden_logical_subtree')
    require(not re.search(r'(?i)(?:^\.env(?:\.|$)|\.(?:pem|key|pfx|p12)$|(?:api[-_]?key|access[-_]?token|credentials?|secret|dpapi)[^/]*\.(?:txt|json|bin|dat)$)',parts[-1]),'credential_logical_name')
    return value


def read_exact(path,expected):
    path=no_links(path)
    require(path.is_file() and type(expected.get('bytes')) is int and 0<=expected['bytes']<=MAX_FILE
        and type(expected.get('sha256')) is str and SHA.fullmatch(expected['sha256']),'invalid_metadata_pin')
    before=path.stat();raw=path.read_bytes();after=path.stat()
    require(pin(raw)=={'bytes':expected['bytes'],'sha256':expected['sha256']}
        and (before.st_mtime_ns,before.st_size)==(after.st_mtime_ns,after.st_size),'metadata_source_changed')
    require(b'\0' not in raw and not any(rule.search(raw) for rule in HARD),'binary_media_or_literal_credential_refused')
    raw.decode('utf-8-sig')
    return raw


def gh(arguments,*,stdout_path=None):
    command=['gh',*arguments]
    if stdout_path is None:
        result=subprocess.run(command,capture_output=True,timeout=120)
        require(result.returncode==0,'GitHub_metadata_request_failed')
        require(len(result.stdout)<=8*1024*1024,'GitHub_metadata_response_too_large')
        return json.loads(result.stdout)
    with Path(stdout_path).open('xb') as output:
        result=subprocess.run(command,stdout=output,stderr=subprocess.PIPE,timeout=180)
    return result.returncode


def remote_release():
    repo=gh(['api','repos/'+REPO])
    require(repo.get('full_name')==REPO and repo.get('private') is True,'repository_not_exact_private')
    release=gh(['api','repos/'+REPO+'/releases/'+str(RELEASE)])
    require(release.get('id')==RELEASE and release.get('draft') is True and release.get('tag_name')==TAG,'release_not_exact_private_draft')
    return release


def matching_asset(expected):
    remote_release()
    pages=gh(['api','repos/'+REPO+'/releases/'+str(RELEASE)+'/assets?per_page=100','--paginate','--slurp'])
    require(type(pages) is list and len(pages)<=10 and all(type(p) is list for p in pages),'invalid_asset_pages')
    matches=[a for page in pages for a in page if a.get('name')==NAME]
    require(len(matches)<=1,'duplicate_named_assets')
    if not matches:return None
    asset=matches[0]
    require(type(asset.get('id')) is int and asset['id']>0 and asset.get('state')=='uploaded'
        and asset.get('size')==expected['bytes'] and asset.get('digest')=='sha256:'+expected['sha256'],'existing_asset_wrong_or_unconfirmed_digest_no_overwrite')
    return asset


def write_member(archive,name,raw):
    info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100600<<16
    info.compress_type=zipfile.ZIP_DEFLATED;archive.writestr(info,raw,compresslevel=6)


def verify_zip(path,expected_sha):
    raw=Path(path).read_bytes();require(hashlib.sha256(raw).hexdigest()==expected_sha,'ZIP_SHA256_mismatch')
    with zipfile.ZipFile(path) as archive:
        names=archive.namelist();require(len(names)==len(set(names)) and len(names)<=MAX_FILES+2,'ZIP_member_count_or_duplicates')
        require(archive.testzip() is None,'ZIP_CRC_failed')
        manifest=json.loads(archive.read('AUDIT-MANIFEST.json'))
        require(manifest.get('schema')=='djai-cleanup-metadata-audit-v1' and manifest.get('source_activation') is False,'wrong_audit_manifest')
        files=manifest['files'];require(type(files) is list and 0<len(files)<=MAX_FILES,'audit_file_count')
        require(set(names)=={'AUDIT-MANIFEST.json','INPUT-MANIFEST.json'}|{row['logical_path'] for row in files},'unexpected_ZIP_members')
        total=0;folded=set()
        for row in files:
            name=safe_logical(row['logical_path']);require(name.casefold() not in folded,'case_colliding_ZIP_paths');folded.add(name.casefold())
            info=archive.getinfo(name);require(info.file_size==row['bytes'] and info.file_size<=MAX_FILE
                and not info.is_dir() and stat.S_IFMT(info.external_attr>>16) in (0,stat.S_IFREG),'unsafe_ZIP_member')
            member=archive.read(name);require(pin(member)=={'bytes':row['bytes'],'sha256':row['sha256']},'ZIP_member_SHA_or_size')
            require(b'\0' not in member and not any(p.search(member) for p in HARD),'ZIP_credential_or_binary_media');member.decode('utf-8-sig')
            total+=len(member)
        require(total<=MAX_TOTAL,'ZIP_logical_total')
        require(pin(archive.read('INPUT-MANIFEST.json'))==manifest['input_manifest_identity'],'input_manifest_identity')
    return {'status':'passed_all_CRC_and_exact_member_SHA','files':len(files),'logical_bytes':total,'extracted':False,'source_activation':False}


def publish(manifest_path,manifest_sha,output_root,upload_approved,recover_existing_only=False):
    require(upload_approved is True,'root_upload_GO_required')
    require(type(recover_existing_only) is bool,'invalid_recovery_mode')
    require(type(manifest_sha) is str and SHA.fullmatch(manifest_sha),'invalid_input_manifest_SHA')
    manifest_raw=read_exact(manifest_path,{'bytes':Path(manifest_path).stat().st_size,'sha256':manifest_sha})
    request=json.loads(manifest_raw)
    require(request.get('schema')=='djai-cleanup-metadata-audit-input-v1'
        and request.get('independent_content_review_approved') is True,'unapproved_input_manifest')
    files=request.get('files');require(type(files) is list and 0<len(files)<=MAX_FILES,'input_file_count')
    output=no_links(output_root);require(not output.exists() and output.parent.is_dir(),'output_must_be_fresh')
    rows=[];data=[];folded=set();total=0
    for row in files:
        name=safe_logical(row['logical_path']);require(name.casefold() not in folded,'duplicate_logical_path');folded.add(name.casefold())
        raw=read_exact(row['source_path'],row);total+=len(raw);require(total<=MAX_TOTAL,'input_logical_total')
        if name.endswith('.json'):json.loads(raw)
        rows.append({'logical_path':name,**pin(raw),'source_path_for_audit_only':row['source_path']});data.append(raw)
    remote_release()
    output.mkdir(exist_ok=False)
    audit={'schema':'djai-cleanup-metadata-audit-v1','source_activation':False,'files':rows,
        'input_manifest_identity':pin(manifest_raw),'limits':['Source metadata recovery only; no audio, model payload, environment, app execution, merge qualification or music-quality approval.']}
    path=output/NAME
    with zipfile.ZipFile(path,'x') as archive:
        write_member(archive,'AUDIT-MANIFEST.json',(json.dumps(audit,indent=2,allow_nan=False)+'\n').encode())
        write_member(archive,'INPUT-MANIFEST.json',manifest_raw)
        for row,raw in zip(rows,data):write_member(archive,row['logical_path'],raw)
    expected=pin(path.read_bytes());local=verify_zip(path,expected['sha256'])
    for row,raw in zip(files,data):require(read_exact(row['source_path'],row)==raw,'source_changed_before_upload')
    require(read_exact(manifest_path,pin(manifest_raw))==manifest_raw,'manifest_changed_before_upload')
    asset=matching_asset(expected);upload_result=None
    if asset is None:
        require(not recover_existing_only,'unknown_outcome_requires_existing_same_official_digest')
        (output/'UPLOAD-ATTEMPT.json').write_text(json.dumps({'ZIP_identity':expected,'release_id':RELEASE,
            'name':NAME,'upload_started':True,'any_unknown_retry_must_use_recover_existing_only':True})+'\n',encoding='utf-8')
        # Never clobber. On failure/timeout, only exact official digest can resolve the outcome.
        try:
            result=subprocess.run(['gh','release','upload',TAG,str(path),'--repo',REPO],capture_output=True,timeout=180)
            upload_result=result.returncode
        except subprocess.TimeoutExpired:
            upload_result='timeout_unknown_outcome'
        (output/'UPLOAD-OUTCOME.json').write_text(json.dumps({'exit_or_unknown_outcome':upload_result,
            'ZIP_identity':expected,'no_automatic_upload_retry':True})+'\n',encoding='utf-8')
        asset=matching_asset(expected)
        require(asset is not None,'upload_not_confirmed_no_retry_or_replacement')
    remote=output/'remote-readback.zip'
    code=gh(['api','repos/'+REPO+'/releases/assets/'+str(asset['id']),'-H','Accept: application/octet-stream'],stdout_path=remote)
    require(code==0,'remote_source_metadata_download_failed')
    require(remote.stat().st_size==expected['bytes'],'remote_download_size_mismatch')
    require(pin(remote.read_bytes())==expected,'remote_download_SHA_or_size_mismatch')
    remote_verification=verify_zip(remote,expected['sha256'])
    after=matching_asset(expected);require(after is not None and after['id']==asset['id'],'asset_changed_during_readback')
    result={'schema':'djai-private-cleanup-audit-publication-v1','status':'private_draft_source_metadata_asset_uploaded_and_full_readback_verified',
        'repository':REPO,'release_id':RELEASE,'tag':TAG,'asset':{'id':asset['id'],'name':NAME,'size':asset['size'],'official_digest':asset['digest']},
        'ZIP_identity':expected,'input_manifest_identity':pin(manifest_raw),'local_verification':local,
        'remote_verification':remote_verification,'upload_exit_or_unknown_outcome':upload_result,
        'existing_asset_reused_without_overwrite':upload_result is None,'source_activation':False,
        'cleanup_execution_or_application_DSP_or_tests':False,'private_draft_rechecked_after_download':True}
    (output/'PUBLICATION-RESULT.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n',encoding='utf-8')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--manifest',required=True)
    parser.add_argument('--manifest-sha256',required=True);parser.add_argument('--output-root',required=True)
    parser.add_argument('--root-upload-approved',action='store_true')
    parser.add_argument('--recover-existing-only',action='store_true');args=parser.parse_args()
    print(json.dumps(publish(args.manifest,args.manifest_sha256,args.output_root,args.root_upload_approved,
        args.recover_existing_only),indent=2))
