"""Root-only fresh controls. No project imports or source installation."""
import argparse, hashlib, json, os, stat, subprocess, sys
from pathlib import Path
ROOT=Path("/workspaces/djai-engine")
HERE=Path('/tmp/djai-fresh-controls-eb86c16043cb41bc85adc8e0a58d3c25')
MANIFEST_BYTES=105840
MANIFEST_SHA='a2abed4bc6a50c0cc24b8ce09834501cdbb7d6be75894681ab863bbed939fc27'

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
    parser.add_argument('--selection',choices=('discovery10','pyin28'),required=True)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==HERE/'prepare_and_run_once.py'
    assert Path(sys.executable).resolve()==(ROOT/'.venv/bin/python').resolve(strict=True)
    held={Path(__file__).resolve():hold(Path(__file__).resolve(),args.operator_bytes,args.operator_sha256)}
    manifest=HERE/'COMMAND-MANIFEST.json'
    held[manifest]=hold(manifest,MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(held[manifest][1])
    assert plan['schema']=='fresh-canonical-controls-launch-v1'
    assert plan['metadata_root']==str(HERE) and plan['status']=='source_only_not_executed'
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    run=plan['selections'][args.selection]
    assert run['expected_count']==(10 if args.selection=='discovery10' else 28)
    assert len({(c['classname'],c['name']) for c in run['expected_cases']})==run['expected_count']
    assert run['no_filters_or_skip_concessions'] and run['canonical_mode_required']
    def safe(base,spelling):
        rel=Path(spelling)
        assert not rel.is_absolute() and rel.as_posix()==spelling and '..' not in rel.parts and '\\' not in spelling
        return base/rel
    for row in plan['root_rows']:
        path=safe(ROOT,row['path'])
        held[path]=hold(path,row['bytes'],row['sha256'])
    for row in plan['payload_rows']:
        path=safe(HERE,row['path'])
        held[path]=hold(path,row['bytes'],row['sha256'])
    def originals():
        for prefix,count in (('src/djai',116),('tests',126)):
            assert members(ROOT,prefix)==plan['membership'][prefix] and len(plan['membership'][prefix])==count
        prove(held)
    originals()
    runroot=Path(run['run_root'])
    assert runroot.parent==Path('/tmp') and not os.path.lexists(runroot)
    before_parent=parents(runroot.parent)
    runroot.mkdir(exist_ok=False)
    run_owner=parents(runroot)
    generated={}
    def final():
        assert parents(runroot)==run_owner and parents(runroot.parent)==before_parent
        originals()
        prove(generated)
    if args.selection=='discovery10':
        # New source-identical cases/fixture-path epoch; no historical directory recreated.
        for row in plan['payload_rows']:
            assert row['path'].startswith('discovery/')
            rel=row['path'][len('discovery/'):]
            target=safe(runroot,rel)
            target.parent.mkdir(parents=True,exist_ok=True)
            generated[target]=publish(target,held[HERE/row['path']][1])
    epoch={'schema':'discovery-retention-current-canonical-epoch-v1','status':'retained_current_canonical_epoch',
        'row_count':242,'rows':plan['canonical_epoch_rows'],
        'production_source_members':plan['membership']['src/djai'],'permanent_test_members':plan['membership']['tests'],
        'changed_rows':[next(r for r in plan['canonical_epoch_rows'] if r['path']=='src/djai/automatic_analysis.py')],
        'capture_scope':'fresh pre-execution original FD/path/ancestor proof under this launch; prior physical continuity not claimed',
        'original_owners':{r['path']:held[ROOT/r['path']][0] for r in plan['canonical_epoch_rows']}}
    epochfolder=runroot/('attempt-'+run['attempt']);epochfolder.mkdir(exist_ok=False)
    epochpath=epochfolder/'CURRENT-EPOCH.json'
    generated[epochpath]=publish(epochpath,encode(epoch))
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):
            environment.pop(key)
    environment.update(run['environment'])
    if args.selection=='discovery10':
        environment.update(DJAI_DISCOVERY_EPOCH_PATH=str(epochpath),
            DJAI_DISCOVERY_EPOCH_BYTES=str(generated[epochpath][2]),DJAI_DISCOVERY_EPOCH_SHA256=generated[epochpath][3])
    else:
        assert environment['DJAI_PYIN_CANONICAL']=='1'
    command=run['guard_argv']
    assert command[:6]==['/workspaces/djai-engine/.venv/bin/python','-B',str(ROOT/'.runtime/run_guarded_check_tmp.py'),'--minimum-launch-mib','1536','--']
    assert command[6:]==run['child_argv'] and command[6:10]==['/workspaces/djai-engine/.venv/bin/python','-B','-m','pytest']
    assert not os.path.lexists(runroot/'pytest-workspace') and not os.path.lexists(runroot/'tests.xml')
    dispatch={'schema':'fresh-canonical-controls-dispatch-v1','status':'prepared_before_guard',
        'selection':args.selection,'attempt':run['attempt'],'command':command,'environment':run['environment'],
        'epoch_reference':{'path':str(epochpath),'bytes':generated[epochpath][2],'sha256':generated[epochpath][3]},
        'source_manifest_reference':{'path':str(manifest),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
        'root_no_jobs_asserted':args.no_jobs_asserted,'current242_verified':True,'limits':plan['limits']}
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode(dispatch))
    final()
    # Original writer descriptors remain open through first retained metadata adoption.
    with (runroot/'guard-parent-stdout.txt').open('xb') as output,(runroot/'guard-parent-stderr.txt').open('xb') as error:
        oo=fields(os.fstat(output.fileno()));eo=fields(os.fstat(error.fileno()))
        assert oo==fields((runroot/'guard-parent-stdout.txt').lstat()) and eo==fields((runroot/'guard-parent-stderr.txt').lstat())
        final()
        completed=subprocess.run(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=output,stderr=error)
        output.flush();error.flush();os.fsync(output.fileno());os.fsync(error.fileno())
        of=fields(os.fstat(output.fileno()));ef=fields(os.fstat(error.fileno()))
        assert of[:4]==oo[:4] and ef[:4]==eo[:4]
        for path,stamp in ((runroot/'guard-parent-stdout.txt',of),(runroot/'guard-parent-stderr.txt',ef)):
            proof=capture(path,4*1024**2)
            assert proof[0][:-1]==stamp
            generated[path]=proof
        assert fields(os.fstat(output.fileno()))==of and fields(os.fstat(error.fileno()))==ef
    final()
    terminal={'schema':'fresh-canonical-controls-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'selection':args.selection,'attempt':run['attempt'],
        'source_postflight':{'current242_rows':242,'production_source_members':116,'permanent_test_members':126,'errors':[]},
        'original_guard_parent_streams':{p.name:{'path':str(p),'bytes':generated[p][2],'sha256':generated[p][3]} for p in (runroot/'guard-parent-stdout.txt',runroot/'guard-parent-stderr.txt')},
        'qualification_claimed':False,'case_counts_not_inferred':True}
    terminalpath=runroot/'TERMINAL.json'
    generated[terminalpath]=publish(terminalpath,encode(terminal),completion=True)
    try:
        final()
        print(json.dumps({'selection':args.selection,'root':str(runroot),'guard_returncode':completed.returncode,'terminal_bytes':generated[terminalpath][2],'terminal_sha256':generated[terminalpath][3]}),flush=True)
        final()
    except BaseException as primary:
        try:
            if physical(terminalpath)==generated[terminalpath][0]:
                terminalpath.unlink()
        except BaseException as secondary:
            primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    return completed.returncode

if __name__=='__main__':
    raise SystemExit(main())
