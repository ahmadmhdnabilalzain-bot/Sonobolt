"""One fixed installed-HDEMUCS batch2 parity diagnostic, never a separator route."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import stat
import sys

ROOT = Path('/workspaces/djai-engine')
FOLDER = ROOT/'development/hdemucs-batch2-parity-diagnostic'


def stamp(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns]


def parents(path):
    answer = []
    for node in [path, *path.parents]:
        s = node.lstat()
        if not stat.S_ISDIR(s.st_mode) or node.resolve(strict=True) != node:
            raise ValueError('Original direct parent required.')
        answer.append([str(node), s.st_dev, s.st_ino, s.st_mode])
    return answer


def hold(path, expected=None, body=False):
    path = Path(path); chain = parents(path.parent); first = stamp(path.lstat())
    if (not stat.S_ISREG(first[2]) or first[3] != 1 or path.resolve(strict=True) != path
            or first[4] > 400*1024**2 or (body and first[4] > 2*1024**2)):
        raise ValueError('Input is not a bounded direct single-link file.')
    digest = hashlib.sha256(); blocks = []; count = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != first:
            raise ValueError('Original file descriptor differs.')
        for block in iter(lambda: stream.read(1024*1024), b''):
            count += len(block)
            if count > first[4]: raise ValueError('Input grew.')
            digest.update(block)
            if body: blocks.append(block)
        if stamp(os.fstat(stream.fileno())) != first:
            raise ValueError('Original descriptor changed while reading.')
    reference = {'path': str(path), 'bytes': count, 'sha256': digest.hexdigest()}
    if (count != first[4] or stamp(path.lstat()) != first or parents(path.parent) != chain
            or (expected is not None and reference != expected)):
        raise ValueError('Original file identity or bytes changed.')
    return (b''.join(blocks) if body else None), {
        'reference': reference, 'physical': first, 'parents': chain}


def prove(rows):
    for row in rows:
        _, current = hold(row['reference']['path'], row['reference'])
        if current != row: raise ValueError('Original authority changed; no recapture.')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--freeze-bytes', type=int, required=True)
    cli.add_argument('--freeze-sha256', required=True)
    args = cli.parse_args()
    if sys.platform != 'linux' or Path.cwd() != ROOT:
        raise ValueError('Use the reviewed Linux workspace.')
    retained = []
    def read(row):
        path = Path(row['path'])
        path = path if path.is_absolute() else ROOT/path
        raw, owner = hold(path, {**row, 'path': str(path)}, body=True)
        retained.append(owner)
        return raw
    raw = read({'path': str(FOLDER/'SOURCE-FREEZE.json'),
                'bytes': args.freeze_bytes, 'sha256': args.freeze_sha256})
    freeze = json.loads(raw)
    if (freeze.get('schema') != 'hdemucs-batch-two-parity-source-freeze-v1'
            or freeze.get('status') != 'held_source_only_unexecuted'
            or freeze.get('activation') is not False):
        raise ValueError('Wrong diagnostic source admission.')
    members = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py'))
    if len(members) != 116 or members != freeze['production_source_members']:
        raise ValueError('Whole current production epoch differs.')
    buffers = {}
    for row in freeze['files']:
        name = row['path']
        if Path(name).is_absolute() or '..' in Path(name).parts or '\\' in name or name in buffers:
            raise ValueError('Source rows must be unique relative paths.')
        buffers[name] = read(row)
    required = set(members) | {'scripts/run_guarded_check.py',
        str((FOLDER/'run_diagnostic.py').relative_to(ROOT)),
        str((FOLDER/'SPECIFICATION.json').relative_to(ROOT))}
    if not required <= buffers.keys(): raise ValueError('Incomplete original source epoch.')
    specification = json.loads(buffers[str((FOLDER/'SPECIFICATION.json').relative_to(ROOT))])
    if specification['limits'] != {'deadline_seconds': 600, 'process_tree_mib': 3072,
            'available_floor_mib': 256, 'minimum_launch_mib': 1536}:
        raise ValueError('Original guard limits differ.')
    if (os.environ.get('PYTHONPATH') != str(ROOT/'src')
            or os.environ.get('PYTHONDONTWRITEBYTECODE') != '1'):
        raise ValueError('Exact canonical import environment required.')
    for key in ('LD_PRELOAD', 'LD_LIBRARY_PATH', 'LD_AUDIT', 'PYTHONHOME', 'PYTHONSTARTUP'):
        if os.environ.get(key): raise ValueError('Injected runtime is unsupported.')
    versions = {name: importlib.metadata.version(name)
                for name in ('torch', 'torchaudio', 'numpy', 'scipy', 'psutil')}
    if versions['torch'].split('+')[0] != '2.8.0' or versions['torchaudio'].split('+')[0] != '2.8.0':
        raise ValueError('Original torch/torchaudio release required.')
    for key in ('checkpoint', 'manifest', 'installed_source'):
        row = specification['model'][key]
        _, owner = hold(ROOT/row['path'], {**row, 'path': str(ROOT/row['path'])})
        retained.append(owner)
    prove(retained)
    import psutil
    parent = psutil.Process(os.getppid())
    parent_birth = parent.create_time()
    parent_argv = [str(ROOT/'.venv/bin/python'), '-B', str(ROOT/'scripts/run_guarded_check.py'),
        '--minimum-launch-mib', '1536', '--', str(ROOT/'.venv/bin/python'), '-B',
        str(FOLDER/'run_diagnostic.py'), '--freeze-bytes', str(args.freeze_bytes),
        '--freeze-sha256', args.freeze_sha256]
    if parent.cmdline() != parent_argv: raise ValueError('Genuine exact original parent guard required.')
    parent_record = {'pid': parent.pid, 'creation_time': parent_birth, 'argv': parent_argv,
                     'limits': specification['limits'], 'new_inner_deadline': False}
    def prove_parent():
        if (not parent.is_running() or parent.create_time() != parent_birth
                or parent.cmdline() != parent_argv or os.getppid() != parent.pid):
            raise ValueError('Original supervising parent changed.')
    output = Path(specification['output_root']); original_parents = parents(output.parent)
    if output.parent != ROOT/'.runtime/temp' or os.path.lexists(output):
        raise ValueError('Only the fresh fixed output reservation is admitted.')
    output.mkdir(mode=0o700); directory_owner = stamp(output.lstat())[:3]
    products = []; payload_bytes = 0
    def prove_output():
        if (stamp(output.lstat())[:3] != directory_owner or output.resolve(strict=True) != output
                or parents(output.parent) != original_parents):
            raise ValueError('Original output directory changed.')
    def retract(path, owner):
        try:
            prove_output(); current = path.lstat()
            if [current.st_dev, current.st_ino, current.st_mode] == owner:
                path.unlink()
        except (OSError, ValueError):
            pass  # Preserve foreign replacement and the primary exception.
    def publish(name, data):
        nonlocal payload_bytes
        prove_output()
        if '/' in name or '\\' in name or len(products) >= 64:
            raise ValueError('Finite output membership exceeded.')
        if payload_bytes+len(data) > specification['output_bound']['maximum_payload_bytes']:
            raise ValueError('Finite output byte bound exceeded.')
        path = output/name; owner = None
        try:
            with path.open('xb') as stream:
                owner = stamp(os.fstat(stream.fileno()))[:3]
                stream.write(data); stream.flush(); os.fsync(stream.fileno())
                written = stamp(os.fstat(stream.fileno()))
                if stamp(path.lstat()) != written: raise ValueError('Published descriptor was replaced.')
            expected = {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}
            _, proof = hold(path, expected)
            if proof['physical'] != written or proof['physical'][:3] != owner:
                raise ValueError('Original publication owner changed at readback.')
            prove_output(); products.append(proof); payload_bytes += len(data)
            return proof
        except BaseException:
            if owner is not None: retract(path, owner)
            raise
    completion = None
    try:
        import numpy as np
        import torch
        from torchaudio.models import _hdemucs
        from djai import chunks, stem_model
        if (Path(_hdemucs.__file__).resolve(strict=True) != ROOT/specification['model']['installed_source']['path']
                or Path(chunks.__file__).resolve(strict=True) != ROOT/'src/djai/chunks.py'
                or Path(stem_model.__file__).resolve(strict=True) != ROOT/'src/djai/stem_model.py'):
            raise ValueError('Imported implementation path differs.')
        model, manifest = stem_model.load_stem_model()
        if (model.training or torch.get_num_threads() != 2
                or manifest['sha256'] != specification['model']['checkpoint']['sha256']
                or model.audio_channels != 2 or list(model.sources) != ['drums', 'bass', 'other', 'vocals']
                or any(p.dtype != torch.float32 or p.device.type != 'cpu' for p in model.parameters())):
            raise ValueError('Original model state/device/dtype differs.')
        prove_parent(); prove(retained)
        cases = []
        for case in specification['cases']:
            n = np.arange(case['frames'], dtype=np.float64)
            left = .13*np.sin(2*np.pi*223*n/44100)+.04*np.cos(2*np.pi*607*n/44100)
            source = np.stack([left, -left+.03*np.sin(2*np.pi*941*n/44100)]).astype(np.float32)
            active = np.zeros(case['frames'], dtype=bool)
            for lo, hi in case['active_ranges']: active[lo:hi] = True
            source[:, ~active] = 0
            for channel, frame, value in case['impulses']:
                source[channel, frame] += np.float32(value)
            source_proof = publish(case['id']+'-input.f32', source.astype('<f4', copy=False).tobytes())
            cases.append((case, source, source_proof))
        # All fixed inputs are durably frozen before the first model forward.
        prove(products); prove_parent()
        observations = []; all_equal = True; forwards = []
        def describe(array, name):
            return {'shape': list(array.shape), 'dtype': str(array.dtype),
                'finite': bool(np.all(np.isfinite(array))),
                'output': publish(name, array.astype('<f4', copy=False).tobytes())['reference']}
        def compare(a, b):
            same_shape = a.shape == b.shape
            finite = bool(np.all(np.isfinite(a)) and np.all(np.isfinite(b)))
            bits = int(np.count_nonzero(a.view(np.uint32) != b.view(np.uint32))) if same_shape else None
            maximum = float(np.max(np.abs(a.astype(np.float64)-b.astype(np.float64)))) if same_shape and finite else None
            return {'same_shape': same_shape, 'both_float32': a.dtype == b.dtype == np.float32,
                    'both_finite': finite, 'bit_mismatch_count': bits,
                    'maximum_absolute_difference_descriptive_only': maximum,
                    'bit_identical': bool(same_shape and finite and a.dtype == b.dtype == np.float32 and bits == 0)}
        def forward(windows, label):
            prove_parent(); prove_output()
            tensor = torch.from_numpy(np.stack(windows))
            with torch.inference_mode(): values = model(tensor).cpu().numpy()
            record = {'label': label, 'batch_size': len(windows), 'shape': list(values.shape),
                      'dtype': str(values.dtype), 'finite': bool(np.all(np.isfinite(values))),
                      'raw_output_sha256': hashlib.sha256(np.ascontiguousarray(values).tobytes()).hexdigest()}
            record['retained_metadata'] = publish(f'forward-{len(forwards):02d}.json',
                (json.dumps(record,indent=2,allow_nan=False)+'\n').encode())['reference']
            forwards.append(record)
            if values.shape != (len(windows), 4, 2, 88200) or values.dtype != np.float32:
                raise ValueError('Installed forward returned an invalid shape or dtype.')
            return [np.ascontiguousarray(value) for value in values]
        for case, source, input_proof in cases:
            windows = [np.pad(source[:, start:start+88200], ((0,0),(0,max(0,start+88200-source.shape[1]))))
                       for start in range(0, source.shape[1], 66150)]
            silent = [i for i,w in enumerate(windows) if np.max(np.abs(w), initial=0) < 1e-8]
            if len(windows) != case['expected_windows'] or silent != case['expected_silent_windows']:
                raise ValueError('Declared fixed fixture did not reach its exact window/silence geometry.')
            baseline = []
            for i, window in enumerate(windows):
                baseline.append(np.zeros((4,2,88200), np.float32) if i in silent else
                                forward([window], case['id']+f'-singleton-{i}')[0])
            candidate = [None]*len(windows); pending = []; batches = []
            def flush():
                if pending:
                    batches.append(list(pending))
                    values = forward([windows[i] for i in pending], case['id']+f'-batch-{len(batches)}')
                    for i,value in zip(pending,values): candidate[i] = value
                    pending.clear()
            for i,window in enumerate(windows):
                if i in silent:
                    flush(); candidate[i] = np.zeros((4,2,88200), np.float32)
                else:
                    pending.append(i)
                    if len(pending) == 2: flush()
            flush()
            if batches != case['expected_candidate_batches']: raise ValueError('Candidate grouping differs.')
            rows = []
            for i,(a,b) in enumerate(zip(baseline,candidate)):
                row = {'index': i, 'start_frame': i*66150,
                    'valid_frames': min(88200,source.shape[1]-i*66150), 'silence_bypass': i in silent,
                    'singleton': describe(a, case['id']+f'-singleton-{i}.f32'),
                    'candidate': describe(b, case['id']+f'-candidate-{i}.f32'), 'comparison': compare(a,b)}
                all_equal = all_equal and row['comparison']['bit_identical']; rows.append(row)
            def overlap_add(predictions):
                counter = 0; emitted = []; position = 0
                def predict(window):
                    nonlocal counter
                    if counter >= len(windows) or not np.array_equal(window.view(np.uint32), windows[counter].view(np.uint32)):
                        raise ValueError('Canonical overlap/add window association differs.')
                    result = predictions[counter]; counter += 1; return result
                for start,value in chunks.separate_chunks(lambda start,count: source[:,start:start+count], predict,
                        frames=source.shape[1], channels=2, window=88200, hop=66150, sources=4):
                    if start != position: raise ValueError('Canonical emitted coverage gap.')
                    position += value.shape[-1]; emitted.append(value)
                if counter != len(windows) or position != source.shape[1]: raise ValueError('Incomplete original coverage.')
                return np.concatenate(emitted, axis=-1)
            a = overlap_add(baseline); b = overlap_add(candidate); joined = compare(a,b)
            all_equal = all_equal and joined['bit_identical']
            observations.append({'id': case['id'], 'input': input_proof['reference'], 'windows': rows,
                'candidate_batches': batches, 'overlap_add': {'singleton': describe(a,case['id']+'-ola-singleton.f32'),
                    'candidate': describe(b,case['id']+'-ola-candidate.f32'), 'comparison': joined}})
        descendants = psutil.Process().children(recursive=True)
        if descendants: raise ValueError('Diagnostic unexpectedly created subprocesses.')
        answer = {'schema':'hdemucs-batch-two-parity-diagnostic-v1',
            'status':'finite_bit_parity_pass' if all_equal else 'diagnostic_no_go',
            'case_count':len(observations), 'cases':observations, 'forward_calls':forwards,
            'parent_guard':parent_record, 'package_versions':versions,
            'input_authorities':retained, 'observed_subprocesses_at_terminal':[],
            'no_performance_or_quality_admission':True, 'activation':False}
        data = (json.dumps(answer,indent=2,allow_nan=False)+'\n').encode()
        completion = publish('result.json', data)
        footer = json.dumps({'status':answer['status'],'result':completion['reference']},sort_keys=True)
        prove_parent(); prove_output(); prove(products); prove(retained)
        if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')) != members:
            raise ValueError('Whole production membership changed.')
        print(footer,flush=True)
        prove_parent(); prove_output(); prove(products); prove(retained)
        if sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')) != members:
            raise ValueError('Whole production membership changed after footer.')
        return 0 if all_equal else 1
    except BaseException:
        if completion is not None:
            retract(Path(completion['reference']['path']), completion['physical'][:3])
        raise


if __name__ == '__main__':
    raise SystemExit(main())
