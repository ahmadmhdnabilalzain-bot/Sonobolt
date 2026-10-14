"""Root-invoked bounded read-only exact24 GTZAN byte admission; no array imports."""
import argparse, hashlib, json, os, shutil, stat, sys, time
from pathlib import Path
ROOT=Path('/workspaces/djai-engine')
SELF=Path('/tmp/probe_gtzan_existing_inputs_c514b9c041c044b2b763f1df54db0ddd.py')
FRESH_DATA_ROOT=Path('/tmp/djai-gtzan-existing-feature-inputs-c514b9c041c044b2b763f1df54db0ddd')
ROWS=[{'bytes': 1094, 'path': 'benchmarks/gtzan-features-pilot/ANNOTATION-LICENSE', 'sha256': '5476ec1e3de92a2ff96356452c324dc2a566e48d8c98a22503aab88763798aaa'}, {'bytes': 548, 'path': 'benchmarks/gtzan-features-pilot/FEATURE-LICENSE.txt', 'sha256': 'e993568530c7cd3a4e5df7aabfe7bbb022430f7bd4b14995e6f8336116dc4810'}, {'bytes': 541, 'path': 'benchmarks/gtzan-features-pilot/gtzan_blues_00000.beats', 'sha256': 'd0b2244c2762ec5713a85b04e79d5572ef1286026f6a21801770bc8e3e00f887'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_blues_00000.npy', 'sha256': '2207942d06e5391339af48eb8931c1d1a03c95a6394cfb14b26cb61c2e118000'}, {'bytes': 406, 'path': 'benchmarks/gtzan-features-pilot/gtzan_classical_00000.beats', 'sha256': '782d441f7d25f0e6c18d98e2e6e095b41c84a9a0e1647f1c3678d7b0b2dd6e46'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_classical_00000.npy', 'sha256': 'bca5bdbf17c88c85260461d0ba82ab88af5dec4319774e77c4bb4b605947f31e'}, {'bytes': 367, 'path': 'benchmarks/gtzan-features-pilot/gtzan_country_00000.beats', 'sha256': 'a7a9c50a2ae5ade31331ea826ee018f9429cdb6551313e19b391f6dacd32db10'}, {'bytes': 385408, 'path': 'benchmarks/gtzan-features-pilot/gtzan_country_00000.npy', 'sha256': 'ac76858cf068913065ac599e3be41a1b642b963386edc72fa2bf7981da2481a2'}, {'bytes': 496, 'path': 'benchmarks/gtzan-features-pilot/gtzan_disco_00000.beats', 'sha256': '29a11deaaae2474a4fea8a9be5f84a5e0f3a541bafbdb762186855d063e7100f'}, {'bytes': 385920, 'path': 'benchmarks/gtzan-features-pilot/gtzan_disco_00000.npy', 'sha256': 'd58fbecbcb63d96bbfc998bab335fe4d9f20d391db8b18259bcb5360fb0d1b31'}, {'bytes': 519, 'path': 'benchmarks/gtzan-features-pilot/gtzan_hiphop_00000.beats', 'sha256': '80d31fd15b92b4d1d949b2acb91c4bf363481f48077f749a1933b945f7983ac5'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_hiphop_00000.npy', 'sha256': '01326ed4e014e61a9ede3ab890c4fe1a6c8023e337fba15d487bee8b768934a0'}, {'bytes': 419, 'path': 'benchmarks/gtzan-features-pilot/gtzan_jazz_00002.beats', 'sha256': '35ee3508ff51f4e98b12cf13ec7d7a6f8535fd6a79fd0aa401d01cee7d6ec1ac'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_jazz_00002.npy', 'sha256': '1a0da4555c740377512b5f7e488e88650a6b1913833af521602cefbf39f41310'}, {'bytes': 405, 'path': 'benchmarks/gtzan-features-pilot/gtzan_metal_00000.beats', 'sha256': '0c7e37259b187f307a405aaa67e3c16288af95922a95e9537f2af7942eb3f72a'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_metal_00000.npy', 'sha256': 'd86d979d52683eb8e794a01aa4c92d6c75c565a11e4cdd60f8f52611a8995e8c'}, {'bytes': 281, 'path': 'benchmarks/gtzan-features-pilot/gtzan_pop_00000.beats', 'sha256': '4e9e764fc2285d2e6ddd9fadcaae2fe4634d8a07500524666947dd5412728631'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_pop_00000.npy', 'sha256': '05ada147b399e002e82f3eed64d0b1ba08c06328aafdde15c078f1cc1ef42d69'}, {'bytes': 520, 'path': 'benchmarks/gtzan-features-pilot/gtzan_reggae_00000.beats', 'sha256': '5ebed4f34e0a37a6e678ed559df4b803716b4c3461ba13bcc3db8a15e7a6e00d'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_reggae_00000.npy', 'sha256': '07cefb4605c2fea810f666f1f0e9c246f2311b8915d2e860c47f379d7f08ae80'}, {'bytes': 521, 'path': 'benchmarks/gtzan-features-pilot/gtzan_rock_00000.beats', 'sha256': '2ff04475591eb04c6cce934e636b327e2e2c129ff14e252d8b822655562c824d'}, {'bytes': 384384, 'path': 'benchmarks/gtzan-features-pilot/gtzan_rock_00000.npy', 'sha256': '93cebc37582c7f2248f049a0fdf2de3bc76625c8f806f923dbe8f5e85cea2904'}, {'bytes': 9640, 'path': 'benchmarks/gtzan-features-pilot/manifest.json', 'sha256': '4733f3967b6e408e6e558e432fc7b8c1d1bf00a7466c569ec57f8d1de6a3af2b'}, {'bytes': 1154, 'path': 'benchmarks/gtzan-features-pilot/selection.json', 'sha256': '76fb047ea83f44b8acc9ae1adb7ba3a66081f66efa3feb207c326964f0a35f3e'}]

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def parents(path):
    rows=[]
    for p in path.parents:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True)!=p:
            raise ValueError('Original direct ancestor invalid: '+str(p))
        rows.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return rows

def hold(path,size,digest,deadline):
    ancestry=parents(path);first=fields(path.lstat())
    if not stat.S_ISREG(first[2]) or first[3]!=1 or path.resolve(strict=True)!=path:
        raise ValueError('Original leaf is not one direct regular owner.')
    if first[4]!=size or not 0<=size<=1024**2:
        raise ValueError('Original exact declared file size differs.')
    total=0;hashvalue=hashlib.sha256()
    with path.open('rb') as f:
        if fields(os.fstat(f.fileno()))!=first:raise ValueError('Original FD differs.')
        while True:
            if time.monotonic()>=deadline:raise TimeoutError('Original60s metadata probe deadline expired.')
            block=f.read(65536)
            if not block:break
            total+=len(block)
            if total>size:raise ValueError('Original declared bytes exceeded.')
            hashvalue.update(block)
        if fields(os.fstat(f.fileno()))!=first:raise ValueError('Original FD changed during read.')
    if fields(path.lstat())!=first or parents(path)!=ancestry:raise ValueError('Original leaf/ancestor changed during read.')
    if (total,hashvalue.hexdigest())!=(size,digest):raise ValueError('Original declared SHA256 differs.')
    return first,ancestry

def main():
    started=time.monotonic();deadline=started+60
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-bytes',type=int,required=True);parser.add_argument('--self-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    selfproof=hold(SELF,args.self_bytes,args.self_sha256,deadline)
    assert len(ROWS)==len({r['path'] for r in ROWS})==24 and sum(r['bytes'] for r in ROWS)<8*1024**2
    observations=[];originals={}
    for row in ROWS:
        path=ROOT/row['path']
        assert path.parent==ROOT/'benchmarks/gtzan-features-pilot'
        observed={'expected_reference':row,'original_cloud_path':str(path)}
        try:
            proof=hold(path,row['bytes'],row['sha256'],deadline)
            originals[path]=(row,proof)
            observed.update(status='matched',original_physical=list(proof[0]),original_parents=proof[1])
        except FileNotFoundError as error:
            observed.update(status='missing',error={'type':type(error).__name__,'message':str(error)})
        except (OSError,ValueError) as error:
            observed.update(status='mismatch_or_invalid_owner',error={'type':type(error).__name__,'message':str(error)})
        observations.append(observed)
    storage={str(p):{'total_bytes':shutil.disk_usage(p).total,'free_bytes':shutil.disk_usage(p).free} for p in (ROOT,Path('/tmp'))}
    fresh_absent=not os.path.lexists(FRESH_DATA_ROOT)
    for path,(row,proof) in originals.items():
        if hold(path,row['bytes'],row['sha256'],deadline)!=proof:raise ValueError('Originally matched input changed at terminal proof.')
    if hold(SELF,args.self_bytes,args.self_sha256,deadline)!=selfproof:raise ValueError('Original probe source changed.')
    result={'schema':'gtzan-original24-current-byte-admission-v1','status':'complete_readonly_inventory',
        'source_reference':{'path':str(SELF),'bytes':args.self_bytes,'sha256':args.self_sha256},
        'rows':observations,'counts':{key:sum(r['status']==key for r in observations) for key in ('matched','missing','mismatch_or_invalid_owner')},
        'all24_match':len(originals)==24,'declared_total_bytes':sum(r['bytes'] for r in ROWS),
        'proposed_fresh_data_root':str(FRESH_DATA_ROOT),'fresh_data_root_absent_at_probe':fresh_absent,
        'storage_at_probe':storage,'elapsed_seconds':time.monotonic()-started,'deadline_seconds':60,
        'scope':'Original byte/owner observations only. No NPY decoding, numerical arrays, model/audio imports, target test, media acquisition, filesystem write, historical physical continuity or current inference claim.'}
    raw=json.dumps(result,sort_keys=True,separators=(',',':'),allow_nan=False)
    assert len(raw.encode())<=128*1024 and time.monotonic()<deadline
    print(raw,flush=True)
    for path,(row,proof) in originals.items():
        if fields(path.lstat())!=proof[0] or parents(path)!=proof[1]:raise ValueError('Original owner changed after stdout.')
    assert hold(SELF,args.self_bytes,args.self_sha256,deadline)==selfproof
    return 0

if __name__=='__main__':raise SystemExit(main())
