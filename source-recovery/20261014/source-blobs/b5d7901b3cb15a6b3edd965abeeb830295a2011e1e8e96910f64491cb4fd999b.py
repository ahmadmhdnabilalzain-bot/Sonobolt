import json
import os
from pathlib import Path
import sys
import zipfile
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root/'src'))
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['PYTHONPATH'] = str(root/'src')
os.environ['OMP_NUM_THREADS'] = '2'
os.environ['MKL_NUM_THREADS'] = '2'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
from djai.cache import file_hash
from djai.intro_preparation import prepare_intro
manifest = json.loads((root/'INPUTS.json').read_text())
for name, identity in manifest['files'].items():
    assert file_hash(root/name) == identity, name
model_link = root/'models'
assert not model_link.exists()
model_link.symlink_to('/workspaces/djai-engine/models', target_is_directory=True)
try:
    result = prepare_intro(root/'source.mp3', root/'output')
    (root/'result.json').write_text(json.dumps(result, indent=2))
finally:
    archive = root/'return.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as bundle:
        paths = list((root/'output').rglob('*')) if (root/'output').exists() else []
        if (root/'result.json').exists():
            paths.append(root/'result.json')
        identities = {}
        for path in paths:
            if path.is_file():
                name = path.relative_to(root).as_posix()
                identities[name] = file_hash(path)
                bundle.write(path, name)
        bundle.writestr('RETURN-HASHES.json', json.dumps(identities, indent=2))
    print(json.dumps({'return_archive': str(archive), 'bytes': archive.stat().st_size,
                      'sha256': file_hash(archive)}), flush=True)
