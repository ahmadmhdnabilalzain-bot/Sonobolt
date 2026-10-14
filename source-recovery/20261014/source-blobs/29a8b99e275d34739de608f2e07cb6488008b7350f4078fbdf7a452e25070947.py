"""Root-only exact six cloud source synchronization; metadata only, no tests/imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
ROOT = Path('/workspaces/djai-engine')
TMP_ROOT = Path('/tmp/djai-full-repair-six-sync-db51107be7884df188d8a76abecd15f5')
ATTEMPT = 'db51107be7884df188d8a76abecd15f5'
PLAN = {'path': 'inputs/INSTALLATION-MANIFEST.json', 'bytes': 4816, 'sha256': 'c38bf0fc0b2b618ff6d03d2fcae86995a13f6a201287811fe665768e37c46c8c'}
TARGETS = ('.github/workflows/verify.yml', 'development/ci-arabic-stems25-current-candidate/conftest.py', 'development/structure-v3-forward-candidate/test_stem_admission.py', 'development/spleeter-stem-only-bootstrap-candidate/frozen-before-bootstrap-repair.py', 'development/structure-v3-forward-candidate/frozen-before-portability-test_stem_admission.py', 'development/structure-v3-forward-candidate/test_receipt_portability.py')
MAX_LEAF = 16*1024**2

def require(condition, message):
    if not condition:
        raise ValueError(message)
def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()
def identity(body):
    return len(body), hashlib.sha256(body).hexdigest()
def fields(item):
    return (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
            item.st_size, item.st_mtime_ns, item.st_ctime_ns)
def ancestry(path):
    rows = []
    for parent in path.parents:
        item = parent.lstat()
        require(stat.S_ISDIR(item.st_mode) and not parent.is_symlink()
                and parent.resolve(strict=True) == parent, 'Indirect ancestor.')
        rows.append((str(parent), item.st_dev, item.st_ino, item.st_mode))
    return tuple(rows)
def hold(path, expected=None):
    parents = ancestry(path)
    first = fields(path.lstat())
    require(path.is_absolute() and path.resolve(strict=True) == path
            and not path.is_symlink() and stat.S_ISREG(first[2]) and first[3] == 1
            and 0 <= first[4] <= MAX_LEAF, 'Original bounded single-link leaf required.')
    with path.open('rb') as stream:
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'Original FD differs.')
        body = stream.read(first[4]+1)
        require(fields(os.fstat(stream.fileno()))[:6] == first[:6], 'FD changed while reading.')
    require(len(body) == first[4] and fields(path.lstat()) == first
            and ancestry(path) == parents, 'Original leaf/ancestors changed while reading.')
    if expected is not None:
        require(identity(body) == expected, 'Original bytes differ from exact pin.')
    return body, first, parents
def relative(root, spelling):
    require(type(spelling) is str and spelling, 'Explicit relative spelling required.')
    path = PurePosixPath(spelling)
    require(not path.is_absolute() and '..' not in path.parts and '\\' not in spelling
            and ':' not in spelling and str(path) == spelling, 'Unsafe proposal path.')
    return root.joinpath(*path.parts)
def decode(body):
    value = json.loads(body, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    encoded(value)
    return value
def row_shape(row):
    require(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
            and type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_LEAF
            and type(row['sha256']) is str and re.fullmatch('[0-9a-f]{64}', row['sha256']),
            'Malformed original byte identity.')
def reprove(held, replacements):
    for path, original in held.items():
        expected = replacements.get(path, original)
        require(hold(path) == expected, 'Original authority changed: '+str(path))
def owned_write(path, body, parents):
    require(ancestry(path) == parents, 'Owned writer ancestor changed.')
    owner = None
    try:
        with path.open('xb') as stream:
            initial = fields(os.fstat(stream.fileno()))
            owner = initial[:4]
            require(stat.S_ISREG(owner[2]) and owner[3] == 1
                    and fields(path.lstat()) == initial and ancestry(path) == parents,
                    'Original writer/path differ.')
            stream.write(body); stream.flush(); os.fsync(stream.fileno())
            written = fields(os.fstat(stream.fileno()))
            require(written[:4] == owner and fields(path.lstat()) == written
                    and ancestry(path) == parents, 'Original writer changed after flush.')
            proof = hold(path, identity(body))
            require(proof[1][:6] == written[:6] and proof[2] == parents
                    and fields(os.fstat(stream.fileno()))[:6] == written[:6],
                    'Readback adopted a different original writer.')
        require(hold(path) == proof, 'Original writer changed at close.')
        return proof
    except BaseException:
        if owner is not None:
            remove_owned(path, owner, parents)
        raise
def remove_owned(path, owner, parents):
    try:
        if fields(path.lstat())[:4] == owner and ancestry(path) == parents:
            path.unlink()
    except (OSError, ValueError):
        pass

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--self-bytes',required=True,type=int)
    parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    require(sys.version_info[:2]==(3,11),'Reviewed Python3.11 required.')
    require(Path.cwd()==ROOT and ROOT.resolve(strict=True)==ROOT and TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Exact workspace and fixed TMP root required.')
    own=Path(__file__).absolute();require(own==TMP_ROOT/'install_once.py','Exact installer path required.')
    held={own:hold(own,(args.self_bytes,args.self_sha256))}
    def retain(path,row):
        row_shape(row);proof=hold(path,(row['bytes'],row['sha256']))
        if path in held:require(held[path]==proof,'Original authority differs from first capture.')
        else:held[path]=proof
        return proof
    planpath=relative(TMP_ROOT,PLAN['path']);plan=decode(retain(planpath,PLAN)[0])
    require(plan['schema']=='full-repair-six-cloud-sync-installation-v1' and plan['status']=='source_only_root_cloud_sync_not_invoked'
            and plan['attempt']==ATTEMPT and plan['workspace_root']==str(ROOT) and plan['metadata_root']==str(TMP_ROOT)
            and [e['target'] for e in plan['entries']]==list(TARGETS),'Exact six-target plan differs.')
    expected_ref=plan['expected_source'];require(expected_ref['path']=='inputs/EXPECTED-SOURCE.json','Fixed expected source path required.')
    expected=decode(retain(relative(TMP_ROOT,expected_ref['path']),expected_ref)[0])
    require(expected['schema']=='full-repair-six-sync-expected-source-v1'
            and expected['counts']=={'rows':494,'production':116,'permanent':126,'candidate_python':248},'Exact expected source scope differs.')
    rows=expected['source_rows'];require(len(rows)==len({x['path'] for x in rows})==494,'Complete unique494 rows required.')
    mapping={x['path']:x for x in rows}
    source=expected['production_members'];tests=expected['permanent_python_members'];candidates=expected['candidate_python_members'];scopes=expected['candidate_source_scopes']
    require(len(source)==116 and len(tests)==126 and len(candidates)==248 and len(scopes)==39
            and source==sorted(set(source)) and tests==sorted(set(tests)) and candidates==sorted(set(candidates))
            and set(mapping)==set(source+tests+candidates+['.github/workflows/verify.yml','.runtime/run_guarded_check_tmp.py','pyproject.toml','development/ci-selector-stems25-current-candidate/CURRENT-SOURCE-ORIGIN.json']), 'Complete declared memberships differ.')
    bytarget={e['target']:e for e in plan['entries']};missing=set();absence_parents={};before={};payloads={}
    for i,e in enumerate(plan['entries']):
        require(e['target'] not in set(source+tests) and e['after']==mapping[e['target']], 'Target is outside permitted six fixture/workflow leaves.')
        require(e['payload']['path']=='payload/%02d.txt'%i,'Exact payload path required.')
        row_shape(e['after']);row_shape(e['payload'])
        require((e['payload']['bytes'],e['payload']['sha256'])==(e['after']['bytes'],e['after']['sha256']),'Payload association differs.')
        target=relative(ROOT,e['target']);payloads[target]=retain(relative(TMP_ROOT,e['payload']['path']),e['payload'])
        if i<3:
            require(e['kind']=='existing' and e['before']['path']==e['target'],'Original predecessor required.')
            before[target]=retain(target,e['before'])
        else:
            require(e['kind']=='absent' and e['before'] is None,'Explicit original absence required.')
            absence_parents[target]=ancestry(target);require(not os.path.lexists(target),'New source leaf already exists.')
            missing.add(e['target'])
    for row in rows:
        row_shape(row);name=row['path'];target=relative(ROOT,name)
        if name in missing:continue
        if name in bytarget:continue
        retain(target,row)
    originals={p:v for p,v in held.items()};published={};backups={};stages={};released_stages={}
    def membership():
        require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').rglob('*.py'))==source
                and sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py'))==tests,'Canonical116/126 membership changed.')
        actual=sorted(set(p.relative_to(ROOT).as_posix() for spelling in scopes for p in relative(ROOT,spelling).rglob('*.py')))
        still_missing={name for name in missing if relative(ROOT,name) not in published}
        require(actual==[name for name in candidates if name not in still_missing], 'Selected candidate Python membership changed.')
        for target,parents in absence_parents.items():
            require(ancestry(target)==parents,'Original absent leaf ancestors changed.')
            if target not in published:require(not os.path.lexists(target),'Foreign source at originally absent leaf.')
    def original_proofs():
        reprove(originals,published);reprove(backups,{});reprove(published,{})
        for target,(stage,proof) in stages.items():require(hold(stage)==proof,'Original stage changed.')
        membership()
        for stage,proof in released_stages.items():
            require(not os.path.lexists(stage) and ancestry(stage)==proof[2], 'Released original temporary stage absence changed.')
    original_proofs()
    folder=TMP_ROOT/('attempt-'+ATTEMPT);pa=ancestry(folder);require(not os.path.lexists(folder),'One-use attempt already exists.');folder.mkdir()
    owner=(folder.lstat().st_dev,folder.lstat().st_ino,folder.lstat().st_mode)
    def final_proof():
        s=folder.lstat();require((s.st_dev,s.st_ino,s.st_mode)==owner and ancestry(folder)==pa and folder.resolve(strict=True)==folder,'Original attempt changed.')
        original_proofs()
    receipt=None;records=[]
    try:
        final_proof()
        # All three original predecessor backups before any of six stages.
        for i,e in enumerate(plan['entries'][:3]):
            target=relative(ROOT,e['target']);backup=folder/('%02d-original.txt'%i)
            backups[backup]=owned_write(backup,before[target][0],ancestry(backup))
        require(len(backups)==3,'All three backups required before stages.');final_proof()
        for i,e in enumerate(plan['entries']):
            target=relative(ROOT,e['target']);stage=target.with_name(target.name+'.full-repair-six-'+ATTEMPT+'.tmp')
            require(not os.path.lexists(stage),'Stage collision.')
            stages[target]=(stage,owned_write(stage,payloads[target][0],ancestry(target)))
        require(len(stages)==6,'All six stages required before publication.');final_proof()
        for e in plan['entries']:
            target=relative(ROOT,e['target']);stage,stageproof=stages[target];final_proof()
            if e['kind']=='existing':
                require(hold(target)==before[target] and ancestry(target)==stageproof[2],'Original predecessor changed.')
                os.replace(stage,target);installed=hold(target,(e['after']['bytes'],e['after']['sha256']))
                require(installed[1][:6]==stageproof[1][:6] and installed[2]==stageproof[2],'Installed leaf differs from original stage.')
                del stages[target]
            else:
                require(not os.path.lexists(target) and ancestry(target)==absence_parents[target],'Original absence lost before exclusive publication.')
                installed=owned_write(target,stageproof[0],absence_parents[target])
                require(identity(installed[0])==(e['after']['bytes'],e['after']['sha256']),'New original writer differs from staged bytes.')
                # Hold the three original new-leaf stage proofs through all six publications.
            published[target]=installed
            records.append({'identity':e['after'],'kind':e['kind'],'original_predecessor':{'physical':before[target][1],'parents':before[target][2]} if target in before else None,'original_absence_parents':absence_parents.get(target),'original_stage':{'path':str(stage),'physical':stageproof[1],'parents':stageproof[2]},'published_owner':{'physical':installed[1],'parents':installed[2]}})
            final_proof()
        require(len(published)==6,'All six original successors required.')
        for row in rows:require(identity(hold(relative(ROOT,row['path']))[0])==(row['bytes'],row['sha256']),'Terminal full494 after bytes differ.')
        final_proof()
        require(len(stages)==3 and all(target in absence_parents for target in stages), 'Only three original new-leaf stage copies may be released.')
        for target,(stage,proof) in list(stages.items()):
            final_proof()
            require(target in published and hold(target)==published[target] and hold(stage)==proof, 'Original published target or temporary stage changed before release.')
            remove_owned(stage,proof[1][:4],proof[2])
            require(not os.path.lexists(stage) and ancestry(stage)==proof[2], 'Original stage release did not complete; preserve foreign or changed leaf.')
            released_stages[stage]=proof
            del stages[target]
            final_proof()
        require(len(released_stages)==3 and not stages, 'All three original unused stages must be released before success.')
        final_proof()
        value={'schema':'full-repair-six-cloud-sync-installation-receipt-v1','status':'six_sources_synchronized_diagnostic_not_executed','attempt':ATTEMPT,'installation_manifest':PLAN,'expected_source':expected_ref,'published':records,'backups':[{'path':str(p),'bytes':len(v[0]),'sha256':identity(v[0])[1],'physical':v[1],'parents':v[2]} for p,v in backups.items()],'released_original_new_leaf_stages':[{'path':str(p),'bytes':len(v[0]),'sha256':identity(v[0])[1],'physical':v[1],'parents':v[2],'absence_confirmed':True} for p,v in released_stages.items()],'after_source_rows':494,'production_sources':116,'permanent_python':126,'selected_candidate_python':248,'original_predecessors':3,'original_absences':3,'tests_executed':False,'production_tests_changed':False,'limits_changed':False,'Git_publication':False,'CI_acceptance':False,'serialized_owner_checks_not_kernel_CAS':True}
        out=folder/'INSTALLED.json';receipt=(out,owned_write(out,encoded(value),ancestry(out)))
        final_proof();require(hold(receipt[0])==receipt[1],'Original receipt changed.')
        print(json.dumps({'receipt':str(out),'bytes':len(receipt[1][0]),'sha256':identity(receipt[1][0])[1],'published':6}),flush=True)
        final_proof();require(hold(receipt[0])==receipt[1],'Original receipt changed after footer.')
    except BaseException:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        # Preserve originals/backups/stages/partial publications and all foreign leaves.
        raise

if __name__=='__main__':main()
