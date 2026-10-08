"""RED-only bound request entry; standard library until actual worker loading."""
import importlib.util
from pathlib import Path


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name,Path(__file__).with_name(file))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_BACKEND = _load('_djai_isolated_pinned_backend','isolated_backend.py')
_WORKER = _load('_djai_isolated_bound_worker','isolated_worker.py')


def run_bound_request(request_path, request_sha256, *, backend_loader=None):
    """Read bounded finite original JSON and verify its original bytes/SHA.

Run existing full-source worker with the selected real backend by default;
retain request, original-source, dependency and entry/backend/code identities
through final publication. Late failure must retract only known owned outputs
and preserve original source, unrelated files and the primary exception.
No launch, retry, timeout reset or independent process lifecycle.
After actual RED, isolated_worker.__main__ will delegate to this entry; launch
must later use the existing jobs supervisor directly with selected interpreter.
"""
    contract = _WORKER.contract
    owned = []
    try:
        path = contract._path(request_path)
        expected = contract._sha(request_sha256)
        job,request_identity = contract._read(path)
        if request_identity['sha256'] != expected:
            raise ValueError('Original isolated request bytes differ from the supervisor hash.')
        original_job = contract._json(job)
        source = contract._path(job['source'])
        source_identity = contract._file(source)
        if source_identity['sha256'] != contract._sha(job['source_sha256']):
            raise ValueError('Isolated request source differs from its original identity.')
        selected = contract._json(job['selection'])
        # This child earns its own one genuine baseline; a parent context is
        # never serialized or trusted across the process boundary.
        verifier = _BACKEND.new_verifier(job['selection'])
        verify = _BACKEND.bind_verifier(verifier,job['selection'])
        destination = contract._path(job['destination'],directory=True)
        code = [contract._file(Path(module.__file__)) for module in
                (_BACKEND,_WORKER,contract,contract._EXTERNAL)]
        code.append(contract._file(Path(__file__)))
        loader = _BACKEND.load_backend if backend_loader is None else backend_loader
        if not callable(loader): raise ValueError('Selected backend loader is invalid.')
        result = _WORKER.work(job,backend_loader=loader,verifier=verifier)
        # Worker's return is a genuine completed full-source publication. Retain
        # only those exact owned locations and current physical identities;
        # never adopt an arbitrary path from a foreign/malformed result.
        if (not isinstance(result,dict) or result.get('status') != 'complete'
                or result.get('source_sha256') != source_identity['sha256']):
            raise ValueError('Full-source worker returned an unbound publication.')
        output_path = destination/'separation.json'
        if result.get('result_path') != str(output_path):
            raise ValueError('Worker result is outside its fixed owned location.')
        physical = contract._path(output_path)
        stat = physical.stat(); owned.append((physical,(stat.st_dev,stat.st_ino)))
        saved,output_identity = contract._read(output_path)
        if contract._json(saved) != contract._json(result):
            raise ValueError('Saved worker publication differs from its returned result.')
        audio = [(destination/'canonical.wav',result['canonical_sha256'])]
        if result.get('canonical_path') != str(audio[0][0]):
            raise ValueError('Canonical file escaped the exact publication location.')
        rows = result.get('stems')
        if not isinstance(rows,list) or {row['name'] for row in rows} != set(_WORKER.NAMES) or len(rows) != 4:
            raise ValueError('Full-source worker has an incomplete stem publication.')
        for row in rows:
            wanted = destination/(row['name']+'.wav')
            if row.get('path') != str(wanted):
                raise ValueError('Stem file escaped the exact owned publication location.')
            audio.append((wanted,row['sha256']))
        audio_identities = []
        for location,digest in audio:
            physical = contract._path(location)
            stat = physical.stat(); owned.append((physical,(stat.st_dev,stat.st_ino)))
            identity = contract._file(physical)
            if identity['sha256'] != contract._sha(digest):
                raise ValueError('Worker derivative changed before bound entry publication.')
            audio_identities.append(identity)
        # No backend/provider/model callback follows this final authority pass.
        if contract._json(job) != original_job or contract._json(job['selection']) != selected:
            raise ValueError('Original isolated request expectations changed during inference.')
        verify(job['selection'])
        for identity in [request_identity,source_identity,*code,*audio_identities,output_identity]:
            contract._file(identity['path'],identity)
        return result
    except BaseException as primary:
        # Retract the completed JSON first so late entry failure never leaves an
        # advertised completed record. Physical replacement remains untouched.
        ordered = sorted(owned,key=lambda row:row[0].name == 'separation.json')
        for error in _WORKER._retract(ordered):
            if hasattr(primary,'add_note'): primary.add_note('Bound entry cleanup incomplete: '+error)
        if isinstance(primary,(OSError,KeyError,TypeError,AttributeError)):
            raise ValueError('Cannot publish the original bound isolated request: '+str(primary)) from primary
        raise
