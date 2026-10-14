"""Root-only terminal metadata export. No project imports, media reads or jobs.

This tool does not qualify a public control. It preserves literal terminal
guard/JUnit and finite original pytest case metadata for independent review.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import re
import signal
import stat
import time
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path('/workspaces/djai-engine')
FAMILY = 'development/original-source-local-tempo-public-candidate'
FREEZE = ROOT / FAMILY / 'SOURCE-SUCCESSOR-FREEZE.json'
FREEZE_BYTES = 63326
FREEZE_SHA = '2cf5b20d1a6e6cbc7694de57f95ad201f6be196e92ab82f15f8250bf3bdb7754'
LEAF = 16 * 1024**2
TOTAL = 64 * 1024**2
MAX_FILES = 2000
MAX_ENTRIES = 10000
DEADLINE = 300
PRUNE = {'sources', 'frozen-source', 'private-source', '__pycache__', '.git'}
KNOWN_LOGS = {'cli-error.log', 'worker.log'}
CASE_PATTERN = r'(?:/tmp|/workspaces/djai-engine/\.runtime/temp)/pytest-of-[A-Za-z0-9_-]+/pytest-[0-9]+/test_[A-Za-z0-9_-]+'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, allow_nan=False, indent=2)+'\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def physical(value):
    return [value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns]


def parents(path):
    require(path.is_absolute() and '..' not in path.parts and path.resolve()==path,
            'Aliased or relative metadata path.')
    rows=[]
    for parent in reversed(path.parents):
        value=parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode),
                'Metadata ancestor is not an original regular directory.')
        rows.append([str(parent), value.st_dev, value.st_ino, value.st_mode])
    return rows


def read(path, expected=None, cap=LEAF):
    ancestry=parents(path); before=path.lstat()
    require(stat.S_ISREG(before.st_mode) and not stat.S_ISLNK(before.st_mode)
            and before.st_nlink==1 and before.st_size<=cap, 'Invalid metadata leaf or cap exceeded: '+str(path))
    fd=os.open(path, os.O_RDONLY | getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as stream:
        require(physical(os.fstat(stream.fileno()))[:6]==physical(before)[:6], 'Metadata FD/path mismatch.')
        raw=stream.read(cap+1)
        require(physical(os.fstat(stream.fileno()))[:6]==physical(before)[:6], 'Metadata FD changed during read.')
    require(len(raw)==before.st_size and len(raw)<=cap and physical(path.lstat())==physical(before)
            and parents(path)==ancestry, 'Metadata original changed during read.')
    row={'path':str(path),'bytes':len(raw),'sha256':digest(raw),
         'physical':physical(before),'ancestors':ancestry}
    if expected is not None:
        require(all(row[k]==expected[k] for k in ('path','bytes','sha256')), 'Metadata byte identity differs.')
        if 'physical' in expected:
            require(row==expected, 'Original retained metadata stamp changed.')
    return raw,row


def inventory(case):
    require(re.fullmatch(CASE_PATTERN,str(case)),
        'Case root must be one explicit original pytest tmp_path, not a broad directory.')
    ancestry=parents(case/'_not_read'); root_stat=case.lstat()
    require(stat.S_ISDIR(root_stat.st_mode), 'Case directory is not regular.')
    rows=[]; skipped=[]; entries=0; directories=[]
    stack=[case]
    while stack:
        folder=stack.pop(); stamp=folder.lstat()
        require(stat.S_ISDIR(stamp.st_mode) and not stat.S_ISLNK(stamp.st_mode), 'Symlink in case catalog.')
        directories.append([str(folder),stamp.st_dev,stamp.st_ino,stamp.st_mode])
        with os.scandir(folder) as iterator:
            children=sorted(iterator,key=lambda item:item.name)
        for entry in children:
            entries+=1;require(entries<=MAX_ENTRIES,'Case catalog exceeds finite entry limit.')
            path=Path(entry.path);value=path.lstat(); relative=path.relative_to(case)
            require(not stat.S_ISLNK(value.st_mode), 'Symlink in case metadata tree.')
            if stat.S_ISDIR(value.st_mode):
                if entry.name in PRUNE:
                    skipped.append({'path':str(path),'reason':'source/media directory excluded'})
                else: stack.append(path)
            elif stat.S_ISREG(value.st_mode):
                if path.suffix in {'.json','.xml','.txt'} or path.name in KNOWN_LOGS:
                    rows.append(path)
                    require(len(rows)<=MAX_FILES-5,'Metadata file count exceeds limit.')
                else:
                    skipped.append({'path':str(path),'reason':'extension excluded; bytes not opened'})
            else: raise ValueError('Nonregular case entry.')
    require(parents(case/'_not_read')==ancestry and
            physical(case.lstat())[:3]==physical(root_stat)[:3], 'Case root was replaced.')
    return sorted(rows),skipped,sorted(directories)


def derive_case(xml, explicit):
    # Read only XML failure/error text; no arbitrary path discovered from stdout.
    texts='\n'.join((node.text or '') for node in xml.iter() if node.tag in {'failure','error'})
    found=sorted(set(re.findall(CASE_PATTERN,texts)))
    if explicit:
        case=Path(explicit)
        require(not found or str(case) in found,'Explicit case does not match original JUnit failure path.')
        return case,'root_explicit_observed_tmp_path'
    require(len(found)==1,'JUnit does not identify one case; root must supply --tmp-path.')
    return Path(found[0]),'original_junit_failure_text'


def main():
    started=time.monotonic()
    signal.signal(signal.SIGALRM,lambda *_: (_ for _ in ()).throw(TimeoutError('Metadata collector300s expired.')))
    signal.alarm(DEADLINE)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guard-result',required=True)
    parser.add_argument('--guard-sha256',required=True)
    parser.add_argument('--junit',required=True)
    parser.add_argument('--junit-sha256',required=True)
    parser.add_argument('--tmp-path')
    parser.add_argument('--output',required=True)
    args=parser.parse_args()
    self_raw,self_row=read(Path(__file__).resolve())
    raw,freeze_row=read(FREEZE)
    require(len(raw)==FREEZE_BYTES and digest(raw)==FREEZE_SHA,'Held335 source freeze changed.')
    freeze=json.loads(raw); source_rows=freeze['files']+freeze['external_files']
    require(len(source_rows)==335,'Source335 membership changed.')
    # Hash the finite declared source closure without importing it or archives.
    source_proofs=[]
    for row in source_rows:
        path=ROOT/row['path'];_,proof=read(path,dict(row,path=str(path)))
        source_proofs.append(proof)
    origin=json.loads(read(ROOT/FAMILY/'SOURCE-ORIGIN.json')[0])
    def verify_membership():
        require(sorted(str(p.relative_to(ROOT)).replace('\\','/') for p in (ROOT/'src/djai').rglob('*.py'))
                ==sorted(origin['production_source_members']), 'Canonical114 membership differs.')
        require(sorted(str(p.relative_to(ROOT)).replace('\\','/') for p in (ROOT/'tests').rglob('*.py'))
                ==sorted(origin['permanent_test_members']), 'Permanent125 membership differs.')
    verify_membership()
    guard_path=Path(args.guard_result); junit_path=Path(args.junit)
    require(guard_path.is_relative_to(ROOT/'.runtime') and guard_path.name=='result.json', 'Guard path outside runtime result.')
    require(junit_path.is_relative_to(ROOT/'.runtime') and junit_path.suffix=='.xml','JUnit path outside runtime XML.')
    guard_raw,guard_row=read(guard_path); junit_raw,junit_row=read(junit_path)
    require(digest(guard_raw)==args.guard_sha256 and digest(junit_raw)==args.junit_sha256,'Root original guard/JUnit pins differ.')
    guard=json.loads(guard_raw); xml=ET.fromstring(junit_raw)
    require(guard['status'] in {'complete','failed'} and guard.get('returncode') is not None,
            'Guard is not terminal.')
    require(guard['output_directory']==str(guard_path.parent),'Guard output directory differs.')
    require(guard['limits']=={'process_tree_mib':3072,'available_floor_mib':256,
            'deadline_seconds':600,'minimum_launch_mib':1536},'Original public guard caps differ.')
    scopes=json.loads(read(ROOT/FAMILY/'CONTROL-MANIFEST.json')[0])['scopes'][1:]
    selected=[scope for scope in scopes if scope['child_argv']==guard['command']]
    require(len(selected)==1 and len(list(xml.iter('testcase')))==1,'Guard is not one declared public control.')
    case,case_authority=derive_case(xml,args.tmp_path)
    selected_paths,skipped,tree=inventory(case)
    original_paths=[guard_path,guard_path.parent/'stdout.txt',guard_path.parent/'stderr.txt',junit_path]
    files=[];buffers=[];total=0
    for i,path in enumerate(original_paths+selected_paths):
        raw,row=read(path);total+=len(raw)
        require(total<=TOTAL and i<MAX_FILES-1,'Metadata aggregate limit exceeded.')
        if i<4: name='guard/'+['result.json','stdout.txt','stderr.txt','tests.xml'][i]
        else:
            name='case/'+path.relative_to(case).as_posix()
            if path.suffix=='.log':name+='.txt' # exact original text, never decoded/reformatted
        row['archive_name']=name;files.append(row);buffers.append(raw)
    require(len({row['archive_name'] for row in files})==len(files),
            'Metadata ZIP names collide after known-log suffix mapping.')
    stream_associations={}
    for key,index in [('stdout_sha256',1),('stderr_sha256',2)]:
        if key in guard:
            require(guard[key]==files[index]['sha256'],'Original recorded guard stream digest differs.')
            stream_associations[key]={'association':'original_guard_recorded_sha_validated',
                                      'recorded_sha256':guard[key]}
        else:
            require(guard['status']=='failed','Completed guard must retain original stream hash fields.')
            stream_associations[key]={'association':'absent_in_original_failed_guard',
                'recorded_sha256':None,
                'observed_at_collection_reference':{k:files[index][k] for k in
                    ('path','bytes','sha256','physical','ancestors')},
                'scope':'Current original-path buffer proof; not a guard-recorded digest or during-execution proof.'}
    if guard['status']=='complete':
        require(guard.get('source_inventory_unchanged') is True,
                'Completed guard must report original canonical post-inventory proof.')
    if 'source_inventory_unchanged' in guard:
        require(type(guard['source_inventory_unchanged']) is bool,'Malformed original source-inventory field.')
    cases=[{'classname':c.get('classname'),'name':c.get('name'),
            'failed':c.find('failure') is not None,'error':c.find('error') is not None,
            'skipped':c.find('skipped') is not None} for c in xml.iter('testcase')]
    require([(c['classname'],c['name']) for c in cases]==[(r['classname'],r['name'])
            for r in selected[0]['junit_identities']],'Original JUnit case differs.')
    manifest={'schema':'original-local-tempo335-terminal-metadata-export-v1',
        'scope':'Literal metadata only; no public/music/P23 acceptance claim.',
        'guard_status':guard['status'],'guard_returncode':guard['returncode'],
        'original_guard_stream_associations':stream_associations,
        'original_guard_source_inventory_field':{'present':'source_inventory_unchanged' in guard,
            'value':guard.get('source_inventory_unchanged'),
            'scope':'Literal original guard claim only; absence is not true.'},
        'current_collection_source_scope':'Held335 and canonical114/test125 proven before/after collection only; not evidence that failed guard performed its post-inventory check.',
        'source_freeze':freeze_row,'collector':self_row,'case_root':str(case),
        'case_root_authority':case_authority,'cases':cases,'files':files,
        'excluded_unopened':skipped,'total_original_bytes':total,
        'limits':{'seconds':300,'total_bytes':TOTAL,'leaf_bytes':LEAF,'files':MAX_FILES},
        'log_names':'Known original .log text preserved with .txt archive suffix; original path retained.'}
    manifest_raw=encoded(manifest);require(total+len(manifest_raw)<=TOTAL,'Manifest exceeds total allowance.')
    output=Path(args.output)
    require(output.is_relative_to(ROOT/'.runtime/cloud-reports') and output.suffix=='.zip','Output outside new runtime ZIP.')
    output_parents=parents(output);owner=None
    try:
        fd=os.open(output,os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600)
        with os.fdopen(fd,'wb') as stream:
            owner=physical(os.fstat(stream.fileno()))[:4]
            with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
                archive.writestr('MANIFEST.json',manifest_raw)
                for row,raw in zip(files,buffers):archive.writestr(row['archive_name'],raw)
            stream.flush();os.fsync(stream.fileno())
            require(physical(os.fstat(stream.fileno()))[:4]==owner,'Original ZIP FD changed.')
        zip_raw,zip_row=read(output,cap=TOTAL)
        require(zip_row['physical'][:4]==owner and zip_row['ancestors']==output_parents,'ZIP original owner changed.')
        expected_payloads=[('MANIFEST.json',manifest_raw)]+[
            (row['archive_name'],raw) for row,raw in zip(files,buffers)]
        with zipfile.ZipFile(io.BytesIO(zip_raw),'r') as archive:
            require(archive.namelist()==[name for name,_ in expected_payloads],
                    'Original ZIP member names/order differ from held export.')
            for item,(name,raw) in zip(archive.infolist(),expected_payloads):
                require(item.file_size==len(raw) and not item.flag_bits&1,
                        'Original ZIP member size/encryption differs.')
                payload=archive.read(name) # bounded known sizes; validates original CRC
                require(len(payload)==len(raw) and digest(payload)==digest(raw),
                        'Original ZIP member bytes differ from held metadata.')
        for proof in source_proofs+[self_row,freeze_row]:read(Path(proof['path']),proof)
        verify_membership()
        for row in files:read(Path(row['path']),{k:v for k,v in row.items() if k!='archive_name'})
        require(inventory(case)==(selected_paths,skipped,tree),'Case metadata membership changed during export.')
        read(output,zip_row,cap=TOTAL)
        require(time.monotonic()-started<DEADLINE,'Metadata deadline expired before terminal footer.')
        print(json.dumps({'metadata_export_complete':True,'output_reference':zip_row,
            'manifest_sha256':digest(manifest_raw),'metadata_files':len(files),
            'elapsed_seconds':time.monotonic()-started,'no_media_opened':True},sort_keys=True))
    except BaseException:
        if owner is not None:
            try:
                if parents(output)==output_parents and physical(output.lstat())[:4]==owner:output.unlink()
            except (OSError,ValueError):pass
        raise
    finally:signal.alarm(0)


if __name__=='__main__':
    main()
