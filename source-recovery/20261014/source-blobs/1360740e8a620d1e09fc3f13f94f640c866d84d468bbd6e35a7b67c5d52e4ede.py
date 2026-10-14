"""Same-host original supervisor grant, using the genuine private-job context.

The authentic launcher remains unactivated until its separate admission release.
Test operation substitution is internal and never encoded in a grant.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import stat
import time
import psutil

GRANT_LIMIT = 2 * 1024**2
POLICY = 'jam-alt-original-supervisor-grant-v1'
LAUNCHER_RELATIVE = '/tmp/djai-jamalt-discovery-family-768024a08a574d5297ea3adfdc80a6ae/launcher_candidate.py'
LAUNCHER_PIN = (32315, '649d46793444482f9f59a0efbbe88ad7573aa64d6525ec08bea534e052f764eb')
CURRENT_ADMISSION_PIN = (187559, '1720f6997f496754db4b63e021549520628cd3acd2784beb02d930dd0ca27d9f')
ALIAS_CONTROLLER_PIN = (17313, 'c78fc50349a9c9eeb9ba22e05c4d982dd4f09df686129f365e90fca914ea5e0f')
LEGACY_CONTROLLER_PIN = (14313, '4dce6a43cb6cab42ae634d1f15c3fdaf71c640da8db6015eb7a94b7a2d0ee769')
_NATIVE_CLOCK = time.monotonic


def _physical(path, *, directory=False):
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Grant authority must use its original physical absolute path.')
    for part in [*path.parents, path]:
        row = part.lstat()
        if stat.S_ISLNK(row.st_mode) or getattr(row, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Grant authority contains a link/reparse point.')
    row = path.lstat()
    if directory:
        if not stat.S_ISDIR(row.st_mode):
            raise ValueError('Grant root is not a physical directory.')
    elif not stat.S_ISREG(row.st_mode) or row.st_nlink != 1 or row.st_size > 2*1024**3:
        raise ValueError('Grant authority must be a bounded single-link regular file.')
    return [row.st_dev, row.st_ino, row.st_size, row.st_mtime_ns, row.st_ctime_ns]


def _identity(path):
    path = Path(path)
    before = _physical(path)
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024**2), b''):
            value.update(block)
    if _physical(path) != before:
        raise ValueError('Original authority changed during its full byte pass.')
    return {'path': str(path), 'size': before[2], 'sha256': value.hexdigest(), 'physical': before}


def _read(path, limit):
    before = _physical(path)
    if before[2] > limit:
        raise ValueError('Original grant/journal exceeds its JSON budget.')
    with Path(path).open('rb') as stream:
        raw = stream.read(limit+1)
    if len(raw) > limit or _physical(path) != before:
        raise ValueError('Original grant/journal changed or grew during bounded read.')
    value = json.loads(raw.decode('utf-8'), parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    if not isinstance(value, dict):
        raise ValueError('Original grant/journal is not an object.')
    return raw, value


def _verify_rows(rows):
    for row in rows:
        if (not isinstance(row, dict) or set(row) != {'path','size','sha256','physical'}
                or _identity(Path(row['path'])) != row):
            raise ValueError('Original grant/source/code/runtime authority changed.')


def _interpreter_launch(path):
    """Bind an original launch spelling separately from its physical target."""
    path=Path(path)
    if not path.is_absolute():raise ValueError('Original interpreter launch path must be absolute.')
    ancestors=[]
    for parent in path.parents:
        _physical(parent,directory=True)
        row=parent.lstat()
        ancestors.append([str(parent),row.st_dev,row.st_ino,row.st_mode])
    def alias_stamp():
        row=path.lstat()
        if getattr(row,'st_file_attributes',0)&0x400 or not (stat.S_ISLNK(row.st_mode) or stat.S_ISREG(row.st_mode)) or row.st_nlink!=1:
            raise ValueError('Original interpreter alias must be a regular file or a single-link symbolic link.')
        return [row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,row.st_mtime_ns,row.st_ctime_ns], os.readlink(path) if stat.S_ISLNK(row.st_mode) else None
    before,link=alias_stamp();resolved=path.resolve(strict=True);target=_identity(resolved)
    if alias_stamp()!=(before,link) or path.resolve(strict=True)!=resolved:
        raise ValueError('Original interpreter alias changed during target verification.')
    after=[]
    for parent in path.parents:
        _physical(parent,directory=True)
        row=parent.lstat();after.append([str(parent),row.st_dev,row.st_ino,row.st_mode])
    if after!=ancestors:raise ValueError('Original interpreter launch ancestry changed.')
    return {'path':str(path),'resolved_path':str(resolved),'sha256':target['sha256'],
            'size':target['size'],'physical':before,'link_target':link,
            'target_physical':target['physical'],'ancestors':ancestors}

def _controller_base(launch, child):
    """Admit explicitly pinned producer epochs with their original argv policy."""
    implementation = launch['execution']['implementation']
    extra = launch['jam_supervisor']
    controller = _identity(Path(implementation['controller_path']))
    epoch = (controller['size'], controller['sha256'])
    if controller['sha256'] != implementation['controller_sha256']:
        raise ValueError('Original controller bytes differ from its launch authority.')
    if epoch == LEGACY_CONTROLLER_PIN:
        if 'interpreter_launch' in extra:
            raise ValueError('Legacy producer cannot invent a new alias policy.')
        return [implementation['python_path'], str(child)]
    if epoch != ALIAS_CONTROLLER_PIN:
        raise ValueError('Unknown controller source epoch cannot issue an admitted grant.')
    binding = extra.get('interpreter_launch')
    if not isinstance(binding, dict):
        raise ValueError('Earned alias producer requires its original launch binding.')
    actual = _interpreter_launch(Path(binding['path']))
    if (json.dumps(actual, sort_keys=True, allow_nan=False) != json.dumps(binding, sort_keys=True, allow_nan=False)
            or actual['resolved_path'] != implementation['python_path']
            or actual['sha256'] != implementation['python_sha256']):
        raise ValueError('Original interpreter alias/target/ancestry differs from the issued grant.')
    return [actual['path'], str(child)]


def consume_grant(path, expected_sha256):
    """Bind the original live issuer/journal then use genuine from_launch."""
    path = Path(path)
    raw, launch = _read(path, GRANT_LIMIT)
    digest = hashlib.sha256(raw).hexdigest()
    if (not isinstance(expected_sha256, str) or len(expected_sha256) != 64
            or digest != expected_sha256):
        raise ValueError('Original grant digest differs from command admission.')
    try:
        extra = launch['jam_supervisor']
        execution = launch['execution']
        root = Path(extra['project_root'])
        folder = path.parent
        _physical(root, directory=True)
        _physical(folder, directory=True)
        if (extra['policy_version'] != POLICY or path.name != 'launcher-grant.json'
                or folder.parent != Path('/tmp/djai-jamalt-discovery-verification')
                or not folder.name.startswith('guarded-')
                or Path(launch['output_root']) != folder/'worker'
                or launch['duration_seconds'] != 60. or launch['instructions'] is not None
                or len(launch['paths']) != 2 or len(set(launch['paths'])) != 2):
            raise ValueError('Grant is outside its fixed original source/output policy.')
        implementation = execution['implementation']
        child = Path(__file__).resolve()
        base = _controller_base(launch, child)
        if extra['command'] != base or extra['child_identity'] != _identity(child):
            raise ValueError('Grant fixed child command/code identity changed.')
        rows = extra['authority_rows']
        if not isinstance(rows, list) or not rows:
            raise ValueError('Original grant authority rows are missing.')
        _verify_rows(rows)
        members = sorted(str(p) for p in (root/'src/djai').glob('*.py'))
        if (sorted(extra['source_hashes']) != members
                or {row['path']:row['sha256'] for row in implementation['source_inventory']} != extra['source_hashes']):
            raise ValueError('Original source implementation membership/bindings differ.')
        issuer_pid, issuer_birth = execution['supervisor_pid'], execution['supervisor_birth']
        if type(issuer_pid) is not int or issuer_pid <= 0 or isinstance(issuer_birth,bool) or not isinstance(issuer_birth,(int,float)) or not math.isfinite(issuer_birth):
            raise ValueError('Original issuer identity is malformed.')
        issuer = psutil.Process(issuer_pid)
        current = psutil.Process()
        command = issuer.cmdline()
        if (issuer.create_time() != issuer_birth or not issuer.is_running()
                or current.ppid() != issuer_pid
                or len(command) < 3 or Path(command[1]) != Path(implementation['controller_path'])
                or command[2:] != ['--jam-alt-launcher']):
            raise ValueError('Live issuer birth/parent/fixed command does not match.')
        if 'interpreter_launch' in extra:
            # The live issuer may use a relative spelling or pythonw; its own
            # resolved original runtime role is distinct from the child argv.
            observed_issuer = _interpreter_launch(Path(command[0]).absolute())
            if (observed_issuer['resolved_path'] != implementation['supervisor_python_path']
                    or observed_issuer['sha256'] != implementation['supervisor_python_sha256']):
                raise ValueError('Live issuer interpreter differs from its original runtime authority.')
        if psutil.Process(issuer_pid).create_time() != issuer_birth or current.ppid() != issuer_pid:
            raise ValueError('Original issuer changed during command discovery.')
        journal = folder/'result.json'
        journal_raw, saved = _read(journal, 2*1024**2)
        reference = {'path':str(path),'bytes':len(raw),'sha256':digest}
        argv = [*base,'--grant',str(path),'--sha256',digest]
        if (saved.get('status') != 'running' or saved.get('command') != argv
                or saved.get('supervisor_grant') != reference
                or saved.get('source_hashes_at_launch') != extra['source_hashes']
                or saved.get('output_directory') != str(folder)):
            raise ValueError('Original live supervisor journal does not bind this exact grant/argv.')
        # Native constructor retains all original type/resource/time/archive checks.
        from djai.mix_execution import ExecutionContext
        context, native_launch = ExecutionContext.from_launch(path, digest)
        if native_launch != launch:
            raise ValueError('Native context consumed a different original grant buffer.')
        _verify_rows(rows)
        if _read(path,GRANT_LIMIT)[0] != raw or _read(journal,2*1024**2)[0] != journal_raw:
            raise ValueError('Original launch/journal changed during context reconstruction.')
        if _controller_base(launch, child) != base:
            raise ValueError('Original controller/alias command changed during native reconstruction.')
        return context, deepcopy(launch)
    except (KeyError, TypeError, AttributeError, OSError, UnicodeError) as error:
        raise ValueError('Invalid original supervisor grant: '+str(error)) from error


def _admit_default_release(project_root):
    """Queued pair admission; old software/performance records remain historical."""
    project_root = Path(project_root)
    path = project_root / LAUNCHER_RELATIVE
    admission_path = path.parent / 'CURRENT-ADMISSION.json'
    row, admission_row = _identity(path), _identity(admission_path)
    if ((row['size'], row['sha256']) != LAUNCHER_PIN
            or CURRENT_ADMISSION_PIN is None
            or (admission_row['size'], admission_row['sha256']) != CURRENT_ADMISSION_PIN):
        raise ValueError('Current116 launcher/admission is unsealed or changed.')
    raw, declared = _read(admission_path, 512*1024)
    if (hashlib.sha256(raw).hexdigest() != admission_row['sha256']
            or declared.get('schema') != 'jamalt-discovery-current116126-source-admission-v1'
            or declared.get('status') != 'source_proposed_runtime_actual_qualifications_required'
            or declared.get('activation') is not False or declared.get('merge_clearance') is not False
            or declared.get('natural_acceptance') is not False
            or set(declared.get('files', {})) != {'launcher_candidate.py','CODE-PINS.json','FIXED-PROTOCOL.json','PAIR-PINS.json'}
            or declared['files']['launcher_candidate.py'] != {'bytes': LAUNCHER_PIN[0], 'sha256': LAUNCHER_PIN[1]}):
        raise ValueError('New pair source admission scope differs.')
    retained = [row, admission_row]
    for name, expected in declared['files'].items():
        actual = _identity(path.parent/name)
        if expected != {'bytes': actual['size'], 'sha256': actual['sha256']}:
            raise ValueError('New loader source/configuration differs.')
        retained.append(actual)

    def retain_reference(reference):
        if not isinstance(reference, dict) or set(reference) != {'path','bytes','sha256'}:
            raise ValueError('Original metadata reference is malformed.')
        spelling = Path(reference['path'])
        target = spelling if spelling.is_absolute() else project_root/spelling
        if '..' in spelling.parts or target.resolve() != target:
            raise ValueError('Original metadata path is indirect.')
        if not target.is_relative_to(project_root):
            if (not spelling.is_absolute()
                    or declared['exact_tmp_references'].get(str(target)) != reference):
                raise ValueError('Outside-project metadata is not an exact source-admitted record.')
        original = _identity(target)
        if {'bytes':original['size'],'sha256':original['sha256']} != {k:reference[k] for k in ('bytes','sha256')}:
            raise ValueError('Original source-admitted bytes differ.')
        retained.append(original)
        return target, original

    def read_reference(reference):
        target, original = retain_reference(reference)
        buffer, value = _read(target,512*1024)
        if (len(buffer),hashlib.sha256(buffer).hexdigest()) != (original['size'],original['sha256']):
            raise ValueError('Original metadata changed during reading.')
        return value

    historical = read_reference(declared['historical_release_reference'])
    if (historical.get('schema') != 'jamalt-current-word-loader14-only-release-v1'
            or historical.get('status') != 'qualified_loader14_only_child_and_natural_unqualified'
            or historical.get('natural_launch_authorized') is not False):
        raise ValueError('Historical loader-only release scope changed.')
    loader = read_reference(historical['loader_qualification_reference'])
    word = read_reference(historical['word_qualification_reference'])
    driver = historical['driver_reference']
    if (loader.get('schema') != 'jamalt-current-word-loader-relative-fourteen-controls-qualified-v1'
            or loader.get('status') != 'qualified_actual_fourteen_loader_software_controls'
            or loader.get('counts') != {'passed':14,'failed':0,'errors':0,'skipped':0}
            or loader.get('launcher_reference') != historical['launcher_origin_reference']
            or loader.get('driver_reference') != driver
            or loader.get('word_driver_qualification') != historical['word_qualification_reference']
            or loader.get('natural_release') is not False or loader.get('activation') is not False
            or word.get('schema') != 'jamalt-valid-fade-seventeen-controls-actual-independent-qualification-v1'
            or word.get('status') != 'qualified_actual_seventeen_software_controls'
            or word.get('counts') != {'passed':17,'failed':0,'errors':0,'skipped':0}
            or word.get('driver_reference') != driver
            or word.get('natural_activation') is not False or word.get('merge_clearance') is not False):
        raise ValueError('Historical loader/word software associations changed.')
    child = read_reference(declared['historical_child_qualification_reference'])
    if (child.get('schema') != 'jamalt-current-word-child-twelve-controls-qualified-v1'
            or child.get('status') != 'qualified_actual_twelve_child_software_controls'
            or child.get('counts') != {'passed':12,'failed':0,'errors':0,'skipped':0}
            or child.get('loader_only_release_reference') != declared['historical_release_reference']
            or child.get('loader14_qualification_reference') != historical['loader_qualification_reference']
            or child.get('word17_qualification_reference') != historical['word_qualification_reference']
            or child.get('activation') is not False or child.get('natural_launch_authorized') is not False):
        raise ValueError('Historical child software scope changed.')
    codes_raw, codes = _read(path.parent/'CODE-PINS.json',512*1024)
    expected_codes = declared['files']['CODE-PINS.json']
    if (len(codes_raw),hashlib.sha256(codes_raw).hexdigest()) != (expected_codes['bytes'],expected_codes['sha256']):
        raise ValueError('Current code inventory changed during reading.')
    current_driver = declared['driver_reference']
    if (codes.get('word_driver_status') != 'reviewed_queued_pair_derivative_not_original_word17_body'
            or codes.get('word_driver_prerequisite',{}).get('driver_reference') != current_driver
            or codes.get('word_driver_prerequisite',{}).get('historical_driver_reference') != driver
            or codes.get('word_driver_prerequisite',{}).get('qualification_reference') != historical['word_qualification_reference']
            or (current_driver['bytes'],current_driver['sha256']) !=
                (29846, 'd436e68c0efb075f76d482c8d8c42201a43a9a592ca79c760ec68920717eb9a0')):
        raise ValueError('Queued derivative differs from its independently declared source body.')
    members = sorted(p.relative_to(project_root).as_posix() for p in (project_root/'src/djai').glob('*.py'))
    if len(members) != 116 or codes.get('production_source_members') != members:
        raise ValueError('Current116 whole source membership differs.')
    code_hashes = {}
    for relative in members:
        actual = _identity(project_root/relative)
        if codes['files'][relative] != {'bytes':actual['size'],'sha256':actual['sha256']}:
            raise ValueError('Current source row differs from admission.')
        retained.append(actual);code_hashes[str(project_root/relative)] = actual['sha256']
    current = read_reference(declared['historical_canonical28_qualification_reference'])
    if (current.get('schema') != 'pyin-production-canonical-twenty-eight-qualified-v1'
            or current.get('status') != 'qualified_actual_canonical_linux_twenty_eight_software_controls'
            or [current.get(k) for k in ('passed','failures','errors','skips')] != [28,0,0,0]
            or current.get('activation') is not False or current.get('merge_clearance') is not False
            or current.get('source_audit',{}).get('production_members') != 116
            or current.get('source_audit',{}).get('selected_whole_epoch') != 'integrated'):
        raise ValueError('Current canonical28 qualification is not earned.')
    full = read_reference(declared['historical_full_worker_qualification_reference'])
    coverage = full.get('coverage',{})
    outcome = full.get('outcome',{})
    protocol_raw, protocol = _read(path.parent/'FIXED-PROTOCOL.json',512*1024)
    protocol_pin = declared['files']['FIXED-PROTOCOL.json']
    if (len(protocol_raw),hashlib.sha256(protocol_raw).hexdigest()) != (protocol_pin['bytes'],protocol_pin['sha256']):
        raise ValueError('Original fixed pair protocol changed during reading.')
    first = protocol['source_rows'][0]
    first_source = {'path':str(project_root/first['path_relative_to_project']),
                    'bytes':first['bytes'],'sha256':first['sha256']}
    allowance = 44.908077999250054
    remaining = outcome.get('worker_remaining_subgrant_seconds')
    elapsed = outcome.get('worker_elapsed_seconds')
    driver_elapsed = outcome.get('driver_elapsed_before_final_reproof_seconds')
    times = (remaining,elapsed,driver_elapsed)
    if (any(isinstance(t,bool) or not isinstance(t,(int,float)) or not math.isfinite(t) for t in times)
            or not 0 < remaining <= allowance or not 0 <= elapsed <= remaining
            or not 0 <= driver_elapsed <= allowance):
        raise ValueError('Original full-worker allocation/timing evidence differs.')
    if (full.get('schema') != 'pyin-canonical-full-worker310-actual-performance-qualified-v1'
            or full.get('status') != 'qualified_actual_canonical_complete_fullinput_worker_performance_only'
            or full.get('outcome',{}).get('outer_returncode') != 0
            or full.get('outcome',{}).get('worker_status') != 'complete'
            or full.get('outcome',{}).get('cleanup_complete') is not True
            or full.get('activation') is not False or full.get('merge_clearance') is not False
            or outcome.get('original_absolute_allowance_seconds') != allowance
            or coverage.get('source_reference') != declared['full_worker_source_reference']
            or coverage.get('source_reference') != first_source
            or coverage.get('canonical_channels') != 1 or coverage.get('canonical_rate_hz') != 32000
            or coverage.get('canonical_duration_seconds') != 216.55525
            or coverage.get('canonical_sha256') != 'a0a0eadaec930b9140f5d32d285306774d6de7009a81163e544eb4f03d1485f4'
            or coverage.get('complete_window_and_global_hop_metadata_exact') is not True
            or coverage.get('estimator_parameters') != {'context_seconds':0.5,'core_seconds':8,
                'fmax_hz':1800,'fmin_hz':65,'frame_length':2048,'hop_seconds':0.01,
                'profile':'general','sample_rate_hz':32000}
            or [coverage.get(k) for k in ('canonical_frames','core_windows','emitted_rows','fastpath_calls','fallback_calls','silent_core_count')]
                != [6929768,28,21656,28,0,0]):
        raise ValueError('Canonical complete full-input worker prerequisite is not earned.')
    # Historical guards retain their own original whole inventory. Only the four
    # unchanged pitch implementation bodies are compared with today's source.
    historical_codes = read_reference(declared['historical_code_inventory_reference'])
    historical_hashes = {str(project_root/name):historical_codes['files'][name]['sha256']
                         for name in historical_codes['production_source_members']}
    for name in ('pyin_exact.py','pyin_frontend.py','pitch_tracking.py','pitch_worker.py'):
        key='src/djai/'+name
        if historical_codes['files'][key] != codes['files'][key]:
            raise ValueError('Historical full-pitch evidence does not match the retained pitch implementation.')
    limits = {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    for qualified in (current,full):
        records = qualified.get('original_cloud_records')
        if not isinstance(records,dict) or not {'guard','stdout','stderr'} <= set(records):
            raise ValueError('Original current qualification records are missing.')
        guard = read_reference(records['guard'])
        if (guard.get('status') != 'complete' or guard.get('returncode') != 0
                or guard.get('limits') != limits or guard.get('source_hashes_at_launch') != historical_hashes
                or guard.get('source_inventory_unchanged') is not True):
            raise ValueError('Current source/native limit qualification association differs.')
        # Native stdout/stderr may be empty. Their identities are retained without
        # parsing text or substituting transport aliases as original records.
        for field in ('stdout','stderr'):
            record = records[field];spelling = Path(record['path'])
            target = spelling if spelling.is_absolute() else project_root/spelling
            if target.resolve() != target or not target.is_relative_to(project_root):
                raise ValueError('Original stream path escaped the project.')
            original = _identity(target)
            if {'bytes':original['size'],'sha256':original['sha256']} != {k:record[k] for k in ('bytes','sha256')}:
                raise ValueError('Original current qualification stream differs.')
            if guard.get(field+'_sha256') != original['sha256']:
                raise ValueError('Native guard does not bind original stream.')
            retained.append(original)
    current_files={**codes['files'],**codes['permanent_test_files']}
    test_members = sorted(p.relative_to(project_root).as_posix()
                          for p in (project_root/'tests').rglob('*.py'))
    if len(test_members)!=126 or test_members!=codes.get('permanent_test_members'):
        raise ValueError('Current126 whole permanent test membership differs.')
    for relative in [*test_members,*codes.get('strict_pyin_setup_files',{})]:
        original=_identity(project_root/relative)
        expected=codes.get('strict_pyin_setup_files',{}).get(relative,current_files.get(relative))
        if expected!={'bytes':original['size'],'sha256':original['sha256']}:
            raise ValueError('Current test/setup admission differs.')
        retained.append(original)
    if (codes.get('strict_pyin_setup_status')!='reviewed_current116126_setup_three'
            or len(codes.get('strict_pyin_setup_files',{}))!=3):
        raise ValueError('Current pYIN setup is not source admitted.')
    private=read_reference(declared['private_queue_qualification_reference'])
    if (private.get('schema')!='natural-analysis-queue-private-primary-ten-controls-qualified-v1'
            or private.get('status')!='qualified_actual_private_ten_software_controls_only'
            or private.get('outcome',{}).get('counts')!={'passed':10,'failed':0,'errors':0,'skipped':0}):
        raise ValueError('Original private queue software prerequisite changed.')
    # Old queued318 evidence stays tied to its original source77008 inventory.
    queued_history = read_reference(declared['historical_queued_code_inventory_reference'])
    if (queued_history['files']['src/djai/automatic_analysis.py'] !=
            {'bytes':77008,'sha256':'ae089753c598a33e0a7f1dc73910d0d82004663976ef39f720d05f7593a0ebeb'}
            or len(queued_history['production_source_members']) != 116):
        raise ValueError('Immutable queued318 historical source epoch differs.')
    queued_hashes = {str(project_root/name):queued_history['files'][name]['sha256']
                     for name in queued_history['production_source_members']}
    epoch = read_reference(declared['current_after_epoch_reference'])
    epoch_rows = {v['path']:{'bytes':v['bytes'],'sha256':v['sha256']} for v in epoch['rows']}
    if (epoch['production_source_members'] != members or epoch['permanent_test_members'] != test_members
            or len(epoch_rows) != 242
            or any(epoch_rows.get(name) != current_files[name] for name in members+test_members)):
        raise ValueError('Current full116126 epoch differs from admitted canonical source.')
    runtime_ref = {'path':os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_PATH',''),
                   'bytes':int(os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_BYTES','0')),
                   'sha256':os.environ.get('DJAI_QUEUE_PAIR_QUALIFICATIONS_SHA256','')}
    if runtime_ref != declared['runtime_qualification_input_reference']:
        raise ValueError('Runtime selection differs from the single source-declared input.')
    runtime = read_reference(runtime_ref)
    roles = ('canonical_queue_ten_history','canonical_discovery_ten',
             'canonical_full_suite','canonical_pyin_twenty_eight')
    if (runtime.get('schema') != 'jamalt-discovery-pair-root-qualification-input-v1'
            or runtime.get('status') != 'root_selected_actual_prerequisites'
            or runtime.get('activation') is not False
            or runtime.get('source_admission_subject') != str(admission_path)
            or set(runtime.get('qualifications',{})) != set(roles)
            or set(declared['actual_qualification_contract']) != set(roles)):
        raise ValueError('The four exact current/history qualification roles are incomplete.')
    for role in roles:
        expected = declared['actual_qualification_contract'][role]
        if runtime['qualifications'][role] != expected['qualification_reference']:
            raise ValueError('Qualification reference differs from its source-declared role.')
        q = read_reference(expected['qualification_reference'])
        if q.get('schema') != expected['schema'] or q.get('status') != expected['status']:
            raise ValueError('Actual qualification role/schema differs: '+role)
        for requirement in expected['required_equalities']:
            value = q
            for key in requirement['keys']: value = value[key]
            if value != requirement['value']:
                raise ValueError('Actual qualification predicate failed: '+role)
        records = q['original_cloud_records']
        if records != expected['original_cloud_records']:
            raise ValueError('Exact original raw qualification references differ.')
        g = read_reference(records[expected['guard_key']])
        if role == 'canonical_queue_ten_history':
            expected_hashes = queued_hashes
        else:
            expected_hashes = {str(Path(expected['guard_source_root'])/name):codes['files'][name]['sha256']
                               for name in members}
            if role != 'canonical_full_suite' and expected['guard_source_root'] != str(project_root):
                raise ValueError('Canonical controls were relabelled to a different source root.')
        if (g.get('status') != 'complete' or g.get('returncode') != 0
                or g.get('limits') != limits or g.get('source_inventory_unchanged') is not True
                or g.get('source_hashes_at_launch') != expected_hashes):
            raise ValueError('Original guard does not bind the exact declared current/history epoch.')
        for field in ('stdout','stderr'):
            _, original = retain_reference(records[expected[field+'_key']])
            if g.get(field+'_sha256') != original['sha256']:
                raise ValueError('Original raw guard stream association differs.')
        target, _ = retain_reference(records[expected['xml_key']])
        if (g['command'] != expected['command']
                or '--junitxml='+str(target) not in expected['command']
                or '--basetemp='+expected['scratch'] not in expected['command']):
            raise ValueError('Actual original command/scratch/XML differ from exact source declaration.')
        for reference in expected['supplementary_json_references']:
            read_reference(reference)
        if role == 'canonical_queue_ten_history':
            if q['selected_queue_test_reference'] != {'path':'tests/test_analysis_obligation_queue.py',**current_files['tests/test_analysis_obligation_queue.py']}:
                raise ValueError('Historical queue10 selected test is no longer byte-identical.')
        elif role == 'canonical_discovery_ten':
            if q['canonical_subject_reference'] != {'path':'src/djai/automatic_analysis.py',**codes['files']['src/djai/automatic_analysis.py']}:
                raise ValueError('Discovery10 does not bind current canonical implementation.')
        elif role == 'canonical_pyin_twenty_eight':
            association = read_reference(q['source_association_reference'])
            associated = {**association['production_epochs']['integrated']['files'],
                          **association['permanent_test_epochs']['integrated']['files']}
            if any(associated.get(name) != {'path':name,**current_files[name]} for name in members+test_members):
                raise ValueError('Strict28 does not bind the complete current116126 source epoch.')
            setup = q['source_association_reference']
            if codes['strict_pyin_setup_files'].get(setup['path']) != {k:setup[k] for k in ('bytes','sha256')}:
                raise ValueError('Strict28 source admission does not match the live setup.')
        else:
            mirror = Path(expected['guard_source_root'])
            if mirror == project_root:
                raise ValueError('The separately qualified mirror must retain its actual source spelling.')
            mirror_members = sorted(p.relative_to(mirror).as_posix() for p in (mirror/'src/djai').glob('*.py'))
            mirror_tests = sorted(p.relative_to(mirror).as_posix() for p in (mirror/'tests').rglob('*.py'))
            if mirror_members != members or mirror_tests != test_members:
                raise ValueError('Original mirror full116126 membership differs from canonical source.')
            mirror_rows = expected['mirror_source_rows']
            if mirror_rows != [{'path':str(mirror/name),**current_files[name]} for name in members+test_members]:
                raise ValueError('Mirror rows are not exact byte copies of the complete canonical epoch.')
            for reference in mirror_rows: retain_reference(reference)
    _verify_rows(retained)
    if (sorted(p.relative_to(project_root).as_posix() for p in (project_root/'src/djai').glob('*.py'))!=members
            or sorted(p.relative_to(project_root).as_posix() for p in (project_root/'tests').rglob('*.py'))!=test_members):
        raise ValueError('Current source/test membership changed at terminal admission.')
    return path, retained


def _default_operation(project_root, output_root, *, execution_context):
    path, retained = _admit_default_release(project_root)
    original_members=(tuple(sorted((Path(project_root)/'src/djai').glob('*.py'))),
                      tuple(sorted((Path(project_root)/'tests').rglob('*.py'))))
    spec = importlib.util.spec_from_file_location('_jam_original_grant_launcher', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _verify_rows(retained)
    result = module.launch(project_root, output_root, execution_context=execution_context)
    if original_members!=(tuple(sorted((Path(project_root)/'src/djai').glob('*.py'))),
                          tuple(sorted((Path(project_root)/'tests').rglob('*.py')))):
        raise ValueError('Current source/test membership changed during the original operation.')
    _verify_rows(retained)
    return result


def run_child(path, expected_sha256, *, operation=None):
    """Delegate under the same original context, without a second allowance."""
    context, launch = consume_grant(path, expected_sha256)
    authority = json.dumps(launch,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    budget = (context.started,context.deadline,context.memory_mib,context.available_floor_mib)
    native_launch_buffer = json.dumps(context._launch[2],sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    grant_row = _identity(Path(path))
    journal_row = _identity(Path(path).parent/'result.json')
    operation = _default_operation if operation is None else operation
    result = operation(Path(launch['jam_supervisor']['project_root']),Path(launch['output_root']),execution_context=context)
    result_buffer = json.dumps(result,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8')
    if not isinstance(result, dict):
        raise ValueError('Fixed diagnostic returned malformed metadata.')
    status = result.get('status')
    if status != 'complete_technical_diagnostic':
        if (status not in {'unsupported', 'incomplete', 'failed'}
                or type(result.get('evaluated_transitions')) is not int
                or result['evaluated_transitions'] != 0
                or not isinstance(result.get('scores'), dict) or result['scores']):
            raise ValueError('Non-complete diagnostic must retain an honest zero-score outcome.')
    # The trusted operation already completed its context/output terminal proof.
    # Do not invoke another caller guard/clock/dependency callback afterward.
    # The original enclosing supervisor retains process/resource enforcement;
    # these original grant/source/code bytes and native deadline remain proved.
    original = json.loads(authority)
    _verify_rows(original['jam_supervisor']['authority_rows'])
    if _identity(Path(path)) != grant_row or _identity(Path(path).parent/'result.json') != journal_row:
        raise ValueError('Original supervisor grant/journal changed during delegation.')
    if sorted(str(p) for p in (Path(original['jam_supervisor']['project_root'])/'src/djai').glob('*.py')) != sorted(original['jam_supervisor']['source_hashes']):
        raise ValueError('Original implementation membership changed during delegation.')
    if json.dumps(launch,sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8') != authority:
        raise ValueError('Original in-memory grant was rebased during delegation.')
    if ((context.started,context.deadline,context.memory_mib,context.available_floor_mib) != budget
            or context._launch[0] != Path(path) or context._launch[1] != expected_sha256
            or json.dumps(context._launch[2],sort_keys=True,ensure_ascii=False,allow_nan=False).encode('utf-8') != native_launch_buffer):
        raise ValueError('Original native context grant/budget authority was rebased.')
    if 'interpreter_launch' in original['jam_supervisor']:
        _controller_base(original, Path(__file__).resolve())
    if _NATIVE_CLOCK() >= budget[1]:
        raise ValueError('Original absolute supervisor deadline expired during final proof.')
    return json.loads(result_buffer)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grant',required=True,type=Path)
    parser.add_argument('--sha256',required=True)
    args=parser.parse_args(argv)
    result=run_child(args.grant,args.sha256)
    return 0 if result.get('status')=='complete_technical_diagnostic' else 2


if __name__=='__main__':
    raise SystemExit(main())
