"""Assemble only exact reviewed final handover source/metadata. Never publish or activate."""
import argparse
import hashlib
import json
import re
import stat
import subprocess
from pathlib import Path, PurePosixPath

ENGINE='6d6b218a3216499b88836afcb1b71a736015a585'
SHA=re.compile(r'[0-9a-f]{64}')
SHA1=re.compile(r'[0-9a-f]{40}')
PREFIXES=('evidence/handover/20261016/final/', 'development/github-recovery/handover/',
          'development/handover-recovery-supplement/')
NOTICES={'third_party/handover-recovery-research/query-bandit-LICENSE.txt',
         'third_party/handover-recovery-research/music-source-separation-training-LICENSE.txt'}
MD='CLAUDE_HANDOVER_20261016.md'
LEDGER='docs/USER-REQUIREMENTS-LEDGER.md'
PROTECTED=('src','tests','development/playlist24-engine','development/mvsep-intro-loop',
           'development/mvsep-outro-loop','development/waveform-diagnostic')
EXTENSIONS={'.py','.ps1','.md','.json','.xml','.yml','.yaml','.toml','.txt','.csv','.cfg','.ini','.patch','.diff','.sha256'}
MAX_FILE=1024*1024-1
MAX_TOTAL=64*1024*1024
HARD=[re.compile(x) for x in (
    rb'(?<![A-Za-z0-9])sk-(?:proj-|svcacct-)?[A-Za-z0-9_-]{20,}',
    rb'AIza[0-9A-Za-z_-]{30,}',rb'(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,})',
    rb'(?:AKIA|ASIA)[A-Z0-9]{16}',rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',rb'data:audio/[A-Za-z0-9.+-]+;base64,[A-Za-z0-9+/]{32,}')]
ROW048=('| DJAI-048 | At19:00Dubai/15:00UTC on16October2026, stop engine feature work, '
    'prepare the complete Claude handover, preserve source/history/evidence in the private GitHub repository '
    'as the source of truth, remove only proven redundant local project files after fresh durable remote '
    'verification, preserve originals/credentials/unpublished work/required unbacked models, then STOP. '
    '| Operational handover instruction. Engine frozen at6d6b218; final handover records exact archive, '
    'cloud, cleanup and independent evidence. Handover does not grant merge clearance, universal track '
    'coverage or professional musical acceptance. |')


def require(value,reason):
    if not value:raise ValueError(reason)


def no_links(path):
    path=Path(path).absolute()
    for item in [path,*path.parents]:
        try:info=item.lstat()
        except FileNotFoundError:continue
        require(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&1024,'link_or_reparse_refused')
    return path


def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def source(path,pin):
    path=no_links(path)
    require(path.is_file() and type(pin.get('bytes')) is int and 0<=pin['bytes']<=MAX_FILE
        and type(pin.get('sha256')) is str and SHA.fullmatch(pin['sha256']),'invalid_source_or_pin')
    before=path.stat();raw=path.read_bytes();after=path.stat()
    require(identity(raw)=={'bytes':pin['bytes'],'sha256':pin['sha256']}
        and (before.st_size,before.st_mtime_ns)==(after.st_size,after.st_mtime_ns),'source_identity_changed')
    require(b'\0' not in raw and not any(x.search(raw) for x in HARD),'hard_credential_or_binary_media_refused')
    raw.decode('utf-8-sig')
    return raw


def target(value):
    require(type(value) is str and value and '\\' not in value and ':' not in value,'unsafe_target')
    parts=PurePosixPath(value).parts
    require(not value.startswith('/') and all(x not in ('','..','.') for x in parts)
        and value=='/'.join(parts),'target_traversal')
    require(value==MD or value in NOTICES or any(value.startswith(p) for p in PREFIXES),'target_outside_handover_scope')
    require(PurePosixPath(value).suffix.lower() in EXTENSIONS,'unselected_target_type')
    return value


def git(git_dir,*args):
    result=subprocess.run(['git','--no-replace-objects','--git-dir='+str(git_dir),*args],capture_output=True,timeout=45)
    require(result.returncode==0,'read_only_git_failed')
    return result.stdout


def assemble(closure_path,closure_sha,git_dir,output_root):
    require(SHA.fullmatch(closure_sha),'invalid_closure_SHA')
    raw=source(closure_path,{'bytes':Path(closure_path).stat().st_size,'sha256':closure_sha})
    closure=json.loads(raw)
    require(closure.get('schema')=='djai-final-handover-publication-closure-v1'
        and closure.get('authorized_to_assemble') is True and closure.get('engine_features_frozen') is True,
        'closure_not_authorized')
    parent=closure.get('parent_head');branch=closure.get('branch')
    require(type(parent) is str and SHA1.fullmatch(parent) and closure.get('engine_head')==ENGINE
        and type(branch) is str and branch.startswith('codex/') and '..' not in branch,'invalid_parent_engine_or_branch')
    root=no_links(output_root)
    require(root.is_dir() and root.name=='handover-final-publication-20261016','unexpected_owned_output_root')
    assembled=no_links(root/'assembled');require(not assembled.exists(),'assembled_must_be_fresh')
    require(git(git_dir,'rev-parse','--verify',parent).decode().strip()==parent,'parent_not_exact')
    engine_trees={}
    for prefix in PROTECTED:
        actual=git(git_dir,'rev-parse',parent+':'+prefix).decode().strip()
        frozen=git(git_dir,'rev-parse',ENGINE+':'+prefix).decode().strip()
        require(actual==frozen,'parent_changed_frozen_engine_tree');engine_trees[prefix]=actual
    rows=closure.get('files');require(type(rows) is list and rows,'approved_files_missing')
    rows=[dict(row) for row in rows]
    supplement=closure.get('supplement_manifest')
    if supplement is not None:
        require(type(supplement) is dict,'invalid_supplement_manifest')
        supraw=source(supplement['source_path'],supplement);sup=json.loads(supraw)
        files=sup.get('files');require(type(files) is dict,'supplement_files_must_be_mapping')
        for name,row in files.items():
            require(type(row) is dict,'invalid_supplement_row')
            item=dict(row);item.setdefault('target',name);item.setdefault('role','inactive_reviewed_source_supplement')
            require(item['target'].startswith('development/handover-recovery-supplement/')
                or item['target'] in NOTICES,'supplement_outside_inactive_prefix')
            rows.append(item)
    require(len(rows)<=256,'too_many_metadata_files')
    names=set();records=[];total=0
    for row in rows:
        name=target(row['target']);require(name.casefold() not in names,'duplicate_target');names.add(name.casefold())
        require(type(row.get('role')) is str and row['role'],'explicit_role_missing')
        blob=source(row['source_path'],row);total+=len(blob);require(total<=MAX_TOTAL,'metadata_total_size')
        records.append((name,blob,row))
    require(MD.casefold() in names,'root_handover_MD_missing')
    ledger=git(git_dir,'show',parent+':'+LEDGER).decode('utf-8')
    require('| DJAI-048 |' not in ledger and ledger.count('| DJAI-047 |')==1,'ledger_048_or047_conflict')
    lines=ledger.splitlines();position=next(i for i,line in enumerate(lines) if line.startswith('| DJAI-047 |'))
    lines.insert(position+1,ROW048);ledger_raw=('\n'.join(lines)+'\n').encode('utf-8')
    require(not any(x.rstrip()!=x for x in ledger_raw.decode().splitlines()),'ledger_whitespace')
    assembled.mkdir(exist_ok=False)
    output_files={}
    for name,blob,row in records:
        path=no_links(assembled.joinpath(*PurePosixPath(name).parts));path.parent.mkdir(parents=True,exist_ok=True)
        require(path.resolve().is_relative_to(assembled.resolve()) and not path.exists(),'output_escape_or_overwrite')
        with path.open('xb') as stream:stream.write(blob)
        output_files[name]=identity(blob)
    ledger_path=assembled/LEDGER;ledger_path.parent.mkdir(parents=True,exist_ok=True)
    with ledger_path.open('xb') as stream:stream.write(ledger_raw)
    output_files[LEDGER]=identity(ledger_raw)
    for name,blob,row in records:
        require(source(row['source_path'],row)==blob,'source_changed_before_finalization')
        require(identity((assembled/name).read_bytes())==output_files[name],'assembled_identity_changed')
    require(source(closure_path,identity(raw))==raw,'closure_changed_before_finalization')
    if supplement is not None:require(source(supplement['source_path'],supplement)==supraw,'supplement_changed_before_finalization')
    result={'schema':'djai-final-handover-assembled-source-v1','status':'ASSEMBLED_SOURCE_ONLY_NOT_COMMITTED_OR_VERIFIED',
        'parent':parent,'parent_head':parent,'engine_head':ENGINE,'branch':branch,'closure_identity':identity(raw),
        'files':output_files,'frozen_engine_tree_identities':engine_trees,'baseline_tree_copy_required':False,
        'assembly_contains_only_explicit_metadata_inactive_sources_and_ledger048':True,'source_activation':False,
        'Git_mutation_publication_cleanup_or_merge_clearance':False,'application_DSP_or_tests_executed':False}
    out=root/'ASSEMBLED.json';require(not out.exists(),'assembly_receipt_must_be_fresh')
    with out.open('x',encoding='utf-8',newline='\n') as stream:json.dump(result,stream,indent=2);stream.write('\n')
    return result


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--closure',required=True);cli.add_argument('--closure-sha256',required=True)
    cli.add_argument('--git-dir',required=True);cli.add_argument('--output-root',required=True)
    args=cli.parse_args()
    result=assemble(args.closure,args.closure_sha256,args.git_dir,args.output_root)
    print(json.dumps({'status':result['status'],'files':len(result['files']),'source_activation':False}))
