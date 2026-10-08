"""Fixed genuine All-In-One CPU forward diagnostic on original identified PJS stems."""
from __future__ import annotations
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
PRIMARY = ROOT / '.venv'
CLOSURE = ROOT / '.runtime/structure-runtime-installed.json'
# Fill only from the parent-generated, reviewed installed-closure receipt before launch.
CLOSURE_PIN = (9522407, '6b5b4fd10a9990534f28def0a61d1928fa7acec8609719a843909a6b038209e1')
PINS = {'src/djai/structure_model.py': (7662, '3edba732a4e6a254ed9fb594a2ef27e41b823aafd2f1ee51a726d6eb0505af31'), 'src/djai/structure_worker.py': (5837, 'b5ed751cec7d03b9654193081a8326a6c699c3aa9a8f8106497b938a9e2933e3'), 'src/djai/audio.py': (11591, '1c7f30440a877b14e6a4d9fce230327bb795a8023e075a702e050cd59c8c820d'), 'src/djai/cache.py': (4677, '40d47a4eb40c1b676800858afbbe3e3af52fc2ad6b22c42851244657b0eb5a07'), 'src/djai/__init__.py': (101, '6e31f85dda6d95b40af04cb264421830ed1cc3d7bec08b094330660509634bc7'), 'models/allinone-fold0/manifest.json': (553, 'd6dbaea42eb0ffd209b541954fafa0ed00fc2cfb0a70591f40f2f12402b745a2'), 'models/allinone-fold0/harmonix-fold0-0vra4ys2.pth': (1400571, '0db596dfb0995f41d62f6267d76a9d54c046f1649bd35e1dbeca0c5f9a7b8acd'), 'third_party/allinone/ACQUISITION.json': (3878, '58322244164a0920b3ceb9f26d3d091d82dd43ce13d5513c5c725321c7bd4fda'), 'third_party/allinone/code-commit.publisher.json': (4320, '0a685cd61c82b6230c842d94fb4abd21fef2752084d214262968a7da900f1b15'), 'third_party/allinone/code-license.publisher.json': (2547, '38d776aace28013590c9727c78dd216bff186116a4d2719b039b1e5e74bb6372'), 'third_party/allinone/LICENSE.code.MIT': (1066, 'f75e7cd094466fd9a06b31eff35068d07f120fcd0c04e2893df75384ae1c4abf'), 'third_party/allinone/NOTICE.md': (2748, 'c8f0be02bb9236ab74d0b63e5f4daa9d860866e747c607ef72456775d5bfd332'), 'third_party/allinone/README.weights.publisher.md': (21, '3e0e15fa0c5cc81675bd69af8eb469d128a725c1a7bfc71f03b7877b7b650567'), 'third_party/allinone/weights-model.publisher.json': (4475, '5dcc4d5c8f0d15ef17fffda773a0bed8aad73c2def741619a85125c920e7d32a')}

REQUIRED = {'all-in-one-infer':'3.1.0', 'hydra-core':'1.3.2', 'omegaconf':'2.3.0',
            'antlr4-python3-runtime':'4.9.3', 'demucs-infer':'4.2.2', 'madmom-infer':'0.2.0',
            'torch':'2.8.0+cpu', 'torchaudio':'2.8.0+cpu', 'numpy':'2.2.6', 'scipy':'1.15.3'}
MODULES = ('allin1_infer','allin1_infer.models.allinone','hydra','omegaconf',
           'antlr4','demucs_infer','madmom_infer','torch','torchaudio','numpy','scipy')
ADMISSION_PIN=(12562,'ea788df624015d70448dce807f59d5aa8bfea394f0714a701a708b22f8e89700')
INPUT_HELPER_PINS={
    'runtime_candidate.py':(21682,'d50e5c1a2e591213422767cb348d4e1a6afc0ae4acaf4a3cd6e116a718de23ef'),
    'external_contract.py':(5715,'edbe80bea14fddb8148d6a177f63bf58f6edd6b6d31ff9ae67f5b9901eba03e2'),
    'isolated_backend.py':(17246,'754be056dc367ff52932d9382eabe5a7fba3b85c89647dee9fa983c988531d5d'),
    'selection_verifier_candidate.py':(15507,'0b365a3e800d87535e3296f31c01403ac9da4f6459b0f32ba3d9ca5b8ab7e3a3')}


def stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def identity(path, expected=None):
    path = Path(os.path.abspath(path))
    def physical():
        for item in (path, *path.parents):
            details = item.lstat()
            wanted = stat.S_ISREG(details.st_mode) if item == path else stat.S_ISDIR(details.st_mode)
            if not wanted or stat.S_ISLNK(details.st_mode):
                raise ValueError('Startup authority path is aliased or nonregular.')
        return path.stat()
    before = physical()
    if expected is not None and before.st_size != expected[0]:
        raise ValueError('Startup authority size differs from original pin.')
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Startup authority changed before read.')
        while block := stream.read(1024*1024):
            size += len(block)
            if size > before.st_size:
                raise ValueError('Startup authority grew during read.')
            digest.update(block)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Startup authority changed during read.')
    if size != before.st_size or stamp(physical()) != stamp(before):
        raise ValueError('Startup authority changed after read.')
    if expected is not None and (size, digest.hexdigest()) != tuple(expected):
        raise ValueError('Startup authority SHA differs from original pin.')
    return {'path':str(path), 'bytes':size, 'sha256':digest.hexdigest(), 'stamp':stamp(before)}


def process_identity(pid):
    raw = Path(f'/proc/{pid}/stat').read_text()
    fields = raw[raw.rfind(')')+2:].split()
    return {'pid':pid, 'ppid':int(fields[1]), 'birth_ticks':int(fields[19])}


def guard_owner():
    current = process_identity(os.getpid())
    for _ in range(64):
        if current['ppid'] <= 1:
            break
        current = process_identity(current['ppid'])
        parts = Path(f"/proc/{current['pid']}/cmdline").read_bytes().split(b'\0')
        cwd = Path(f"/proc/{current['pid']}/cwd").resolve()
        for raw in parts:
            part = Path(os.fsdecode(raw))
            if part.name == 'run_guarded_check.py':
                path = part if part.is_absolute() else cwd/part
                if path.resolve() == ROOT/'scripts/run_guarded_check.py':
                    return current, identity(path)
    raise RuntimeError('Actual project guard ancestor is required.')


def main():
    started = time.monotonic()
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode:
        raise ValueError('Use exactly primary Linux Python -B startup_candidate.py --run under project guard.')
    if Path(sys.prefix) != PRIMARY or CLOSURE_PIN is None:
        raise ValueError('Original primary prefix and parent-reviewed installed closure pin are required.')
    owner, guard_code = guard_owner()
    owner_buffer = json.dumps(owner, sort_keys=True)
    script = identity(Path(__file__))
    originals = {name:identity(ROOT/name, wanted) for name,wanted in PINS.items()}

    # Input admission is pinned before import. It imports no numerical package.
    admission_path=Path(__file__).with_name('stem_admission.py')
    admission_identity=identity(admission_path,ADMISSION_PIN)
    spec=importlib.util.spec_from_file_location('_structure_v3_stem_admission',admission_path)
    admission=importlib.util.module_from_spec(spec);spec.loader.exec_module(admission)
    if identity(admission_path,ADMISSION_PIN)!=admission_identity:
        raise ValueError('Original admission implementation changed during import.')
    admission_configuration=admission._json({'paths':admission.RECEIPT_PATHS,'pins':admission.RECEIPT_PINS})
    input_receipts=[];payloads={}
    for role in admission.RECEIPT_PATHS:
        path=Path(admission.RECEIPT_PATHS[role]);pin=admission.RECEIPT_PINS[role]
        before=identity(path,(pin['bytes'],pin['sha256']))
        with path.open('rb') as stream:raw=stream.read(pin['bytes']+1)
        if ((len(raw),hashlib.sha256(raw).hexdigest())!=(pin['bytes'],pin['sha256'])
                or identity(path,(pin['bytes'],pin['sha256']))!=before):
            raise ValueError('Original supervised stem metadata changed during bounded read.')
        payloads[role]=raw;input_receipts.append(before)
    admitted_buffer=admission.admit_stem_metadata(payloads)
    admitted=json.loads(admitted_buffer)
    selected=admitted['selection'];selection_buffer=admission._json(selected)
    selected_assets={row['path']:row for row in selected['local_assets']}
    proof_buffer=admission._json(admitted['proof_rows'])
    helper_root=ROOT/'development/spleeter-optimized-connected-candidate/runtime'
    helper_rows=[identity(helper_root/name,pin) for name,pin in INPUT_HELPER_PINS.items()]
    spec=importlib.util.spec_from_file_location('_structure_v3_input_backend',helper_root/'isolated_backend.py')
    input_backend=importlib.util.module_from_spec(spec);spec.loader.exec_module(input_backend)
    for row in helper_rows:
        if identity(Path(row['path']))!=row:raise ValueError('Original input verifier helpers changed during import.')
    input_context=input_backend.new_verifier(selected)
    verify_selected=input_backend.bind_verifier(input_context,selected)
    input_originals=[admission_identity,*input_receipts,*helper_rows]
    for row in json.loads(proof_buffer):
        if row['path'] in selected_assets:
            if row!=selected_assets[row['path']]:raise ValueError('Admitted selected proof was rebased.')
        else:input_originals.append(identity(Path(row['path']),(row['bytes'],row['sha256'])))
    # Producer core hashes are historical. The current forward captures its own
    # primary source vector below, including legitimate later evaluator changes.
    historical_producer_code=admitted['implementation_hashes']
    for path,sha in historical_producer_code.items():
        if Path(path).is_relative_to(ROOT/'src/djai'):continue
        row=identity(Path(path))
        if row['sha256']!=sha:raise ValueError('Original selected producer helper source changed.')
        input_originals.append(row)
    input_original_buffer=admission._json(input_originals)
    def audit_stem_input():
        if (admission._json({'paths':admission.RECEIPT_PATHS,'pins':admission.RECEIPT_PINS})!=admission_configuration
                or admission._json(selected)!=selection_buffer or admission._json(admitted)!=admitted_buffer):
            raise ValueError('Original stem admission or selection expectations were rebased.')
        for row in json.loads(input_original_buffer):
            if admission._json(identity(Path(row['path'])))!=admission._json(row):
                raise ValueError('Original stem receipt/derivative/helper changed.')
        verify_selected(selected)
        if time.monotonic()-started>=600:raise TimeoutError('Original whole forward allowance expired.')
    audit_stem_input()
    direct_rows = [admitted['source_identity'],admitted['canonical']['identity'],
                   *[item['identity'] for item in admitted['stems']]]
    for row in direct_rows:
        path=Path(row['path'])
        originals[str(path.relative_to(ROOT))] = identity(path,(row['bytes'],row['sha256']))
    notice = 'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/README.md'
    originals[notice] = identity(ROOT/notice,(2358,'97ae7aa710f64565e90a3be5eaaab0cfb57912d655a37455743220cca01f0345'))
    manifest_path = ROOT/'models/allinone-fold0/manifest.json'
    with manifest_path.open('rb') as stream:
        manifest_bytes = stream.read(PINS['models/allinone-fold0/manifest.json'][0]+1)
    if (len(manifest_bytes),hashlib.sha256(manifest_bytes).hexdigest()) != PINS['models/allinone-fold0/manifest.json']:
        raise ValueError('Original fold manifest changed before bounded parse.')
    original_manifest = json.loads(manifest_bytes)
    closure_identity = identity(CLOSURE, CLOSURE_PIN)
    with CLOSURE.open('rb') as stream:
        closure_bytes = stream.read(CLOSURE_PIN[0]+1)
    if (len(closure_bytes),hashlib.sha256(closure_bytes).hexdigest()) != tuple(CLOSURE_PIN):
        raise ValueError('Installed closure changed before bounded parse.')
    if identity(CLOSURE,CLOSURE_PIN) != closure_identity:
        raise ValueError('Installed closure changed during bounded parse.')
    closure = json.loads(closure_bytes)
    if closure['schema'] != 'djai.structure-runtime-installed.v1':
        raise ValueError('Wrong original installed-closure schema.')
    if any(closure['packages'].get(name) != version for name,version in REQUIRED.items()):
        raise ValueError('Reviewed modern package versions differ.')
    dependencies = {}
    for path,row in closure['files'].items():
        path = Path(path)
        if (not path.is_absolute() or str(path) != os.path.abspath(path)
                or not path.is_relative_to(PRIMARY)):
            raise ValueError('Installed package path escaped the fixed primary prefix.')
        if type(row['bytes']) is not int or row['bytes'] < 0:
            raise ValueError('Invalid installed file size.')
        frozen = identity(path,(row['bytes'],row['sha256']))
        if list(frozen['stamp']) != row['physical']:
            raise ValueError('Installed physical identity differs from original closure.')
        dependencies[str(path)] = frozen
    if not dependencies:
        raise ValueError('Empty installed dependency inventory.')
    interpreter_row = closure['interpreter']
    interpreter_path = Path(sys.executable).resolve()
    if interpreter_path != Path(interpreter_row['path']):
        raise ValueError('Original selected interpreter differs.')
    interpreter = identity(interpreter_path,(interpreter_row['bytes'],interpreter_row['sha256']))
    production = {str(p):identity(p) for p in sorted((ROOT/'src/djai').rglob('*.py'))}
    initial_packages = dict(closure['packages'])
    actual_versions = {name:importlib.metadata.version(name) for name in initial_packages}
    if actual_versions != initial_packages:
        raise ValueError('Installed distribution versions differ from original closure.')

    def boundary():
        if time.monotonic()-started >= 600:
            raise TimeoutError('Original whole startup allowance expired.')
        if json.dumps(process_identity(owner['pid']),sort_keys=True) != owner_buffer:
            raise RuntimeError('Original startup guard identity changed.')

    def audit():
        boundary()
        if identity(CLOSURE,CLOSURE_PIN) != closure_identity or identity(Path(__file__)) != script:
            raise ValueError('Original startup source/closure changed.')
        if identity(Path(guard_code['path'])) != guard_code or identity(interpreter_path) != interpreter:
            raise ValueError('Original guard/interpreter changed.')
        for name,original in originals.items():
            if identity(ROOT/name) != original:
                raise ValueError('Original source/checkpoint/manifest/notice changed.')
        for path,original in dependencies.items():
            if identity(Path(path)) != original:
                raise ValueError('Original installed dependency bytes changed.')
        if {str(p) for p in (ROOT/'src/djai').rglob('*.py')} != set(production):
            raise ValueError('Original production source membership changed.')
        for path,original in production.items():
            if identity(Path(path)) != original:
                raise ValueError('Original production source changed.')
        if {name:importlib.metadata.version(name) for name in initial_packages} != actual_versions:
            raise ValueError('Original installed package versions changed.')
        boundary()
        # Original observers and primary/model checks precede the final complete
        # input selected-file/tree and saved metadata/derivative proof.
        audit_stem_input()

    audit()
    # These offline flags affect only this probe process; no upstream loader/analyze is called.
    os.environ['HF_HUB_OFFLINE'] = '1'
    os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'
    import_started = time.monotonic()
    package = importlib.import_module('allin1_infer')
    worker = importlib.import_module('djai.structure_worker')
    loader_module = importlib.import_module('djai.structure_model')
    if (Path(worker.__file__) != ROOT/'src/djai/structure_worker.py'
            or Path(loader_module.__file__) != ROOT/'src/djai/structure_model.py'
            or worker.load_structure_model is not loader_module.load_structure_model):
        raise ValueError('Genuine worker-selected loader source differs.')
    imported_seconds = time.monotonic()-import_started
    audit()
    load_started = time.monotonic()
    model, manifest = worker.load_structure_model(ensemble=False)
    load_seconds = time.monotonic()-load_started
    if (manifest != original_manifest or model.training
            or type(model).__module__ != 'allin1_infer.models.allinone'
            or type(model).__name__ != 'AllInOne'):
        raise ValueError('Loader changed manifest or did not return eval mode.')
    # Genuine production feature frontend and genuine loaded CPU forward only.
    from djai.structure_features import stem_spectrogram
    from allin1_infer.spectrogram import STEM_NAMES
    import numpy as np
    import torch
    if len(admitted['stems']) != 4 or {r['name'] for r in admitted['stems']} != set(STEM_NAMES):
        raise ValueError('Original four-stem inventory differs from publisher frontend order.')
    feature_started=time.monotonic()
    feature_records={}; spectra=[]
    for name in STEM_NAMES:
        item=next(r for r in admitted['stems'] if r['name']==name)
        if (item['frames']!=488493 or item['channels']!=2 or item['sample_rate_hz']!=44100
                or item['normalization_applied'] is not False or item['time_origin_seconds']!=0):
            raise ValueError('Original full-recording stem geometry differs.')
        features,record=stem_spectrogram(item['identity']['path'])
        if record['sample_frames']!=488493 or features.shape!=(1108,81) or not np.isfinite(features).all():
            raise ValueError('Genuine stem frontend geometry or finite values differ.')
        feature_records[name]=record;spectra.append(features);boundary()
    spec=np.stack(spectra)
    feature_seconds=time.monotonic()-feature_started
    forward_started=time.monotonic()
    with torch.inference_mode():
        predicted=model(torch.from_numpy(spec).unsqueeze(0))
        functions=torch.softmax(predicted.logits_function[0],dim=0)
        boundaries=torch.sigmoid(predicted.logits_section[0])
    forward_seconds=time.monotonic()-forward_started
    if (tuple(functions.shape)!=(10,1108) or tuple(boundaries.shape)!=(1108,)
            or not torch.isfinite(functions).all() or not torch.isfinite(boundaries).all()
            or not torch.allclose(functions.sum(dim=0),torch.ones(1108),atol=1e-5,rtol=1e-5)
            or not bool(((boundaries>=0)&(boundaries<=1)).all())):
        raise ValueError('Genuine full-recording forward activations are invalid.')
    forward_record={'input_shape':list(spec.shape),'feature_records':feature_records,
        'feature_seconds':feature_seconds,'forward_seconds':forward_seconds,
        'function_shape':list(functions.shape),'boundary_shape':list(boundaries.shape),
        'functions_sha256':hashlib.sha256(functions.cpu().numpy().tobytes()).hexdigest(),
        'boundaries_sha256':hashlib.sha256(boundaries.cpu().numpy().tobytes()).hexdigest(),
        'finite':True,'probability_column_sums_verified':True,
        'input_kind':'authenticated_supervised_spleeter_v3','input_receipt_identities':input_receipts,
        'source_geometry':admitted['source_geometry'],
        'input_selection_sha256':hashlib.sha256(selection_buffer).hexdigest(),
        'input_dependency_count':len(admitted['proof_rows']),
        'derived_original_worker_identity':admitted['derived_worker_result_identity'],
        'historical_producer_implementation_hashes':historical_producer_code,
        'direct_input_identities':direct_rows,'source_license':'PJS CC BY-SA 4.0',
        'spleeter_band_hz':11025,'frontend_frequency_coverage_compatibility':'unvalidated',
        'section_labels_evaluated':False,'musical_accuracy_verified':False}
    boundary()

    tensors = []
    for role,iterator in [('parameter',model.named_parameters()),('buffer',model.named_buffers())]:
        for name,tensor in iterator:
            if tensor.device.type != 'cpu':
                raise ValueError('Loaded model tensor is not on CPU.')
            tensors.append({'role':role,'name':name,'shape':list(tensor.shape),
                            'dtype':str(tensor.dtype),'device':str(tensor.device),'numel':tensor.numel()})
    if not tensors:
        raise ValueError('Loaded model has no identified CPU tensors.')
    origins = {}
    for name in MODULES:
        module = sys.modules.get(name)
        if module is None or getattr(module,'__file__',None) is None:
            raise ValueError('Required genuine module origin is absent.')
        path = Path(module.__file__)
        if str(path) not in dependencies:
            raise ValueError('Loaded dependency origin is absent from original installed closure.')
        origins[name] = {'path':str(path),'sha256':dependencies[str(path)]['sha256']}
    audit()
    # Optional report geometry never resolves interpolations or supplies defaults.
    from omegaconf import OmegaConf
    primitive_config = OmegaConf.to_container(model.cfg, resolve=False, throw_on_missing=False)
    def config_observation(path):
        selected = primitive_config
        for part in path.split('.'):
            if not isinstance(selected, dict) or part not in selected:
                return {'status':'unknown', 'reason':'field_not_present', 'value':None}
            selected = selected[part]
        if type(selected) is not int:
            return {'status':'unknown', 'reason':'field_missing_unresolved_or_not_integer_geometry', 'value':None}
        return {'status':'observed_config_value', 'value':selected}
    config_geometry = {name:config_observation(name) for name in ['fps','dim_input','dim_embed','depth','num_heads']}
    data_geometry = {name:config_observation('data.'+name) for name in ['num_instruments','num_labels']}
    audit()
    report = {'schema':'djai.structure-forward-diagnostic.v1',
        'status':'complete_cpu_forward_technical_execution_only','forward':forward_record,'closure_identity':closure_identity,
        'probe_source':script,'guard':owner,'package_versions':actual_versions,'module_origins':origins,
        'source_and_notice_identities':originals,'production_source_files':len(production),
        'dependency_files':len(dependencies),'import_seconds':imported_seconds,'load_seconds':load_seconds,
        'model_class':type(model).__module__+'.'+type(model).__name__,'model_eval':not model.training,
        'loader':'djai.structure_worker.load_structure_model(ensemble=False)',
        'loader_policy':'Pinned original implementation uses torch.load(map_location=cpu,weights_only=True), strict load_state_dict and eval.',
        'tensor_geometry':tensors,'parameter_numel':sum(x['numel'] for x in tensors if x['role']=='parameter'),
        'model_shape_config':config_geometry,
        'model_data_geometry':data_geometry,
        'elapsed_before_publication_seconds':time.monotonic()-started,
        'limitations':['Genuine forward on one reused Japanese solo singing recording using original Spleeter stems; no section labels or upstream analyze/load_pretrained/model download.',
            'Package file/version/origin proof is not exhaustive OS/loader/ABI closure or loaded instruction/callable attestation.',
            'Finite forward activations do not establish musical accuracy, Arabic coverage, chorus roles, occurrence instructions or compatibility with Spleeter upper-band loss.',
            'Requires successful final audits/stdout flush and enclosing original600s/3072MiB guard completion.']}
    raw = json.dumps(report,sort_keys=True,allow_nan=False)
    audit()
    print(raw,flush=True)
    audit()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
