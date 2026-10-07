"""Evaluation-only installed Spleeter bridge; production defaults stay unchanged.

Actual inference remains the existing direct isolated supervisor's responsibility.
Passing the connected synthetic gate is not evidence of separation accuracy.
"""
from copy import deepcopy
import importlib.util
import math
from pathlib import Path
import time

from djai import automatic_analysis as automatic
from djai.automatic_analysis import LocalAdapters, FatalAnalysisError, SourceChanged
from djai.jobs import run_isolated_worker, WorkerFatalError, WorkerIntegrityError, WorkerResourceError

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('_evaluation_spleeter_contract',
    ROOT/'development/spleeter-runtime-candidate/runtime_candidate.py')
_contract = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_contract)
installed_selection = _contract.installed_selection
_geometry_spec = importlib.util.spec_from_file_location('_evaluation_spleeter_source_geometry',
    ROOT/'development/spleeter-runtime-candidate/isolated_worker.py')
_geometry_worker = importlib.util.module_from_spec(_geometry_spec)
_geometry_spec.loader.exec_module(_geometry_worker)


def _implementation_assets():
    return [_contract._file(path) for path in (Path(__file__).resolve(), Path(_contract.__file__).resolve(),
        Path(_contract._EXTERNAL.__file__).resolve(), Path(_geometry_worker.__file__).resolve())]


def _publication(record, *, source, selected, owned_root):
    """Read exact existing supervised output; never recapture changed derivatives."""
    try:
        original = _contract._json(record)
        selected_buffer = _contract._json(selected)
        _contract.assert_frozen(selected)
        source = _contract._path(source)
        root = _contract._path(owned_root, directory=True)
        source_identity = _contract._file(source)
        if record.get('source_sha256') != source_identity['sha256']:
            raise SourceChanged('Original source changed before isolated attachment.')
        if (record.get('status') != 'complete' or record.get('source') != str(source)
                or record.get('model') != selected['model'] or record.get('runtime') != selected['runtime']
                or record.get('configuration') != _contract.CONFIGURATION
                or record.get('outside_model_band') != 'unknown'):
            raise ValueError('Isolated publication does not retain its selected model/runtime/band policy.')
        geometry = _geometry_worker.inspect_original_wav(source)
        geometry.pop('samples')
        if record.get('source_geometry') != geometry:
            raise ValueError('Isolated geometry differs from the complete original source.')
        frames = record.get('canonical_frames')
        if type(frames) is not int or frames != geometry['expected_canonical_frames']:
            raise ValueError('Canonical full-source integer frame authority differs.')
        duration = record.get('duration_seconds')
        if (isinstance(duration,bool) or not isinstance(duration,(int,float))
                or not math.isfinite(duration) or abs(duration-frames/44100) > 1/44100):
            raise ValueError('Canonical duration differs from exact frame geometry.')
        _contract._sha(record.get('implementation_fingerprint'))
        execution = record.get('isolated_execution')
        if (not isinstance(execution,dict) or execution.get('policy_version') != 'direct-installed-spleeter-v1'
                or execution.get('selection_sha256') != automatic.digest(selected)
                or execution.get('source_geometry') != geometry
                or execution.get('outside_model_band') != 'unknown'
                or execution.get('separation_accuracy_verified') is not False):
            raise ValueError('Isolated execution policy/selection/uncertainty is inconsistent.')
        result_path = _contract._path(record['result_path'])
        folder = result_path.parent
        if result_path.name != 'separation.json' or not folder.is_relative_to(root):
            raise ValueError('Isolated result escaped the owned automatic folder.')
        saved, result_identity = _contract._read(result_path)
        if _contract._json(saved) != original:
            raise ValueError('Isolated return and saved publication differ.')
        canonical = _contract._path(record['canonical_path'])
        if canonical != folder/'canonical.wav' or canonical == source:
            raise ValueError('Canonical file must remain an owned derivative.')
        rows = record.get('stems')
        if (not isinstance(rows,list) or len(rows) != 4
                or any(not isinstance(row,dict) for row in rows)
                or {row.get('name') for row in rows} != set(_contract.NAMES)):
            raise ValueError('Four distinct named stems are required.')
        expected_audio = {str(canonical):_contract._sha(record['canonical_sha256'])}
        for row in rows:
            stem = _contract._path(row['path'])
            if (stem != folder/(row['name']+'.wav') or stem == source
                    or type(row.get('frames')) is not int or row['frames'] != frames
                    or type(row.get('channels')) is not int or row['channels'] != 2
                    or type(row.get('sample_rate_hz')) is not int or row['sample_rate_hz'] != 44100
                    or _contract._number(row.get('time_origin_seconds'),'Stem origin') != 0
                    or row.get('normalization_applied') is not False
                    or _contract._number(row.get('sample_peak'),'Stem peak') < 0):
                raise ValueError('Stem geometry, origin or independent gain is invalid.')
            expected_audio[str(stem)] = _contract._sha(row['sha256'])
        dependencies = {}
        def add(identity, role):
            checked = _contract._file(identity['path'], identity)
            row = {**checked,'role':role}
            old = dependencies.get(row['path'])
            if old and (old['bytes'] != row['bytes'] or old['sha256'] != row['sha256']):
                raise ValueError('Conflicting isolated dependency identity.')
            dependencies[row['path']] = row
        linked = execution.get('dependencies')
        if not isinstance(linked,list) or not linked:
            raise ValueError('Isolated derivative dependency closure is absent.')
        seen = set()
        for item in linked:
            if not isinstance(item,dict) or item.get('path') in seen:
                raise ValueError('Duplicate/malformed isolated dependency.')
            seen.add(item['path'])
            add(item,'isolated_derivative')
        required = {str(source), *expected_audio, *(item['path'] for item in selected['local_assets'])}
        if required != seen:
            raise ValueError('Isolated execution dependency set must match only reviewed source/output/runtime identities.')
        for path, expected in expected_audio.items():
            if dependencies[path]['sha256'] != expected:
                raise ValueError('Isolated audio reference changed before attachment.')
        for item in selected['local_assets']: add(item,'isolated_selected_asset')
        add(source_identity,'original_source')
        add(result_identity,'isolated_result')
        supervision = record.get('supervision')
        if not isinstance(supervision,dict) or supervision.get('cleanup_complete') is not True:
            raise ValueError('Isolated supervisor cleanup is not verified.')
        request, request_identity = _contract._read(folder/'job.json')
        status, status_identity = _contract._read(folder/'job-status.json')
        if (request_identity['sha256'] != supervision.get('request_sha256')
                or request.get('source') != str(source) or request.get('destination') != str(folder)
                or request.get('source_sha256') != source_identity['sha256']
                or request.get('selection') != selected or request.get('configuration') != _contract.CONFIGURATION
                or status.get('status') != 'complete' or status.get('cleanup_complete') is not True
                or status.get('source_sha256') != source_identity['sha256']
                or status.get('request_sha256') != request_identity['sha256']
                or status.get('result_sha256') != result_identity['sha256']):
            raise ValueError('Original isolated request/status publication disagrees.')
        _contract._sha(supervision.get('worker_result_sha256_before_supervisor_fields'))
        if ('worker_result_sha256_before_supervisor_fields' in status and
                status['worker_result_sha256_before_supervisor_fields'] !=
                supervision['worker_result_sha256_before_supervisor_fields']):
            raise ValueError('Original raw worker result identity disagrees.')
        add(request_identity,'isolated_request'); add(status_identity,'isolated_status')
        implementations = supervision.get('implementation_hashes')
        if not isinstance(implementations,dict) or not implementations:
            raise ValueError('Original supervisor implementation identity is absent.')
        for path, expected in implementations.items():
            observed = _contract._file(path)
            if observed['sha256'] != _contract._sha(expected):
                raise ValueError('Original supervising implementation changed.')
            add(observed,'isolated_implementation')
        _contract.assert_frozen(selected)
        if _contract._json(selected) != selected_buffer or _contract._json(record) != original:
            raise ValueError('Selected/output object changed during the attachment audit.')
        for item in dependencies.values(): _contract._file(item['path'],item)
        return list(dependencies.values())
    except FatalAnalysisError:
        raise
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as error:
        raise WorkerIntegrityError('Evaluation isolated publication is invalid: '+str(error)) from error


class EvaluationSpleeterAdapters(LocalAdapters):
    """Explicit internal evaluation opt-in; no automatic HDemucs replacement."""
    def __init__(self, *, model_root, runtime_root):
        self.model_root = Path(model_root)
        self.runtime_root = Path(runtime_root)
        self._publications = {}

    def discover(self, branch):
        if branch.name == 'stems':
            try:
                selected = installed_selection(self.model_root,self.runtime_root)
                if selected is None: return None
                return {'selection':'spleeter-4stems-evaluation-only','model':deepcopy(selected['model']),
                    'local_assets':[*deepcopy(selected['local_assets']),*_implementation_assets()],
                    'isolated_selection':deepcopy(selected)}
            except (OSError,ValueError,KeyError,TypeError) as error:
                raise FatalAnalysisError('Existing isolated installation is corrupt: '+str(error)) from error
        return super().discover(branch)

    def _execute_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        if branch.name == 'stems':
            started = time.monotonic()
            original = _contract._json(selected)
            frozen = deepcopy(selected)
            identity = _contract._file(path)
            remaining = timeout-(time.monotonic()-started)
            if remaining < 1:
                raise WorkerResourceError('Isolated bridge preflight exhausted its original branch allowance.')
            result = run_isolated_worker(path,folder,selection=deepcopy(frozen['isolated_selection']),
                timeout_seconds=remaining,memory_mib=memory_mib)
            if _contract._file(path)['sha256'] != identity['sha256']:
                raise SourceChanged('Original source changed during isolated execution.')
            if _contract._json(selected) != original:
                raise WorkerIntegrityError('Selected bridge authority changed during supervisor execution.')
            closure = _publication(result,source=path,selected=frozen['isolated_selection'],owned_root=folder)
            for item in frozen['local_assets']: _contract._file(item['path'],item)
            if time.monotonic()-started > timeout:
                raise WorkerResourceError('Isolated attachment consumed its original branch allowance.')
            self._publications[result['result_path']] = {
                'record':_contract._json(result),'source':str(Path(path).resolve()),
                'selected':_contract._json(frozen['isolated_selection']),'root':str(Path(folder).resolve()),
                'dependencies':deepcopy(closure)}
            return result
        return super()._execute_worker(branch, path, folder, selected, dependencies, timeout, memory_mib)

    def validate(self, report):
        super().validate(report)
        try:
            sources = report['analysis'].get('sources')
            if sources is None: return
            frozen = self._publications.get(sources.get('result_path'))
            if frozen is None or _contract._json(sources) != frozen['record']:
                raise ValueError('Attached isolated result has no original supervisor authority.')
            for item in frozen['dependencies']: _contract._file(item['path'],item)
        except (OSError,ValueError,KeyError,TypeError) as error:
            raise FatalAnalysisError('Previously attached isolated dependency changed: '+str(error)) from error


def capture_evaluation_closure(report, *, source_path, owned_root):
    """Bind real automatic closure plus every genuine isolated derivative.

    Production capture_dependency_closure currently does not include the
    isolated_execution.dependencies WAV/request/helper closure. An internal
    evaluation wrapper must not advertise those references as globally frozen
    until it validates and retains them alongside the actual base closure.
    """
    try:
        closure = automatic.capture_dependency_closure(report,source_path=source_path,owned_root=owned_root)
        manifest, _ = _contract._read(report['processing']['automatic_manifest_path'])
        sources = report['analysis'].get('sources')
        rows = [row for row in manifest['branches'] if row['name'] == 'stems' and row['status'] == 'complete']
        if sources is None:
            if rows:
                raise ValueError('Completed isolated receipt requires its exact attached source evidence.')
            return closure
        if len(rows) != 1:
            raise ValueError('Completed isolated branch is missing from the automatic receipt.')
        selected = rows[0]['selection']['isolated_selection']
        extra = _publication(sources,source=source_path,selected=selected,owned_root=owned_root)
        dependencies = {row['path']:deepcopy(row) for row in closure['dependencies']}
        for item in extra:
            old = dependencies.get(item['path'])
            if old and (old['bytes'] != item['bytes'] or old['sha256'] != item['sha256']):
                raise ValueError('Evaluation/automatic closures disagree.')
            dependencies[item['path']] = item
        closure['dependencies'] = list(dependencies.values())
        automatic.verify_dependency_closure(closure)
        return closure
    except WorkerFatalError:
        raise
    except (OSError,ValueError,KeyError,TypeError) as error:
        raise WorkerIntegrityError('Cannot freeze the connected evaluation closure: '+str(error)) from error
