"""Root-only exact24 existing licensed-byte copies, exclusive fixed TMP owner."""
import argparse, hashlib, io, json, os, stat, sys, time, zipfile
from pathlib import Path, PurePosixPath
STARTED=time.monotonic()
ROOT=Path('/workspaces/djai-engine')
DATA=Path('/tmp/djai-gtzan-existing-feature-inputs-c514b9c041c044b2b763f1df54db0ddd')
SELF=Path('/tmp/unpack_gtzan_existing_inputs24_083863cd9eb4433db5a6cef5059f1eb7.py')
ARCHIVE=Path('/tmp/gtzan-existing-inputs24-083863cd9eb4433db5a6cef5059f1eb7.zip')
ARCHIVE_BYTES=3066380
ARCHIVE_SHA='fd4f7b77d5420e68bd9ab796fdc6f749a4d414840fbade485b4cb06dcbfcd55c'
ROWS=[{'bytes': 1094, 'path': 'ANNOTATION-LICENSE', 'sha256': '5476ec1e3de92a2ff96356452c324dc2a566e48d8c98a22503aab88763798aaa'}, {'bytes': 548, 'path': 'FEATURE-LICENSE.txt', 'sha256': 'e993568530c7cd3a4e5df7aabfe7bbb022430f7bd4b14995e6f8336116dc4810'}, {'bytes': 541, 'path': 'gtzan_blues_00000.beats', 'sha256': 'd0b2244c2762ec5713a85b04e79d5572ef1286026f6a21801770bc8e3e00f887'}, {'bytes': 384384, 'path': 'gtzan_blues_00000.npy', 'sha256': '2207942d06e5391339af48eb8931c1d1a03c95a6394cfb14b26cb61c2e118000'}, {'bytes': 406, 'path': 'gtzan_classical_00000.beats', 'sha256': '782d441f7d25f0e6c18d98e2e6e095b41c84a9a0e1647f1c3678d7b0b2dd6e46'}, {'bytes': 384384, 'path': 'gtzan_classical_00000.npy', 'sha256': 'bca5bdbf17c88c85260461d0ba82ab88af5dec4319774e77c4bb4b605947f31e'}, {'bytes': 367, 'path': 'gtzan_country_00000.beats', 'sha256': 'a7a9c50a2ae5ade31331ea826ee018f9429cdb6551313e19b391f6dacd32db10'}, {'bytes': 385408, 'path': 'gtzan_country_00000.npy', 'sha256': 'ac76858cf068913065ac599e3be41a1b642b963386edc72fa2bf7981da2481a2'}, {'bytes': 496, 'path': 'gtzan_disco_00000.beats', 'sha256': '29a11deaaae2474a4fea8a9be5f84a5e0f3a541bafbdb762186855d063e7100f'}, {'bytes': 385920, 'path': 'gtzan_disco_00000.npy', 'sha256': 'd58fbecbcb63d96bbfc998bab335fe4d9f20d391db8b18259bcb5360fb0d1b31'}, {'bytes': 519, 'path': 'gtzan_hiphop_00000.beats', 'sha256': '80d31fd15b92b4d1d949b2acb91c4bf363481f48077f749a1933b945f7983ac5'}, {'bytes': 384384, 'path': 'gtzan_hiphop_00000.npy', 'sha256': '01326ed4e014e61a9ede3ab890c4fe1a6c8023e337fba15d487bee8b768934a0'}, {'bytes': 419, 'path': 'gtzan_jazz_00002.beats', 'sha256': '35ee3508ff51f4e98b12cf13ec7d7a6f8535fd6a79fd0aa401d01cee7d6ec1ac'}, {'bytes': 384384, 'path': 'gtzan_jazz_00002.npy', 'sha256': '1a0da4555c740377512b5f7e488e88650a6b1913833af521602cefbf39f41310'}, {'bytes': 405, 'path': 'gtzan_metal_00000.beats', 'sha256': '0c7e37259b187f307a405aaa67e3c16288af95922a95e9537f2af7942eb3f72a'}, {'bytes': 384384, 'path': 'gtzan_metal_00000.npy', 'sha256': 'd86d979d52683eb8e794a01aa4c92d6c75c565a11e4cdd60f8f52611a8995e8c'}, {'bytes': 281, 'path': 'gtzan_pop_00000.beats', 'sha256': '4e9e764fc2285d2e6ddd9fadcaae2fe4634d8a07500524666947dd5412728631'}, {'bytes': 384384, 'path': 'gtzan_pop_00000.npy', 'sha256': '05ada147b399e002e82f3eed64d0b1ba08c06328aafdde15c078f1cc1ef42d69'}, {'bytes': 520, 'path': 'gtzan_reggae_00000.beats', 'sha256': '5ebed4f34e0a37a6e678ed559df4b803716b4c3461ba13bcc3db8a15e7a6e00d'}, {'bytes': 384384, 'path': 'gtzan_reggae_00000.npy', 'sha256': '07cefb4605c2fea810f666f1f0e9c246f2311b8915d2e860c47f379d7f08ae80'}, {'bytes': 521, 'path': 'gtzan_rock_00000.beats', 'sha256': '2ff04475591eb04c6cce934e636b327e2e2c129ff14e252d8b822655562c824d'}, {'bytes': 384384, 'path': 'gtzan_rock_00000.npy', 'sha256': '93cebc37582c7f2248f049a0fdf2de3bc76625c8f806f923dbe8f5e85cea2904'}, {'bytes': 9640, 'path': 'manifest.json', 'sha256': '4733f3967b6e408e6e558e432fc7b8c1d1bf00a7466c569ec57f8d1de6a3af2b'}, {'bytes': 1154, 'path': 'selection.json', 'sha256': '76fb047ea83f44b8acc9ae1adb7ba3a66081f66efa3feb207c326964f0a35f3e'}]
def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result

def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body

def physical(path):
    item = path.lstat()
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns,parents(path.parent))

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def hold(path, size, digest):
    original = physical(path)
    raw = read(path, size, digest, decode=False)
    assert physical(path) == original
    return (original, raw, size, digest)

def capture(path, limit):
    """Hold a newly produced metadata leaf before its first body read."""
    original = physical(path)
    assert stat.S_ISREG(original[2]) and original[3] == 1 and original[4] <= limit
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == original[:-1]
        raw = stream.read(limit + 1)
        assert fields(os.fstat(stream.fileno())) == original[:-1]
    assert physical(path) == original and len(raw) == original[4]
    return (original, raw, len(raw), hashlib.sha256(raw).hexdigest())

def prove(held):
    for path, (original, raw, size, digest) in held.items():
        assert physical(path) == original
        assert read(path, size, digest, decode=False) == raw
        assert physical(path) == original

def publish(path, raw, *, completion=False):
    """Preserve copy failures; retract only an owned failed completion publication."""
    ancestry = parents(path.parent)
    first = None
    try:
        with path.open('xb') as stream:
            first = fields(os.fstat(stream.fileno()))
            assert stat.S_ISREG(first[2]) and first[3] == 1
            assert fields(path.lstat()) == first and parents(path.parent) == ancestry
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            last = fields(os.fstat(stream.fileno()))
            assert last[:4] == first[:4] and last[4] == len(raw)
            assert fields(path.lstat()) == last and parents(path.parent) == ancestry
        assert fields(path.lstat()) == last
        retained = hold(path, len(raw), hashlib.sha256(raw).hexdigest())
        assert retained[0][:-1] == last and retained[0][-1] == ancestry
        return retained
    except BaseException as primary:
        if completion and first is not None:
            try:
                if parents(path.parent) == ancestry and fields(path.lstat())[:4] == first[:4]:
                    path.unlink()
            except BaseException as secondary:
                primary.add_note('Completion original-owner cleanup also failed: '+repr(secondary))
        raise

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def members(base, prefix):
    return sorted(p.relative_to(base).as_posix() for p in (base/prefix).rglob('*.py'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True)
    parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    assert Path(sys.executable).resolve()==(ROOT/'.venv/bin/python').resolve(strict=True)
    held={SELF:hold(SELF,args.self_bytes,args.self_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    assert len(ROWS)==24 and sum(r['bytes'] for r in ROWS)==3863311
    payload={}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        assert z.namelist()==[r['path'] for r in ROWS] and len(set(z.namelist()))==24 and z.testzip() is None
        for row in ROWS:
            name=row['path']; p=PurePosixPath(name)
            assert len(p.parts)==1 and not p.is_absolute() and p.as_posix()==name and '\\' not in name
            info=z.getinfo(name);assert not info.flag_bits&1 and info.file_size==row['bytes']<=1024**2
            raw=z.read(name);assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
            payload[name]=raw
    prove(held)
    assert time.monotonic()<STARTED+60 and DATA.parent==Path('/tmp') and not os.path.lexists(DATA)
    prior=parents(DATA.parent);DATA.mkdir(exist_ok=False);owner=parents(DATA)
    generated={}; completion=DATA/'COPIED.json'
    def final():
        assert time.monotonic()<STARTED+60 and parents(DATA)==owner and parents(DATA.parent)==prior
        assert sorted(p.name for p in DATA.iterdir())==sorted(p.name for p in generated)
        prove(held);prove(generated)
    try:
        for name,raw in payload.items():
            assert time.monotonic()<STARTED+60
            generated[DATA/name]=publish(DATA/name,raw)
        final()
        result={'schema':'gtzan-existing24-fresh-copy-receipt-v1','status':'complete_exact_byte_copy_only',
            'original_physical_continuity_claimed':False,'data_root':str(DATA),'source_archive':{'path':str(ARCHIVE),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},
            'files':[{'path':str(p),'bytes':q[2],'sha256':q[3],'new_original_physical':q[0]} for p,q in generated.items()],
            'file_count':24,'payload_bytes':3863311,'array_or_model_imports':0,'inference_calls':0}
        generated[completion]=publish(completion,encode(result),completion=True)
        final(); print(json.dumps(result,sort_keys=True,separators=(',',':')),flush=True);final()
    except BaseException as primary:
        if completion in generated:
            try:
                if physical(completion)==generated[completion][0]:completion.unlink()
            except BaseException as secondary:primary.add_note('Original completion cleanup also failed: '+repr(secondary))
        raise

if __name__=='__main__':main()
