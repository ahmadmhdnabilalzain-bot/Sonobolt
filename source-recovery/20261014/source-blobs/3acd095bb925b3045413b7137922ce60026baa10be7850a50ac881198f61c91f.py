"""Inactive metadata-only strict28 admission operator; no test/target imports."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
ROOT=Path('/workspaces/djai-engine')
TMP_ROOT=Path('/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31')
ATTEMPT='052eb446d4544c5d95280fcb2f0cb8e31'
MAX_LEAF=16*1024**2
TARGET='development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'
PINS={'inputs/ADMISSION-PROJECTION.json': {'path': 'inputs/ADMISSION-PROJECTION.json', 'bytes': 1873, 'sha256': '47ca44ec83f13c9b0d2484d70d537c275cb5627b633f908c06126e83e3f41855'}, 'inputs/BEFORE-SOURCE.json': {'path': 'inputs/BEFORE-SOURCE.json', 'bytes': 65470, 'sha256': '9ab904a8177351e1c4db50248b8acaa73dc4dcf7f0c187cb47891e67fb4dee63'}, 'inputs/CLOUD-CURRENT-EPOCH.json': {'path': 'inputs/CLOUD-CURRENT-EPOCH.json', 'bytes': 48792, 'sha256': '41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c'}, 'inputs/ORIGINAL-ASSOCIATION.json': {'path': 'inputs/ORIGINAL-ASSOCIATION.json', 'bytes': 132606, 'sha256': '3542479e67c2f701d85ac9b50ff2f30ada9bf44ee3b4bf8188eb021d79edbec0'}, 'inputs/ORIGINAL-CONTROL-MANIFEST.json': {'path': 'inputs/ORIGINAL-CONTROL-MANIFEST.json', 'bytes': 9346, 'sha256': 'fba06421e58dc10945b68a68fd1737933c41fb8861fb2c70e49ea5de706da27f'}, 'inputs/ORIGINAL-DISPATCHER.py.txt': {'path': 'inputs/ORIGINAL-DISPATCHER.py.txt', 'bytes': 9587, 'sha256': '6999317e354f2e95dc33780eecd4afe5f523f25556368958f719c8e34e19c826'}, 'inputs/ORIGINAL-QUALIFIED.json': {'path': 'inputs/ORIGINAL-QUALIFIED.json', 'bytes': 8936, 'sha256': '151e2154a094418264d35d1767af8572259883707430173d9823906810c58155'}, 'inputs/PROPOSED-ASSOCIATION.json': {'path': 'inputs/PROPOSED-ASSOCIATION.json', 'bytes': 132606, 'sha256': 'ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'}, 'CONTROL-MANIFEST.json': {'path': 'CONTROL-MANIFEST.json', 'bytes': 12361, 'sha256': '3fe32b17ae24f421117164346a5a8dfe77a2d633b9298f33c69272c9fe76807d'}}
EXPECTED=['/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/.runtime/run_guarded_check_tmp.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '-m', 'pytest', '-q', 'development/pyin-production-integration-candidate/tests/test_exact_viterbi.py', 'development/pyin-production-integration-candidate/tests/test_pitch_connection.py', 'development/pyin-production-integration-candidate/tests/test_pyin_implementation_closure.py', '--import-mode=importlib', '-p', 'no:cacheprovider', '--basetemp=/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31/pytest-workspace', '--junitxml=/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31/strict-canonical28.xml']
ENVIRONMENT={'DJAI_PYIN_CANONICAL': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': '/workspaces/djai-engine/src', 'OMP_NUM_THREADS': '2', 'MKL_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2'}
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



def load_inputs(self_name,self_bytes,self_sha256):
    require(sys.platform=='linux' and sys.version_info[:2]==(3,11),'Exact Linux Python3.11 required.')
    require(Path.cwd()==ROOT and ROOT.resolve(strict=True)==ROOT and TMP_ROOT.resolve(strict=True)==TMP_ROOT,'Exact roots/cwd required.')
    own=Path(__file__).absolute();require(own==TMP_ROOT/self_name,'Exact operator path required.')
    held={own:hold(own,(self_bytes,self_sha256))}
    for row in PINS.values():
        row_shape(row);path=relative(TMP_ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    manifest=decode(held[TMP_ROOT/'CONTROL-MANIFEST.json'][0])
    inventory=decode(held[TMP_ROOT/'inputs/BEFORE-SOURCE.json'][0])
    old=decode(held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0]);new=decode(held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json'][0])
    cloud=decode(held[TMP_ROOT/'inputs/CLOUD-CURRENT-EPOCH.json'][0])
    require(manifest['schema']=='discovery-current-strict-pyin28-launch-v1' and manifest['attempt']==ATTEMPT and manifest['metadata_root']==str(TMP_ROOT),'Exact reviewed manifest required.')
    require(manifest['mandatory_flag']=={'DJAI_PYIN_CANONICAL':'1'} and manifest['environment']['DJAI_PYIN_CANONICAL']=='1','Strict canonical flag is mandatory.')
    require(manifest['accepted_outcome']=={'passed':28,'failed':0,'errors':0,'skipped':0} and len(manifest['expected_cases'])==manifest['expected_count']==28,'No count/skip weakening.')
    require(manifest['limits']=={'available_floor_mib':256,'deadline_seconds':600,'minimum_launch_mib':1536,'process_tree_mib':3072},'Original resource caps required.')
    require(len(inventory['rows'])==inventory['row_count']==len({r['path'] for r in inventory['rows']}),'Unique current source inventory required.')
    expected=decode(encoded(old));entry=expected['production_epochs']['integrated']['files']['src/djai/automatic_analysis.py']
    entry.update(bytes=85159,sha256='2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114')
    require(expected==new,'Only reviewed integrated analysis row may change.')
    canonical={**new['production_epochs']['integrated']['files'],**new['permanent_test_epochs']['integrated']['files']}
    require(len(canonical)==242 and canonical=={r['path']:r for r in cloud['rows']},'Admission does not join actual full242 cloud epoch.')
    def membership():
        for directory,key,count in [('src/djai','production_members',116),('tests','permanent_test_members',126),('scripts','script_members',53)]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))==inventory[key] and len(inventory[key])==count,'Whole canonical/script membership changed.')
        for directory,key in [('development/pyin-production-integration-candidate/src/djai','private_source_members'),('development/pyin-production-integration-candidate/tests','private_test_members')]:
            require(sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).glob('*.py'))==inventory[key],'Whole selected private membership changed.')
    membership()
    return held,manifest,inventory,membership

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',required=True,type=int);parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--installation-bytes',required=True,type=int);parser.add_argument('--installation-sha256',required=True);args=parser.parse_args()
    held,m,inventory,membership=load_inputs('dispatch_once.py',args.self_bytes,args.self_sha256)
    require(m['parent_argv']==EXPECTED and m['environment']==ENVIRONMENT,'Exact command/environment required.')
    require(EXPECTED.count('-m')==1 and EXPECTED[EXPECTED.index('-m')+1]=='pytest' and not any(x=='-k' or x.startswith('--deselect') for x in EXPECTED),'No selection weakening.')
    for original in inventory['rows']:
        row=m['admission_after'] if original['path']==TARGET else original
        row_shape(row);path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    receipt_path=TMP_ROOT/'admission-installation/INSTALLED.json';proof=hold(receipt_path,(args.installation_bytes,args.installation_sha256));held[receipt_path]=proof
    receipt=decode(proof[0]);require(receipt['schema']=='discovery-pyin28-same-size-admission-installed-v1' and receipt['status']=='metadata_installed_strict28_pending' and receipt['attempt']==ATTEMPT,'Exact actual metadata installation receipt required.')
    require(receipt['manifest']==PINS['CONTROL-MANIFEST.json'] and receipt['installed']==m['admission_after'],'Receipt/admission association differs.')
    require(receipt['edit_mode']=='serialized_same_size_original_fd_not_atomic' and receipt['atomic'] is False and receipt['workspace_stage_created'] is False and receipt['length_unchanged']==receipt['bytes_written']==132606 and receipt['serialized_no_jobs_asserted'] is True,'Exact serialized original-FD receipt required.')
    require(receipt['original']['physical'][:5]==receipt['published']['physical'][:5] and receipt['original']['parents']==receipt['published']['parents'],'Original same-size owner/ancestors were not retained.')
    target=ROOT/TARGET;require(receipt['published']['path']==str(target) and receipt['published']['physical']==list(held[target][1]) and receipt['published']['parents']==[list(x) for x in held[target][2]],'Original installed admission owner changed.')
    backup=receipt['backup'];backup_path=TMP_ROOT/'admission-installation/ORIGINAL-ASSOCIATION.json';require(backup['path']==str(backup_path),'Exact backup path required.')
    backup_proof=hold(backup_path,(m['admission_before']['bytes'],m['admission_before']['sha256']));held[backup_path]=backup_proof
    require(backup['physical']==list(backup_proof[1]) and backup['parents']==[list(x) for x in backup_proof[2]],'Original backup owner changed.')
    basetemp=TMP_ROOT/'pytest-workspace';junit=TMP_ROOT/'strict-canonical28.xml';reservation=TMP_ROOT/'DISPATCH.json'
    require(m['basetemp']==str(basetemp) and m['junit']==str(junit),'Exact fresh TMP outputs required.')
    require(not any(os.path.lexists(p) for p in (basetemp,junit,reservation)),'One-use dispatch/output already exists.')
    output_parents=ancestry(reservation);membership();reprove(held,{})
    env=dict(os.environ)
    for key in list(env):
        if key.startswith(('PYTHON','PYTEST','DJAI_','NUMBA_')):env.pop(key)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','LD_AUDIT'):env.pop(key,None)
    env.update(ENVIRONMENT)
    record={'status':'reserved_before_guard_dispatch','attempt':ATTEMPT,'argv':EXPECTED,'environment':ENVIRONMENT,
            'manifest':PINS['CONTROL-MANIFEST.json'],'installation_receipt':{'path':str(receipt_path),'bytes':len(proof[0]),'sha256':identity(proof[0])[1]},
            'expected_count':28,'skips_allowed':0,'activation':False,'result_earned':False}
    reserved=owned_write(reservation,encoded(record),output_parents);held[reservation]=reserved
    print(json.dumps({'argv':EXPECTED,'environment':ENVIRONMENT,'expected_count':28,'skips_allowed':0,'source_admission':m['admission_after']}),flush=True)
    membership();reprove(held,{})
    require(ancestry(reservation)==output_parents and not os.path.lexists(basetemp) and not os.path.lexists(junit),'Fresh output authority changed.')
    os.execvpe(EXPECTED[0],EXPECTED,env)
if __name__=='__main__':main()
