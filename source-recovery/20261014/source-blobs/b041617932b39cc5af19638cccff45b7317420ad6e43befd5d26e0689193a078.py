"""One bounded byte-exact TMP mirror; invokes only the original unchanged guard."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path('/workspaces/djai-engine')
HERE = Path('/tmp/djai-discovery-fullsuite-mirror-preparation-e94109eb2acb437395919a531ea3a57a')
MANIFEST_BYTES = 71797
MANIFEST_SHA = 'e06a2294e23604936fa594c8fa69f530c3e529e72ae31f38a0b9d98b09cc2eba'
MIRROR = Path('/tmp/djai-discovery-fullsuite-mirror-e94109eb2acb437395919a531ea3a57a')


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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-and-run', action='store_true', required=True)
    parser.add_argument('--operator-bytes', type=int, required=True)
    parser.add_argument('--operator-sha256', required=True)
    args = parser.parse_args()
    assert sys.platform == 'linux' and sys.version_info[:2] == (3,11)
    assert Path.cwd() == ROOT and Path(__file__).resolve() == HERE/'prepare_and_run_once.py'
    python = ROOT/'.venv/bin/python'
    assert Path(sys.executable).resolve() == python.resolve(strict=True)
    held = {Path(__file__).resolve(): hold(Path(__file__).resolve(), args.operator_bytes, args.operator_sha256)}
    manifest_path = HERE/'INTAKE-MANIFEST.json'
    held[manifest_path] = hold(manifest_path, MANIFEST_BYTES, MANIFEST_SHA)
    plan = json.loads(held[manifest_path][1])
    assert plan['schema'] == 'discovery-fullsuite-tmp-mirror-intake-v1'
    assert plan['status'] == 'prospective_source_only_not_executed'
    assert plan['original_root'] == str(ROOT) and plan['mirror_root'] == str(MIRROR)
    assert plan['limits'] == {'deadline_seconds':600,'process_tree_mib':3072,
        'available_floor_mib':256,'minimum_launch_mib':1536}
    rows = plan['rows']
    assert len(rows) == plan['row_count'] == 324
    assert len({r['path'] for r in rows}) == len(rows)
    assert sum(r['bytes'] for r in rows) == plan['total_bytes'] == 2834742
    for prefix, count in (('src/djai',116),('tests',126),('scripts',53)):
        assert len(plan['membership'][prefix]) == count
        assert members(ROOT, prefix) == plan['membership'][prefix]
    parents(MIRROR.parent)
    assert not os.path.lexists(MIRROR), 'One-use mirror exists; no overwrite or replay'
    for row in rows:
        rel = Path(row['path'])
        assert not rel.is_absolute() and rel.as_posix() == row['path'] and '..' not in rel.parts
        assert 0 <= row['bytes'] <= 2*1024**2
        held[ROOT/rel] = hold(ROOT/rel, row['bytes'], row['sha256'])
    assert next(r for r in rows if r['path']=='scripts/run_guarded_check.py') == {
        'path':'scripts/run_guarded_check.py','bytes':5768,
        'sha256':'065f8e6efc76d6ceb5823a14990fb54e4d9707db732d64416215dcbb3f408b6e'}
    # Reproduce audio.executable's original Linux lookup without importing it.
    environment = dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):
            environment.pop(key)
    environment.update(plan['environment'])
    assert os.environ.get('PATH') == plan['tool_probe_inherited_PATH']
    selected_tools = {}
    for name in ('ffmpeg','ffprobe'):
        local = ROOT/'.runtime/ffmpeg'/name
        selected = str(local) if local.exists() else shutil.which(name)
        assert selected is not None
        selected_tools[name] = Path(selected)
    tool_directories = list(dict.fromkeys(str(p.parent) for p in selected_tools.values()))
    environment['PATH'] = os.pathsep.join(tool_directories+[environment.get('PATH','')])
    tools = {}
    tool_aliases = {}
    for name in ('ffmpeg','ffprobe'):
        selected = selected_tools[name]
        assert shutil.which(name, path=environment['PATH']) == str(selected)
        tool_aliases[selected] = (fields(selected.lstat()),str(selected.resolve(strict=True)))
        path = selected.resolve(strict=True)
        size = path.lstat().st_size
        assert 0 < size <= 16*1024**2
        held[path] = capture(path,16*1024**2)
        tools[name] = {'selected_path':str(selected),'resolved_path':str(path),'bytes':size,'sha256':held[path][3],
            'scope':'fresh original source-algorithm selection and same mirror selection; not inherited historical runtime identity'}
        assert {'selected':str(selected),'resolved':str(path),'bytes':size,'sha256':held[path][3]} == plan['tools'][name]
    node = shutil.which('node', path=environment['PATH'])
    assert node is not None, 'Do not introduce Node skips in the mirror'
    assert shutil.which('node') == node == plan['tools']['node']['selected']
    node_path = Path(node).resolve(strict=True)
    held[node_path] = hold(node_path,plan['tools']['node']['bytes'],plan['tools']['node']['sha256'])
    assert str(node_path) == plan['tools']['node']['resolved']
    tool_aliases[Path(node)] = (fields(Path(node).lstat()),str(node_path))
    tools['node'] = plan['tools']['node']
    model_manifest = json.loads(held[ROOT/'models/basic-pitch/manifest.json'][1])
    assert model_manifest['bytes'] == 230444
    assert model_manifest['sha256'] == '2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec'
    MIRROR.mkdir()
    mirror_parent_identity = parents(MIRROR)
    copied = {}
    for row in rows:
        path = MIRROR/row['path']
        path.parent.mkdir(parents=True, exist_ok=True)
        assert parents(MIRROR) == mirror_parent_identity
        copied[path] = publish(path, held[ROOT/row['path']][1])
    runtime = MIRROR/'.runtime'
    runtime.mkdir(exist_ok=False)
    (runtime/'temp').mkdir()
    junit = runtime/'tests.xml'
    child = [str(python),'-B','-m','pytest','-q','-vv','-p','no:cacheprovider',
        '--basetemp='+str(runtime/'pytest-work'),'--junitxml='+str(junit),'tests']
    command = [str(python),'-B',str(MIRROR/'scripts/run_guarded_check.py'),
        '--minimum-launch-mib','1536','--',*child]
    assert child == plan['child_command'] and command == plan['guard_command']
    assert environment['PYTHONPATH'] == str(MIRROR/'src')
    copied[runtime/'DISPATCH.json'] = publish(runtime/'DISPATCH.json', encode({
        'schema':'byte-exact-fullsuite-mirror-dispatch-v1','argv':command,
        'manifest_sha256':MANIFEST_SHA,'original_root':str(ROOT),'mirror_root':str(MIRROR),
        'row_count':324,'limits':plan['limits'],'external_tools':tools,
        'claim_scope':plan['scope'],'no_production_mutation':True}))
    def reprove():
        for prefix in plan['membership']:
            assert members(ROOT,prefix) == members(MIRROR,prefix) == plan['membership'][prefix]
        assert parents(MIRROR) == mirror_parent_identity
        for selected, original in tool_aliases.items():
            assert (fields(selected.lstat()),str(selected.resolve(strict=True))) == original
        for name, selected in selected_tools.items():
            assert shutil.which(name,path=environment['PATH']) == str(selected)
        assert shutil.which('node',path=environment['PATH']) == node
        prove(held)
        prove(copied)
    reprove()
    print(json.dumps({'status':'prepared_byte_exact_mirror','mirror_root':str(MIRROR),
                      'command':command,'limits':plan['limits']}),flush=True)
    reprove()
    # The original guard supplies the sole numerical deadline and resource grant.
    # No import wrapper, test rewrite, extra skip, retries, private package, or cache monkeypatch.
    completed = subprocess.run(command, cwd=MIRROR, env=environment,
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    copied[runtime/'guard-parent-stdout.txt'] = publish(runtime/'guard-parent-stdout.txt', completed.stdout)
    copied[runtime/'guard-parent-stderr.txt'] = publish(runtime/'guard-parent-stderr.txt', completed.stderr)
    lines = completed.stdout.decode('utf-8').strip().splitlines()
    assert len(lines) == 1
    result_path = Path(lines[0])
    assert result_path.parent.parent == runtime/'verification' and result_path.name == 'result.json'
    assert re.fullmatch('guarded-[0-9a-f]{32}',result_path.parent.name)
    copied[result_path] = capture(result_path,2*1024**2)
    result_raw = copied[result_path][1]
    result = json.loads(result_raw)
    assert result['command'] == child and result['limits'] == plan['limits']
    assert result['source_hashes_at_launch'] == {str(MIRROR/r['path']):r['sha256']
        for r in rows if r['path'].startswith('src/djai/') and r['path'].endswith('.py')}
    summary = {'schema':'byte-exact-fullsuite-mirror-terminal-v1','guard_returncode':completed.returncode,
        'guard_result_path':str(result_path),'guard_result_sha256':copied[result_path][3],
        'claim_scope':plan['scope'],'original_and_mirror_full_bytes_reproved':True,
        'producer_fields_absent':[k for k in ('stdout_sha256','stderr_sha256','source_inventory_unchanged') if k not in result]}
    if completed.returncode == 0:
        assert result['status'] == 'complete' and result['returncode'] == 0
        assert result['source_inventory_unchanged'] is True
        for name in ('stdout','stderr'):
            path = result_path.parent/(name+'.txt')
            size = path.stat().st_size
            copied[path] = hold(path,size,result[name+'_sha256'])
        copied[junit] = capture(junit,16*1024**2)
        xml = copied[junit][1]
        cases = list(ET.fromstring(xml).iter('testcase'))
        assert len(cases) == len({(c.get('classname'),c.get('name')) for c in cases}) == 1634
        identities = [(c.get('classname'),c.get('name')) for c in cases]
        identities_raw = json.dumps(identities,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
        assert hashlib.sha256(identities_raw).hexdigest() == plan['required_case_identity_sequence_sha256']
        skips = [{'classname':c.get('classname'),'name':c.get('name'),'message':c.find('skipped').get('message')}
                 for c in cases if c.find('skipped') is not None]
        assert skips == plan['required_skips'] and not any(c.find('failure') is not None or c.find('error') is not None for c in cases)
        summary['observed_counts'] = {'passed':1629,'failure':0,'error':0,'skipped':5}
    reprove()
    terminal = runtime/'TERMINAL.json'
    copied[terminal] = publish(terminal, encode(summary), completion=True)
    try:
        print(json.dumps({'guard_returncode':completed.returncode,'result':str(result_path),
                          'terminal':str(terminal)}),flush=True)
        reprove()
    except BaseException as primary:
        try:
            if physical(terminal) == copied[terminal][0]:
                terminal.unlink()
        except BaseException as secondary:
            primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    return completed.returncode


if __name__ == '__main__':
    raise SystemExit(main())
