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


BASE=Path('/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31')
ZIP=Path('/tmp/djai-discovery-pyin28-052eb446d4544c5d95280fcb2f0cb8e31-source.zip')
ROWS=json.loads('[{"bytes": 12361, "path": "CONTROL-MANIFEST.json", "sha256": "3fe32b17ae24f421117164346a5a8dfe77a2d633b9298f33c69272c9fe76807d"}, {"bytes": 2085, "path": "SOURCE-FREEZE.json", "sha256": "baf87cea5a3a113ffc3dc8769dd68e21d40c047df7037a9fd295435d7ff63d6d"}, {"bytes": 14518, "path": "dispatch_once.py", "sha256": "3acd095bb925b3045413b7137922ce60026baa10be7850a50ac881198f61c91f"}, {"bytes": 1873, "path": "inputs/ADMISSION-PROJECTION.json", "sha256": "47ca44ec83f13c9b0d2484d70d537c275cb5627b633f908c06126e83e3f41855"}, {"bytes": 65470, "path": "inputs/BEFORE-SOURCE.json", "sha256": "9ab904a8177351e1c4db50248b8acaa73dc4dcf7f0c187cb47891e67fb4dee63"}, {"bytes": 48792, "path": "inputs/CLOUD-CURRENT-EPOCH.json", "sha256": "41be87c0313f48178f4980dd41acf241b84c66cc316bc227912f6feb7e61057c"}, {"bytes": 132606, "path": "inputs/ORIGINAL-ASSOCIATION.json", "sha256": "3542479e67c2f701d85ac9b50ff2f30ada9bf44ee3b4bf8188eb021d79edbec0"}, {"bytes": 9346, "path": "inputs/ORIGINAL-CONTROL-MANIFEST.json", "sha256": "fba06421e58dc10945b68a68fd1737933c41fb8861fb2c70e49ea5de706da27f"}, {"bytes": 9587, "path": "inputs/ORIGINAL-DISPATCHER.py.txt", "sha256": "6999317e354f2e95dc33780eecd4afe5f523f25556368958f719c8e34e19c826"}, {"bytes": 8936, "path": "inputs/ORIGINAL-QUALIFIED.json", "sha256": "151e2154a094418264d35d1767af8572259883707430173d9823906810c58155"}, {"bytes": 132606, "path": "inputs/PROPOSED-ASSOCIATION.json", "sha256": "ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a"}, {"bytes": 16069, "path": "install_admission_same_size_once.py", "sha256": "b5acca69f5f6ae8059ab37c612f62d96f99f2595ee6aab82fbec763eabe3b5d9"}]')
require(sys.version_info[:2]==(3,11),'Exact Python3.11 required.')
archive=hold(ZIP,(110809,'204060c1a709544c82f87e9aeb15a657d375a6b059e8cd20cfb0c508f656d87a'))
require(not os.path.lexists(BASE),'One-use metadata root exists.')
BASE.mkdir();require(BASE.resolve(strict=True)==BASE,'Metadata root is indirect.')
held={ZIP:archive};outputs={}
with zipfile.ZipFile(ZIP) as opened:
 infos=opened.infolist();require(len(infos)==12 and len({x.filename for x in infos})==12,'Exact twelve members required.')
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
print(json.dumps({'status':'created_exact_twelve_metadata_files','metadata_root':str(BASE),'workspace_mutations':0,'tests_executed':False}),flush=True)
reprove(held,{});reprove(outputs,{})
