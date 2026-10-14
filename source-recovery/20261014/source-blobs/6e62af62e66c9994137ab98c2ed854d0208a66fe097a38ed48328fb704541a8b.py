"""Strict metadata-only intake for one reviewed natural family. Never runs payload."""
import argparse
import ast
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys
import zipfile
import zlib

ROOT=Path('/workspaces/djai-engine')
INTAKE=Path('/tmp/djai-jamalt-discovery-intake-48e3f11bbf20470393d3a247913709bf')
FAMILY=Path('/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae')
MANIFEST_BYTES=12611
MANIFEST_SHA='71c8d69865b7824a5d2bf3a54853fdc58e03241a442194f72a551e4ccd992abe'
ledger={}
created={}
directories={}


def fields(item):
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)


def parents(path):
    result=[]
    for node in [path,*path.parents]:
        item=node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True)==node
        result.append((str(node),item.st_dev,item.st_ino,item.st_mode))
    return result


def read(path,size,digest):
    assert path.is_absolute() and path==Path(os.path.normpath(path))
    assert type(size) is int and 0<=size<=2*1024*1024
    ancestry=parents(path.parent);original=fields(path.lstat())
    assert stat.S_ISREG(original[2]) and original[3]==1 and path.resolve(strict=True)==path
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno()))==original
        body=stream.read(size+1)
        assert fields(os.fstat(stream.fileno()))==original
    assert fields(path.lstat())==original and parents(path.parent)==ancestry
    assert (len(body),hashlib.sha256(body).hexdigest())==(size,digest)
    retained=(original,ancestry,size,digest)
    if path in ledger:assert ledger[path]==retained,'Original authority changed'
    else:ledger[path]=retained
    return body


def reference(reference):
    assert isinstance(reference,dict) and set(reference)=={'path','bytes','sha256'}
    path=Path(reference['path'])
    assert path.is_absolute() and path.parent==INTAKE
    return read(path,reference['bytes'],reference['sha256'])


def directory(path):
    ancestry=parents(path.parent)
    assert not os.path.lexists(path),'Owned destination already exists'
    path.mkdir(mode=0o700)
    item=path.lstat()
    assert stat.S_ISDIR(item.st_mode) and path.resolve(strict=True)==path
    assert parents(path.parent)==ancestry
    identity=(item.st_dev,item.st_ino,item.st_mode)
    directories[path]=(identity,ancestry)
    return identity


def hold_directories():
    for path,(original,ancestry) in directories.items():
        item=path.lstat()
        assert (item.st_dev,item.st_ino,item.st_mode)==original
        assert stat.S_ISDIR(item.st_mode) and path.resolve(strict=True)==path
        assert parents(path.parent)==ancestry


def write_new(path,body):
    assert path.is_absolute() and path==Path(os.path.normpath(path))
    ancestry=parents(path.parent)
    hold_directories()
    descriptor=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    try:
        original=fields(os.fstat(descriptor))
        assert stat.S_ISREG(original[2]) and original[3]==1
        assert fields(path.lstat())==original and parents(path.parent)==ancestry
        offset=0
        while offset<len(body):
            assert fields(os.fstat(descriptor))[:4]==original[:4]
            assert fields(path.lstat())==fields(os.fstat(descriptor))
            assert parents(path.parent)==ancestry
            hold_directories()
            count=os.write(descriptor,body[offset:])
            assert count>0
            offset+=count
        os.fsync(descriptor)
        final=fields(os.fstat(descriptor))
        assert final[:4]==original[:4] and final[4]==len(body)
        assert fields(path.lstat())==final and parents(path.parent)==ancestry
        digest=hashlib.sha256(body).hexdigest()
        assert read(path,len(body),digest)==body
        assert fields(os.fstat(descriptor))==final
        created[path]=(final,ancestry,len(body),digest)
    finally:
        os.close(descriptor)


def rehold():
    hold_directories()
    for path,(_,_,size,digest) in list(ledger.items()):read(path,size,digest)


parser=argparse.ArgumentParser()
parser.add_argument('--operator-bytes',type=int,required=True)
parser.add_argument('--operator-sha256',required=True)
args=parser.parse_args()
assert sys.platform=='linux' and Path.cwd()==ROOT
assert MANIFEST_BYTES>0 and len(MANIFEST_SHA)==64
self_path=INTAKE/'unpack_once.py'
assert Path(__file__).absolute()==self_path
read(self_path,args.operator_bytes,args.operator_sha256)
intake_ancestry=parents(INTAKE)
manifest_path=INTAKE/'INTAKE-MANIFEST.json'
manifest=json.loads(read(manifest_path,MANIFEST_BYTES,MANIFEST_SHA))
assert manifest['schema']=='jamalt-discovery-twenty-file-fixed-tmp-intake-v1'
assert manifest['status']=='source_proposal_no_cloud_execution'
assert manifest['fixed_family_root']==str(FAMILY) and manifest['fixed_intake_root']==str(INTAKE)
assert manifest['member_count']==20 and manifest['uncompressed_bytes']==825183
association=json.loads(reference(manifest['source_association_reference']))
assert association['family_root']==str(FAMILY) and association['transfer_files']==20
assert association['source_freeze_rows']==594 and association['operator_invoked'] is False
archive_body=reference(manifest['archive_reference'])
assert len(archive_body)==186429 and hashlib.sha256(archive_body).hexdigest()=='17a74fb576703a773805fac34451c20df91807993b813183bfeef54fe34ef693'
members=manifest['members']
names=[r['zip_metadata']['filename'] for r in members]
assert names==sorted(names) and len(set(names))==len(names)==20
declared={r['destination']['path']:r['destination'] for r in association['transfer_allowlist']}
buffers={}
with zipfile.ZipFile(io.BytesIO(archive_body)) as archive:
    assert archive.comment==b''
    infos=archive.infolist()
    assert [i.filename for i in infos]==names
    for info,member in zip(infos,members,strict=True):
        name=info.filename
        assert {key:getattr(info,key) for key in member['zip_metadata']}==member['zip_metadata']
        assert info.orig_filename==name and '\x00' not in name and '\\' not in name
        spelling=Path(name)
        assert not spelling.is_absolute() and '..' not in spelling.parts and '.' not in spelling.parts
        assert not info.is_dir() and info.flag_bits==0 and info.compress_type==zipfile.ZIP_DEFLATED
        assert not stat.S_ISLNK(info.external_attr>>16)
        target=FAMILY/spelling
        assert target==Path(member['destination']['path'])
        assert member['destination']==declared[str(target)]
        expected=member['destination']
        assert info.file_size==expected['bytes'] and 0<=info.file_size<=512*1024
        with archive.open(info,'r') as stream:
            body=stream.read(info.file_size+1)
            assert stream.read(1)==b''
        assert len(body)==expected['bytes'] and hashlib.sha256(body).hexdigest()==expected['sha256']
        assert zlib.crc32(body)&0xffffffff==info.CRC
        if name.endswith('.py'):ast.parse(body,filename=name)
        buffers[name]=body
assert sum(map(len,buffers.values()))==825183
assert set(declared)=={str(FAMILY/name) for name in names}
assert not os.path.lexists(FAMILY),'Fixed family is exclusive; no retry or overwrite'
assert not os.path.lexists(INTAKE/'UNPACKED.json')
assert not os.path.lexists(INTAKE/'UNPACK-ATTEMPT.json')
assert parents(INTAKE)==intake_ancestry
rehold()
attempt={'schema':'jamalt-discovery-intake-attempt-v1','maximum_attempts':1,
    'family_root':str(FAMILY),'archive_reference':manifest['archive_reference'],
    'manifest_sha256':MANIFEST_SHA,'payload_execution':False}
write_new(INTAKE/'UNPACK-ATTEMPT.json',(json.dumps(attempt,sort_keys=True,indent=2)+'\n').encode())
directory(FAMILY)
directory(FAMILY/'qualifications')
for name in names:write_new(FAMILY/name,buffers[name])
expected_members=sorted(['qualifications',*names])
actual_members=sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob('*'))
assert actual_members==expected_members
rehold()
assert parents(INTAKE)==intake_ancestry
assert sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob('*'))==expected_members
receipt={'schema':'jamalt-discovery-twenty-file-intake-receipt-v1',
    'status':'unpacked_exact_source_files_only','archive_reference':manifest['archive_reference'],
    'source_association_reference':manifest['source_association_reference'],
    'manifest_reference':{'path':str(manifest_path),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
    'family_root':str(FAMILY),'member_count':20,'uncompressed_bytes':825183,
    'files':[{'path':str(FAMILY/name),'bytes':len(buffers[name]),'sha256':hashlib.sha256(buffers[name]).hexdigest(),
              'original_owner':list(created[FAMILY/name][0]),'original_ancestors':created[FAMILY/name][1]} for name in names],
    'directories':[{'path':str(p),'original_owner':list(v[0]),'original_ancestors':v[1]} for p,v in directories.items()],
    'original_archive_name_crc_length_sha_all_checked':True,
    'existing_destinations_overwritten':False,'foreign_files_changed':False,
    'payload_imports':False,'payload_execution':False,'numerical_execution':False,
    'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False}
receipt_body=(json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode()
write_new(INTAKE/'UNPACKED.json',receipt_body)
rehold()
assert parents(INTAKE)==intake_ancestry
assert sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob('*'))==expected_members
print(json.dumps({'status':'unpacked_exact_source_files_only','receipt':{'path':str(INTAKE/'UNPACKED.json'),
    'bytes':len(receipt_body),'sha256':hashlib.sha256(receipt_body).hexdigest()},
    'member_count':20,'payload_execution':False}),flush=True)
rehold()
assert parents(INTAKE)==intake_ancestry
assert sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob('*'))==expected_members
