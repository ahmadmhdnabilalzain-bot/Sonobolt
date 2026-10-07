"""Publish adapter metadata separately from an immutable supervised result.

These bound reads detect observed identity changes; they are not an operating
system lock or a guarantee against an unobserved concurrent filesystem writer.
"""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import time
import uuid

from .cache import atomic_json, file_hash
from .jobs import WorkerFatalError, WorkerIntegrityError, WorkerResourceError


MAX_JSON_BYTES = 32 * 1024**2


def _reject_constant(value):
    raise ValueError('Nonfinite JSON value: '+value)


def _canonical(value):
    payload = json.dumps(value, ensure_ascii=False, allow_nan=False,
                         sort_keys=True, separators=(',', ':')).encode('utf-8')
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError('Pipeline artifact exceeds its 32 MiB JSON budget.')
    return payload


def _read_bound(path):
    if path.is_symlink() or path.resolve() != path:
        raise ValueError('Pipeline authority uses an aliased path.')
    if path.stat().st_size > MAX_JSON_BYTES:
        raise ValueError('Pipeline authority exceeds its 32 MiB JSON budget.')
    with path.open('rb') as stream:
        payload = stream.read(MAX_JSON_BYTES+1)
    if len(payload) > MAX_JSON_BYTES:
        raise ValueError('Pipeline authority exceeds its 32 MiB JSON budget.')
    identity = hashlib.sha256(payload).hexdigest()
    value = json.loads(payload.decode('utf-8'), parse_constant=_reject_constant)
    if not isinstance(value, dict) or file_hash(path) != identity:
        raise ValueError('Pipeline authority changed during its bound read or is not an object.')
    _canonical(value)
    return value, identity


def publish_pipeline_result(worker_result, source, metadata, *, deadline):
    """Return a separate JSON artifact linked to unchanged worker/journal bytes.

    ``worker_result`` must exactly match the completed artifact returned by the
    supervisor. Pipeline metadata cannot replace supervision or source fields.
    The original adapter's monotonic deadline includes publication and final
    identity reads. It is an observed deadline check, not I/O preemption.
    """
    derived_path = None
    derived_owned = False
    try:
        if (isinstance(deadline, bool) or not isinstance(deadline, (int, float))
                or not math.isfinite(deadline) or deadline <= 0):
            raise ValueError('Pipeline publication requires a finite positive monotonic deadline.')

        def guard_deadline():
            now = time.monotonic()
            if not math.isfinite(now) or now >= deadline:
                raise WorkerResourceError('Pipeline publication exceeded the original adapter deadline.')

        guard_deadline()
        if not isinstance(worker_result, dict) or not isinstance(metadata, dict):
            raise ValueError('Pipeline publication requires result and metadata objects.')
        reserved = {'result_path', 'supervised_worker_artifact', 'status',
                    'source_sha256', 'supervision', 'resources'}
        if reserved.intersection(metadata):
            raise ValueError('Pipeline metadata cannot replace supervised authority fields.')
        expected_object = _canonical(worker_result)
        _canonical(metadata)
        raw_path = worker_result.get('result_path')
        if not isinstance(raw_path, str) or not Path(raw_path).is_absolute():
            raise ValueError('Supervised worker result needs an absolute recorded path.')
        worker_path = Path(raw_path)
        journal_path = worker_path.parent/'job-status.json'
        actual, worker_identity = _read_bound(worker_path)
        journal, journal_identity = _read_bound(journal_path)
        if _canonical(actual) != expected_object:
            raise ValueError('Returned worker object differs from its persisted publication.')
        if (actual.get('status') != 'complete'
                or not isinstance(actual.get('supervision'), dict)
                or actual['supervision'].get('cleanup_complete') is not True
                or journal.get('status') != 'complete'
                or journal.get('cleanup_complete') is not True
                or journal.get('result_sha256') != worker_identity):
            raise ValueError('Worker completion, cleanup or result journal identity is unverified.')
        source_path = Path(source).resolve()
        source_identity = file_hash(source_path)
        if (actual.get('source_sha256') != source_identity
                or ('source_sha256' in journal and journal['source_sha256'] != source_identity)):
            raise ValueError('Supervised worker publication belongs to a changed source.')

        def verify_originals():
            if (worker_path.resolve() != worker_path or journal_path.resolve() != journal_path
                    or file_hash(worker_path) != worker_identity
                    or file_hash(journal_path) != journal_identity
                    or file_hash(source_path) != source_identity):
                raise ValueError('Worker, journal or source changed during pipeline publication.')

        verify_originals()
        guard_deadline()
        result = deepcopy(actual)
        result.update(deepcopy(metadata))
        derived_path = worker_path.parent/('pipeline-'+uuid.uuid4().hex+'.json')
        result['result_path'] = str(derived_path)
        result['supervised_worker_artifact'] = {
            'path': str(worker_path), 'sha256': worker_identity,
            'status_path': str(journal_path), 'status_sha256': journal_identity}
        intended = _canonical(result)
        # Reserve this one new path exclusively; never overwrite worker data.
        with derived_path.open('xb'):
            pass
        derived_owned = True
        atomic_json(derived_path, result)
        persisted, derived_identity = _read_bound(derived_path)
        if _canonical(persisted) != intended:
            raise ValueError('Derived pipeline publication differs from its intended object.')
        verify_originals()
        if file_hash(derived_path) != derived_identity:
            raise ValueError('Derived pipeline publication changed before return.')
        guard_deadline()
        return result
    except BaseException as error:
        fatal = (error if not isinstance(error, Exception) or isinstance(error, WorkerFatalError)
                 else WorkerIntegrityError('Cannot bind pipeline publication: '+str(error)))
        if derived_owned:
            try:
                if derived_path.parent.resolve() != derived_path.parent:
                    raise OSError('Cannot retract pipeline data through a changed directory.')
                derived_path.unlink(missing_ok=True)
            except OSError as cleanup_error:
                fatal.secondary_errors = [{'stage': 'pipeline_artifact_cleanup',
                    'type': type(cleanup_error).__name__, 'message': str(cleanup_error)}]
        if fatal is error:
            raise
        raise fatal from error
