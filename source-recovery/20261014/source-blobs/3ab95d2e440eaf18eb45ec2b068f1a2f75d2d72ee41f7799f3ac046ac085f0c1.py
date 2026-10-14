"""Inventory local retained bytes only; no re-creation of original cloud paths."""
import hashlib
import json
from pathlib import Path, PurePosixPath

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-prerequisite-recovery'
FAMILY='/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd'
MIRROR='/tmp/djai-discovery-fullsuite-mirror-5f6d237914344d9384047af9fbe1108f'
PACKET=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation/sealed-family'

def row(name,body):return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def pin(reference,path):
    actual=ref(path)
    assert all(actual[k]==reference[k] for k in ('bytes','sha256'))
    return {'original_cloud_reference':reference,'retained_local_reference':actual}

freeze=json.loads((PACKET/'SOURCE-FREEZE.json').read_bytes())
outside=[r for r in freeze['owned_files']+freeze['external_files'] if r['path'].startswith('/tmp/')]
retained={}
qconfigs=[('canonical_discovery_ten','.runtime/discovery-canonical10-actual-independent/QUALIFIED.json','.runtime/DISCOVERY-CANONICAL10-'),
    ('canonical_pyin_twenty_eight','.runtime/discovery-current-pyin28-actual-independent/QUALIFIED.json','.runtime/DISCOVERY-PYIN28-'),
    ('canonical_full_suite','.runtime/discovery-fullsuite-mirror-actual-independent/QUALIFIED.json','.runtime/DISCOVERY-FULLSUITE-MIRROR-')]
quals={}
for role,relative,prefix in qconfigs:
    qpath=ROOT/relative;q=json.loads(qpath.read_bytes());quals[role]=ref(qpath)
    names={'guard':'result.json','stdout':'stdout.txt','stderr':'stderr.txt','junit':'tests.xml'}
    for key,r in q['original_cloud_records'].items():
        retained[r['path']]=pin(r,ROOT/(prefix+names.get(key,key)))
    if role=='canonical_discovery_ten':
        r=q['installation']['cloud_current_epoch_original_reference']
        retained[r['path']]=pin(r,ROOT/'.runtime/DISCOVERY-TMP-CLOUD-CURRENT-EPOCH.json')
    elif role=='canonical_pyin_twenty_eight':
        r=q['command_manifest_reference']
        retained[r['path']]=pin(r,ROOT/'.runtime/discovery-current-pyin28-preparation/same-size-successor/packet/CONTROL-MANIFEST.json')
        r=q['original_cloud_installation_reference']
        retained[r['path']]=pin(r,ROOT/'.runtime/DISCOVERY-PYIN28-ADMISSION-INSTALLED.json')
    else:
        r=q['command_manifest_reference']
        retained[r['path']]=pin(r,ROOT/'.runtime/discovery-fullsuite-tmp-mirror-preparation/INTAKE-MANIFEST.json')
        for key,r in q['original_additional_cloud_records'].items():
            retained[r['path']]=pin(r,ROOT/('.runtime/DISCOVERY-FULLSUITE-MIRROR-'+key))
rows=[];unmatched=[]
for r in outside:
    name=r['path']
    if name.startswith(FAMILY+'/'):
        association=pin(r,PACKET/str(PurePosixPath(name).relative_to(FAMILY)))
        association['role']='already_reviewed_natural_family_input'
    elif name.startswith(MIRROR+'/src/') or name.startswith(MIRROR+'/tests/'):
        association=pin(r,ROOT/str(PurePosixPath(name).relative_to(MIRROR)))
        association['role']='current_canonical_body_equal_to_original_mirror_body_not_original_mirror_owner'
    elif name in retained:
        association=retained[name];association['role']='retained_original_metadata_bytes_not_original_native_owner'
    else:unmatched.append(r);continue
    rows.append(association)
report={'schema':'jamalt-discovery-prerequisite-retained-local-availability-v1',
    'status':'local_byte_availability_only_actual_cloud_inventory_pending',
    'tmp_reference_count':len(outside),'matched_local_body_count':len(rows),'unmatched':unmatched,
    'current_qualification_references':quals,'rows':rows,
    'new_evidence_location_is_not_original_native_path':True,
    'all_original_Q_documents_and_original_cloud_record_paths_preserved':True,
    'no_qualification_or_owner_regeneration':True,'cloud_paths_written':False,
    'cloud_calls':False,'target_imports':False,'numerical_execution':False}
path=PREP/'RETAINED-LOCAL-AVAILABILITY.json'
with path.open('xb') as stream:stream.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(path)))
print(json.dumps({'tmp_rows':len(outside),'matched':len(rows),'unmatched':unmatched}))
