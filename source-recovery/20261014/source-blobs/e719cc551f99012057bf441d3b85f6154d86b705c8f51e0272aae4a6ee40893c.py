"""Apply one explicit source bundle under the owned cloud checkout."""
import hashlib,json,sys,zipfile
from pathlib import Path,PurePosixPath
root=Path('/workspaces/djai-engine'); source=Path(sys.argv[1]);raw=source.read_bytes()
assert hashlib.sha256(raw).hexdigest()==sys.argv[2]
with zipfile.ZipFile(source) as bundle:
    spec=json.loads(bundle.read('TRANSFER-MANIFEST.json'))['files']
    assert sorted(bundle.namelist())==sorted(['TRANSFER-MANIFEST.json',*spec])
    validated=[]
    for name,row in spec.items():
        relative=PurePosixPath(name)
        assert not relative.is_absolute() and '..' not in relative.parts
        assert name.startswith('development/') or name.startswith('.runtime/cloud-reports/')
        path=root/name;assert path.resolve().is_relative_to(root)
        value=bundle.read(name)
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
        if path.exists():assert path.is_file() and not path.is_symlink()
        validated.append((path,value))
    for path,value in validated:
        path.parent.mkdir(parents=True,exist_ok=True)
        assert path.resolve().is_relative_to(root)
        path.write_bytes(value)
    for path,value in validated:assert path.read_bytes()==value
print(json.dumps({'literal_files_written_and_verified':len(validated),'bundle_sha256':sys.argv[2]}))
