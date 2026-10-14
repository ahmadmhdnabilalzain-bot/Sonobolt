"""Cloud-only guarded actual import/native observation, no inference/audio."""
import hashlib,importlib,json,stat,sys
from pathlib import Path
root=Path('/workspaces/djai-engine'); destination=root/'.runtime/cloud-reports/intro-runtime-import-observation.json'
assert not destination.exists()
modules={name:importlib.import_module(name) for name in ('djai','beat_this','beat_this.inference','torch','torchaudio','soxr','djai.engine')}
origins={name:str(Path(module.__file__).resolve()) for name,module in modules.items()}
paths={Path(sys.executable).resolve()}
for line in Path('/proc/self/maps').read_text().splitlines():
    parts=line.split(None,5)
    if len(parts)==6 and parts[-1].startswith('/'):
        path=Path(parts[-1]); assert path.is_file(),parts[-1];paths.add(path.resolve())
files=[]
for path in sorted(paths):
    before=path.stat(); assert stat.S_ISREG(before.st_mode)
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024**2),b''): digest.update(chunk)
    assert path.stat()==before
    files.append({'path':str(path),'bytes':before.st_size,'sha256':digest.hexdigest()})
value={'schema':'intro-runtime-actual-import-observation-v1','status':'actual_imports_complete_no_inference','origins':origins,'mapped_files':files,'scope':'Actual selected modules and currently mapped native files only. No beat inference, audio decode or prediction accuracy; inference may load additional files and must be audited separately.'}
with destination.open('x',encoding='utf-8') as stream: json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
print(json.dumps({'path':str(destination),'mapped_files':len(files),'origins':origins,'sha256':hashlib.sha256(destination.read_bytes()).hexdigest()}))
