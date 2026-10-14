"""Developer experiment admission for already published model predictions.

No customer option, provider selection, label access or model acquisition.
The root dispatcher supplies a literal pinned admission document. Both model
records must be independently qualified before the public waveform experiment.
"""
import os
import hashlib
from pathlib import Path
from . import authority as a


def _qualified_model_module():
    """Admit only the frozen root-lookup derivation of the qualified producer.

    Whole original bytes are reconstructed and hashed. No model algorithm,
    solver, prediction, or historical qualification record is rewritten.
    """
    path = a.HERE / 'clock/coherent_grid.py'
    proof = a.reference(path)
    if (proof['bytes'] != 19956 or proof['sha256'] !=
            '1d5fb40c697d226c98dd2b18ea4c7e6cbc7f6433a968d176405e634674e54199'):
        raise ValueError('Unreviewed model-loader source derivation.')
    with path.open('rb') as stream:
        first = os.fstat(stream.fileno())
        if (first.st_dev, first.st_ino, first.st_mode, first.st_nlink,
                first.st_size, first.st_mtime_ns, first.st_ctime_ns) != proof['physical'][:7]:
            raise ValueError('Model-loader derivation descriptor changed.')
        raw = stream.read(19957)
        last = os.fstat(stream.fileno())
        if (last.st_dev, last.st_ino, last.st_mode, last.st_nlink,
                last.st_size, last.st_mtime_ns, last.st_ctime_ns) != proof['physical'][:7]:
            raise ValueError('Model-loader derivation changed while reading.')
    a.prove(proof)
    if len(raw) != 19956 or hashlib.sha256(raw).hexdigest() != proof['sha256']:
        raise ValueError('Model-loader derivation bytes changed.')
    old = b"    root = next((p for p in Path(__file__).resolve().parents\n                 if (p / 'src/djai/__init__.py').is_file()), None)\n    if root is None:"
    new = b"    from ..authority import ROOT\n    root = ROOT\n    if not (root / 'src/djai/__init__.py').is_file():"
    if raw.count(new) != 1:
        raise ValueError('Exact reviewed root-lookup hunk is absent.')
    original = raw.replace(new, old)
    original_sha = hashlib.sha256(original).hexdigest()
    if (len(original) != 20002 or original_sha !=
            '7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc'):
        raise ValueError('Historical qualified producer body differs.')
    return original_sha, proof


def admit_models():
    path = os.environ.get('DJAI_GRID_MODELS_ADMISSION')
    size = os.environ.get('DJAI_GRID_MODELS_ADMISSION_BYTES', '')
    sha = os.environ.get('DJAI_GRID_MODELS_ADMISSION_SHA256', '')
    if (not path or not size.isascii() or not size.isdigit()
            or not 0 < int(size) <= a.MAX_JSON or len(sha) != 64
            or any(c not in '0123456789abcdef' for c in sha)):
        raise ValueError('The controlled route requires pinned prepublished models.')
    config, proof = a.read({'path': path, 'bytes': int(size), 'sha256': sha})
    if (config.get('schema') != 'coherent-grid-prepublished-pair-admission-v1'
            or config.get('production_activation') is not False
            or config.get('music_quality') != 'unknown'):
        raise ValueError('Unknown experimental model admission.')
    base = a.ROOT / '.runtime/coherent-grid-model-publications'
    parent = Path(path).parent
    if (parent.parent != base or not parent.name.startswith('pair-')
            or Path(path).name != 'ADMISSION.json'):
        raise ValueError('Prepublished model admission escaped its private domain.')
    refs = config.get('model_references')
    if not isinstance(refs, list) or len(refs) != 2:
        raise ValueError('Both model predictions are required.')
    held = [proof]
    for index, row in enumerate(refs):
        if row.get('path') != str(parent / f'model-{index}.json'):
            raise ValueError('Model prediction order or path differs.')
        model, checked = a.read(row)
        if (model.get('schema') != 'constrained-coherent-reported-grid-model-v1'
                or model.get('status') != 'compatible_constrained_estimated_constant_grid'
                or model.get('clock_activation') is not False):
            raise ValueError('A complete experimental model is required.')
        held.append(checked)
    qualification, qualified = a.read(config['qualification_reference'])
    qualified_module_sha, module_proof = _qualified_model_module()
    held.append(module_proof)
    if (Path(qualified['path']).parent != parent
            or Path(qualified['path']).name != 'QUALIFIED.json'
            or qualification.get('schema') != 'coherent-grid-model-publication-qualified-v1'
            or qualification.get('status') != 'qualified_original_report_predictions_only'
            or qualification.get('model_references') != refs
            or qualification.get('model_module_sha256') != qualified_module_sha
            or qualification.get('solver_sha256') !=
                'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
            or qualification.get('clock_activation') is not False):
        raise ValueError('Independent model-publication association differs.')
    held.append(qualified)
    a.verify(held)
    return refs, held
