"""Read-only complete prerequisite inventory. No imports or execution of payloads."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

ROOT=Path('/workspaces/djai-engine')
INTAKE=Path('/tmp/djai-jamalt-prerequisite-inventory-0898ccfd55a94f13a12f401bbfcf683c')
FREEZE_BYTES=129374
FREEZE_SHA='7a795dbc0fdc1467a7527a451737bee7fea50af9d6f8a140343238f4ba933ac8'
FAMILY=Path('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd')
MAXIMUM_FILE_BYTES=16*1024*1024


def fields(item):
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,item.st_size,item.st_mtime_ns,item.st_ctime_ns)


def ancestry(path):
    result=[]
    for node in [path,*path.parents]:
        item=node.lstat()
        if not stat.S_ISDIR(item.st_mode) or node.resolve(strict=True)!=node:
            raise ValueError('Nonphysical directory: '+str(node))
        result.append([str(node),item.st_dev,item.st_ino,item.st_mode])
    return result


def observe(reference,*,retain_body=False):
    spelling=Path(reference['path'])
    target=spelling if spelling.is_absolute() else ROOT/spelling
    record={'expected':reference,'actual_path':str(target)}
    try:
        if '..' in spelling.parts or target!=Path(os.path.normpath(target)):
            raise ValueError('Noncanonical source spelling')
        first_parents=ancestry(target.parent)
        original=fields(target.lstat())
        if not stat.S_ISREG(original[2]) or original[3]!=1 or target.resolve(strict=True)!=target:
            raise ValueError('Source is not a physical single-link regular file')
        if not 0<=original[4]<=MAXIMUM_FILE_BYTES:
            record.update(status='outside_read_bound',actual_bytes=original[4])
            return record,None
        digest=hashlib.sha256();total=0;parts=[]
        with target.open('rb') as stream:
            if fields(os.fstat(stream.fileno()))!=original:raise ValueError('Original descriptor changed at open')
            while True:
                block=stream.read(min(1024*1024,MAXIMUM_FILE_BYTES-total+1))
                if not block:break
                total+=len(block)
                if total>MAXIMUM_FILE_BYTES:raise ValueError('File grew beyond the bounded read')
                digest.update(block)
                if retain_body:parts.append(block)
            if fields(os.fstat(stream.fileno()))!=original:raise ValueError('Original descriptor changed during read')
        if fields(target.lstat())!=original or ancestry(target.parent)!=first_parents:
            raise ValueError('Original source ownership changed during read')
        actual={'bytes':total,'sha256':digest.hexdigest()}
        record.update(status='match' if actual=={k:reference[k] for k in ('bytes','sha256')} else 'mismatch',
            actual=actual,original_owner=list(original),original_ancestors=first_parents)
        return record,b''.join(parts) if retain_body else None
    except FileNotFoundError as error:
        record.update(status='missing',missing_component=error.filename)
    except (OSError,ValueError) as error:
        record.update(status='unreadable_or_changed',error_type=type(error).__name__,error=str(error))
    return record,None


def members(folder,recursive):
    try:
        ancestry(folder)
        paths=folder.rglob('*.py') if recursive else folder.glob('*.py')
        names=sorted(p.relative_to(ROOT).as_posix() for p in paths)
        return {'status':'observed','members':names,'count':len(names)}
    except (OSError,ValueError) as error:
        return {'status':'unreadable_or_changed','error_type':type(error).__name__,'error':str(error)}


parser=argparse.ArgumentParser()
parser.add_argument('--operator-bytes',type=int,required=True)
parser.add_argument('--operator-sha256',required=True)
args=parser.parse_args()
assert sys.platform=='linux' and Path.cwd()==ROOT
self_path=INTAKE/'inventory.py'
assert Path(__file__).absolute()==self_path
self_ref={'path':str(self_path),'bytes':args.operator_bytes,'sha256':args.operator_sha256}
self_record,_=observe(self_ref)
assert self_record['status']=='match'
freeze_ref={'path':str(INTAKE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA}
freeze_record,freeze_body=observe(freeze_ref,retain_body=True)
assert freeze_record['status']=='match'
freeze=json.loads(freeze_body)
assert freeze['schema']=='jamalt-discovery-fixed-tmp-source-freeze-v1'
rows=freeze['owned_files']+freeze['external_files']
assert len(rows)==freeze['row_count']==590 and len({r['path'] for r in rows})==590
assert len(freeze['production_members'])==116 and len(freeze['permanent_test_members'])==126
before_production=members(ROOT/'src/djai',False)
before_tests=members(ROOT/'tests',True)
results=[observe(reference)[0] for reference in rows]
by_path={r['expected']['path']:r for r in results}
missing=[r for r in results if r['status']=='missing']
mismatched=[r for r in results if r['status']=='mismatch']
other_failures=[r for r in results if r['status'] not in {'match','missing','mismatch'}]
canonical_names=freeze['production_members']+freeze['permanent_test_members']
canonical=[by_path[n] for n in canonical_names]
canonical_terminal=[observe(by_path[n]['expected'])[0] for n in canonical_names]
canonical_changed=[]
for before,after in zip(canonical,canonical_terminal,strict=True):
    if before!=after:canonical_changed.append({'before':before,'after':after})
after_production=members(ROOT/'src/djai',False)
after_tests=members(ROOT/'tests',True)
canonical_member_match=(before_production==after_production and before_tests==after_tests
    and after_production.get('members')==freeze['production_members']
    and after_tests.get('members')==freeze['permanent_test_members'])
auxiliary=[
    {'path':str(FAMILY/'dispatch_once.py'),'bytes':9159,'sha256':'df84f25963ba898ee8ecc9823397fdb2783af76220885a569a8239616dd9b028'},
    {'path':str(FAMILY/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
    {'path':'/tmp/djai-jamalt-discovery-intake-10ea90b497f543729f8c0f0cc82cae09/run_natural_once.sh','bytes':586,'sha256':'7a7d06b7ba9b0b1d8cdd22e8eb77aed6bf848129d4f65a2af8cafa8aa865c2b8'}]
auxiliary_results=[observe(r)[0] for r in auxiliary]
after_self,_=observe(self_ref);after_freeze,_=observe(freeze_ref)
assert after_self==self_record and after_freeze==freeze_record
def compact(record):
    return {k:v for k,v in record.items() if k not in ('original_owner','original_ancestors')}
groups={}
for r in results:
    parts=Path(r['actual_path']).parts
    group='/'.join(parts[:3]) if r['actual_path'].startswith('/tmp/') else '/workspaces/djai-engine'
    counts=groups.setdefault(group,{})
    counts[r['status']]=counts.get(r['status'],0)+1
canonical_all_match=(canonical_member_match and not canonical_changed
    and all(r['status']=='match' for r in canonical_terminal))
report={'schema':'jamalt-discovery-prerequisite-actual-inventory-v1',
    'status':'inventory_complete_all590_match' if all(r['status']=='match' for r in results) else 'inventory_complete_prerequisites_missing_or_changed',
    'execution_root':str(ROOT),'expected_freeze_reference':freeze_ref,
    'reference_count':590,'matched':sum(r['status']=='match' for r in results),
    'missing_count':len(missing),'mismatch_count':len(mismatched),'other_failure_count':len(other_failures),
    'missing':[compact(r) for r in missing],'mismatched':[compact(r) for r in mismatched],
    'other_failures':[compact(r) for r in other_failures],'path_group_counts':groups,
    'canonical242':{'all_current_rows_and_membership_match':canonical_all_match,
        'production_before':before_production,'production_after':after_production,
        'permanent_tests_before':before_tests,'permanent_tests_after':after_tests,
        'expected_row_count':242,'matching_rows':sum(r['status']=='match' for r in canonical_terminal),
        'failures':[compact(r) for r in canonical_terminal if r['status']!='match'],
        'changes_between_two_reads':canonical_changed,
        'automatic_analysis':compact(by_path['src/djai/automatic_analysis.py']),
        'epoch_rows':[{'path':r['expected']['path'],**r['actual']} for r in canonical_terminal if r['status']=='match']},
    'launch_auxiliary_separate_from590':[compact(r) for r in auxiliary_results],
    'one_use_reservation_exists':os.path.lexists(FAMILY/'ATTEMPT.json'),
    'inspection_scope':'Read-only snapshot with repeated current242 byte/owner checks; no reconstruction of missing originals or new qualification.',
    'file_mutations':False,'payload_imports':False,'numerical_execution':False,
    'source_activation':False,'natural_attempt_started_by_inventory':False,
    'qualification_earned':False,'retry_authorized_by_inventory':False}
print(json.dumps(report,sort_keys=True,indent=2,allow_nan=False),flush=True)
