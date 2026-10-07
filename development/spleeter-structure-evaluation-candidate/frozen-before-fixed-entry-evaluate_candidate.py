"""Connected PJS automatic stem/section evaluation RED seam.

Evaluation-only. Actual execution requires the parent's existing whole-job
resource guard; a cooperative callback is not hard process containment.
"""
from copy import deepcopy
import importlib.util
import json
import math
import os
from pathlib import Path
import uuid

from djai import automatic_analysis as automatic
from djai.jobs import WorkerFatalError, WorkerIntegrityError

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_IDENTITY = {'bytes':1599172,'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
MODEL_ROOT = ROOT/'.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT/'.runtime/spleeter-runtime-v2'
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}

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
    raise NotImplementedError('Actual source/model/runtime/publisher preflight is not implemented.')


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


def main():
    raise NotImplementedError('Fixed-source guarded entrypoint remains blocked pending connected RED.')


if __name__ == '__main__': main()
