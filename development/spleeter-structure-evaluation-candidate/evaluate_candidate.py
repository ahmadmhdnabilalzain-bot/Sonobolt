"""Connected PJS automatic stem/section evaluation RED seam.

Evaluation-only. Actual execution requires the parent's existing whole-job
resource guard; a cooperative callback is not hard process containment.
"""
from copy import deepcopy
import importlib.util
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import sys
import time
import uuid

from djai import automatic_analysis as automatic
from djai.jobs import WorkerFatalError, WorkerIntegrityError

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_IDENTITY = {'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
MODEL_ROOT = ROOT/'.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT/'.runtime/spleeter-runtime-v2'
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}
EXPECTED_SOURCE_GEOMETRY = {'frames':531692, 'sample_rate_hz':48000, 'channels':1,
    'format_tag':1, 'bits_per_sample':24, 'expected_canonical_frames':488493}
STRUCTURE_CHECKPOINT = ROOT/'models/allinone-fold0/harmonix-fold0-0vra4ys2.pth'
STRUCTURE_CHECKPOINT_IDENTITY = {'bytes':1400571,
    'sha256':'0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd'}
STRUCTURE_MANIFEST = STRUCTURE_CHECKPOINT.parent/'manifest.json'
STRUCTURE_REVISION = '379e5fd010b3fdd0ee8381ff8cbcfa51d70b5c19'
OUTPUT_ROOT = ROOT/'benchmarks/spleeter-structure-evaluation'
_NOTICE_ROOT = ROOT/'third_party/allinone'
PUBLISHER_NOTICES = [
    {'path':str(_NOTICE_ROOT/name), 'bytes':size, 'sha256':sha, 'role':'publisher_notice'}
    for name,size,sha in (
        ('ACQUISITION.json',3878,'58322244164a0920b3ceb9f26d3d091d82dd43ce13d5513c5c725321c7bd4fda'),
        ('code-commit.publisher.json',4320,'0a685cd61c82b6230c842d94fb4abd21fef2752084d214262968a7da900f1b15'),
        ('code-license.publisher.json',2547,'38d776aace28013590c9727c78dd216bff186116a4d2719b039b1e5e74bb6372'),
        ('LICENSE.code.MIT',1066,'f75e7cd094466fd9a06b31eff35068d07f120fcd0c04e2893df75384ae1c4abf'),
        ('NOTICE.md',2748,'c8f0be02bb9236ab74d0b63e5f4daa9d860866e747c607ef72456775d5bfd332'),
        ('README.weights.publisher.md',21,'3e0e15fa0c5cc81675bd69af8eb469d128a725c1a7bfc71f03b7877b7b650567'),
        ('weights-model.publisher.json',4475,'5dcc4d5c8f0d15ef17fffda773a0bed8aad73c2def741619a85125c920e7d32a'))]
SOURCE_NOTICES = [{'path':str(SOURCE.parents[1]/'README.md'), 'bytes':2358,
    'sha256':'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345',
    'role':'source_notice'}]
_IMPLEMENTATION_PINS = {
    ROOT/'development/spleeter-automatic-bridge-candidate/bridge_candidate.py':
        (15501,'9d1fcd48c9bb96067b8844b3e573a0270ced4995170467382fca6bf4321cd05a'),
    ROOT/'development/spleeter-runtime-candidate/runtime_candidate.py':
        (21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    ROOT/'development/spleeter-runtime-candidate/external_contract.py':
        (5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
    ROOT/'development/spleeter-runtime-candidate/isolated_worker.py':
        (22525,'a4fedccc3814cd4cd70c823c22a5135daae95383c8b46a1a3eaed524da403596')}


def _static_path(path, directory=False):
    """Local stdlib authority fence before selected-runtime/registry callbacks."""
    path = Path(os.path.abspath(path))
    if path.resolve() != path:
        raise ValueError('Fixed input must be a physical unaliased path.')
    for item in (path, *path.parents):
        details = item.lstat()
        if (stat.S_ISLNK(details.st_mode) or getattr(details,'st_file_attributes',0)&0x400
                or not (stat.S_ISDIR(details.st_mode) if item != path or directory
                        else stat.S_ISREG(details.st_mode))):
            raise ValueError('Fixed input or ancestor is not physical.')
    return path


def _static_file(path, expected=None):
    path = _static_path(path)
    before = path.stat()
    def stamp(details):
        return details.st_dev,details.st_ino,details.st_size,details.st_mtime_ns,details.st_ctime_ns
    if not 0 <= before.st_size <= 16*1024**2:
        raise ValueError('Fixed small authority exceeds its bounded read.')
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Fixed authority changed before reading.')
        raw = stream.read(16*1024**2+1)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Fixed authority changed during reading.')
    observed = {'path':str(path), 'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}
    if (len(raw) != before.st_size or stamp(_static_path(path).stat()) != stamp(before)
            or expected is not None and (observed['bytes'],observed['sha256'])
            != (expected['bytes'],expected['sha256'])):
        raise ValueError('Fixed authority differs from its original byte identity.')
    return observed


def _static_code():
    files = [Path(__file__).resolve(), ROOT/'scripts/run_guarded_check.py',
             *_IMPLEMENTATION_PINS, *sorted((ROOT/'src/djai').glob('*.py'))]
    result = []
    for path in dict.fromkeys(files):
        pin = _IMPLEMENTATION_PINS.get(path)
        expected = None if pin is None else {'bytes':pin[0], 'sha256':pin[1]}
        result.append(_static_file(path, expected))
    return result


def _same_code(rows):
    current = {str(path.resolve()) for path in (ROOT/'src/djai').glob('*.py')}
    original = {row['path'] for row in rows if Path(row['path']).parent == ROOT/'src/djai'}
    if current != original:
        raise ValueError('Original primary code membership changed.')
    for row in rows: _static_file(row['path'], row)


def _unique_rows(rows):
    result = {}
    for row in rows:
        old = result.get(row['path'])
        if old is not None and (old['bytes'],old['sha256']) != (row['bytes'],row['sha256']):
            raise ValueError('Original physical authorities disagree.')
        if old is None: result[row['path']] = deepcopy(row)
    return list(result.values())

_spec = importlib.util.spec_from_file_location('_connected_spleeter_evaluation_bridge',
    ROOT/'development/spleeter-automatic-bridge-candidate/bridge_candidate.py')
_bridge = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_bridge)
_contract = _bridge._contract


def _failure(message, error=None):
    failure = WorkerIntegrityError(message)
    if error is not None:
        raise failure from error
    raise failure


def _merge(closure, identities):
    """Extend the existing closure without rebasing a previously observed file."""
    result = deepcopy(closure)
    rows = {row['path']:deepcopy(row) for row in result['dependencies']}
    for item in identities:
        old = rows.get(item['path'])
        if old is not None and (old['sha256'] != item['sha256'] or old['bytes'] != item['bytes']):
            _failure('Connected dependency authorities disagree: '+item['path'])
        if old is None:
            rows[item['path']] = deepcopy(item)
    result['dependencies'] = list(rows.values())
    automatic.verify_dependency_closure(result)
    return result


def _code_assets():
    files = [Path(__file__).resolve(), Path(_bridge.__file__).resolve(),
        Path(_contract.__file__).resolve(), Path(_contract._EXTERNAL.__file__).resolve(),
        Path(_bridge._geometry_worker.__file__).resolve()]
    # These are executed by the connected route, not only mentioned in its map.
    files += [ROOT/'src/djai'/name for name in ('automatic_analysis.py', 'jobs.py',
        'contracts.py', 'fusion.py', 'lyric_recurrence.py', 'voice_activity_query.py')]
    return [_contract._file(path) for path in dict.fromkeys(files)]


def _authority(value, original_source):
    """Validate the preflight result against independent original physical bytes."""
    try:
        value = json.loads(_contract._json(value))
        source = value['source_identity']
        if source != original_source:
            raise ValueError('Preflight source differs from the original physical source.')
        _contract._file(source['path'], source)
        geometry = value['source_geometry']
        decoded = _bridge._geometry_worker.inspect_original_wav(source['path'])
        decoded.pop('samples')
        if decoded != geometry:
            raise ValueError('Preflight geometry differs from the complete original WAV.')
        if not isinstance(value.get('source_license'), str) or not value['source_license'].strip():
            raise ValueError('Preflight must retain the separate source rights observation.')
        model = value['structure_model']
        _contract._sha(model['sha256'])
        if type(model.get('bytes')) is not int or model['bytes'] <= 0:
            raise ValueError('Functional checkpoint requires a positive byte identity.')
        rows = value['dependencies']
        if not isinstance(rows, list) or not rows:
            raise ValueError('Preflight dependencies are missing.')
        seen, checkpoints, notices = set(), [], []
        for row in rows:
            observed = _contract._file(row['path'], row)
            if observed['path'] in seen:
                raise ValueError('Preflight dependency paths must be unique.')
            seen.add(observed['path'])
            if row.get('role') == 'structure_checkpoint': checkpoints.append(row)
            if row.get('role') == 'publisher_notice': notices.append(row)
        if len(checkpoints) != 1 or not notices or any(row['bytes'] <= 0 for row in notices):
            raise ValueError('Require the functional checkpoint and separate retained publisher notice.')
        if (checkpoints[0]['bytes'], checkpoints[0]['sha256']) != (model['bytes'], model['sha256']):
            raise ValueError('Functional model identity disagrees with its physical checkpoint.')
        _contract.assert_frozen(value['runtime_selection'])
        return value
    except WorkerFatalError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        _failure('Invalid connected preflight authority: '+str(error), error)


def _cleanup(owned):
    errors = []
    for path, expected in reversed(owned):
        try:
            if not path.exists(): continue
            physical = _contract._path(path)
            details = physical.stat()
            if (details.st_dev, details.st_ino) != expected:
                raise ValueError('Refusing to remove a replaced diagnostic summary.')
            physical.unlink()
        except (OSError, ValueError) as error:
            errors.append(str(error))
    return errors


def _note(error, stage, secondary):
    error.add_note(stage+': '+str(secondary)[:2000])


def _pure_deadline(budget, original):
    deadline, reserve, memory, clock = original
    if (budget.deadline, budget.reserve_render, budget.memory_mib, budget.clock) != original:
        _failure('Connected evaluation cannot change its original shared allowance.')
    now = clock()
    if isinstance(now, bool) or not isinstance(now, (int, float)) or not math.isfinite(now):
        _failure('Shared monotonic clock is invalid.')
    if now >= deadline-reserve:
        raise automatic.BudgetExceeded('Final evaluation reads consumed the original analysis allowance.')


def publish_summary(path, value, owned):
    """Exclusive summary writer records ownership before any possible failure."""
    raw = _contract._json(value)
    path = Path(path)
    _contract._path(path.parent, directory=True)
    with path.open('xb') as stream:
        details = os.fstat(stream.fileno())
        owned.append((path, (details.st_dev, details.st_ino)))
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return _contract._file(path)


def preflight_inputs(source_path, adapters):
    """Bind actual full original source and installed runtime/functional weights.

    Require retained publisher weights/license notices independently of code;
    no downloads, install functions, default model changes or graph imports.
    """
    try:
        # No selected helper/registry is called until all fixed small source,
        # checkpoint, notice and implementation bytes have been established.
        settings = {'source':str(SOURCE), 'source_identity':deepcopy(SOURCE_IDENTITY),
            'geometry':deepcopy(EXPECTED_SOURCE_GEOMETRY), 'checkpoint':str(STRUCTURE_CHECKPOINT),
            'checkpoint_identity':deepcopy(STRUCTURE_CHECKPOINT_IDENTITY),
            'manifest':str(STRUCTURE_MANIFEST), 'revision':STRUCTURE_REVISION,
            'publisher_notices':deepcopy(PUBLISHER_NOTICES), 'source_notices':deepcopy(SOURCE_NOTICES),
            'model_root':str(MODEL_ROOT), 'runtime_root':str(RUNTIME_ROOT)}
        if Path(os.path.abspath(source_path)) != Path(settings['source']):
            raise ValueError('Only the fixed full original PJS recording is authorized.')
        if not settings['publisher_notices'] or not settings['source_notices']:
            raise ValueError('Separate retained source and publisher notices are mandatory.')
        code = _static_code()
        source = _static_file(settings['source'], settings['source_identity'])
        checkpoint = {**_static_file(settings['checkpoint'], settings['checkpoint_identity']),
                      'role':'structure_checkpoint'}
        manifest_identity = {**_static_file(settings['manifest']), 'role':'structure_manifest'}
        notices = []
        for rows,role in ((settings['publisher_notices'],'publisher_notice'),
                          (settings['source_notices'],'source_notice')):
            for row in rows:
                if row.get('role') != role or type(row.get('bytes')) is not int or row['bytes'] <= 0:
                    raise ValueError('Retained notice identity is missing, empty or has the wrong scope.')
                notices.append({**_static_file(row['path'], row), 'role':role})
        dependencies = _unique_rows([checkpoint,manifest_identity,*notices,*code])
        manifest, observed_manifest = _contract._read(settings['manifest'])
        if observed_manifest != {key:manifest_identity[key] for key in ('path','bytes','sha256')}:
            raise ValueError('Functional manifest changed before bounded parsing.')
        if (manifest.get('sha256') != checkpoint['sha256'] or manifest.get('bytes') != checkpoint['bytes']
                or manifest.get('revision') != settings['revision']):
            raise ValueError('Functional manifest does not bind the pinned original fold0 checkpoint/revision.')
        geometry = _bridge._geometry_worker.inspect_original_wav(source['path'])
        geometry.pop('samples')
        if (any(geometry.get(key) != value for key,value in settings['geometry'].items())
                or geometry['sha256'] != source['sha256'] or geometry['bytes'] != source['bytes']):
            raise ValueError('Full original recording geometry differs from the fixed source protocol.')
        runtime = _contract.installed_selection(settings['model_root'],settings['runtime_root'])
        if runtime is None:
            raise ValueError('Original installed v2 Spleeter model/runtime is unavailable.')
        runtime_buffer = _contract._json(runtime)
        section_branch = next(branch for branch in automatic.BRANCHES if branch.name == 'sections')
        selected = adapters.discover(section_branch)
        if selected is None or selected.get('model') != manifest:
            raise ValueError('Actual installed functional model differs from the pinned physical manifest.')
        selected_buffer = _contract._json(selected)
        selected_assets = []
        for row in selected.get('local_assets',[]):
            selected_assets.append(_contract._file(row['path'], row))
        dependencies = _unique_rows([*dependencies,*selected_assets])
        # Callback-mutated current assets can never become new expected hashes.
        _contract.assert_frozen(json.loads(runtime_buffer))
        for row in [source,*dependencies]: _static_file(row['path'], row)
        _same_code(code)
        return {'source_identity':source, 'source_geometry':geometry,
            'runtime_selection':json.loads(runtime_buffer), 'structure_model':deepcopy(manifest),
            'structure_selection_sha256':hashlib.sha256(selected_buffer).hexdigest(),
            'dependencies':dependencies, 'source_license':'PJS corpus ver1.1; Junya Koguchi and Shinnosuke Takamichi; CC BY-SA 4.0',
            'rights_scope':'Separate retained original code MIT and weights publisher MIT metadata; dependency notices remain separate.'}
    except WorkerFatalError:
        raise
    except (OSError,ValueError,KeyError,TypeError,AttributeError,StopIteration) as error:
        _failure('Fixed source/model/runtime preflight failed: '+str(error), error)


def run_evaluation(*, source_path, output_root, budget, adapters, preflight=preflight_inputs):
    """Run genuine automatic orchestration and mandatory extended closure.

    All seven existing optional branches keep their actual discovery/admission
    policy. Completed stems/sections are distinguished from honest partial maps.
    Exact source, runtime, model, publisher, code and extended output authorities
    stay frozen through summary callbacks. No independent chorus accuracy claim.
    """
    owned, summary_path = [], None
    try:
        # Cancellation precedes even the heavyweight preflight callback.
        budget.guard_analysis()
        original_budget = (budget.deadline, budget.reserve_render, budget.memory_mib, budget.clock)
        if budget.memory_mib != LIMITS['process_tree_rss_mib']:
            _failure('Use the existing fixed 3072 MiB shared job budget.')
        source = _contract._path(source_path)
        source_identity = _contract._file(source)
        code = _code_assets()
        authority = _authority(preflight(source, adapters), source_identity)
        authority_buffer = _contract._json(authority)
        budget.guard_analysis()
        _pure_deadline(budget, original_budget)
        initial = [source_identity, *code, *authority['dependencies'],
                   *authority['runtime_selection']['local_assets']]
        for item in initial: _contract._file(item['path'], item)

        root = Path(os.path.abspath(output_root))
        existing = root
        while not existing.exists(): existing = existing.parent
        _contract._path(existing, directory=True)
        root.mkdir(parents=True, exist_ok=True)
        _contract._path(root, directory=True)
        folder = root/('evaluation-'+uuid.uuid4().hex)
        folder.mkdir()
        _contract._path(folder, directory=True)
        summary_path = folder/'results.json'
        automatic_root = folder/'automatic'
        report = automatic.analyze_automatic(source, output_root=automatic_root,
            budget=budget, remaining_tracks=0, adapters=adapters)
        closure = _bridge.capture_evaluation_closure(report, source_path=source,
                                                     owned_root=automatic_root)
        closure = _merge(closure, initial)
        rows = report['processing']['automatic_branches']
        states = {row['name']:row['status'] for row in rows}
        if states.get('stems') == 'complete':
            stems = report['analysis']['sources']
            if (stems['source_geometry'] != authority['source_geometry']
                    or stems['isolated_execution']['selection_sha256']
                    != automatic.digest(authority['runtime_selection'])):
                _failure('Actual separation differs from the original preflight authority.')
        if states.get('sections') == 'complete':
            if report['analysis']['semantic_structure']['model'] != authority['structure_model']:
                _failure('Actual functional section checkpoint differs from preflight.')
        complete = states.get('stems') == states.get('sections') == 'complete'
        result = {'status':'complete_technical_execution_only' if complete else 'partial_evidence',
            'limits':deepcopy(LIMITS), 'original_deadline_monotonic':original_budget[0],
            'source_identity':deepcopy(source_identity), 'source_geometry':deepcopy(authority['source_geometry']),
            'source_license':authority['source_license'], 'structure_model':deepcopy(authority['structure_model']),
            'automatic_map_path':closure['map_path'], 'automatic_manifest_path':closure['manifest_path'],
            'branch_receipts':deepcopy(rows), 'dependency_closure':deepcopy(closure),
            'outside_model_band':'unknown', 'separation_accuracy_verified':False,
            'music_structure_accuracy_verified':False, 'second_chorus_instruction_verified':False,
            'limitations':['Engineering execution only; no human or functional-role reference scored.',
                'Spleeter 11-kHz model band differs from the section 17-kHz frontend/training input.',
                'The existing analysis reserve and all seven optional branch admission policies remain unchanged.',
                'Hard containment belongs to the actual enclosing guard; cooperative metadata does not prove it.',
                'PJS is a short solo Japanese sentence; it does not establish Arabic or whole-song chorus quality.']}
        intended = _contract._json(result)
        frozen_closure = _contract._json(closure)
        # Observers precede final callback-free authority reads. Writer receives
        # an independent object; it cannot mutate the original expected oracle.
        budget.guard_analysis()
        publish_summary(summary_path, json.loads(intended), owned)
        budget.guard_analysis()
        # Retained byte hashes alone cannot detect newly added tree members.
        # Reassert the ORIGINAL sealed selection after all publication observers;
        # never rebuild the expected authority from the current installation.
        _contract.assert_frozen(json.loads(authority_buffer)['runtime_selection'])
        saved, summary_identity = _contract._read(summary_path)
        if _contract._json(saved) != intended:
            _failure('Published diagnostic summary differs from its immutable intended content.')
        automatic.verify_dependency_closure(json.loads(frozen_closure))
        for item in initial: _contract._file(item['path'], item)
        if _contract._json(authority) != authority_buffer:
            _failure('Original connected authority changed during publication.')
        _contract._file(summary_path, summary_identity)
        _pure_deadline(budget, original_budget)
        return json.loads(intended)
    except BaseException as error:
        # Always retract first. Failed-journal callbacks cannot bypass cleanup
        # or replace the primary failure. Unrelated files are never removed.
        for failure in _cleanup(owned): _note(error, 'Summary cleanup failed', failure)
        if summary_path is not None:
            failed = {'status':'failed', 'error':{'type':type(error).__name__, 'message':str(error)[:2000]},
                      'music_structure_accuracy_verified':False, 'second_chorus_instruction_verified':False}
            failure_owned = []
            try:
                publish_summary(summary_path, failed, failure_owned)
            except BaseException as secondary:
                for failure in _cleanup(failure_owned): _note(error, 'Failed-journal cleanup failed', failure)
                _note(error, 'Failed-journal publication failed', secondary)
        if isinstance(error, (OSError, ValueError, KeyError, TypeError, AttributeError)):
            _failure('Connected evaluation integrity failed: '+str(error), error)
        raise


def process_identity(pid):
    if type(pid) is not int or pid <= 0:
        raise ValueError('Expected an original positive process identity.')
    with Path(f'/proc/{pid}/stat').open('rb') as stream:
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError('Kernel process observation exceeds its bounded read.')
    text = raw.decode('utf-8')
    end = text.rfind(')')
    if end < 0 or int(text.split(' ',1)[0]) != pid:
        raise ValueError('Kernel process identity is malformed.')
    fields = text[end+2:].split()
    return {'pid':pid, 'ppid':int(fields[1]), 'birth_ticks':int(fields[19])}


def enclosing_guard():
    """Locate the real fixed parent guard; no standalone fallback launch."""
    guard_path = ROOT/'scripts/run_guarded_check.py'
    current = process_identity(os.getpid())
    for _ in range(64):
        if current['ppid'] <= 1: break
        current = process_identity(current['ppid'])
        with Path(f"/proc/{current['pid']}/cmdline").open('rb') as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError('Parent command observation exceeds its bounded read.')
        cwd = Path(f"/proc/{current['pid']}/cwd").resolve()
        for part in raw.split(b'\0'):
            argument = os.fsdecode(part)
            if Path(argument).name != 'run_guarded_check.py': continue
            candidate = Path(argument) if Path(argument).is_absolute() else cwd/argument
            if candidate.resolve() == guard_path:
                original = deepcopy(current)
                code = _static_file(guard_path)
                if process_identity(original['pid']) != original:
                    raise RuntimeError('Original enclosing guard changed during discovery.')
                return original, code
    raise RuntimeError('An actual enclosing project resource guard is required.')


def main():
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Use exactly Linux -B --run under the actual project guard.')
    # This start precedes guard discovery, asset hashing and every registry.
    started = time.monotonic()
    owner, guard_code = enclosing_guard()
    original_owner = deepcopy(owner)
    original_guard = deepcopy(guard_code)
    code = _static_code()
    adapters = _bridge.EvaluationSpleeterAdapters(model_root=MODEL_ROOT, runtime_root=RUNTIME_ROOT)
    summary_path, owned = None, []
    preflight_buffers = []

    def supervise():
        try:
            if process_identity(original_owner['pid']) != original_owner:
                raise ValueError('Original enclosing guard process identity changed.')
            resources = adapters.resources()
            available = resources['available_mib']
            rss = resources['process_tree_mib']
            if (any(isinstance(value,bool) or not isinstance(value,(int,float))
                    or not math.isfinite(value) or value < 0 for value in (available,rss))
                    or available < 256 or rss > 3072):
                raise ValueError('Original 256 MiB floor or 3072 MiB process-tree ceiling was violated.')
        except WorkerFatalError:
            raise
        except (OSError,ValueError,KeyError,TypeError,IndexError) as error:
            _failure('Enclosing diagnostic supervision failed: '+str(error), error)

    budget = automatic.SharedJobBudget(deadline_monotonic=started+600,
        supervisor_guard=supervise, clock=time.monotonic, memory_mib=3072)
    original_budget = (budget.deadline,budget.reserve_render,budget.memory_mib,budget.clock)

    def bound_preflight(source, selected_adapters):
        authority = preflight_inputs(source, selected_adapters)
        # Freeze caller/guard code in the same genuine closure before inference.
        authority['dependencies'] = _unique_rows([*authority['dependencies'], *code, original_guard])
        preflight_buffers.append(_contract._json(authority))
        _same_code(code)
        _static_file(original_guard['path'], original_guard)
        return json.loads(preflight_buffers[-1])

    try:
        result = run_evaluation(source_path=SOURCE, output_root=OUTPUT_ROOT,
            budget=budget, adapters=adapters, preflight=bound_preflight)
        intended = _contract._json(result)
        if len(preflight_buffers) != 1:
            _failure('Fixed diagnostic requires its one original preflight authority.')
        # Resolve only this result's genuine owned folder. Never enumerate or
        # delete unrelated previous diagnostics to retract a failed protocol.
        map_path = _contract._path(result['automatic_map_path'])
        folder = _contract._path(map_path.parents[2], directory=True)
        output_root = _contract._path(OUTPUT_ROOT, directory=True)
        if folder.parent != output_root or not folder.name.startswith('evaluation-'):
            _failure('Published automatic map is outside this diagnostic output authority.')
        summary_path = folder/'results.json'
        saved, summary_identity = _contract._read(summary_path)
        details = _contract._path(summary_path).stat()
        owned.append((summary_path,(details.st_dev,details.st_ino)))
        if _contract._json(saved) != intended:
            _failure('Original connected summary differs from its returned protocol.')
        closure_buffer = _contract._json(result['dependency_closure'])
        authority_buffer = preflight_buffers[0]

        def verify():
            # Resource/process observers precede the final immutable file proof.
            budget.guard_analysis()
            authority = json.loads(authority_buffer)
            _contract.assert_frozen(authority['runtime_selection'])
            automatic.verify_dependency_closure(json.loads(closure_buffer))
            for row in [authority['source_identity'], *authority['dependencies']]:
                _static_file(row['path'], row)
            _same_code(code)
            _static_file(original_guard['path'],original_guard)
            observed, receipt = _contract._read(summary_path)
            if _contract._json(observed) != intended or receipt != summary_identity:
                _failure('Diagnostic protocol no longer matches its original saved summary.')
            _pure_deadline(budget,original_budget)

        verify()
        sys.stdout.write(intended.decode('utf-8')+'\n')
        sys.stdout.flush()
        # Writing stdout can fail, block or invoke an observer. Its return does
        # not bypass original selection membership, file bytes or the deadline.
        verify()
        return json.loads(intended)
    except BaseException as error:
        for failure in _cleanup(owned): _note(error,'Fixed protocol cleanup failed',failure)
        if summary_path is not None:
            failure_owned = []
            try:
                publish_summary(summary_path,{'status':'failed',
                    'error':{'type':type(error).__name__,'message':str(error)[:2000]},
                    'music_structure_accuracy_verified':False,
                    'second_chorus_instruction_verified':False},failure_owned)
            except BaseException as secondary:
                for failure in _cleanup(failure_owned): _note(error,'Protocol failure-journal cleanup failed',failure)
                _note(error,'Protocol failure journal unavailable',secondary)
        if isinstance(error,(OSError,ValueError,KeyError,TypeError,AttributeError,IndexError)):
            _failure('Fixed diagnostic publication integrity failed: '+str(error),error)
        raise


if __name__ == '__main__': main()
