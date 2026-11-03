"""Verify private GitHub-only source recovery and retain pinned existing artifacts."""
import argparse
import hashlib
import io
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import time
import zipfile

REPO='ahmadmhdnabilalzain-bot/djai-engine'
MAX_ASSET=2_000_000_000
MAX_TOTAL=8*1024**3

def require(value,reason):
    if not value:raise ValueError(reason)

def sha_file(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def gh_json(path):
    return json.loads(subprocess.check_output(['gh','api','repos/'+REPO+('/'+path if path else '')],timeout=120))

def write_json(path,value):
    with path.open('x',encoding='utf8') as stream:json.dump(value,stream,indent=2);stream.write('\n')

def private_draft(release):
    current=gh_json('releases/'+str(release['id']))
    require(current['id']==release['id'] and current['tag_name']==release['tag_name']
        and current['draft'] is True and gh_json('')['private'] is True,
        'private_repository_or_exact_draft_changed')
    return current

def archive_integrity(path):
    with zipfile.ZipFile(path) as archive:
        members=archive.infolist();require(0<len(members)<=100000,'ZIP_member_budget')
        require(len({i.filename for i in members})==len(members),'duplicate_ZIP_member')
        require(sum(i.file_size for i in members)<=64*1024**3,'expanded_ZIP_byte_budget')
        for item in members:
            parts=item.filename.rstrip('/').split('/')
            require(item.filename and not item.filename.startswith('/') and '\\' not in item.filename
                and ':' not in item.filename and all(p and p not in ('.','..') for p in parts),
                'unsafe_ZIP_member_path')
            require(not stat.S_ISLNK(item.external_attr>>16),'ZIP_symlink_member')
        require(archive.testzip() is None,'ZIP_member_CRC_failed')
    return {'members':len(members),'all_member_CRC_passed':True,'safe_paths_no_symlinks':True}

def download_actions_ranges(endpoint,path,expected):
    # Reuse the qualified cloud native-archive transport without editing its source.
    module_path=Path('development/playlist24-engine/admit_artifact.py').resolve()
    require(module_path.is_file() and not module_path.is_symlink()
        and module_path.stat().st_size==11945
        and sha_file(module_path)=='0f641929c759cf0ab27db71a89c2e042d3b34edd1262f2788871a5c5533c3887',
        'qualified_range_module_identity_mismatch')
    aid=int(endpoint.split('/')[2]);spec=importlib.util.spec_from_file_location('djai_preservation_ranges_'+str(aid),module_path)
    A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)
    A.ARTIFACT=aid;A.SIZE=expected['bytes'];A.DIGEST=expected['sha256']
    require(A.SIZE>=4 and A.DEADLINE_SECONDS==900 and A.PARALLEL_RANGES==4,
        'qualified_range_configuration_mismatch')
    state=A.TransferState();root=path.parent/('range-'+str(aid));root.mkdir(mode=0o700)
    try:
        url=A.bounded_call(lambda:A.resolve_storage(state),state)
        A.validate_storage_url(url);state.phase='opaque_range_probe';count=min(65536,A.SIZE)
        response=A.bounded_call(lambda:A.open_storage(url,0,count-1,min(15.,state.remaining())),state)
        with response:
            tag=response.headers.get('ETag')
            require(type(tag) is str and re.fullmatch(r'"[\x21\x23-\x7e]{1,200}"',tag) is not None,
                'range_probe_ETag_invalid')
            require(response.status==206 and response.headers.get('Content-Range')==f'bytes 0-{count-1}/{A.SIZE}'
                and response.headers.get('Content-Length')==str(count)
                and response.headers.get('Content-Encoding','identity')=='identity','range_probe_headers_invalid')
            opaque=A.bounded_call(lambda:A.read_chunk(response,count+1,min(15.,state.remaining())),state)
            require(type(opaque) is bytes and len(opaque)==count,'range_probe_length_invalid')
        probe={'artifact_id':aid,'status':'opaque_range_probe_passed','bytes':count,
            'range_206_ContentRange_Length_identity_passed':True,
            'ETag_sha256':hashlib.sha256(tag.encode()).hexdigest(),
            'qualified_transport_code_sha256':sha_file(module_path),
            'audio_decoded':False,'signed_URL_or_credentials_saved':False}
        write_json(path.parent/('range-'+str(aid)+'-probe.json'),probe)
        def same_blob(url,start,end,timeout):
            response=A.open_storage(url,start,end,timeout)
            if response.headers.get('ETag')!=tag:
                response.close();raise A.TransportError('storage_range_response_invalid')
            return response
        archive=A.transfer_archive(root,url,state,open_range=same_blob)
        require(archive.stat().st_size==expected['bytes'] and sha_file(archive)==expected['sha256'],
            'range_transfer_identity_mismatch')
        require(sha_file(module_path)==probe['qualified_transport_code_sha256'],
            'qualified_range_module_mutated')
        archive.rename(path)
        write_json(path.parent/('range-'+str(aid)+'-complete.json'),{
            'artifact_id':aid,'status':'whole_archive_ranges_verified',
            'bytes':expected['bytes'],'sha256':expected['sha256'],
            'transport':state.snapshot('complete'),'probe':probe,
            'same_blob_ETag_required_for_all_ranges':True,'source_module_unchanged':True,
            'audio_decoded_or_source_activated':False})
    except Exception as error:
        state.stop.set()
        reason=error.args[0] if type(error) is A.TransportError and len(error.args)==1 and error.args[0] in A.SAFE_REASONS else 'bounded_range_transport_refused'
        write_json(path.parent/('range-'+str(aid)+'-failed.json'),{
            'artifact_id':aid,'reason_code':reason,'exception_type':type(error).__name__,
            'transport':state.snapshot('failed'),'signed_URLs_messages_or_credentials_saved':False})
        raise ValueError('bounded_Actions_range_download_failed') from None


def download(endpoint,path,expected):
    require(not path.exists(),'download_target_exists')
    require(type(expected['bytes']) is int and 0<expected['bytes']<=MAX_ASSET,'asset_size_outside_bounds')
    require(re.fullmatch('[0-9a-f]{64}',expected['sha256']) is not None,'invalid_asset_digest')
    require(shutil.disk_usage(path.parent).free>expected['bytes']+1024**3,'insufficient_workspace_capacity')
    actions=re.fullmatch(r'actions/artifacts/[0-9]+/zip',endpoint) is not None
    release=re.fullmatch(r'releases/assets/[0-9]+',endpoint) is not None
    require(actions or release,'unsupported_binary_endpoint')
    if actions:return download_actions_ranges(endpoint,path,expected)
    accept='application/vnd.github+json' if actions else 'application/octet-stream'
    with path.open('xb') as stream:
        result=subprocess.run(['gh','api','-H','Accept: '+accept,'repos/'+REPO+'/'+endpoint],
            stdout=stream,stderr=subprocess.PIPE,timeout=1200)
    if result.returncode!=0:
        # Project only closed scalar metadata. Never save stderr, URLs, response messages or auth.
        statuses=set(re.findall(r'\bHTTP\s+(\d{3})\b',result.stderr.decode('utf8',errors='replace')))
        unsupported=False
        if path.stat().st_size<=4096:
            try:
                error=json.loads(path.read_bytes())
                unsupported=isinstance(error,dict) and error.get('status')=='415' and 'Unsupported' in str(error.get('message','')) and 'Accept' in str(error.get('message',''))
            except (ValueError,UnicodeError):pass
        write_json(path.parent/'DOWNLOAD-FAILED.json',{'stage':'GitHub_binary_download',
            'endpoint_kind':'actions_artifact_zip' if actions else 'release_asset',
            'Accept':accept,'returncode':result.returncode,
            'HTTP_status':int(next(iter(statuses))) if len(statuses)==1 else None,
            'unsupported_Accept_classified':unsupported,'received_bytes':path.stat().st_size,
            'response_text_URLs_or_credentials_retained':False})
    require(result.returncode==0,'GitHub_binary_download_failed')
    require(path.stat().st_size==expected['bytes'] and sha_file(path)==expected['sha256'],
        'download_identity_mismatch')

def source_recovery(manifest,work,report):
    row=manifest['source_archive'];aid=row['asset_id']
    require(type(aid) is int and aid>0,'invalid_source_asset_id')
    meta=gh_json('releases/assets/'+str(aid))
    require(meta['name']==row['name'] and meta['state']=='uploaded' and meta['size']==row['bytes'],
        'source_release_asset_metadata_mismatch')
    if meta.get('digest'):require(meta['digest']=='sha256:'+row['sha256'],'source_release_digest_mismatch')
    path=work/'source-recovery.zip'
    download('releases/assets/'+str(aid),path,row)
    output=work/'historical-source-recovery'
    result=subprocess.run([sys.executable,'-B','development/github-recovery/recovery_archive.py',
        '--zip',str(path),'--sha256',row['sha256'],'--extract-to',str(output)],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=600)
    require(result.returncode==0,'portable_source_restore_failed')
    restored=json.loads(result.stdout)
    require(restored['status']=='passed_source_recovery_archive_verification'
        and restored['extracted'] is True,'portable_source_restore_status_mismatch')
    recovery=json.loads((output/'RECOVERY-MANIFEST.json').read_bytes()) if (output/'RECOVERY-MANIFEST.json').exists() else None
    # The portable extractor restores logical source files, not its own manifest.
    if recovery is None:
        import zipfile
        with zipfile.ZipFile(path) as archive:recovery=json.loads(archive.read('RECOVERY-MANIFEST.json'))
    bundle=output/'git-history/five-unpublished-commits.bundle'
    result=subprocess.run(['git','bundle','verify',str(bundle)],stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,timeout=120)
    require(result.returncode==0,'GitHub_only_bundle_prerequisites_or_verification_failed')
    listed=subprocess.check_output(['git','bundle','list-heads',str(bundle)],timeout=60).decode().splitlines()
    require(len(listed)==5,'recovered_bundle_head_count_mismatch')
    report['source_archive']={'asset_id':aid,'bytes':row['bytes'],'sha256':row['sha256'],
        'restore':restored,'five_commit_bundle_verify_exit':0,'advertised_heads':listed,
        'source_activation':False}
    write_json(work/'source-recovery-readback.json',report['source_archive'])
    return output,recovery

def published_duplicates(manifest,output,report):
    row=manifest['published_duplicate_inventory']
    relative=row['logical_path']
    require(type(relative) is str and relative.startswith('handover-support/')
        and '..' not in relative.split('/') and '\\' not in relative and ':' not in relative,
        'invalid_duplicate_inventory_logical_path')
    path=output/relative
    require(path.is_file() and path.stat().st_size==row['bytes'] and sha_file(path)==row['sha256'],
        'duplicate_inventory_readback_mismatch')
    rows=json.loads(path.read_bytes())['files'];require(0<len(rows)<=30000,'duplicate_inventory_bounds')
    objects={}
    for item in rows:
        blob=item['raw_Git_blob_sha1'];require(re.fullmatch('[0-9a-f]{40}',blob) is not None,'invalid_published_blob')
        expected={'bytes':item['bytes'],'sha256':item['sha256']}
        require(type(expected['bytes']) is int and 0<=expected['bytes']<=16*1024**2
            and re.fullmatch('[0-9a-f]{64}',expected['sha256']) is not None,'invalid_duplicate_identity')
        require(blob not in objects or objects[blob]==expected,'conflicting_blob_identities');objects[blob]=expected
    require(sum(v['bytes'] for v in objects.values())<=512*1024**2,'published_blob_readback_budget')
    keys=sorted(objects)
    raw=subprocess.run(['git','cat-file','--batch'],input=('\n'.join(keys)+'\n').encode(),
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=300,check=True).stdout
    stream=io.BytesIO(raw)
    for blob in keys:
        header=stream.readline().decode().strip().split(' ')
        require(len(header)==3 and header[:2]==[blob,'blob'],'published_blob_missing_from_GitHub_clone')
        size=int(header[2]);require(size==objects[blob]['bytes'],'published_blob_size_mismatch')
        value=stream.read(size);require(len(value)==size and stream.read(1)==b'\n','truncated_published_blob')
        require(hashlib.sha256(value).hexdigest()==objects[blob]['sha256'],'published_blob_content_mismatch')
    require(stream.read()==b'','unexpected_published_blob_batch_tail')
    report['published_duplicate_readback']={'files':len(rows),'unique_blobs':len(objects),
        'inventory_sha256':row['sha256'],'all_saved_local_SHA256_joined_to_GitHub_clone':True,
        'git_cat_file_exit':0,'source_execution':False}
    write_json(work_report(output)/'published-duplicates-readback.json',report['published_duplicate_readback'])

def work_report(output):
    return output.parent

def retain_artifact(row,release,work,index):
    artifact=gh_json('actions/artifacts/'+str(row['artifact_id']))
    require(artifact['expired'] is False and artifact['id']==row['artifact_id']
        and artifact['size_in_bytes']==row['bytes'] and artifact['name']==row['artifact_name'],
        'artifact_metadata_mismatch')
    run=artifact['workflow_run'];require(run['id']==row['run_id'] and run['head_sha']==row['head'],
        'artifact_producer_mismatch')
    require(artifact.get('digest')=='sha256:'+row['sha256'],'artifact_official_digest_mismatch')
    name=row['release_name'];require(re.fullmatch('[A-Za-z0-9_.-]{1,150}',name) is not None,'invalid_release_asset_name')
    require(all(x['name']!=name for x in private_draft(release)['assets']),
        'release_asset_already_exists_refuse_overwrite')
    path=work/name;download('actions/artifacts/'+str(row['artifact_id'])+'/zip',path,row)
    integrity=archive_integrity(path)
    require(sha_file(path)==row['sha256'],'artifact_changed_before_upload')
    current=private_draft(release)
    require(all(x['name']!=name for x in current['assets']),'release_asset_appeared_refuse_overwrite')
    result=subprocess.run(['gh','release','upload',release['tag_name'],str(path),'--repo',REPO],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=1200)
    require(result.returncode==0,'private_release_upload_failed')
    assets=private_draft(release)['assets'];matching=[a for a in assets if a['name']==name]
    require(len(matching)==1 and matching[0]['state']=='uploaded' and matching[0]['size']==row['bytes'],
        'uploaded_release_asset_mismatch')
    asset=matching[0]
    if asset.get('digest'):require(asset['digest']=='sha256:'+row['sha256'],'uploaded_release_digest_mismatch')
    back=work/('readback-'+name);download('releases/assets/'+str(asset['id']),back,row)
    require(sha_file(path)==row['sha256'],'artifact_changed_during_readback')
    receipt={**row,'release_asset_id':asset['id'],'release_id':release['id'],'ZIP_integrity':integrity,
        'private_uploaded_and_redownloaded':True,'original_artifact_unchanged':True,
        'media_decoded_or_processed':False}
    write_json(work/f'artifact-{index:02d}-readback.json',receipt)
    path.unlink();back.unlink()
    return receipt

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True);parser.add_argument('--sha256',required=True)
    parser.add_argument('--work',required=True);args=parser.parse_args()
    raw=Path(args.manifest).read_bytes();require(hashlib.sha256(raw).hexdigest()==args.sha256,'manifest_identity_mismatch')
    manifest=json.loads(raw);require(manifest['schema']=='djai-private-GitHub-preservation-v1','unsupported_manifest')
    require(gh_json('')['private'] is True,'repository_must_remain_private')
    release=gh_json('releases/'+str(manifest['release_id']))
    require(release['id']==manifest['release_id'] and release['tag_name']==manifest['release_tag']
        and release['draft'] is True,'release_must_remain_the_exact_private_draft')
    rows=manifest['artifacts'];require(type(rows) is list and len(rows)<=32,'artifact_count_budget')
    require(len({r['artifact_id'] for r in rows})==len(rows)
        and len({r['release_name'] for r in rows})==len(rows),'duplicate_artifact_enrollment')
    require(all(type(r['bytes']) is int and 0<r['bytes']<=MAX_ASSET
        and type(r['artifact_id']) is int and r['artifact_id']>0
        and type(r['run_id']) is int and r['run_id']>0
        and re.fullmatch('[0-9a-f]{40}',r['head']) is not None
        and re.fullmatch('[0-9a-f]{64}',r['sha256']) is not None for r in rows),'invalid_artifact_identity')
    require(sum(r['bytes'] for r in rows)<=MAX_TOTAL,'total_preservation_byte_budget')
    work=Path(args.work).resolve();require(not work.exists() and work.parent.is_dir(),'work_directory_must_be_fresh')
    work.mkdir();start=time.monotonic()
    report={'schema':'djai-private-GitHub-preservation-result-v1','status':'running',
        'manifest_sha256':args.sha256,'release_id':release['id'],'release_tag':release['tag_name'],
        'artifacts':[],'feature_build_or_source_activation':False,'source_of_truth':'private GitHub'}
    try:
        output,_=source_recovery(manifest,work,report)
        published_duplicates(manifest,output,report)
        for index,row in enumerate(rows):report['artifacts'].append(retain_artifact(row,release,work,index))
        private_draft(release)
        report.update(status='passed',elapsed_seconds=time.monotonic()-start,
            requested_artifacts=len(rows),verified_artifacts=len(report['artifacts']),
            source_archive_and_remote_blob_recovery_verified=True)
        write_json(work/'PRESERVATION-RESULT.json',report)
        print(json.dumps(report))
    except BaseException as error:
        report.update(status='failed',exception_type=type(error).__name__,
            elapsed_seconds=time.monotonic()-start)
        write_json(work/'PRESERVATION-FAILED.json',report)
        raise

if __name__=='__main__':main()
