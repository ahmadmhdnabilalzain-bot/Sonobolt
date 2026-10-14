"""Bounded independent source/metadata review. No payload imports or execution."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PREP = ROOT / '.runtime/jamalt-discovery-successor-launch-preparation'
PACK = PREP / 'sealed-family'
PRIOR = ROOT / 'development/jamalt-queued-pair-current126-candidate'
held = {}


def stamp(p):
    s=p.lstat()
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)


def ancestry(p):
    rows=[]
    for a in reversed(p.parents):
        s=a.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s,'st_file_attributes',0)&0x400
        rows.append((str(a),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


def read(p):
    p=Path(p);before=stamp(p);parents=ancestry(p)
    assert p.resolve()==p and stat.S_ISREG(before[2]) and before[3]==1
    assert 0<=before[4]<=16*1024**2
    with p.open('rb') as f:
        first=os.fstat(f.fileno());fd=(first.st_dev,first.st_ino,first.st_mode,first.st_nlink,first.st_size,first.st_mtime_ns,first.st_ctime_ns)
        assert fd[:6]==before[:6]
        raw=f.read(before[4]+1)
        last=os.fstat(f.fileno())
        assert fd==(last.st_dev,last.st_ino,last.st_mode,last.st_nlink,last.st_size,last.st_mtime_ns,last.st_ctime_ns)
    assert len(raw)==before[4] and stamp(p)==before and ancestry(p)==parents
    captured=(before,parents,raw)
    if p in held:assert held[p]==captured
    else:held[p]=captured
    return raw


def ref(name,raw):
    return {'path':str(name),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def local_ref(p):
    return ref(p.relative_to(ROOT).as_posix(),read(p))


def funcs(raw):
    return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}


def constants(raw):
    result={}
    for n in ast.parse(raw).body:
        if isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
            try:result[n.targets[0].id]=ast.literal_eval(n.value)
            except (ValueError,TypeError):pass
    return result


def main():
    p=ROOT/'.runtime/jamalt-discovery-root-transfer-preparation/fresh-prerequisites'
    old=p.parent
    proposal=json.loads(read(p/'SOURCE-PROPOSAL.json'))
    assert local_ref(p/'SOURCE-PROPOSAL.json')['sha256']=='31e67e850907d75d4a81a6750d3b5f075a10e15b13e947dbe3c0028b455e6d65'
    operator=read(p/'unpack_once.py');prior=read(p/'frozen-unexecuted-v1/unpack_once.py')
    assert ref('',operator)['sha256']=='6e62af62e66c9994137ab98c2ed854d0208a66fe097a38ed48328fb704541a8b'
    assert ref('',prior)['sha256']=='875f934bbf71f10f3937a8a5b018563b41cf2fb60b64a7156da4ca012c56eaa2'
    assert operator.count(b"association['source_freeze_rows']==594")==1
    assert operator.replace(b"association['source_freeze_rows']==594",b"association['source_freeze_rows']==590",1)==prior
    assert funcs(operator)==funcs(read(old/'unpack_once.py'))
    for item in proposal['transfer_allowlist']:
        assert ref(item['destination']['path'],read(ROOT/item['local']))==item['destination']
    manifest=json.loads(read(p/'INTAKE-MANIFEST.json'));commands=json.loads(read(p/'COMMANDS.json'))
    association=json.loads(read(p/'SEALED-SOURCE-ASSOCIATION.json'))
    assert local_ref(ROOT/proposal['original_source_association']['path'])==proposal['original_source_association']
    assert read(p/'SEALED-SOURCE-ASSOCIATION.json')==read(ROOT/proposal['original_source_association']['path'])
    assert association['source_freeze_rows']==594 and association['transfer_files']==manifest['member_count']==20
    assert association['transfer_bytes']==manifest['uncompressed_bytes']==commands['fixed_TMP_family_file_bytes']==825183
    assert association['family_root']==proposal['fixed_family_root']==manifest['fixed_family_root']
    assert ref(proposal['intake_manifest_reference']['path'],read(p/'INTAKE-MANIFEST.json'))==proposal['intake_manifest_reference']
    assert ref(manifest['archive_reference']['path'],read(p/'NATURAL-FIXED-TMP-PACKET.zip'))==manifest['archive_reference']
    archive=read(p/'NATURAL-FIXED-TMP-PACKET.zip')
    assert archive==read(ROOT/proposal['original_archive_reference']['path'])
    declared={r['destination']['path']:r['destination'] for r in association['transfer_allowlist']}
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        assert len(z.infolist())==20 and z.testzip() is None
        assert sorted(z.namelist())==[r['zip_metadata']['filename'] for r in manifest['members']]
        for row in manifest['members']:
            info=z.getinfo(row['zip_metadata']['filename'])
            assert all(getattr(info,k)==v for k,v in row['zip_metadata'].items())
            assert ref(row['destination']['path'],z.read(info))==row['destination']==declared[row['destination']['path']]
    c=constants(operator)
    assert c['MANIFEST_BYTES']==12611 and c['MANIFEST_SHA']==proposal['intake_manifest_reference']['sha256']
    assert commands['metadata_only_intake_argv']==proposal['metadata_only_intake_argv']
    assert commands['metadata_only_intake_argv'][-1]==ref('',operator)['sha256']
    assert commands['numerical_operator_argv']==association['one_use_operator_argv']
    assert commands['single_numerical_wrapper_argv']==proposal['single_numerical_wrapper_argv']
    wrapper=read(p/'run_natural_once.sh')
    expected=('exec '+' '.join(commands['numerical_operator_argv'])+' > '+commands['operator_stdout']+' 2> '+commands['operator_stderr'])
    assert wrapper.decode().splitlines()[-1]==expected and b'set -o noclobber' in wrapper
    assert commands['additional_guard'] is False and commands['retry'] is False and commands['failure_is_success'] is False
    cwd=json.loads(read(p/'CWD-WRAPPER.json'))
    assert ref(cwd['transfer']['destination']['path'],read(ROOT/cwd['transfer']['local']))==cwd['transfer']['destination']
    assert read(ROOT/cwd['transfer']['local'])==read(ROOT/cwd['original_reference']['path'])
    assert local_ref(ROOT/cwd['original_reference']['path'])==cwd['original_reference']
    assert cwd['argv'][4:]==commands['metadata_only_intake_argv']
    # Reconstruct all ordinary top-level changes against the reviewed original.
    normalized=operator
    substitutions=[(proposal['fixed_intake_root'],json.loads(read(old/'SOURCE-PROPOSAL.json'))['fixed_intake_root']),
      (proposal['fixed_family_root'],json.loads(read(old/'SOURCE-PROPOSAL.json'))['fixed_family_root']),
      ('12611','12606'),(proposal['intake_manifest_reference']['sha256'],'ed94d3e2eb46a28583bc69fc69c174f94239de80d29fb81e0c9ee5a8582b87e0'),
      ('825183','666307'),("association['source_freeze_rows']==594","association['source_freeze_rows']==590"),
      ('186429','178535'),(proposal['original_archive_reference']['sha256'],'ce27038a0b314715a84771dc2fa4b73eee8bb61a5d7a3c80df10c678c00a4a53')]
    for new,oldvalue in substitutions:normalized=normalized.replace(new.encode(),oldvalue.encode())
    assert normalized==read(old/'unpack_once.py')
    for path in list(held):read(path)
    result={'schema':'jamalt-fresh594-strict20-intake-source-review-v1','status':'CLEAR_SOURCE_ONLY_ROOT_METADATA_INTAKE_UNEXECUTED',
      'findings':[],'closed_finding':{'initial_unexecuted_reference':local_ref(p/'frozen-unexecuted-v1/unpack_once.py'),'problem':'590-row predecessor literal would reject the new594 association before any write.','repair':'Only590 to594 in operator; exact reverse reconstructs preserved initial bytes.'},
      'proposal_reference':local_ref(p/'SOURCE-PROPOSAL.json'),'operator_reference':local_ref(p/'unpack_once.py'),'command_reference':local_ref(p/'COMMANDS.json'),'cwd_wrapper_reference':local_ref(p/'CWD-WRAPPER.json'),
      'checks':{'six_transfer_bodies_exact':True,'optional_seventh_cwd_wrapper_exact_original':True,'strict20_ZIP_and_literal_metadata_exact':True,'all_safety_helper_ASTs_exact_original':True,'full_source_reverse_to_reviewed_original_exact':True,'source_family594_command_and_825183_bytes_match':True,'wrapper_original_noclobber_and_exact_dispatch_argv':True,'original_owner_ancestry_membership_reproof_footer_unchanged':True,'no_payload_import_or_numerical_execution_by_intake':True},
      'no_invocation':True,'no_cloud_calls':True,'natural_acceptance':False,'activation':False}
    out=HERE/'FRESH594-STRICT20-INTAKE-REVIEW.json'
    raw=(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()
    with out.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert read(out)==raw
    for path in list(held):read(path)
    print(json.dumps(local_ref(out)))


if __name__=='__main__':main()

