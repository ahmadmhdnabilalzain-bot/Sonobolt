"""Exact constants/metadata successor of reviewed strict intake; no invocation."""
from pathlib import Path
import ast
import hashlib
import json
import re
import shlex
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=ROOT/'.runtime/jamalt-discovery-root-transfer-preparation'
OUT=BASE/'fresh-prerequisites'
NATURAL=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
INTAKE='/tmp/djai-jamalt-discovery-intake-48e3f11bbf20470393d3a247913709bf'
def encoded(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
def ref(p,b):return dict(path=p,bytes=len(b),sha256=sha(b))
def local(p):return ref(p.relative_to(ROOT).as_posix(),p.read_bytes())
def functions(b):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(b).body if isinstance(n,ast.FunctionDef)}

apath=NATURAL/'FRESH-PREREQUISITES-SOURCE-ASSOCIATION.json'
abody=apath.read_bytes();assert (len(abody),sha(abody))==(26536,'cca07802a000f4d1073baa97c947e58923f3caf4935b922c4610b10768ef8ca4')
a=json.loads(abody);family=a['family_root']
zpath=NATURAL/'NATURAL-FRESH-PREREQUISITES-PACKET.zip'
zbody=zpath.read_bytes();assert (len(zbody),sha(zbody))==(186429,'17a74fb576703a773805fac34451c20df91807993b813183bfeef54fe34ef693')
bodies={}
def put(n,b):
    if not isinstance(b,bytes):b=encoded(b)
    assert n not in bodies;bodies[n]=b
    return ref(INTAKE+'/'+n,b)
aref=put('SEALED-SOURCE-ASSOCIATION.json',abody)
zref=put('NATURAL-FIXED-TMP-PACKET.zip',zbody)
byname={t['destination']['path']:t['destination'] for t in a['transfer_allowlist']}
records=[]
with zipfile.ZipFile(zpath) as z:
    assert len(z.infolist())==20 and z.comment==b''
    for i in z.infolist():
        expected=byname[family+'/'+i.filename]
        assert ref(expected['path'],z.read(i))==expected
        records.append(dict(destination=expected,zip_metadata={k:getattr(i,k) for k in ['filename','CRC','file_size','compress_size','compress_type','flag_bits','external_attr','create_system','header_offset']}))
total=sum(r['destination']['bytes'] for r in records)
assert total==a['transfer_bytes']
manifest=json.loads((BASE/'INTAKE-MANIFEST.json').read_bytes())
manifest.update(fixed_intake_root=INTAKE,fixed_family_root=family,archive_reference=zref,source_association_reference=aref,members=records,uncompressed_bytes=total)
mref=put('INTAKE-MANIFEST.json',manifest)
old=(BASE/'unpack_once.py').read_text(encoding='utf-8')
source=old.replace('/tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09',INTAKE).replace('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd',family)
source=source.replace('666307',str(total)).replace('178535',str(len(zbody))).replace('ce27038a0b314715a84771dc2fa4b73eee8bb61a5d7a3c80df10c678c00a4a53',sha(zbody))
for name,value in [('MANIFEST_BYTES',mref['bytes']),('MANIFEST_SHA',mref['sha256'])]:
    source,n=re.subn(r'^'+name+'=.*$',name+'='+repr(value),source,flags=re.MULTILINE);assert n==1
assert functions(source)==functions(old)
compile(source,'unpack_once.py','exec')
uref=put('unpack_once.py',source.encode())
wrapper=('#!/usr/bin/env bash\nset -euo pipefail\nset -o noclobber\n'
 '# Run once only after the metadata-only intake returned success.\n'
 'cd -- /workspaces/djai-engine\nexec '+shlex.join(a['one_use_operator_argv'])+
 ' > '+shlex.quote(INTAKE+'/natural-operator.stdout.txt')+' 2> '+shlex.quote(INTAKE+'/natural-operator.stderr.txt')+'\n')
wref=put('run_natural_once.sh',wrapper.encode())
oldcommands=json.loads((BASE/'COMMANDS.json').read_bytes())
def relocate(v):
    if isinstance(v,str):return v.replace('/tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09',INTAKE).replace('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd',family)
    if isinstance(v,list):return [relocate(x) for x in v]
    if isinstance(v,dict):return {k:relocate(x) for k,x in v.items()}
    return v
commands=relocate(oldcommands)
unpackargv=['/workspaces/djai-engine/.venv/bin/python','-I','-B',uref['path'],'--operator-bytes',str(uref['bytes']),'--operator-sha256',uref['sha256']]
commands.update(metadata_only_intake_argv=unpackargv,wrapper_reference=wref,numerical_operator_argv=a['one_use_operator_argv'],fixed_TMP_family_file_bytes=total)
cref=put('COMMANDS.json',commands)
OUT.mkdir(exist_ok=False)
for name,b in bodies.items():
    with (OUT/name).open('xb') as f:f.write(b)
proposal=dict(schema='jamalt-discovery-fresh-prerequisites-intake-successor-v1',status='inactive_source_only_root_review_transport_and_execution_required',
    predecessor_source_proposal_reference=local(BASE/'SOURCE-PROPOSAL.json'),predecessor_unpacker_reference=local(BASE/'unpack_once.py'),
    original_source_association=local(apath),original_archive_reference=local(zpath),fixed_intake_root=INTAKE,fixed_family_root=family,
    intake_manifest_reference=mref,unpacker_reference=uref,command_reference=cref,wrapper_reference=wref,
    transfer_allowlist=[dict(local=(OUT/n).relative_to(ROOT).as_posix(),destination=ref(INTAKE+'/'+n,b)) for n,b in bodies.items()],
    metadata_only_intake_argv=unpackargv,single_numerical_wrapper_argv=['bash',wref['path']],working_directory='/workspaces/djai-engine',
    all_existing_helper_ASTs_unchanged=True,terminal_footer_all_ledger_ancestry_membership_reholds_retained=True,
    exact20_members_and_raw_ZIP_CRC_length_SHA=True,exclusive_creation_no_overwrite=True,
    no_payload_import_or_execution_in_unpacker=True,all_originals_preserved=True,
    limits=a['limits'],duration_seconds=60,maximum_renders=2,maximum_attempts=1,cpu_threads=2,render_reserve_seconds=90,
    metadata_only_memory_note=f'Exact archive {len(zbody)} bytes and {total} expanded family bytes; existing 2 MiB read bound unchanged.',
    workspace_family_bytes_written=0,cloud_transfer=False,cloud_execution=False,tests_executed=False,natural_execution=False,merge_clearance=False)
dest=OUT/'SOURCE-PROPOSAL.json'
with dest.open('xb') as f:f.write(encoded(proposal))
print(json.dumps(local(dest)));print(json.dumps(dict(unpacker=uref,manifest=mref,commands=cref,wrapper=wref)))
