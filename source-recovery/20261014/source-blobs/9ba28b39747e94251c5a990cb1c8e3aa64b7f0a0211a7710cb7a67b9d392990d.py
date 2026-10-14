"""Developer experiment admission for already published model predictions.

No customer option, provider selection, label access or model acquisition.
The root dispatcher supplies a literal pinned admission document. Both model
records must be independently qualified before the public waveform experiment.
"""
import os
from pathlib import Path
from . import authority as a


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
    if (Path(qualified['path']).parent != parent
            or Path(qualified['path']).name != 'QUALIFIED.json'
            or qualification.get('schema') != 'coherent-grid-model-publication-qualified-v1'
            or qualification.get('status') != 'qualified_original_report_predictions_only'
            or qualification.get('model_references') != refs
            or qualification.get('model_module_sha256') != a.reference(
                a.HERE / 'clock/coherent_grid.py')['sha256']
            or qualification.get('solver_sha256') !=
                'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
            or qualification.get('clock_activation') is not False):
        raise ValueError('Independent model-publication association differs.')
    held.append(qualified)
    a.verify(held)
    return refs, held
