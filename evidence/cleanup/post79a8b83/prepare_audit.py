"""New read-only 126-file native-clock archive audit. Never removes files."""
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess

ROOT=Path(r'C:\Users\Opera\Projects\DJAI')
HEAD='79a8b83dff5e92d6da90cec303467b92c8643bc4'
HERE=ROOT/'.runtime/cleanup-post79a8b83-preparation'
MAPPING=ROOT/'.runtime/cloud-reports/native-clock-source-archives.json'
STAGES={
 'staged-native-clock-contract':'development/jam-alt-native-clock-contract-candidate',
 'staged-native-clock-workers':'development/jam-alt-native-clock-workers-candidate',
 'staged-native-clock-lyric-endpoint':'development/jam-alt-native-clock-endpoint-fixture-attempt-candidate',
 'staged-native-clock-endpoint-corrected':'development/jam-alt-native-clock-endpoint-candidate',
 'staged-native-clock-word-boundary':'development/jam-alt-native-clock-word-boundary-candidate'}

def git(*args):
    return subprocess.run(['git',*args],cwd=ROOT,capture_output=True,check=True).stdout

def physical(path,*,directory=False):
    path=Path(path).absolute()
    for current in [*reversed(path.parents),path]:
        row=current.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row,'st_file_attributes',0)&1024:
            raise ValueError('Symlink/reparse: '+str(current))
        if current!=path and not stat.S_ISDIR(row.st_mode):
            raise ValueError('Non-directory ancestor: '+str(current))
    row=path.lstat()
    if directory:
        if not stat.S_ISDIR(row.st_mode):raise ValueError('Not physical directory: '+str(path))
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink!=1:
        raise ValueError('Not one-link physical regular file: '+str(path))
    if path.resolve(strict=True)!=path:raise ValueError('Physical path differs: '+str(path))
    return {'device':row.st_dev,'inode':row.st_ino,'size':row.st_size,
            'mtime_ns':row.st_mtime_ns,'ctime_ns':row.st_ctime_ns,'link_count':row.st_nlink}

def file(path):
    before=physical(path);count=0;sha=hashlib.sha256()
    with Path(path).open('rb') as stream:
        remaining=before['size']+1
        while remaining:
            raw=stream.read(min(1024*1024,remaining))
            if not raw:break
            count+=len(raw);remaining-=len(raw);sha.update(raw)
    if count!=before['size'] or physical(path)!=before:
        raise ValueError('Changed during read: '+str(path))
    return {'bytes':count,'sha256':sha.hexdigest(),'physical':before}

def walk(folder):
    physical(folder,directory=True)
    with os.scandir(folder) as entries:
        rows=sorted(entries,key=lambda entry:entry.name)
    for entry in rows:
        path=Path(entry.path)
        if entry.is_dir(follow_symlinks=False):yield from walk(path)
        else:yield path

def main():
    if git('rev-parse','HEAD').decode().strip()!=HEAD or git('rev-parse','origin/main').decode().strip()!=HEAD:
        raise ValueError('Publication refs differ')
    mapping=json.loads(MAPPING.read_bytes())
    if mapping['status']!='complete' or {row['stage']:row['tracked_folder'] for row in mapping['folders']}!=STAGES:
        raise ValueError('Unexpected mapping')
    rows=[];seen=set();retained=[];notes=[]
    for declaration in mapping['folders']:
        stage=ROOT/'.runtime'/declaration['stage'];counterpart=ROOT/declaration['tracked_folder']
        original_paths=list(walk(stage))
        if len(original_paths)!=declaration['exact_copies']:raise ValueError('Changed stage membership')
        for path in original_paths:
            if not path.is_relative_to(stage):raise ValueError('Out of stage')
            relative=path.relative_to(stage);target=counterpart/relative
            original=file(path);saved=file(target)
            if (original['bytes'],original['sha256'])!=(saved['bytes'],saved['sha256']):raise ValueError('Working archive differs')
            inode=(original['physical']['device'],original['physical']['inode'])
            if inode in seen or inode==(saved['physical']['device'],saved['physical']['inode']):raise ValueError('Alias identity')
            seen.add(inode)
            rel=target.relative_to(ROOT).as_posix();blob=git('show',HEAD+':'+rel)
            if len(blob)!=original['bytes'] or hashlib.sha256(blob).hexdigest()!=original['sha256']:raise ValueError('Committed archive differs: '+rel)
            if git('ls-files','--',path.relative_to(ROOT).as_posix()).strip():raise ValueError('Original source is tracked')
            rows.append({'original_path':str(path),'original_relative':path.relative_to(ROOT).as_posix(),**original,
                         'counterpart_relative':rel,'counterpart_path':str(target),'counterpart_physical':saved['physical'],
                         'git_blob_sha1':git('rev-parse',HEAD+':'+rel).decode().strip(),
                         'reason':'Exact single-link physical staging duplicate preserved byte-for-byte in working and published archive'})
        note=counterpart/'ARCHIVE-NOTE.md';saved=file(note);rel=note.relative_to(ROOT).as_posix();blob=git('show',HEAD+':'+rel)
        if len(blob)!=saved['bytes'] or hashlib.sha256(blob).hexdigest()!=saved['sha256']:raise ValueError('Archive note differs')
        notes.append({'path':str(note),'relative':rel,**saved})
    if len(rows)!=126:raise ValueError('Expected exactly 126 candidates')
    previous=ROOT/'.runtime/cleanup-post7f942/preflight-9751397a1478454aa23855a75f6694f9.json'
    old=json.loads(previous.read_bytes())['protected']
    if len(old)!=8:raise ValueError('Expected protected8')
    for name,declared in old.items():
        actual=file(name)
        if actual!=declared:raise ValueError('Previous protected authority differs: '+name)
        retained.append({'path':name,**actual})
    # Bind current physical production/pilot authorities; no model/media/environment file is a cleanup target.
    pilot=ROOT/'development/jam-alt-native-clock-pilot-candidate'
    release=json.loads((pilot/'FAMILY-VERIFIED-RELEASE.json').read_bytes())
    active=[]
    for name,row in release['files'].items():
        actual=file(pilot/name)
        if (actual['bytes'],actual['sha256'])!=(row['bytes'],row['sha256']):raise ValueError('Current pilot differs: '+name)
        active.append({'path':str(pilot/name),**actual})
    active.append({'path':str(pilot/'FAMILY-VERIFIED-RELEASE.json'),**file(pilot/'FAMILY-VERIFIED-RELEASE.json')})
    native=ROOT/'.runtime/NATIVE-CLOCK-PRODUCTION-PINS.json'
    for name,row in json.loads(native.read_bytes())['external_dependencies'].items():
        actual=file(ROOT/name)
        if (actual['bytes'],actual['sha256'])!=(row['bytes'],row['sha256']):raise ValueError('Current production differs: '+name)
        active.append({'path':str(ROOT/name),**actual})
    active.append({'path':str(native),**file(native)})
    # Search active text only. Archived stages intentionally retain historical paths.
    roots=[ROOT/'src',ROOT/'scripts',ROOT/'tests',pilot]
    matches=[]
    for folder in roots:
        for path in walk(folder):
            if path.suffix not in ('.py','.json','.md'):continue
            raw=path.read_bytes()
            if any(('.runtime/'+name).encode() in raw or ('.runtime\\'+name).encode() in raw for name in STAGES):
                matches.append(path.relative_to(ROOT).as_posix())
    if matches:raise ValueError('Active code/config references stage: '+repr(matches))
    if git('rev-parse','HEAD').decode().strip()!=HEAD or git('rev-parse','origin/main').decode().strip()!=HEAD:
        raise ValueError('Refs changed during audit')
    audit={'status':'read_only_preparation_no_deletion','schema':'djai.native-clock-staging-cleanup.v1',
           'publication_commit':HEAD,'local_head_origin_match':True,'mapping_authority':{'path':str(MAPPING),**file(MAPPING)},
           'candidate_count':len(rows),'candidate_logical_bytes':sum(row['bytes'] for row in rows),
           'rows':rows,'directories_allowed_for_deletion':[],
           'archive_notes_retained':notes,'previous_protected8':retained,'current_pilot_and_production_retained':active,
           'active_reference_scan':{'roots':[str(path) for path in roots],'extensions':['.py','.json','.md'],'matches':matches},
           'deletion_blocked_until':'Parent confirms active authentic guard e8ba terminal and performs fresh per-file preflight/process observation.',
           'protected_scope':'All unlisted files, current pilot/default10 raw, NATIVE pins, recordings, annotations, models, environments, runtimes, scripts and docs retained.',
           'limitations':['Read-only working/HEAD byte equality and physical stamps are point-in-time. No deletion or directory removal occurred.',
                          'Protected8 verifies original diagnostic/acquisition metadata; it does not freshly rehash model or environment leaf bytes.',
                          'Active cloud process is known from parent. No local/cloud job was launched; root must check current use before removal.',
                          'Local HEAD/origin verified; remote publication equality is parent-provided four-head observation, not refreshed here.']}
    raw=(json.dumps(audit,indent=2)+'\n').encode();(HERE/'AUDIT.json').write_bytes(raw)
    (HERE/'ALLOWLIST.json').write_bytes((json.dumps({'status':'read_only_candidate_allowlist_not_execution_authority','publication_commit':HEAD,'audit_sha256':hashlib.sha256(raw).hexdigest(),'candidate_count':len(rows),'files':[{'path':row['original_path'],'bytes':row['bytes'],'sha256':row['sha256']} for row in rows],'directories':[]},indent=2)+'\n').encode())
    print(json.dumps({'candidate_files':len(rows),'logical_bytes':audit['candidate_logical_bytes'],'protected8':len(retained),'current_retained':len(active),'audit_sha256':hashlib.sha256(raw).hexdigest(),'active_stage_references':matches}))

if __name__=='__main__':main()
