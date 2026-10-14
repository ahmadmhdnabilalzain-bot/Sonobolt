"""Author only the strict intake and exact root command; no payload execution."""
import ast
import hashlib
import json
from pathlib import Path
import re
import shlex
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-root-transfer-preparation'
NATURAL=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
INTAKE='/tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09'
FAMILY='/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd'

def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def row(name,body):return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def put(name,body):
    if not isinstance(body,bytes):body=encoded(body)
    path=PREP/name
    with path.open('xb') as stream:stream.write(body)
    return row(INTAKE+'/'+name,body)

abody=(NATURAL/'SEALED-SOURCE-ASSOCIATION.json').read_bytes()
assert (len(abody),hashlib.sha256(abody).hexdigest())==(13841,'c8fea65f340b1489c7ede69cd9a47d644506bb85fb6a595c5a73496f3ff9286f')
a=json.loads(abody)
zbody=(NATURAL/'NATURAL-FIXED-TMP-PACKET.zip').read_bytes()
assert (len(zbody),hashlib.sha256(zbody).hexdigest())==(178535,'ce27038a0b314715a84771dc2fa4b73eee8bb61a5d7a3c80df10c678c00a4a53')
aref=put('SEALED-SOURCE-ASSOCIATION.json',abody)
zref=put('NATURAL-FIXED-TMP-PACKET.zip',zbody)
by_path={r['destination']['path']:r['destination'] for r in a['transfer_allowlist']}
records=[]
with zipfile.ZipFile(PREP/'NATURAL-FIXED-TMP-PACKET.zip') as z:
    assert len(z.infolist())==20 and z.comment==b''
    for info in z.infolist():
        expected=by_path[FAMILY+'/'+info.filename]
        body=z.read(info)
        assert row(expected['path'],body)==expected
        records.append({'destination':expected,'zip_metadata':{k:getattr(info,k) for k in
            ('filename','CRC','file_size','compress_size','compress_type','flag_bits','external_attr','create_system','header_offset')}})
manifest={'schema':'jamalt-discovery-twenty-file-fixed-tmp-intake-v1',
    'status':'source_proposal_no_cloud_execution','fixed_intake_root':INTAKE,'fixed_family_root':FAMILY,
    'archive_reference':zref,'source_association_reference':aref,'members':records,
    'member_count':20,'uncompressed_bytes':666307,
    'source_only':True,'payload_execution':False,'overwrite':False,
    'failure_policy':'Stop and retain any exclusively owned partial files and attempt record. No retry, replacement, rollback or foreign-file cleanup.'}
mref=put('INTAKE-MANIFEST.json',manifest)
source=(PREP/'unpack_once.template.py').read_text(encoding='utf-8')
for name,value in [('MANIFEST_BYTES',mref['bytes']),('MANIFEST_SHA',mref['sha256'])]:
    source,count=re.subn(r'^'+name+'=.*$',name+'='+repr(value),source,flags=re.MULTILINE);assert count==1
ast.parse(source);compile(source,'unpack_once.py','exec')
uref=put('unpack_once.py',source.encode())
operator_argv=a['one_use_operator_argv']
assert operator_argv==['/workspaces/djai-engine/.venv/bin/python','-I','-B',FAMILY+'/dispatch_once.py',
    '--operator-bytes','9159','--operator-sha256','df84f25963ba898ee8ecc9823397fdb2783af76220885a569a8239616dd9b028']
wrapper=('#!/usr/bin/env bash\nset -euo pipefail\nset -o noclobber\n'
    '# Run once only after the metadata-only intake returned success.\n'
    'cd -- /workspaces/djai-engine\n'
    'exec '+shlex.join(operator_argv)+' > '+shlex.quote(INTAKE+'/natural-operator.stdout.txt')+
    ' 2> '+shlex.quote(INTAKE+'/natural-operator.stderr.txt')+'\n')
wref=put('run_natural_once.sh',wrapper.encode())
unpack_argv=['/workspaces/djai-engine/.venv/bin/python','-I','-B',uref['path'],
    '--operator-bytes',str(uref['bytes']),'--operator-sha256',uref['sha256']]
command={'schema':'jamalt-discovery-root-transfer-command-v1','status':'source_only_no_commands_executed',
    'working_directory':'/workspaces/djai-engine','metadata_only_intake_argv':unpack_argv,
    'metadata_intake_receipt':INTAKE+'/UNPACKED.json','metadata_attempt_record':INTAKE+'/UNPACK-ATTEMPT.json',
    'single_numerical_wrapper_argv':['bash',wref['path']],
    'wrapper_reference':wref,'numerical_operator_argv':operator_argv,
    'operator_stdout':INTAKE+'/natural-operator.stdout.txt','operator_stderr':INTAKE+'/natural-operator.stderr.txt',
    'operator_reservation_path':FAMILY+'/ATTEMPT.json',
    'supervisor_result_parent':'/tmp/djai-jamalt-discovery-verification',
    'supervisor_result_directory_policy':'One new guarded-<UUID> directory created by the unchanged supervisor; exact directory is observed from this attempt after launch.',
    'supervisor_result_leafs':['result.json','stdout.txt','stderr.txt','launcher-grant.json','worker'],
    'temporary_root':'/tmp/djai-jamalt-discovery-temp',
    'working_workspace_source_root':'/workspaces/djai-engine',
    'limits':a['limits'],'cpu_threads':2,'duration_seconds':60,'maximum_renders':2,'maximum_attempts':1,
    'render_reserve_seconds':90,'wait_seconds':0,'additional_guard':False,'retry':False,
    'no_numerical_execution_by_intake':True,'no_resource_cap_override_by_wrapper':True,
    'workspace_family_bytes_written':0,'fixed_TMP_family_file_bytes':666307,
    'failure_is_success':False,'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False}
cref=put('COMMANDS.json',command)
transfer=[zref,aref,mref,uref,wref,cref]
proposal={'schema':'jamalt-discovery-root-transfer-source-proposal-v1',
    'status':'inactive_source_only_root_review_transport_and_execution_required',
    'fixed_intake_root':INTAKE,'fixed_family_root':FAMILY,
    'original_source_association':ref(NATURAL/'SEALED-SOURCE-ASSOCIATION.json'),
    'original_archive_reference':ref(NATURAL/'NATURAL-FIXED-TMP-PACKET.zip'),
    'natural_source_independent_review':ref(ROOT/'.runtime/jamalt-discovery-natural-source-independent/SOURCE-REVIEW.json'),
    'intake_manifest_reference':mref,'unpacker_reference':uref,'command_reference':cref,
    'transfer_allowlist':[{'local':(PREP/Path(r['path']).name).relative_to(ROOT).as_posix(),'destination':r} for r in transfer],
    'metadata_only_intake_argv':unpack_argv,'single_numerical_wrapper_argv':['bash',wref['path']],
    'working_directory':'/workspaces/djai-engine','unpacker_imports_only_stdlib':True,
    'raw_zip_exact_pin_and_all20_names_crc_sizes_sha_checked':True,
    'only_frozen_destinations_under_fixed_TMP_family':True,
    'exclusive_family_and_leaf_creation_no_overwrite':True,'original_FD_leaf_parent_ownership_held':True,
    'all_payload_buffers_checked_before_family_creation':True,
    'no_payload_import_or_execution_in_unpacker':True,'all_created_source_bytes_reheld_before_receipt':True,
    'retains_partial_owned_files_on_failure':True,
    'metadata_only_memory_upper_bound_note':'One 178535-byte archive plus 666307 uncompressed payload bytes, JSON/ZIP parsing overhead, and bounded 2MiB reads; no numerical imports.',
    'source_activation':False,'cloud_transfer':False,'cloud_execution':False,'tests_executed':False,
    'natural_execution':False,'natural_acceptance':False,'ci_acceptance':False,'merge_clearance':False}
path=PREP/'SOURCE-PROPOSAL.json'
with path.open('xb') as stream:stream.write(encoded(proposal))
print(json.dumps(ref(path)))
print(json.dumps({'unpacker':uref,'manifest':mref,'commands':cref,'wrapper':wref}))
