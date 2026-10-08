"""Candidate installed v3 handoff; no production or musical promotion.

One original selection verifier belongs to the supervised set. Numerical work
stays in the earned isolated supervisor, with its unchanged branch allowance.
Source hashes bind files, not all loaded instructions in a trusted interpreter.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import time

from djai import automatic_analysis as automatic
from djai.audio import ROOT
from . import producer_contract as producer
from . import linked_evidence as linked

MODEL_ROOT = ROOT / '.runtime/spleeter-4stems-verified'
RUNTIME_ROOT = ROOT / '.runtime/spleeter-runtime-v3'
RUNTIME_MANIFEST_PIN = (3626674, '8bfb4c58780a44352b81942b652be026849911f5662964ab1a58cb8d050e80be')
STEM_READINESS = {'readiness_schema': 'stem-startup-readiness-v1', 'status': 'unqualified',
    'minimum_startup_seconds': None, 'runtime_manifest_sha256': RUNTIME_MANIFEST_PIN[1],
    'scope': 'Actual v3 cold return is not qualified within the original automatic branch grant.'}
HELPER_DIRECTORY = ROOT / 'development/spleeter-optimized-connected-candidate/runtime'
_JOBS_PATH = ROOT / 'development/spleeter-optimized-connected-candidate/jobs.py'
_JOBS_PIN = (29518, '8df2fc25c157747727fba1f34d357a625cf333cbb8a1c54f2f469e5589b9b695')
_HELPERS = {
    'runtime_candidate.py': (21682, 'd50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    'external_contract.py': (5715, 'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
    'isolated_backend.py': (17246, '754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d'),
    'isolated_worker.py': (29434, '8e12e3dad4c1d171cdf7b2c258d5af233470aed4fca3dc1faa2221e1c860ddf4'),
    'isolated_entry.py': (5950, 'aef51eb19ab657608836e4191741d51e701a42681f8887fccb4b85fcf8d82c90'),
    'isolated_main.py': (1307, '5829559f455854d6e3686e7a4707979090afee907d957ac4853dc3548443b660'),
    'selection_verifier_candidate.py': (15507, '0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3'),
}


def _json(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def _identity(path, pin=None):
    """Small bootstrap code authority before importing the original contract."""
    path = Path(path)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError('Candidate code path must be physical and absolute.')
    for item in (path, *path.parents):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
            raise ValueError('Candidate code has a linked ancestor.')
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('Candidate code must be an unaliased regular file.')
    def stamp(info):
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns
    digest = hashlib.sha256(); size = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Candidate code changed before its bound read.')
        for data in iter(lambda: stream.read(1024**2), b''):
            size += len(data)
            if size > before.st_size: raise ValueError('Candidate code grew during reading.')
            digest.update(data)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Candidate code changed during its bound read.')
    if (stamp(path.lstat()) != stamp(before) or size != before.st_size
            or pin is not None and (size, digest.hexdigest()) != tuple(pin)):
        raise ValueError('Candidate code differs from its original released identity.')
    return {'path': str(path), 'bytes': size, 'sha256': digest.hexdigest()}


def _load(name, path, pin):
    original = _identity(path, pin)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _identity(path, (original['bytes'], original['sha256']))
    return module


# Package qualification preserves genuine .audio/.cache imports. Registry/model
# discovery stays inside the original analysis grant, not this source loader.
_SUPERVISOR = _load('djai._product_spleeter_jobs', _JOBS_PATH, _JOBS_PIN)
_run_isolated_worker = _SUPERVISOR.run_isolated_worker


def _settings():
    return _json({'model': str(MODEL_ROOT), 'runtime': str(RUNTIME_ROOT),
                  'manifest_pin': RUNTIME_MANIFEST_PIN, 'helpers': str(HELPER_DIRECTORY),
                  'helper_pins': _HELPERS, 'jobs': str(_JOBS_PATH), 'jobs_pin': _JOBS_PIN, 'readiness': STEM_READINESS})


class InstalledSpleeterAdapters(automatic.LocalAdapters):
    def __init__(self):
        self._settings = _settings()
        code = [_identity(Path(__file__).resolve()), _identity(Path(producer.__file__).resolve()),
                _identity(Path(linked.__file__).resolve()), _identity(_JOBS_PATH, _JOBS_PIN)]
        code.extend(_identity(HELPER_DIRECTORY/name, pin) for name, pin in _HELPERS.items())
        self._code = _json(code)
        self._backend = _load('_product_spleeter_backend', HELPER_DIRECTORY/'isolated_backend.py',
                              _HELPERS['isolated_backend.py'])
        self._contract = self._backend._CONTRACT
        self._selection = self._selected = None
        self._verifier = self._verify_selected = None
        self._publications = {}
        self._closures = {}
        self._selection_links = None
        self._publication_links = {}
        self._folder = self._owned_root = None
        self._check_code()

    def bind_analysis_folder(self, folder, owned_root):
        self._folder, self._owned_root = Path(folder), Path(owned_root)
        if not self._folder.is_relative_to(self._owned_root):
            raise automatic.FatalAnalysisError('Automatic producer folder escaped its owned analysis root.')

    def startup_admission(self, branch, allowance):
        self._check_code()
        if branch.name != 'stems': return {'admitted': True}
        return producer.stem_admission(STEM_READINESS, available_seconds=allowance)

    def publication_reference(self, artifact):
        return json.loads(self._publication_links[artifact['result_path']])

    def _check_code(self):
        if _settings() != self._settings:
            raise ValueError('Original installed product policy was rebased.')
        for row in json.loads(self._code):
            _identity(row['path'], (row['bytes'], row['sha256']))

    def _verify(self):
        # Selected observation precedes the final nonselected authority pass.
        if self._selection is not None:
            selected = json.loads(self._selection)
            if _json(self._selected) != self._selection:
                raise ValueError('Original selected registry object was rebased.')
            self._verify_selected(selected)
        self._check_code()
        if self._selection_links is not None:
            links = json.loads(self._selection_links)
            if linked.read_reference(links['selection_reference'], owned_root=self._owned_root) != json.loads(self._selection):
                raise ValueError('Original linked selection was changed or replaced.')
            if list(linked.read_dependency_rows(links['dependency_index_reference'], owned_root=self._owned_root)) != json.loads(self._selection)['local_assets']:
                raise ValueError('Original linked selected index changed.')
        for reference in self._publication_links.values():
            original = linked.read_reference(json.loads(reference), owned_root=self._owned_root)
            record = linked.read_reference(original['artifact_reference'], owned_root=self._owned_root)
            producer.verify_publication_links(json.loads(reference), owned_root=self._owned_root,
                expected_source_sha256=record['source_sha256'])
        for raw in self._publications.values():
            for row in json.loads(raw)['dependencies']:
                self._contract._file(row['path'], row)

    def discover(self, branch):
        if branch.name != 'stems':
            return super().discover(branch)
        try:
            self._verify()
            if self._selection is None:
                receipt = Path(RUNTIME_ROOT)/'runtime-manifest.json'
                if not os.path.lexists(receipt): return None
                _identity(receipt, RUNTIME_MANIFEST_PIN)
                selected = self._contract.installed_selection(MODEL_ROOT, RUNTIME_ROOT)
                if selected is None: return None
                self._selection = _json(selected)
                self._selected = json.loads(self._selection)
                self._verifier = self._backend.new_verifier(self._selected)
                self._verify_selected = self._backend.bind_verifier(self._verifier, self._selected)
                self._verify()
            selected = json.loads(self._selection)
            if self._selection_links is None:
                if self._folder is None: raise ValueError('Original analysis scope missing before selection publication.')
                self._selection_links = _json(producer.publish_selection_links(selected, self._folder/'selection-links'))
            links = json.loads(self._selection_links)
            return {'selection': 'installed-spleeter-v3-candidate', 'model': deepcopy(selected['model']),
                    **links}
        except automatic.FatalAnalysisError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise automatic.FatalAnalysisError('Existing v3 installation authority failed: '+str(error)) from error

    def _publication(self, record, source_identity, owned_root):
        """Retain a genuine supervised result; never synthesize completion."""
        contract = self._contract
        intended = _json(record)
        selected = json.loads(self._selection)
        self._verify()
        source = contract._path(source_identity['path'])
        root = contract._path(owned_root, directory=True)
        contract._file(source, source_identity)
        path = contract._path(record['result_path'])
        if path.name != 'separation.json' or not path.parent.is_relative_to(root):
            raise ValueError('Isolated result escaped the actual automatic folder.')
        saved, result_id = contract._read(path)
        request, request_id = contract._read(path.with_name('job.json'))
        status, status_id = contract._read(path.with_name('job-status.json'))
        supervision, execution = record['supervision'], record['isolated_execution']
        if (_json(saved) != intended or record.get('status') != 'complete'
                or record.get('source') != str(source) or record.get('source_sha256') != source_identity['sha256']
                or record.get('model') != selected['model'] or record.get('runtime') != selected['runtime']
                or record.get('configuration') != contract.CONFIGURATION or record.get('outside_model_band') != 'unknown'
                or execution.get('policy_version') != 'direct-installed-spleeter-v1'
                or execution.get('selection_sha256') != hashlib.sha256(self._selection).hexdigest()
                or execution.get('source_geometry') != record.get('source_geometry')
                or execution.get('outside_model_band') != 'unknown'
                or execution.get('separation_accuracy_verified') is not False
                or supervision.get('cleanup_complete') is not True
                or request_id['sha256'] != supervision.get('request_sha256')
                or request.get('source') != str(source) or request.get('source_sha256') != source_identity['sha256']
                or request.get('destination') != str(path.parent) or request.get('selection') != selected
                or request.get('configuration') != contract.CONFIGURATION
                or status.get('status') != 'complete' or status.get('cleanup_complete') is not True
                or status.get('source_sha256') != source_identity['sha256']
                or status.get('request_sha256') != request_id['sha256']
                or status.get('result_sha256') != result_id['sha256']):
            raise ValueError('Original isolated request/result/status/selection chain disagrees.')
        raw_worker = {key: value for key, value in record.items()
                      if key not in {'isolated_execution', 'resources', 'supervision'}}
        raw_sha = hashlib.sha256(contract._json(raw_worker)).hexdigest()
        if (raw_sha != supervision.get('worker_result_sha256_before_supervisor_fields')
                or raw_sha != status.get('worker_result_sha256_before_supervisor_fields')):
            raise ValueError('Derived original raw-worker identity disagrees.')
        frames = record['canonical_frames']
        if (type(frames) is not int or frames <= 0
                or frames != record['source_geometry']['expected_canonical_frames']
                or abs(contract._number(record['duration_seconds'], 'Canonical duration')-frames/44100) > 1/44100):
            raise ValueError('Canonical full-source geometry disagrees.')
        audio = {str(path.with_name('canonical.wav')): contract._sha(record['canonical_sha256'])}
        if record.get('canonical_path') not in audio:
            raise ValueError('Canonical path is outside its exact owned location.')
        stems = record['stems']
        if len(stems) != 4 or {row['name'] for row in stems} != set(contract.NAMES):
            raise ValueError('Four distinct complete named stems are required.')
        for row in stems:
            target = str(path.with_name(row['name']+'.wav'))
            if (row.get('path') != target or row.get('frames') != frames or row.get('channels') != 2
                    or row.get('sample_rate_hz') != 44100 or row.get('time_origin_seconds') != 0
                    or row.get('normalization_applied') is not False):
                raise ValueError('Stem path, geometry or gain differs from the supervised result.')
            audio[target] = contract._sha(row['sha256'])
        linked = execution['dependencies']
        expected = {str(source), *audio, *(row['path'] for row in selected['local_assets'])}
        if (not isinstance(linked, list) or len(linked) != len(expected)
                or {row['path'] for row in linked} != expected):
            raise ValueError('Isolated dependency membership is missing, duplicated or unexpected.')
        dependencies = {}
        def add(row, role):
            checked = contract._file(row['path'], row)
            old = dependencies.get(checked['path'])
            if old and any(old[key] != checked[key] for key in ('bytes', 'sha256')):
                raise ValueError('Contradictory isolated dependency identities.')
            dependencies[checked['path']] = {**checked, 'role': role}
        for row in linked: add(row, 'isolated_derivative')
        for name, sha in audio.items():
            if dependencies[name]['sha256'] != sha: raise ValueError('Referenced audio identity changed.')
        for row in selected['local_assets']: add(row, 'isolated_selected_asset')
        for row, role in ((source_identity, 'original_source'), (result_id, 'isolated_result'),
                          (request_id, 'isolated_request'), (status_id, 'isolated_status')):
            add(row, role)
        implementations = supervision.get('implementation_hashes')
        if not isinstance(implementations, dict) or not implementations:
            raise ValueError('Original supervising code authority is missing.')
        for name, sha in implementations.items():
            row = contract._file(name)
            if row['sha256'] != contract._sha(sha): raise ValueError('Supervising code changed.')
            add(row, 'isolated_implementation')
        for row in json.loads(self._code): add(row, 'isolated_adapter_implementation')
        self._verify()
        if _json(record) != intended: raise ValueError('Returned isolated object changed during attachment.')
        for row in dependencies.values(): contract._file(row['path'], row)
        return _json({'record': json.loads(intended), 'dependencies': list(dependencies.values())})

    def _execute_worker(self, branch, path, folder, selected, dependencies, timeout, memory_mib):
        if branch.name != 'stems':
            return super()._execute_worker(branch, path, folder, selected, dependencies, timeout, memory_mib)
        started = time.monotonic()
        try:
            self._verify()
            original = _json(selected)
            if self._selection is None or selected.get('selection_reference') != json.loads(self._selection_links)['selection_reference']:
                raise ValueError('Worker must use the original whole-set installed selection.')
            source_identity = self._contract._file(path)
            remaining = timeout-(time.monotonic()-started)
            if remaining < 1: raise automatic.BudgetExceeded('Original stem branch grant expired in preflight.')
            result = _run_isolated_worker(path, folder, selection=json.loads(self._selection),
                timeout_seconds=remaining, memory_mib=memory_mib, _verifier=self._verifier)
            if _json(selected) != original: raise ValueError('Original adapter selection changed in execution.')
            raw = self._publication(result, source_identity, folder)
            if time.monotonic()-started > timeout:
                raise automatic.BudgetExceeded('Original stem branch grant expired in attachment.')
            self._publications[result['result_path']] = raw
            reference = producer.publish_publication_links(result['result_path'], json.loads(raw)['dependencies'],
                Path(result['result_path']).parent/'publication-links', selection_links=json.loads(self._selection_links),
                owned_root=self._owned_root)
            self._publication_links[result['result_path']] = _json(reference)
            if time.monotonic()-started > timeout:
                raise automatic.BudgetExceeded('Original stem grant expired in linked publication.')
            return result
        except automatic.FatalAnalysisError:
            raise
        except (OSError, ValueError, KeyError, TypeError, AttributeError, _SUPERVISOR.WorkerFatalError) as error:
            raise automatic.FatalAnalysisError('Installed v3 stem execution aborted: '+str(error)) from error

    def attach(self, report, branch, artifact):
        result = super().attach(report, branch, artifact)
        if branch.name == 'stems':
            result = producer.attach_linked_source(result, artifact['result_path'],
                selection_links=json.loads(self._selection_links), owned_root=self._owned_root)
        return result

    def validate(self, report):
        super().validate(report)
        try:
            self._verify()
            sources = report['analysis'].get('sources')
            if sources is not None:
                if sources.get('source_view_schema') != 'linked-sources-v1':
                    raise ValueError('Attached stems must retain their original linked source view.')
                path = sources['artifact_reference']['path']
                original = self._publications.get(path)
                if original is None or path not in self._publication_links:
                    raise ValueError('Attached stem view lacks original supervised publication.')
                linked.verify_source_view(sources, owned_root=self._owned_root,
                    expected_source_sha256=report['source']['sha256'])
                if linked.read_reference(sources['artifact_reference'], owned_root=self._owned_root) != json.loads(original)['record']:
                    raise ValueError('Original isolated record differs from its linked view.')
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise automatic.FatalAnalysisError('Retained isolated evidence changed: '+str(error)) from error

    def capture_closure(self, report, *, source_path, owned_root):
        self.validate(report)
        closure = automatic.capture_dependency_closure(report, source_path=source_path, owned_root=owned_root)
        rows = [row for row in report['processing']['automatic_branches']
                if row['name'] == 'stems' and row['status'] == 'complete']
        sources = report['analysis'].get('sources')
        if bool(rows) != (sources is not None) or len(rows) > 1:
            raise automatic.FatalAnalysisError('Completed stem branch and attached evidence differ.')
        if sources is not None:
            if (rows[0]['selection'].get('selection_reference') != sources['selection_reference']
                    or rows[0].get('publication_reference') != self.publication_reference(
                        {'result_path': sources['artifact_reference']['path']})):
                raise automatic.FatalAnalysisError('Saved automatic linked selection/publication was rebased.')
        # Full rows remain in the original indexed publication. Generic closure
        # verification resolves every row; compact transport drops no evidence.
        raw = _json(closure)
        self._closures[closure['manifest_path']] = raw
        self.verify_closure(closure)
        return closure

    def verify_closure(self, closure):
        self.verify_retained()
        self.check_closure(closure)

    def verify_retained(self):
        try:
            self._verify()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise automatic.FatalAnalysisError('Original isolated selection or publication changed: '+str(error)) from error

    def check_closure(self, closure):
        """Pure final byte pass after the context's selected observations."""
        try:
            original = self._closures[closure['manifest_path']]
            if _json(closure) != original:
                raise ValueError('The retained whole-job isolated closure was rebased.')
            automatic.verify_dependency_closure(json.loads(original))
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            raise automatic.FatalAnalysisError('Whole-job isolated closure changed: '+str(error)) from error


def make_adapters():
    return InstalledSpleeterAdapters()
