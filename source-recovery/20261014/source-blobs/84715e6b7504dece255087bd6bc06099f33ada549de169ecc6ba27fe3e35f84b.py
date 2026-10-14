from pathlib import Path
import json
base=Path('/tmp/djai-discovery-fullsuite-mirror-5f6d237914344d9384047af9fbe1108f/.runtime/verification')
folders=list(base.glob('guarded-*'))
assert len(folders)==1
folder=folders[0]
assert folder.resolve(strict=True)==folder
out={'guard_folder':str(folder),'result_exists':(folder/'result.json').exists()}
path=folder/'stdout.txt'
assert path.is_file() and path.stat().st_size<16*1024**2
with path.open('rb') as stream:
    stream.seek(max(0,path.stat().st_size-8192))
    body=stream.read(8192)
out['tail_lines']=body.decode('utf-8',errors='replace').splitlines()[-4:]
print(json.dumps(out))
