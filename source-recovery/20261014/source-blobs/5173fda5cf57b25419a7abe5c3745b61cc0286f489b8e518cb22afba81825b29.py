"""Read-only active-after publication check; does not stage or execute payloads."""
import copy
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OLD=ROOT/'.runtime/discovery-current-ci-publication-preparation'
PROPOSAL=ROOT/'.runtime/discovery-current-ci-integration-preparation/SOURCE-PROPOSAL.json'
RECEIPT=ROOT/'.runtime/discovery-current-ci-local-installation-3c4f9a96e90f49e3b202ceec3387e6d4/INSTALLED.json'
HEAD='ccba761a9873da6a04a98e4c34831a05f66442c0'
held={}

def digest(raw):return hashlib.sha256(raw).hexdigest()
def fields(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def parents(p):
    rows=[]
    for a in reversed(p.parents):
        s=a.lstat();assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode)
        assert not getattr(s,'st_file_attributes',0)&0x400
        rows.append((str(a),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)
def read(p):
    p=Path(p);before=fields(p.lstat());ancestry=parents(p)
    assert p.resolve()==p and stat.S_ISREG(before[2]) and before[3]==1 and 0<=before[4]<=16*1024**2
    with p.open('rb') as f:
        fd=fields(os.fstat(f.fileno()));assert fd[:6]==before[:6]
        raw=f.read(before[4]+1);assert fields(os.fstat(f.fileno()))==fd
    assert fields(p.lstat())==before and parents(p)==ancestry and len(raw)==before[4]
    value=(before,ancestry,raw)
    if p in held:assert held[p]==value
    else:held[p]=value
    return raw
def ref(p,raw):return {'path':str(p),'bytes':len(raw),'sha256':digest(raw)}
def local(p):return ref(p.relative_to(ROOT).as_posix(),read(p))
def git(*args,input=None):
    env=os.environ.copy();env['GIT_OPTIONAL_LOCKS']='0'
    result=subprocess.run(['git','--no-optional-locks',*args],cwd=ROOT,input=input,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=60)
    assert result.returncode==0,result.stderr.decode('utf-8','replace')
    return result.stdout
def publish(name,value,binary=False):
    raw=value if binary else (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
    p=HERE/name
    with p.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    assert p.read_bytes()==raw
    return ref(p.relative_to(ROOT).as_posix(),raw)

def main():
    assert Path.cwd().resolve()==ROOT and git('rev-parse','HEAD').decode().strip()==HEAD
    oldraw=read(OLD/'PUBLICATION-INTAKE.json')
    assert (len(oldraw),digest(oldraw))==(1087255,'fcd4cebabc073c66cc348b0dc5bfee9a90b5c69cb2c068c102fcec31a198c430')
    old=json.loads(oldraw);assert old['head']==HEAD
    oldreview=read(OLD/'REVIEW.json');assert (len(oldreview),digest(oldreview))==(54548,'d0576f776ba9dfe29d65c972f92286d432cb29392eb8f794194791a39bcfd4b2')
    proposal=json.loads(read(PROPOSAL));targets={r['target']:r for r in proposal['targets']};assert len(targets)==23
    receipt_raw=read(RECEIPT);assert (len(receipt_raw),digest(receipt_raw))==(15929,'a641f61b8a3002f4bcb59b64d56d339e097983180f676dd3fd166bee3fc94630')
    receipt=json.loads(receipt_raw);assert receipt['status']=='source_installed_tests_and_CI_pending' and receipt['target_count']==23
    owners={r['path']:r for r in receipt['records']};assert set(owners)==set(targets)
    index_raw=git('ls-files','--stage','-z');assert digest(index_raw)==old['git_before_after']['index_listing_sha256']
    index_path=Path(git('rev-parse','--git-path','index').decode().strip())
    if not index_path.is_absolute():index_path=ROOT/index_path
    index=read(index_path);assert digest(index)==old['git_before_after']['index_body_sha256']
    assert not git('diff','--cached','--name-status','-z')
    rows=copy.deepcopy(old['rows']);docs_change=None
    for row in rows:
        name=row['path'];raw=read(ROOT/name);actual=ref(name,raw)
        if name=='docs/PROGRESS.md' and actual!=row['expected_after']:
            docs_change={'previous':row['expected_after'],'current':actual}
            row['expected_after']=actual
        assert actual==row['expected_after'],name
        row['worktree_observed_reference']=actual
        if name in targets:
            assert actual==targets[name]['after']
            assert ref(name,read(ROOT/targets[name]['proposed_path']))==actual
            owner=owners[name]
            assert {'path':name,'bytes':owner['bytes'],'sha256':owner['sha256']}==actual
            assert tuple(owner['published_physical'])==fields((ROOT/name).lstat())
            if targets[name]['before'] is not None:
                assert ref(name,read(Path(owner['backup'])))==targets[name]['before']
                assert fields(Path(owner['backup']).lstat())[:2]==tuple(owner['original_physical'][:2])
            else:
                assert owner['backup'] is None and owner['original_physical'] is None
            row['worktree_state']='installed_after_exact'
            row['source_buffer']=name
            row['installed_original_owner_reference']=local(RECEIPT)
        else:row['worktree_state']='current_exact'
    assert len(rows)==646
    changes=[r['path'] for r in rows if r['publication_action']!='already_committed_exact']
    tracked_changes=[r['path'] for r in rows if r['publication_action']=='update_tracked']
    additions=[r['path'] for r in rows if r['publication_action']=='add_required_untracked']
    assert len(changes)==35 and len(tracked_changes)==24 and len(additions)==11
    stage_raw=b''.join(n.encode()+b'\0' for n in changes)
    assert stage_raw==read(OLD/'STAGE-PATHSPEC.nul')
    assert git('diff','--name-only','-z').split(b'\0')[:-1]==[n.encode() for n in tracked_changes]
    tracked={x.decode() for x in git('ls-files','-z').split(b'\0') if x}
    assert all(n not in tracked for n in additions)
    attributes=git('check-attr','-z','--stdin','text','filter',input=b''.join(r['path'].encode()+b'\0' for r in rows)).split(b'\0')
    assert attributes[-1]==b''
    for i in range(0,len(attributes)-1,3):
        _,a,v=attributes[i:i+3]
        assert (a,v) in ((b'text',b'unset'),(b'filter',b'unspecified'))
    manifest_path=ROOT/'development/pyin-production-ci-candidate/PUBLICATION-MANIFEST.json'
    manifest=json.loads(read(manifest_path));assert len(manifest['current_closure'])==534 and len(manifest['code_files'])==330
    source_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))
    test_members=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))
    assert source_members==manifest['production_members'] and len(source_members)==116
    assert test_members==manifest['permanent_test_members'] and len(test_members)==126
    for p in list(held):read(p)
    assert git('rev-parse','HEAD').decode().strip()==HEAD
    assert git('ls-files','--stage','-z')==index_raw and read(index_path)==index
    assert not git('diff','--cached','--name-status','-z')
    assert git('diff','--name-only','-z').split(b'\0')[:-1]==[n.encode() for n in tracked_changes]
    out=copy.deepcopy(old)
    out.update(schema='discovery-current-ci-git-publication-active-after-intake-v1',
        status='active_after23_exact_readonly_no_index_or_git_mutation',rows=rows,
        installation_receipt_reference=local(RECEIPT),prior_intake_reference=local(OLD/'PUBLICATION-INTAKE.json'),
        worktree_observed_states={'installed_after_exact':23,'current_exact':623},
        docs_latest_reference=local(ROOT/'docs/PROGRESS.md'),docs_change_since_preinstall_audit=docs_change,
        existing_tracked_dirty_paths=tracked_changes,
        remaining_root_actions=['Freshly reprove HEAD/index and all35 intended after-bytes; stage only the literal35 pathspec.',
                                'Verify exact35 staged membership and blob hashes before commit/push.'],
        audit_script_reference=local(Path(__file__).resolve()))
    out['scope']=[x for x in out['scope'] if not x.startswith('Root must install23')]
    out['scope'].append('All23 are now installed and match reviewed after bytes and installer original owners; no CI verdict is inferred.')
    outputs=[publish('ACTIVE-AFTER-PUBLICATION-INTAKE.json',out),
             publish('STAGE-PATHSPEC.nul',stage_raw,True),
             publish('STAGE-ALLOWLIST.txt',('\n'.join(changes)+'\n').encode(),True)]
    review={'schema':'discovery-current-ci-publication-active-after-review-v1',
            'status':'CLEAR_ACTIVE_AFTER23_SOURCE_AND_EXACT35_PUBLICATION_ALLOWLIST_ONLY',
            'findings':[],'head':HEAD,'counts':old['counts'],
            'installation_receipt_reference':local(RECEIPT),
            'prior_review_reference':local(OLD/'REVIEW.json'),
            'current_publication_manifest_reference':local(manifest_path),
            'all_23_installed_after_byte_and_owner_checks':True,'existing_original_backup_count':19,
            'new_exclusive_target_count':4,'required_current_files_held_before_after':646,
            'index_body_and_listing_unchanged':True,'index_empty_staged_diff':True,
            'original_stage35_pathspec_unchanged':True,'active_tracked_modifications_exact24':True,
            'required_untracked_additions_exact11':additions,
            'docs_latest_reference':local(ROOT/'docs/PROGRESS.md'),
            'docs_change_since_preinstall_audit':docs_change,
            'all_selected_text_attributes_preserve_bytes':True,
            'outputs':outputs,'remaining':['Root alone stages exact35 and validates staged blobs before commit/push.',
                'Fresh exact-head CI and natural outcome remain separate.'],
            'git_writes':False,'canonical_writes':False,'target_imports':False,'numerical_execution':False,'cloud_calls':False}
    outputs.append(publish('REVIEW.json',review))
    print(json.dumps({'counts':old['counts'],'outputs':outputs,'docs':review['docs_latest_reference']},indent=2))

if __name__=='__main__':main()
