from pathlib import Path,PurePosixPath
import hashlib,json,os,re,stat,sys,zipfile
MAX_LEAF=16*1024**2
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


BASE=Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79')
ZIP=Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79-source.zip')
ROWS=json.loads('[{"bytes": 4380, "path": "SOURCE-FREEZE.json", "sha256": "5b52da69fb0a4b9dc38a6f7253c0df347b7b0e43e1f3d9d69e209a39fcbe513a"}, {"bytes": 4703, "path": "controls/CONTROL-MANIFEST.json", "sha256": "f77a7bc7021744395276ebd1048ec910b942e070857aa77d0bead4620114cb0f"}, {"bytes": 938, "path": "controls/README.md", "sha256": "87f6f691acd5d197de161ba26335f0f8f5b6de37fb9122fc8744f07d140d8d10"}, {"bytes": 1835, "path": "controls/SOURCE-FREEZE.json", "sha256": "6b5177488aecf86cbe5023aba7c81db73f83b01118d926ca02cf195692e8e444"}, {"bytes": 18296, "path": "controls/test_discovery_proof_reuse.py", "sha256": "22dab223eeb7e0a492455d5232ca8aa03407c98722caff5e7ca7deb985575bba"}, {"bytes": 1772, "path": "inputs/EPOCH-CONTRACT.json", "sha256": "543f7ca23314282b2c3f7ace630a035beb525d2a2bd99d53cddc2334d1909502"}, {"bytes": 3358, "path": "inputs/INSTALLATION-MANIFEST.json", "sha256": "5a86bf5bf518b5a850375dc3781d94790b660493e637ff3296fce4df23927656"}, {"bytes": 3398, "path": "inputs/SOURCE-PROPOSAL.json", "sha256": "60af7761ba479394d37a8c89d07cb226e806423ccab220a3ef612938524eaabe"}, {"bytes": 17297, "path": "inputs/prior/ORIGINAL-CONTROLS.py.txt", "sha256": "fe0cd7bdac431e22af13eccff2abbb5f1017bcd4947747f5df5d378b31d7d755"}, {"bytes": 16392, "path": "inputs/prior/ORIGINAL-INSTALLER.py.txt", "sha256": "831761dde30b085e9e916d921d68292b3f7b1e6f3f640f91e714255236225d7e"}, {"bytes": 18267, "path": "inputs/prior/PLAN.json", "sha256": "7d8bab28a454f4d4f7df7d7c56113f91c9447e3bdeba0880345e3b8b9c368a0d"}, {"bytes": 14929, "path": "inputs/prior/PRIVATE-CONTROLS.py.txt", "sha256": "74b093031f0b096897e5dfed47ca8ef769e74da173828990b237037bd6bd53b4"}, {"bytes": 9498, "path": "inputs/prior/PRIVATE-QUALIFIED.json", "sha256": "cb1c241995e91f63e29c97aa158f7299e1d35012164a5d4c908e4873c515ea96"}, {"bytes": 52421, "path": "inputs/prior/PRIVATE-SOURCE-FREEZE.json", "sha256": "10312bd4ae8818616d6b448d8b5a0716f13c16a63991671bdd1526112a517587"}, {"bytes": 4059, "path": "inputs/prior/RETENTION-SOURCE-REVIEW.json", "sha256": "7172563da45af6e228addd1b3b56b83c15f5b2fd2809fad9374aeba6778224a1"}, {"bytes": 20803, "path": "install_once.py", "sha256": "02aac56bf9651be8291a4ded7ad91d8a72aee5a633774e80dfa13cda6aede461"}]')
require(sys.version_info[:2]==(3,11),'Exact Python3.11 required.')
archive=hold(ZIP,(62496,'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e'))
require(not os.path.lexists(BASE),'One-use metadata root exists.')
BASE.mkdir();require(BASE.resolve(strict=True)==BASE,'Metadata root is indirect.')
held={ZIP:archive};outputs={}
with zipfile.ZipFile(ZIP) as opened:
 infos=opened.infolist();require(len(infos)==16 and len({x.filename for x in infos})==16,'Exact sixteen members required.')
 require({x.filename for x in infos}=={x['path'] for x in ROWS},'Transfer inventory differs.')
 require(opened.testzip() is None,'Archive CRC failure.')
 for row in ROWS:
  path=relative(BASE,row['path']);info=opened.getinfo(row['path'])
  require(not info.is_dir() and info.file_size==row['bytes'] and info.file_size<=MAX_LEAF,'Transfer member length differs.')
  raw=opened.read(info);require(identity(raw)==(row['bytes'],row['sha256']),'Transfer exact bytes differ.')
  path.parent.mkdir(parents=True,exist_ok=True)
  outputs[path]=owned_write(path,raw,ancestry(path))
require(sorted(p.relative_to(BASE).as_posix() for p in BASE.rglob('*') if p.is_file())==sorted(x['path'] for x in ROWS),'Published metadata membership differs.')
reprove(held,{});reprove(outputs,{})
print(json.dumps({'status':'created_exact_sixteen_metadata_files','metadata_root':str(BASE),'workspace_mutations':0,'tests_executed':False}),flush=True)
reprove(held,{});reprove(outputs,{})
