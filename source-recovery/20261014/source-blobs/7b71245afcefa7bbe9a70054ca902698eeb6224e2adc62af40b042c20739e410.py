"""Private real HDEMUCS structural binding; never a musical quality certificate."""
from copy import deepcopy
import math
import os
import stat
from pathlib import Path
import time

from .intro_contract import (_buffer, _digest, _proof, _read, _source, _verify,
                             _file_hash, MAX_JSON)

SCHEMA = 'real-separation-intro-structural-v1'
MODEL = 'HDEMUCS_HIGH_MUSDB'
NAMES = ('drums', 'bass', 'other', 'vocals')


def _reference(path, sha):
    path = Path(path)
    return {'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha}


def _restore(proofs):
    """JSON physical lists must equal ORIGINAL stamps; never silently rebaseline."""
    result = []
    for row in proofs:
        current = _proof(row)
        if _buffer(current['physical']) != _buffer(row.get('physical')):
            raise ValueError('Original real-separation physical authority changed.')
        result.append(current)
    return result


def _scan_identity(source, canonical, stems):
    import numpy as np
    import soundfile as sf
    expected = (source['frames'], 44100, 2, 'FLOAT')
    for row in (source, canonical, *stems):
        info = sf.info(row['path'])
        if (info.frames, info.samplerate, info.channels, info.subtype) != expected:
            raise ValueError('Only native44100 stereoFLOAT identity clocks are supported.')
    with sf.SoundFile(source['path']) as original, sf.SoundFile(canonical['path']) as derived:
        for values in original.blocks(blocksize=16384, dtype='float32', always_2d=True):
            other = derived.read(len(values), dtype='float32', always_2d=True)
            if (values.shape != other.shape or not np.array_equal(values, other)
                    or not np.isfinite(values).all()
                    or np.max(np.abs(values), initial=0) > 1e6):
                raise ValueError('Canonical samples are not the admitted native identity.')
    for row in stems:
        with sf.SoundFile(row['path']) as reader:
            for values in reader.blocks(blocksize=16384, dtype='float32', always_2d=True):
                if values.shape[1] != 2 or not np.isfinite(values).all() or np.max(np.abs(values), initial=0) > 1e6:
                    raise ValueError('Real stem PCM violates finite implementation bounds.')


def verify_real_separation_descriptor(descriptor, *, source_reference, execution_context):
    """Pure original byte/clock proof. No resource, caller or model observations."""
    from djai.mix_execution import ExecutionContext
    if not isinstance(execution_context, ExecutionContext) or execution_context._launch is None:
        raise ValueError('Real consumer requires the original admitted ExecutionContext.')
    context = execution_context
    before = _buffer([descriptor, source_reference])
    if (not isinstance(descriptor, dict) or descriptor.get('schema') != SCHEMA
            or descriptor.get('purpose') != 'structural_evaluation_only'
            or descriptor.get('quality_status') != 'unknown_not_qualified'
            or descriptor.get('source_reference') != source_reference
            or _digest({k:v for k,v in descriptor.items() if k != 'descriptor_sha256'}) != descriptor.get('descriptor_sha256')):
        raise ValueError('Real structural descriptor cannot mint isolation or intro qualification.')
    closure = descriptor['original_automatic_closure']
    if (closure not in context._closures or context._fatal is not None
            or _digest(context._launch[2]) != descriptor['original_launch_semantic_sha256']
            or _digest(closure) != descriptor['automatic_closure_semantic_sha256']):
        raise ValueError('Real descriptor is not the original retained launch/automatic closure.')
    proofs = _restore(descriptor['retained_dependencies'])
    declared = {r['path']:r for r in proofs}
    required = [(context._launch[0], context._launch[1])]
    implementation = context._launch[2]['execution']['implementation']
    for row in implementation['source_inventory']:
        required.extend(((row['path'],row['sha256']), (row['archive_path'],row['sha256'])))
    for key in ('python','supervisor_python','ffmpeg','ffprobe','controller'):
        required.append((implementation[key+'_path'],implementation[key+'_sha256']))
    required.append((implementation['controller_archive'],implementation['controller_sha256']))
    for row in closure['dependencies']:
        actual = declared.get(row['path'])
        if actual is None or (actual['bytes'],actual['sha256']) != (row['bytes'],row['sha256']):
            raise ValueError('Original automatic dependency is absent from real descriptor proof.')
    for path,sha in required:
        actual = declared.get(str(path))
        if actual is None or actual['sha256'] != sha:
            raise ValueError('Original launch/code/native authority is absent from real descriptor proof.')
    original, manifest_proof = _read(descriptor['original_result_reference'])
    if (_digest(original) != descriptor['original_result_semantic_sha256']
            or original.get('model') != descriptor['original_model']
            or original['model'].get('name') != MODEL
            or original['model'].get('sources') != list(NAMES)
            or original['model'].get('sample_rate_hz') != 44100
            or original['model'].get('channels') != 2
            or original.get('status') != 'complete'
            or original.get('source') != source_reference['path']
            or original.get('source_sha256') != source_reference['sha256']
            or original.get('canonical_frames') != source_reference['frames']):
        raise ValueError('Original real producer/model/source chain differs.')
    rows = descriptor['stem_references']
    if [r.get('name') for r in rows] != list(NAMES):
        raise ValueError('Exactly four ordered original real stems are required.')
    originals = {r['name']: r for r in original['stems']}
    for row in rows:
        if {k:v for k,v in row.items() if k != 'bytes'} != originals[row['name']]:
            raise ValueError('Added byte-size view changed an original worker field.')
    if (descriptor['canonical_reference']['path'] != original['canonical_path']
            or descriptor['canonical_reference']['sha256'] != original['canonical_sha256']):
        raise ValueError('Canonical lineage changed.')
    _source(source_reference)
    _verify(proofs)
    if _buffer([descriptor, source_reference]) != before:
        raise ValueError('Original real structural descriptor changed during proof.')
    return original, deepcopy(rows), [*proofs, manifest_proof]


def bind_real_separation(report, *, source_reference, automatic_closure,
                         execution_context, destination):
    """Bind existing genuine automatic outputs, never rerun or relabel a model.

    Fresh pre-import runtime/source admission is owned by the enclosing launcher.
    This stage uses its ORIGINAL context and preserves the rendering reservation.
    """
    native_clock = time.monotonic
    from djai.mix_execution import ExecutionContext
    from djai.automatic_analysis import verify_dependency_closure
    if not isinstance(execution_context, ExecutionContext) or execution_context._launch is None:
        raise ValueError('Real separation adapter requires genuine original launch authority.')
    context = execution_context
    original_inputs = _buffer([report, source_reference, automatic_closure])
    original_launch = context._launch
    original_launch_bytes = _buffer(original_launch[2])
    original_closures = _buffer(context._closures)
    budget = context.analysis_budget()
    original_context = (context.started, context.deadline, context.memory_mib,
                        context.available_floor_mib, context.clock, context._supervisor_guard,
                        budget.deadline, budget.reserve_render, budget.reserve_baseline,
                        budget.clock, budget.supervisor_guard, budget.memory_mib)
    code = Path(__file__).resolve()
    proofs = [_proof(_reference(code, _file_hash(code))), _source(source_reference)]
    if automatic_closure not in context._closures:
        raise ValueError('Automatic closure was not retained by the ORIGINAL context.')
    verify_dependency_closure(automatic_closure)
    if (automatic_closure['source_sha256'] != source_reference['sha256']
            or report['source']['sha256'] != source_reference['sha256']
            or report['source']['path'] != source_reference['path']
            or source_reference['sample_rate_hz'] != 44100 or source_reference['channels'] != 2
            or report['source']['duration_seconds'] != round(source_reference['frames']/44100, 6)):
        raise ValueError('Original report/native source identity differs.')
    launch, launch_proof = _read(_reference(original_launch[0], original_launch[1]))
    if _buffer(launch) != original_launch_bytes or source_reference['path'] not in launch['paths']:
        raise ValueError('Original private launch source/buffer association differs.')
    proofs.append(launch_proof)
    # Retain declared launch/source/archive/native/runtime rows in addition to
    # automatic dependencies. This does not create another grant/deadline.
    def retain_rows(value):
        if isinstance(value, dict):
            if isinstance(value.get('path'), str) and isinstance(value.get('sha256'), str):
                row = _reference(value['path'], value['sha256'])
                expected = value.get('bytes', value.get('size'))
                if expected is not None and row['bytes'] != expected:
                    raise ValueError('Original declared launch file size changed.')
                proofs.append(_proof(row))
                if isinstance(value.get('archive_path'), str):
                    proofs.append(_proof(_reference(value['archive_path'], value['sha256'])))
            for child in value.values(): retain_rows(child)
        elif isinstance(value, list):
            for child in value: retain_rows(child)
    retain_rows(launch); retain_rows(context._closures)
    implementation = launch['execution']['implementation']
    for key in ('python', 'supervisor_python', 'ffmpeg', 'ffprobe', 'controller'):
        proofs.append(_proof(_reference(implementation[key+'_path'], implementation[key+'_sha256'])))
    proofs.append(_proof(_reference(implementation['controller_archive'], implementation['controller_sha256'])))
    dependencies = automatic_closure['dependencies']
    maps = [r for r in dependencies if r['role'] == 'automatic_map']
    results = [r for r in dependencies if r['role'] == 'branch_stems']
    if len(maps) != 1 or len(results) != 1:
        raise ValueError('One original automatic map and real stems branch are required.')
    saved, saved_proof = _read(maps[0]); proofs.append(saved_proof)
    manifest, result_proof = _read(results[0]); proofs.append(result_proof)
    if saved != report or report['analysis'].get('sources') != manifest:
        raise ValueError('Full original map and installed separation result disagree.')
    model = manifest.get('model', {})
    if (model.get('name') != MODEL or model.get('sources') != list(NAMES)
            or model.get('sample_rate_hz') != 44100 or model.get('channels') != 2
            or 'producer' in manifest or manifest.get('status') != 'complete'
            or manifest.get('source') != source_reference['path']
            or manifest.get('source_sha256') != source_reference['sha256']
            or manifest.get('canonical_frames') != source_reference['frames']
            or manifest.get('configuration') != {'segment_seconds': 2.0, 'overlap': .25,
                'device': 'cpu', 'threads': 2, 'weighting': 'Hann with 0.001 floor, normalized overlap/add'}):
        raise ValueError('Unsupported or relabeled real separation producer/configuration.')
    model_rows = [r for r in dependencies if r['role'] == 'model_asset_stems']
    checkpoint = [r for r in model_rows if r['sha256'] == model['sha256'] and r['bytes'] == model['bytes']]
    registry = [r for r in model_rows if Path(r['path']).name == 'manifest.json']
    if len(checkpoint) != 1 or len(registry) != 1 or _read(registry[0])[0] != model:
        raise ValueError('Original selected checkpoint/registry association differs.')
    job_folder = Path(results[0]['path']).parent
    if Path(results[0]['path']) != job_folder/'separation.json':
        raise ValueError('Original real branch is not the worker separation result.')
    supervision = manifest.get('supervision', {})
    if supervision.get('cleanup_complete') is not True:
        raise ValueError('Original real worker cleanup was not complete.')
    job, proof = _read(_reference(job_folder/'job.json', supervision['request_sha256'])); proofs.append(proof)
    status_path = job_folder/'job-status.json'
    status, proof = _read(_reference(status_path, _file_hash(status_path))); proofs.append(proof)
    if (job.get('source') != source_reference['path'] or job.get('source_sha256') != source_reference['sha256']
            or job.get('destination') != str(job_folder) or job.get('segment_seconds') != 2.0
            or job.get('overlap') != .25 or status.get('status') != 'complete'
            or status.get('cleanup_complete') is not True
            or status.get('result_sha256') != results[0]['sha256']
            or status.get('request_sha256') != supervision['request_sha256']
            or status.get('source_sha256') != source_reference['sha256']
            or status.get('implementation_hashes') != supervision.get('implementation_hashes')):
        raise ValueError('Original real request/status/result association differs.')
    implementations = supervision['implementation_hashes']
    # Derive the ORIGINAL project root from the already bound source inventory,
    # rather than using a caller path or assuming this candidate's nesting.
    inventory = launch['execution']['implementation']['source_inventory']
    worker_rows = [r for r in inventory if r['path'].endswith('/src/djai/stems_worker.py')]
    if len(worker_rows) != 1 or implementations.get(worker_rows[0]['path']) != worker_rows[0]['sha256']:
        raise ValueError('Actual installed worker is absent from original implementation authority.')
    for name, sha in implementations.items():
        if not any(r['path'] == name and r['sha256'] == sha for r in inventory):
            raise ValueError('Worker implementation is not the original admitted production source.')
        proofs.append(_proof(_reference(name, sha)))
    canonical = _reference(manifest['canonical_path'], manifest['canonical_sha256'])
    if Path(canonical['path']) != job_folder/'canonical.wav':
        raise ValueError('Canonical lineage escaped the original worker path.')
    proofs.append(_proof(canonical))
    originals = manifest['stems']
    if (len(originals) != 4 or {r.get('name') for r in originals} != set(NAMES)
            or len({r.get('path') for r in originals}) != 4):
        raise ValueError('Exactly four distinct real stems are required.')
    stems = []
    for name in NAMES:
        row = deepcopy(next(r for r in originals if r['name'] == name))
        if (row.get('frames'), row.get('sample_rate_hz'), row.get('channels'),
                row.get('time_origin_seconds'), row.get('normalization_applied')) != (source_reference['frames'], 44100, 2, 0, False):
            raise ValueError('Real stem native clock/origin/normalization differs.')
        if (isinstance(row['time_origin_seconds'], bool) or row.get('normalization_applied') is not False
                or any(type(row.get(k)) is not int for k in ('frames','sample_rate_hz','channels'))):
            raise ValueError('Real stem clock/origin/normalization fields are invalid.')
        if Path(row['path']) != job_folder/(name+'.wav'):
            raise ValueError('Real stem differs from its original named worker output.')
        row['bytes'] = Path(row['path']).stat().st_size
        proofs.append(_proof(row)); stems.append(row)
    # All declared original leaf identities are captured before any new caller
    # guard/clock observations; native PCM scanning stays under the old grant.
    context.guard(); budget.guard_analysis(); context.verify_dependencies()
    _verify(proofs)
    _scan_identity(source_reference, canonical, stems)
    context.guard(); context.verify_dependencies(); budget.guard_analysis()
    descriptor = {'schema': SCHEMA, 'purpose': 'structural_evaluation_only',
        'quality_status': 'unknown_not_qualified', 'model_discriminator': MODEL,
        'source_reference': deepcopy(source_reference), 'report_semantic_sha256': _digest(report),
        'automatic_closure_semantic_sha256': _digest(automatic_closure),
        'original_automatic_closure': deepcopy(automatic_closure),
        'original_launch_semantic_sha256': _digest(original_launch[2]),
        'original_result_reference': {k:results[0][k] for k in ('path','bytes','sha256')},
        'original_result_semantic_sha256': _digest(manifest), 'original_model': deepcopy(model),
        'canonical_reference': canonical, 'stem_references': stems,
        'source_mapping': {'method': 'verified_native_canonical_sample_identity',
                           'source_start_frame': 0, 'canonical_start_frame': 0,
                           'frames': source_reference['frames'], 'sample_rate_hz': 44100},
        'retained_dependencies': deepcopy(proofs),
        'limitations': ['Actual real-model artifacts; structural checks are not vocal leakage or instrument preservation qualification.',
                        'This descriptor cannot establish meter, phrase, no-intro or voice absence.']}
    descriptor['descriptor_sha256'] = _digest(descriptor)
    destination = Path(destination)
    owned_root = Path(launch['output_root'])
    if (not destination.is_absolute() or destination.resolve() != destination
            or not destination.is_relative_to(owned_root)):
        raise ValueError('Descriptor publication escaped original grant-owned output.')
    parents = []
    for parent in destination.parents:
        details = parent.lstat()
        if not stat.S_ISDIR(details.st_mode) or parent.is_symlink() or parent.resolve() != parent:
            raise ValueError('Descriptor output ancestor is indirect.')
        parents.append((parent, details.st_dev, details.st_ino))
    payload = _buffer(descriptor)
    if len(payload) > MAX_JSON: raise ValueError('Real descriptor exceeds unchanged16MiB JSON cap.')
    # No directory creation or existing-path replacement in this adapter.
    _verify(proofs)
    owned = None
    try:
        with destination.open('xb') as handle:
            opened = os.fstat(handle.fileno()); owned = (opened.st_dev, opened.st_ino)
            handle.write(payload); handle.flush(); os.fsync(handle.fileno())
        published = _proof(_reference(destination, _digest(descriptor)))
        if tuple(published['physical'][:2]) != owned: raise ValueError('Owned descriptor changed identity.')
        context.guard(); context.verify_dependencies(); budget.guard_analysis()
        proof_started = native_clock(); observed = context.clock()
        if isinstance(observed, bool) or not isinstance(observed, (int,float)) or not math.isfinite(observed):
            raise ValueError('Original final caller clock must be finite.')
        verify_real_separation_descriptor(descriptor, source_reference=source_reference, execution_context=context)
        _verify([*proofs, published])
        current = (context.started, context.deadline, context.memory_mib, context.available_floor_mib,
                   context.clock, context._supervisor_guard, budget.deadline, budget.reserve_render,
                   budget.reserve_baseline, budget.clock, budget.supervisor_guard, budget.memory_mib)
        if (current != original_context or context._budget is not budget or context._fatal is not None
                or context._launch is not original_launch or _buffer(context._launch[2]) != original_launch_bytes
                or _buffer(context._closures) != original_closures
                or _buffer([report, source_reference, automatic_closure]) != original_inputs):
            raise ValueError('Original context/report/closure authority changed.')
        elapsed = native_clock()-proof_started
        if not math.isfinite(elapsed) or elapsed < 0 or observed+elapsed >= original_context[6]-original_context[7]:
            raise TimeoutError('Original analysis allowance/render reserve expired during final proof.')
        return {k:published[k] for k in ('path','bytes','sha256')}
    except BaseException:
        if owned is not None:
            try:
                value = destination.lstat()
                original_parents = all(not parent.is_symlink() and parent.resolve() == parent
                    and stat.S_ISDIR(parent.lstat().st_mode)
                    and (parent.lstat().st_dev,parent.lstat().st_ino) == (device,inode)
                    for parent,device,inode in parents)
                if original_parents and (value.st_dev,value.st_ino) == owned and not destination.is_symlink():
                    destination.unlink()
            except OSError: pass
        raise
