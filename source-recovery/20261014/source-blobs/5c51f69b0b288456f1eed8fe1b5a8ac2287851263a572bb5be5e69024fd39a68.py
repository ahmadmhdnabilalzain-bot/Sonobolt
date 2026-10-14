import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a')
FREEZE_BYTES=112400
FREEZE_SHA='545ce2f7975ee8e395791f0ca88cbc73872b3cf10c992d3a89cd0f82a0ff3b67'
MANIFEST_BYTES=1564
MANIFEST_SHA='f53df0b690d1457a1ee9db0d4979c1f12b934524fd93833a9cdc20b6f504634e'
CASE_NAMES=['test_actual_unqualified_pair_cannot_compile_positive_contract', 'test_caller_qualified_flags_and_test_purpose_do_not_admit_natural', 'test_natural_source_substitution_refuses_before_planning', 'test_neutral_ramp_uses_midpoint_ratios_and_preserves_varied_cycles', 'test_genuine_create_mix_natural_branch_refuses_without_ordinary_fallback']
SELF=Path('/tmp/collect_natural5_original_498721749b5847358158255d8bfe3993.py')
OUTPUT=Path('/tmp/djai-natural5-metadata-continuation-498721749b5847358158255d8bfe3993')
CURRENT_PROBE_ROWS=[{'bytes': 84, 'current_physical': [2065, 5789325, 33190, 1, 84, 1791641994388753609, 1791641994388753609], 'parents': [['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/execution', 2065, 5789323, 16878], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a', 2065, 5789178, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/execution/guard-parent-stdout.txt', 'sha256': '35ec0edd2ecebed0d3557d09bfc15a886610a93771d155c4a3dea99f117cf3c6'}, {'bytes': 0, 'current_physical': [2065, 5789326, 33190, 1, 0, 1791641983637753416, 1791641983637753416], 'parents': [['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/execution', 2065, 5789323, 16878], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a', 2065, 5789178, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/execution/guard-parent-stderr.txt', 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}, {'bytes': 15841, 'current_physical': [2065, 5789331, 33190, 1, 15841, 1791641994387753609, 1791641994387753609], 'parents': [['/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7', 2065, 5789327, 16878], ['/tmp/djai-guarded-verification', 2065, 5767189, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7/result.json', 'sha256': '3e495a7aa3dae23c399eeaa24a869a0d87ed60b32b6a7284890df88666aa6cee'}, {'bytes': 1464, 'current_physical': [2065, 5789329, 33190, 1, 1464, 1791641993911753601, 1791641993911753601], 'parents': [['/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7', 2065, 5789327, 16878], ['/tmp/djai-guarded-verification', 2065, 5767189, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7/stdout.txt', 'sha256': '6c674c272637feeb5a1bfc2418969353179643393e1edd6d05b406cdf20207ad'}, {'bytes': 0, 'current_physical': [2065, 5789330, 33190, 1, 0, 1791641983935753421, 1791641983935753421], 'parents': [['/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7', 2065, 5789327, 16878], ['/tmp/djai-guarded-verification', 2065, 5767189, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-guarded-verification/guarded-7e098cea5da948a1b4a197c44b02eff7/stderr.txt', 'sha256': 'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'}, {'bytes': 938, 'current_physical': [2065, 5789374, 33190, 1, 938, 1791641993626753596, 1791641993626753596], 'parents': [['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a', 2065, 5789178, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/tests.xml', 'sha256': '043055e7036e1981ebb54dce868273838abaf36e45887a9f5ce1df0a6b95f6a0'}, {'bytes': 13900, 'current_physical': [2065, 5789378, 33152, 1, 13900, 1791641993454753593, 1791641993455753593], 'parents': [['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/pytest-temp/test_genuine_create_mix_natura0/output/mix-job-ffa0939bad1e4d328fae883dd1957200', 2065, 5789356, 16878], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/pytest-temp/test_genuine_create_mix_natura0/output', 2065, 5789355, 16878], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/pytest-temp/test_genuine_create_mix_natura0', 2065, 5789334, 16832], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/pytest-temp', 2065, 5789333, 16832], ['/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a', 2065, 5789178, 16878], ['/tmp', 2065, 5767169, 17391], ['/', 45, 1501908, 16877]], 'path': '/tmp/djai-natural-contract-five-f6bbfb87cbb14686b9f52f685ea0888a/pytest-temp/test_genuine_create_mix_natura0/output/mix-job-ffa0939bad1e4d328fae883dd1957200/result.json', 'sha256': '700fe9aa9b1f8bb9d5f169f37625e1a16b1708251fc3a0c66a46fa8c9bfdd4ee'}]
PROBE_REFERENCE={'path': '.runtime/natural-five-collection-probe-actual-47ba9b7554ee41b294eadc0ff887be4a/SSH.stdout.txt', 'bytes': 41720, 'sha256': 'dae5c00648fdcf870ed81cf5f1edb1d501c6f7755e6630322229e3a371d59ac5'}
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
    parser=argparse.ArgumentParser(description='Metadata continuation only; never runs a guard or target.')
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and Path(__file__).resolve()==SELF and Path.cwd()==ROOT
    held={SELF:hold(SELF,args.operator_bytes,args.operator_sha256)}
    for row in CURRENT_PROBE_ROWS:
        path=Path(row['path']); proof=hold(path,row['bytes'],row['sha256'])
        assert list(proof[0][:-1])==row['current_physical']
        assert [list(p) for p in proof[0][-1]]==row['parents']
        held[path]=proof
    freeze_path=HERE/'SOURCE-FREEZE.json';held[freeze_path]=hold(freeze_path,FREEZE_BYTES,FREEZE_SHA)
    freeze=json.loads(held[freeze_path][1])
    assert freeze['row_count']==452 and len(freeze['owned_files'])==138 and len(freeze['external_files'])==314
    for row in freeze['owned_files']:
        name=PurePosixPath(row['candidate_path']);assert not name.is_absolute() and '..' not in name.parts
        path=HERE/str(name);held[path]=hold(path,row['bytes'],row['sha256'])
    for row in freeze['external_files']:
        name=PurePosixPath(row['path']);assert not name.is_absolute() and '..' not in name.parts
        path=ROOT/str(name);held[path]=hold(path,row['bytes'],row['sha256'])
    plan=json.loads(held[HERE/'COMMAND-MANIFEST.json'][1])
    assert held[HERE/'COMMAND-MANIFEST.json'][2:]==(MANIFEST_BYTES,MANIFEST_SHA)
    assert plan['case_names']==CASE_NAMES and plan['expected_cases']==5
    assert not os.path.lexists(HERE/'execution/TERMINAL.json')
    basetemp=HERE/'pytest-temp'
    def direct_manifests():
        found=[]
        for test_dir in sorted(basetemp.iterdir()):
            item=test_dir.lstat()
            if stat.S_ISLNK(item.st_mode):
                continue
            if not stat.S_ISDIR(item.st_mode):
                continue
            parents(test_dir)
            output=test_dir/'output'
            if not os.path.lexists(output):
                continue
            parents(output)
            for folder in sorted(output.iterdir()):
                parents(folder)
                assert folder.name.startswith('mix-job-') and len(folder.name)==40
                if os.path.lexists(folder/'result.json'):found.append(folder/'result.json')
        assert len(found)==1
        return found
    manifest_path=Path(CURRENT_PROBE_ROWS[-1]['path'])
    assert direct_manifests()==[manifest_path]
    source_roots={ROOT:parents(ROOT),HERE:parents(HERE)}
    generated={}
    def final():
        assert all(parents(p)==v for p,v in source_roots.items())
        assert members(ROOT,'src/djai')==freeze['production_members']
        assert members(ROOT,'tests')==freeze['permanent_test_members']
        assert members(ROOT,'scripts')==freeze['script_members']
        assert members(HERE,'src/djai')==freeze['prospective_production_members']
        expected=sorted(r['candidate_path'] for r in freeze['owned_files'] if r['candidate_path'].startswith('tests/') and r['candidate_path'].endswith('.py'))
        assert members(HERE,'tests')==expected
        assert direct_manifests()==[manifest_path] and not os.path.lexists(HERE/'execution/TERMINAL.json')
        prove(held);prove(generated)
    final()
    metadata={};records=[];omissions=[]
    def retain(path,name,role='original_guard_or_test_producer'):
        assert name not in metadata and len(metadata)<31
        proof=capture(path,4*1024**2)
        if path in held:assert proof==held[path]
        elif path in generated:assert proof==generated[path]
        else:held[path]=proof
        metadata[name]=proof[1]
        records.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},
            'original_physical':proof[0],'capture_scope':'Current stable metadata capture after failed original collection; probe owners retained for seven specified rows.',
            'producer_role':role})
    def optional(path,name):
        if os.path.lexists(path):retain(path,name)
        else:omissions.append({'path':str(path),'reason':'original_producer_did_not_publish_leaf'})
    guard_path=Path(CURRENT_PROBE_ROWS[2]['path']); retain(guard_path,'guard/result.json')
    guard=json.loads(metadata['guard/result.json'])
    dispatch_path=HERE/'execution/DISPATCH.json';retain(dispatch_path,'operator/DISPATCH.json')
    dispatch=json.loads(metadata['operator/DISPATCH.json'])
    assert guard['status']=='complete' and guard['returncode']==0 and guard['source_inventory_unchanged'] is True
    assert dispatch['command'][5]=='--' and guard['command']==dispatch['command'][6:]
    assert guard['limits']==dispatch['limits']
    assert guard['output_directory']==str(guard_path.parent)
    for leaf in ('stdout.txt','stderr.txt'):
        retain(guard_path.parent/leaf,'guard/'+leaf)
        assert hashlib.sha256(metadata['guard/'+leaf]).hexdigest()==guard[leaf[:-4]+'_sha256']
    retain(HERE/'tests.xml','tests.xml')
    for leaf in ('guard-parent-stdout.txt','guard-parent-stderr.txt'):
        retain(HERE/'execution'/leaf,'operator/'+leaf)
    for leaf in ('prepared-natural-diagnostic.json','native-coordinate-qualification.json'):
        retain(HERE/'evidence'/leaf,'inputs/'+leaf,'byte_exact_historical_transport_input_current_owner')
    retain(manifest_path,'core/result.json');core=json.loads(metadata['core/result.json']);folder=manifest_path.parent
    assert core['manifest_path']==str(manifest_path)
    for leaf in ('request.json','planning.json'):optional(folder/leaf,'core/'+leaf)
    optional(folder/'prepared-entry/unsupported.json','core/unsupported.json')
    for i,path in enumerate(core.get('map_paths',[])):
        assert i<2;path=Path(path);assert path.is_relative_to(folder);retain(path,'core/map-'+str(i)+'.json')
    for i,item in enumerate(core.get('automatic_analysis',[])):
        assert i<2;path=Path(item['closure']['manifest_path']);assert path.is_relative_to(folder)
        retain(path,'core/automatic-'+str(i)+'.json')
    omissions.append({'path':str(HERE/'execution/TERMINAL.json'),'reason':'Original dispatcher failed before terminal publication; never recreated.'})
    final();assert OUTPUT.parent==Path('/tmp') and not os.path.lexists(OUTPUT);OUTPUT.mkdir(exist_ok=False)
    output_owner=parents(OUTPUT);receipt=OUTPUT/'CONTINUATION.json'
    post={'canonical_external_rows':314,'candidate_rows':138,'canonical_production_members':116,
        'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':130,'errors':[],
        'temporal_scope':'Fresh metadata-continuation source proof; no retroactive original-dispatch terminal claim.'}
    generated[receipt]=publish(receipt,encode({'schema':'natural-five-metadata-continuation-v1','status':'original_metadata_collected',
        'original_dispatcher_returncode':1,'original_guard_returncode':0,'original_guard_path':str(guard_path),
        'current_probe_reference':PROBE_REFERENCE,'source_postflight':post,'no_test_or_model_replay':True,
        'original_terminal_recreated':False,'qualification_claimed':False}),completion=True)
    try:
        retain(receipt,'operator/CONTINUATION.json','new_metadata_continuation_only')
        collection={'schema':'natural-contract-five-original-metadata-continuation-stream-v1','guard_status_as_recorded':guard['status'],
            'guard_returncode_as_recorded':0,'operator_returncode':1,'continuation_returncode':0,
            'original_records':records,'original_omissions':omissions,'source_postflight':post,
            'source_freeze_reference':{'path':str(freeze_path),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
            'source_manifest_reference':{'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
            'counts_not_inferred':True,'media_or_model_bodies_collected':False,'qualification_claimed':False,
            'natural_acceptance':False,'canonical_activation':False}
        metadata['COLLECTION.json']=encode(collection)
        assert len(metadata)<=32 and sum(map(len,metadata.values()))<=16*1024**2
        final();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for name,body in metadata.items():archive.writestr(name,body)
        packed=buffer.getvalue();assert len(packed)<=16*1024**2
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            assert archive.namelist()==list(metadata) and archive.testzip() is None
            assert all(archive.read(name)==body for name,body in metadata.items())
        final();assert parents(OUTPUT)==output_owner
        digest=hashlib.sha256(packed).hexdigest()
        print('NATURAL_CONTRACT_FIVE_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
        encoded=base64.b64encode(packed).decode('ascii')
        for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
        final();print('NATURAL_CONTRACT_FIVE_METADATA_END '+str(len(packed))+' '+digest,flush=True)
        final();assert parents(OUTPUT)==output_owner
    except BaseException as primary:
        try:
            if physical(receipt)==generated[receipt][0]:receipt.unlink()
        except BaseException as secondary:primary.add_note('Owned continuation receipt cleanup failed: '+repr(secondary))
        raise
    return 0


if __name__=='__main__':raise SystemExit(main())
