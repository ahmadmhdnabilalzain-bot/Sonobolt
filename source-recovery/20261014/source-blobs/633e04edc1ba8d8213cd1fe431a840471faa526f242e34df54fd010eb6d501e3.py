from pathlib import Path
import ast,hashlib,json
root=Path.cwd();base=root/'.runtime/full-repair-tmp-diagnostic-preparation'
manifest=json.loads((base/'COMMAND-MANIFEST.json').read_bytes());scope=json.loads((base/'SOURCE-SCOPE.json').read_bytes());freeze=json.loads((base/'SOURCE-FREEZE.json').read_bytes())
print(json.dumps({'manifest_keys':list(manifest),'scope_keys':list(scope),'freeze_keys':list(freeze)},indent=2))
