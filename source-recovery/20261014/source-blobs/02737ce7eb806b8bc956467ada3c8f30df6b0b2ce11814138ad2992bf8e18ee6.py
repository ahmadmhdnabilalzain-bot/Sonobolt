"""Build an inactive equal-length admission successor; never import or run targets."""
import ast
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path('C:/Users/Opera/Projects/DJAI')
BASE = ROOT / '.runtime/discovery-current-pyin28-preparation'
OLD = BASE / 'packet'
OUT = BASE / 'same-size-successor'
PACKET = OUT / 'packet'
ATTEMPT = '052eb446d4544c5d95280fcb2f0cb8e31'
TMP = '/tmp/djai-discovery-pyin28-' + ATTEMPT
WORK = '/workspaces/djai-engine'
TARGET = 'development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json'

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()

def row(name, body):
    return {'path': name, 'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()}

def ref(path):
    return row(path.relative_to(ROOT).as_posix(), path.read_bytes())

def functions(source):
    return {n.name: ast.dump(n, include_attributes=False) for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}

original_association_body = (BASE / 'SOURCE-ASSOCIATION.json').read_bytes()
original_association = json.loads(original_association_body)
assert row('', original_association_body)['sha256'] == '7f124e4aebc63f9c118f7a21af68bbeebcaefea4f9bcb18c78b767784c24249c'
assert len(original_association_body) == 14526
for item in original_association['transfer_allowlist']:
    assert row(item['path'], (OLD / item['path']).read_bytes()) == item
before = (OLD / 'inputs/ORIGINAL-ASSOCIATION.json').read_bytes()
after = (OLD / 'inputs/PROPOSED-ASSOCIATION.json').read_bytes()
assert len(before) == len(after) == 132606 and (ROOT / TARGET).read_bytes() == before
inventory = json.loads((OLD / 'inputs/BEFORE-SOURCE.json').read_bytes())
assert inventory['row_count'] == len(inventory['rows']) == 320
for item in inventory['rows']:
    assert row(item['path'], (ROOT / item['path']).read_bytes()) == item
PACKET.mkdir(parents=True, exist_ok=False)
files = {}

def put(name, value):
    body = value if isinstance(value, bytes) else encoded(value)
    path = PACKET / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('xb') as stream:
        stream.write(body)
    files[name] = row(name, body)
    return files[name]

pins = {}
for item in original_association['transfer_allowlist']:
    if item['path'].startswith('inputs/'):
        pins[item['path']] = put(item['path'], (OLD / item['path']).read_bytes())
manifest = json.loads((OLD / 'CONTROL-MANIFEST.json').read_bytes())
old_tmp = manifest['metadata_root']
old_attempt = manifest['attempt']
manifest['attempt'] = ATTEMPT
manifest['metadata_root'] = TMP
for key in ('parent_argv', 'child_argv'):
    manifest[key] = [v.replace(old_tmp, TMP) for v in manifest[key]]
for key in ('basetemp', 'junit'):
    manifest[key] = manifest[key].replace(old_tmp, TMP)
manifest['admission_edit_mode'] = 'serialized_same_size_original_fd_not_atomic'
manifest['root_serialization_precondition'] = 'All numerical/test/source-mutating jobs closed before invocation; no concurrent reader or writer of this admission JSON throughout editing.'
manifest['workspace_stage_created'] = False
manifest['exact_existing_length'] = 132606
manifest_ref = put('CONTROL-MANIFEST.json', manifest)
pins['CONTROL-MANIFEST.json'] = manifest_ref
original_installer = (OLD / 'install_admission_once.py').read_text()
prefix = original_installer[:original_installer.index('def main():')]
prefix = prefix.replace(old_tmp, TMP).replace(old_attempt, ATTEMPT)
lines = prefix.splitlines(keepends=True)
assert sum(line.startswith('PINS=') for line in lines) == 1
prefix = ''.join('PINS=' + repr(pins) + '\n' if line.startswith('PINS=') else line for line in lines)
installer_main = r'''
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--self-bytes',required=True,type=int);parser.add_argument('--self-sha256',required=True)
    parser.add_argument('--serialized-no-jobs',required=True,action='store_true');args=parser.parse_args()
    held,m,inventory,membership=load_inputs('install_admission_same_size_once.py',args.self_bytes,args.self_sha256)
    require(args.serialized_no_jobs and m['admission_edit_mode']=='serialized_same_size_original_fd_not_atomic' and m['exact_existing_length']==132606 and m['workspace_stage_created'] is False,'Explicit serialized same-size operation required.')
    for row in inventory['rows']:
        row_shape(row);path=relative(ROOT,row['path']);held[path]=hold(path,(row['bytes'],row['sha256']))
    target=ROOT/TARGET;before=held[target];proposed=held[TMP_ROOT/'inputs/PROPOSED-ASSOCIATION.json']
    require(before[0]==held[TMP_ROOT/'inputs/ORIGINAL-ASSOCIATION.json'][0] and identity(before[0])==(m['admission_before']['bytes'],m['admission_before']['sha256']),'Original admission differs.')
    require(identity(proposed[0])==(m['admission_after']['bytes'],m['admission_after']['sha256']),'Proposed admission differs.')
    require(len(before[0])==len(proposed[0])==before[1][4]==m['admission_before']['bytes']==m['admission_after']['bytes']==132606,'Exact existing equal length required; no resize permitted.')
    reprove(held,{});membership()
    folder=TMP_ROOT/'admission-installation';parents=ancestry(folder);require(not os.path.lexists(folder),'One-use admission attempt exists.');folder.mkdir()
    owner=fields(folder.lstat())[:3];backup=None;receipt=None;published={};written_bytes=0;fd_opened=False
    def final():
        require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents,'Original admission directory changed.')
        reprove(held,published);membership()
        if backup is not None:require(hold(backup[0])==backup[1],'Original backup changed.')
    def fd_readback(stream,expected):
        observed=fields(os.fstat(stream.fileno()))
        require(observed[:5]==before[1][:5] and fields(target.lstat())==observed and ancestry(target)==before[2],'Original same-size FD/path owner or ancestors changed.')
        stream.seek(0);body=stream.read(132607)
        require(body==expected and len(body)==132606 and fields(os.fstat(stream.fileno()))==observed and fields(target.lstat())==observed and ancestry(target)==before[2],'Original FD full-body readback changed.')
        return observed
    try:
        final();path=folder/'ORIGINAL-ASSOCIATION.json';backup=(path,owned_write(path,before[0],ancestry(path)))
        final();require(hold(target)==before,'Original admission changed before opening writable FD.')
        # No O_CREAT, O_TRUNC, resize, replacement, restore, or workspace staging.
        descriptor=os.open(target,os.O_RDWR|os.O_NOFOLLOW|os.O_CLOEXEC);fd_opened=True
        try:
            stream=os.fdopen(descriptor,'r+b',buffering=0)
        except BaseException:
            os.close(descriptor)
            raise
        with stream:
            require(fd_readback(stream,before[0])==before[1],'Original writable FD differs from frozen before state.')
            final();require(fd_readback(stream,before[0])==before[1],'Original writable FD changed before first write.')
            expected=before[0]
            while written_bytes<132606:
                fd_readback(stream,expected)
                end=min(written_bytes+65536,132606);stream.seek(written_bytes)
                count=stream.write(memoryview(proposed[0])[written_bytes:end])
                require(type(count) is int and 0<count<=end-written_bytes,'Bounded same-size write made no valid progress.')
                written_bytes+=count
                expected=proposed[0][:written_bytes]+before[0][written_bytes:]
                fd_readback(stream,expected)
            stream.flush();os.fsync(stream.fileno())
            observed=fd_readback(stream,proposed[0]);installed=hold(target,identity(proposed[0]))
            require(installed[1]==observed and installed[1][:5]==before[1][:5] and installed[2]==before[2] and fields(os.fstat(stream.fileno()))==observed,'Completed edit lost original owner, size, or ancestors.')
        require(hold(target)==installed,'Edited admission changed at original FD close.')
        published[target]=installed;final()
        value={'schema':'discovery-pyin28-same-size-admission-installed-v1','status':'metadata_installed_strict28_pending','attempt':ATTEMPT,
               'edit_mode':'serialized_same_size_original_fd_not_atomic','serialized_no_jobs_asserted':True,'atomic':False,'workspace_stage_created':False,'length_unchanged':132606,'bytes_written':written_bytes,
               'manifest':PINS['CONTROL-MANIFEST.json'],'installed':m['admission_after'],
               'original':{'physical':before[1],'parents':before[2]},
               'backup':{'path':str(backup[0]),'physical':backup[1][1],'parents':backup[1][2],'bytes':len(before[0]),'sha256':identity(before[0])[1]},
               'published':{'path':str(target),'physical':installed[1],'parents':installed[2]},
               'full_source_rows':inventory['row_count'],'production':116,'permanent':126,'scripts':53,
               'tests_executed':False,'production_or_test_source_changed':False,'CI_acceptance':False,'merge_clearance':False}
        out=folder/'INSTALLED.json';receipt=(out,owned_write(out,encoded(value),ancestry(out)));final()
        require(hold(out)==receipt[1],'Original receipt changed.');print(json.dumps({'receipt':str(out),'bytes':len(receipt[1][0]),'sha256':identity(receipt[1][0])[1]}),flush=True)
        final();require(hold(out)==receipt[1],'Original receipt changed after footer.')
    except BaseException as error:
        if receipt is not None:remove_owned(receipt[0],receipt[1][1][:4],receipt[1][2])
        # Preserve target as found, including partial own edits or foreign replacement.
        # A best-effort TMP-only diagnostic never serves as a success receipt.
        try:
            require(fields(folder.lstat())[:3]==owner and ancestry(folder)==parents,'Failure directory authority changed.')
            failure={'status':'failed_no_success_receipt','attempt':ATTEMPT,'error_type':type(error).__name__,'edit_mode':'serialized_same_size_original_fd_not_atomic','fd_opened':fd_opened,'bytes_reported_written':written_bytes,'target_may_be_partially_edited':fd_opened,'automatic_restore_attempted':False,'workspace_stage_created':False,'tests_executed':False}
            failure_path=folder/'FAILED.json';owned_write(failure_path,encoded(failure),ancestry(failure_path))
        except BaseException:
            pass
        raise
if __name__=='__main__':main()
'''
installer_ref = put('install_admission_same_size_once.py', (prefix + installer_main).encode())
original_dispatcher = (OLD / 'dispatch_once.py').read_text()
dispatcher = original_dispatcher.replace(old_tmp, TMP).replace(old_attempt, ATTEMPT)
lines = dispatcher.splitlines(keepends=True)
dispatcher = ''.join('PINS=' + repr(pins) + '\n' if line.startswith('PINS=') else line for line in lines)
dispatcher = dispatcher.replace("require(not any(x in EXPECTED for x in ['-k','-m','--deselect']) or EXPECTED.count('-m')==1 and EXPECTED[EXPECTED.index('-m')+1]=='pytest','No selection weakening.')", "require(EXPECTED.count('-m')==1 and EXPECTED[EXPECTED.index('-m')+1]=='pytest' and not any(x=='-k' or x.startswith('--deselect') for x in EXPECTED),'No selection weakening.')")
dispatcher = dispatcher.replace('discovery-pyin28-one-json-admission-installed-v1', 'discovery-pyin28-same-size-admission-installed-v1')
needle = "    target=ROOT/TARGET;require(receipt['published']['path']"
assert dispatcher.count(needle) == 1
extra = "    require(receipt['edit_mode']=='serialized_same_size_original_fd_not_atomic' and receipt['atomic'] is False and receipt['workspace_stage_created'] is False and receipt['length_unchanged']==receipt['bytes_written']==132606 and receipt['serialized_no_jobs_asserted'] is True,'Exact serialized original-FD receipt required.')\n    require(receipt['original']['physical'][:5]==receipt['published']['physical'][:5] and receipt['original']['parents']==receipt['published']['parents'],'Original same-size owner/ancestors were not retained.')\n"
dispatcher = dispatcher.replace(needle, extra + needle)
dispatcher_ref = put('dispatch_once.py', dispatcher.encode())
helper_source = (ROOT / '.runtime/discovery-retention-tmp-installation-successor/packet/install_once.py').read_text()
helper_source = helper_source[helper_source.index('def require('):helper_source.index('def main():')]
helpers = functions(helper_source)
assert len(helpers) == 12
for name in ('install_admission_same_size_once.py', 'dispatch_once.py'):
    source = (PACKET / name).read_bytes()
    ast.parse(source);compile(source,name,'exec')
    actual = functions(source)
    assert all(actual[name] == value for name, value in helpers.items())
assert 'os.replace(' not in (PACKET / 'install_admission_same_size_once.py').read_text()
assert 'stream.truncate(' not in (PACKET / 'install_admission_same_size_once.py').read_text()
assert manifest['expected_cases'] == json.loads((OLD / 'CONTROL-MANIFEST.json').read_bytes())['expected_cases']
freeze_ref = put('SOURCE-FREEZE.json', {'schema':'discovery-current-pyin28-same-size-transfer-freeze-v1','status':'source_only_unexecuted','metadata_root':TMP,'files':[files[k] for k in sorted(files)],'source_activation':False,'tests_executed':False})
transfer = [files[k] for k in sorted(files)]
association = dict(original_association)
association.update(schema='discovery-current-pyin28-same-size-source-preparation-v1', metadata_root=TMP, source_freeze=freeze_ref, manifest=manifest_ref, installer=installer_ref, dispatcher=dispatcher_ref, transfer_allowlist=transfer)
association['atomic_predecessor_preserved'] = ref(BASE / 'SOURCE-ASSOCIATION.json')
association['atomic_predecessor_zip_preserved'] = ref(BASE / 'source-packet.zip')
association['edit_mode'] = 'serialized_same_size_original_fd_not_atomic'
association['external_serialization_precondition'] = manifest['root_serialization_precondition']
association['serialization_flag_is_operator_assertion_not_process_detection'] = True
association['source_inventory']['direct_and_integrated_rows'] = 264
association['disk_prerequisite'] = {'workspace_stage_created':False,'exact_existing_length':132606,'backup_and_metadata_under_fixed_TMP':True,'zero_allocation_guaranteed':False,'note':'No new workspace file or resize is requested. Filesystem copy-on-write or metadata allocation can still fail; partial original-owner edits and backup remain, without success receipt.'}
association['future_install_argv'] = [WORK+'/.venv/bin/python','-I','-B',TMP+'/install_admission_same_size_once.py','--self-bytes',str(installer_ref['bytes']),'--self-sha256',installer_ref['sha256'],'--serialized-no-jobs']
association['future_dispatch_argv'] = [WORK+'/.venv/bin/python','-I','-B',TMP+'/dispatch_once.py','--self-bytes',str(dispatcher_ref['bytes']),'--self-sha256',dispatcher_ref['sha256'],'--installation-bytes','ROOT_SUPPLIES_ACTUAL_RECEIPT_LENGTH','--installation-sha256','ROOT_SUPPLIES_ACTUAL_RECEIPT_SHA256']
association['actual_guard_argv'] = manifest['parent_argv']
association['junit'] = manifest['junit']
association['remaining_root_gates'] = ['Close all numerical/test/source-mutating jobs and exclude concurrent admission readers/writers before invoking this serialized, non-atomic edit.','Independently review this successor, including partial-failure preservation and exact same-size original-FD authority.','Invoke the sole JSON admission edit and independently qualify its actual success receipt before launch.','Launch exact strict28 once with mandatory flag; require original28 unique PASS,0FAIL,0ERROR,0SKIP and full-source postflight.','Historical28, canonical10 and full126 results do not substitute for this fresh strict28 result.']
with (OUT / 'SOURCE-ASSOCIATION.json').open('xb') as stream:
    stream.write(encoded(association))
(OUT/'README.md').write_text('''# Inactive same-size strict pYIN28 admission successor

This preserves the atomic predecessor. No operator has been invoked, no cloud call or test has run, and the active admission remains unchanged.

The sole prospective workspace edit is the existing CURRENT-SOURCE-ASSOCIATION.json: exactly132606 bytes before and after, changing only the integrated automatic_analysis.py byte/hash row to85159/2837. All original28 test/fixture source bytes, cases, flags, rate grids, native implementation observers, full real-worker assertions, tolerances and resource limits remain frozen.

The operator first holds all320 source rows (including264 direct/integrated source rows and116/126 canonical membership), all53 scripts, pinned metadata and original ancestors. It writes its original JSON backup only under the fixed TMP root. It opens the existing file O_RDWR|O_NOFOLLOW without creating, truncating, resizing or replacing it, verifies the original FD and complete old body, then writes bounded chunks strictly inside132606 bytes. Every chunk has complete FD readback and original device/inode/mode/nlink/size/ancestor checks. It flushes/fsyncs, reholds exact new bytes and the original owner, then repeats full-source proof before and after writing the success receipt.

This is serialized in-place editing, not atomic replacement or atomic compare-and-swap. Root must first close all numerical/test/source-mutating jobs and exclude concurrent readers/writers. The mandatory --serialized-no-jobs flag records that operator assertion; it does not inspect or stop processes. Partial failure is preserved, with the original TMP backup and best-effort TMP failure diagnostic; there is no automatic restore and no success receipt. A foreign file is never deliberately restored, resized, deleted or adopted. There is no workspace stage; filesystem copy-on-write/metadata allocation can still fail, so zero disk allocation is not guaranteed.

The dispatcher requires the actual receipt with retained original owner/size and exact after bytes. It uses the same original three test files and mandatory DJAI_PYIN_CANONICAL=1, CPU2,600seconds,3072MiB tree cap,256MiB available floor and1536MiB minimum launch. Scratch/JUnit metadata use this fixed TMP root and the existing TMP guard writes under /tmp/djai-guarded-verification. There are no selection filters or skip allowances.

Root must independently associate raw guard/JUnit/stdout/stderr to exactly28 unique PASS cases, no skips/errors/failures, launch source hashes and fresh full-source postflight. This packet earns no test, musical-quality, CI or merge acceptance.
''',encoding='utf-8')
with zipfile.ZipFile(OUT/'source-packet.zip','x',compression=zipfile.ZIP_DEFLATED) as archive:
    for item in transfer:
        archive.writestr(item['path'],(PACKET/item['path']).read_bytes())
with zipfile.ZipFile(OUT/'source-packet.zip') as archive:
    assert archive.testzip() is None and sorted(archive.namelist()) == [r['path'] for r in transfer]
    for item in transfer:
        assert row(item['path'],archive.read(item['path'])) == item
assert (ROOT/TARGET).read_bytes() == before
assert (BASE/'SOURCE-ASSOCIATION.json').read_bytes() == original_association_body
for item in inventory['rows']:
    assert row(item['path'],(ROOT/item['path']).read_bytes()) == item
for name in ('SOURCE-ASSOCIATION.json','source-packet.zip'):
    print(json.dumps(ref(OUT/name)))
print(json.dumps({'installer':installer_ref,'dispatcher':dispatcher_ref,'manifest':manifest_ref,'freeze':freeze_ref,'tmp':TMP,'rows':320,'unchanged_cases':28}))
