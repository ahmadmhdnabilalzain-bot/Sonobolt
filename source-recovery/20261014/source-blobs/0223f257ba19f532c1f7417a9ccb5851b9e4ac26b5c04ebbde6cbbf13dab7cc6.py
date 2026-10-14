"""Read-only exact source-packet inventory; no extraction or target imports."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import time
import zipfile

ROOT = Path('/workspaces/djai-engine')
ARCHIVE_BYTES = 2181384
ARCHIVE_SHA = '5a89fd82de18b4188a8887713827e0ad1dc0931b40643ef20747f6d7fe3c6abd'
FREEZE = 'development/two-track-prepared-entry-adapter-candidate/SOURCE-REUSE-BASS-SUCCESSOR-FREEZE.json'
FREEZE_BYTES = 122560
FREEZE_SHA = '93378f28bccf4ca0520dbc6de76f22808d43935ab816c91c68a2df1d9c2c857e'
START = time.monotonic()
LIMIT = 16*1024**2


def budget():
    if time.monotonic()-START >= 300:
        raise TimeoutError('Read-only metadata inventory exceeded300seconds.')


def fields(item):
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns)


def ancestry(path):
    rows=[]
    for node in path.parents:
        try:
            item=node.lstat()
        except FileNotFoundError:
            rows.append({'path':str(node),'missing':True})
            continue
        direct=stat.S_ISDIR(item.st_mode) and node.resolve(strict=True)==node
        rows.append({'path':str(node),'dev':item.st_dev,'ino':item.st_ino,
                     'mode':item.st_mode,'direct_directory':direct})
    return rows


def observe(path):
    budget()
    parents=ancestry(path)
    try:
        item=path.lstat()
    except FileNotFoundError:
        return {'exists':False,'owner':None,'parents':parents}
    return {'exists':True,'owner':fields(item),'parents':parents,
            'direct_regular_single_link':stat.S_ISREG(item.st_mode)
                and item.st_nlink==1 and path.resolve(strict=True)==path
                and all(r.get('direct_directory') is True for r in parents)}


def read(path,maximum):
    before=observe(path)
    if not before.get('direct_regular_single_link') or before['owner'][4]>maximum:
        raise ValueError('Input must be bounded direct single-link regular metadata: '+str(path))
    data=bytearray()
    with path.open('rb') as stream:
        if fields(os.fstat(stream.fileno()))!=before['owner']:
            raise ValueError('Original metadata descriptor differs: '+str(path))
        while True:
            budget();block=stream.read(min(1024**2,maximum+1-len(data)))
            if not block:break
            data.extend(block)
            if len(data)>maximum:raise ValueError('Metadata exceeds bound: '+str(path))
        if fields(os.fstat(stream.fileno()))!=before['owner']:
            raise ValueError('Original metadata descriptor changed: '+str(path))
    if observe(path)!=before or len(data)!=before['owner'][4]:
        raise ValueError('Original metadata changed during read: '+str(path))
    return bytes(data),before


def confined(name):
    pure=PurePosixPath(name)
    if (type(name) is not str or pure.is_absolute() or '..' in pure.parts
            or str(pure)!=name or '\\' in name or not pure.parts):
        raise ValueError('Unsafe source row.')
    if pure.suffix not in ('.json','.py','.txt','.md','.toml','.xml') and name not in (
            'development/adjacent-set-ci-admission-candidate/Dockerfile',
            'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp'):
        raise ValueError('Only exact source and metadata names are admitted.')
    return ROOT/name


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--archive',required=True)
    args=parser.parse_args()
    if Path.cwd()!=ROOT or ROOT.resolve(strict=True)!=ROOT:
        raise ValueError('Exact cloud repository cwd required.')
    archive=Path(args.archive)
    if not archive.is_absolute() or not archive.is_relative_to(ROOT/'.runtime'):
        raise ValueError('Archive must be an explicit original runtime metadata path.')
    raw,archive_owner=read(archive,ARCHIVE_BYTES)
    if (len(raw),hashlib.sha256(raw).hexdigest())!=(ARCHIVE_BYTES,ARCHIVE_SHA):
        raise ValueError('Original source ZIP differs.')
    with zipfile.ZipFile(io.BytesIO(raw)) as bundle:
        freeze=bundle.read(FREEZE)
        if (len(freeze),hashlib.sha256(freeze).hexdigest())!=(FREEZE_BYTES,FREEZE_SHA):
            raise ValueError('Original source freeze differs.')
        value=json.loads(freeze)
        if (value['schema']!='two-track-prepared-entry-source-freeze-v1'
                or value['row_count']!=568 or len(value['owned_files'])!=30
                or len(value['external_files'])!=538):
            raise ValueError('Exact568 source schema required.')
        expected=value['owned_files']+value['external_files']+[
            {'path':FREEZE,'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA}]
        if (len(expected)!=569 or len({r['path'] for r in expected})!=569
                or bundle.namelist()!=[r['path'] for r in expected]
                or len(bundle.infolist())!=569 or sum(r['bytes'] for r in expected)>64*1024**2):
            raise ValueError('Exact finite archive membership/order required.')
        for row in expected:
            budget();confined(row['path'])
            if (set(row)!={'path','bytes','sha256'} or type(row['bytes']) is not int
                    or not 0<=row['bytes']<=LIMIT or type(row['sha256']) is not str
                    or len(row['sha256'])!=64):raise ValueError('Malformed expected metadata row.')
            info=bundle.getinfo(row['path'])
            if info.file_size!=row['bytes']:raise ValueError('Archive member size differs.')
            payload=bundle.read(info)  # Includes original uncompressed CRC check; never extracts.
            if hashlib.sha256(payload).hexdigest()!=row['sha256']:
                raise ValueError('Original archive payload differs.')
    results=[];held={archive:archive_owner};counts={'same':0,'missing':0,'mismatch':0}
    for row in expected:
        path=confined(row['path']);current=observe(path)
        digest=None;reason=None
        if not current['exists']:
            kind='missing';reason='original_leaf_absent'
        elif not current.get('direct_regular_single_link'):
            kind='mismatch';reason='indirect_or_nonregular_or_multilink_HOLD'
        elif current['owner'][4]>LIMIT:
            kind='mismatch';reason='existing_leaf_exceeds_metadata_bound_HOLD'
        else:
            body,owner=read(path,LIMIT);held[path]=owner
            digest=hashlib.sha256(body).hexdigest()
            kind='same' if (len(body),digest)==(row['bytes'],row['sha256']) else 'mismatch'
            reason='exact_current_bytes' if kind=='same' else 'existing_bytes_differ_HOLD'
            current=owner
        held.setdefault(path,current);counts[kind]+=1
        results.append({'classification':kind,'reason':reason,'expected':row,
                        'observed_sha256':digest,'current_observation':current})
    def reprove():
        for path,original in held.items():
            if observe(path)!=original:raise ValueError('Original inventory changed before return: '+str(path))
    reprove()
    output={'schema':'prepared-entry568-readonly-cloud-inventory-v1',
            'status':'observed_readonly_inventory_not_installed','archive_reference':{
                'path':str(archive),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},
            'archive_current_owner':archive_owner,'source_freeze_reference':{
                'path':FREEZE,'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
            'expected_rows':569,'counts':counts,'rows':results,
            'changed_metadata_requires_explicit_reviewed_installation':True,
            'target_imports':False,'mutations':False,'tests_executed':False,
            'cloud_physical_continuity_with_old_receipts_claimed':False}
    encoded=json.dumps(output,sort_keys=True,separators=(',',':'),allow_nan=False)
    if len(encoded.encode())>16*1024**2:raise ValueError('Inventory JSON exceeds16MiB.')
    print(encoded,flush=True)
    reprove()


if __name__=='__main__':main()
