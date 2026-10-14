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


BASE=Path('/tmp/djai-full-repair-six-sync-db51107be7884df188d8a76abecd15f5')
ZIP=Path('/tmp/djai-full-repair-six-sync-db51107be7884df188d8a76abecd15f5-source.zip')
ROWS=json.loads('[{"bytes": 1672, "path": "SOURCE-FREEZE.json", "sha256": "6825fa377b3612a181c7928e4282628460481097ed37e10d7fe7bdcd940b70d4"}, {"bytes": 123859, "path": "inputs/EXPECTED-SOURCE.json", "sha256": "9bf89b59ccaec5119b2b281dc9d4443eff2b76589472c35b6c58b9ed6b7d14cb"}, {"bytes": 4816, "path": "inputs/INSTALLATION-MANIFEST.json", "sha256": "c38bf0fc0b2b618ff6d03d2fcae86995a13f6a201287811fe665768e37c46c8c"}, {"bytes": 15907, "path": "install_once.py", "sha256": "29a8b99e275d34739de608f2e07cb6488008b7350f4078fbdf7a452e25070947"}, {"bytes": 39238, "path": "payload/00.txt", "sha256": "74229e95fbffae48acc0d00c391a256ba071f1af0f261a81fe9662e8d792d557"}, {"bytes": 1366, "path": "payload/01.txt", "sha256": "a6b173f327dd452813d69b212c060a06af60c879343aba8363e9b99306bb9174"}, {"bytes": 9799, "path": "payload/02.txt", "sha256": "0a0dff41cbb47888de09001d5206e2fbae589a54c61d7213f76fc05b56d6ccad"}, {"bytes": 19336, "path": "payload/03.txt", "sha256": "a0b158cb7d00ef1dc242b635f4c4de8c470bc89108281977d194872783ce8cb4"}, {"bytes": 9747, "path": "payload/04.txt", "sha256": "55934a585aefbee35838d6cb9424442a1146cff1bd35f1a1d540bfc8862a2a30"}, {"bytes": 3988, "path": "payload/05.txt", "sha256": "a08bc01548d630b4569264399950025e2814b221419d4fa6b5d46ef4449c56b3"}]')
require(sys.version_info[:2]==(3,11),'Exact Python3.11 required.')
archive=hold(ZIP,(60385, '08d00a9bb0541ed29882dfdd6f55e5f1037693a35a4974113f7f5a4114484c66'))
require(not os.path.lexists(BASE),'One-use metadata root exists.')
BASE.mkdir();require(BASE.resolve(strict=True)==BASE,'Metadata root is indirect.')
held={ZIP:archive};outputs={}
with zipfile.ZipFile(ZIP) as opened:
 infos=opened.infolist();require(len(infos)==10 and len({x.filename for x in infos})==10,'Exact ten members required.')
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
print(json.dumps({'status':'created_exact_ten_metadata_files','metadata_root':str(BASE),'workspace_mutations':0,'tests_executed':False}),flush=True)
reprove(held,{});reprove(outputs,{})
