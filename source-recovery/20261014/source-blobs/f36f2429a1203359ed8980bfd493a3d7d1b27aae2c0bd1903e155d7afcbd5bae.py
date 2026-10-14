import hashlib,json,zipfile
from pathlib import Path,PurePosixPath
root=Path('/workspaces/djai-engine')
bundle_path=root/'.runtime/dbn-build-reviewed-inputs.zip'
raw=bundle_path.read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(1476591,'1fe7545711c5e1299f5a8c583359881d252f3701db921b3547db7259eb5f3b15')
allowed=('development/generated-intro-tempo-candidate/musical_qualification/temporal_comparison/dependency_preparation/','.runtime/madmom-fixed-build-wheels/','.runtime/madmom27f032-source-cache/')
with zipfile.ZipFile(bundle_path) as bundle:
    spec=json.loads(bundle.read('TRANSFER-MANIFEST.json'))['files']
    assert len(spec)==26 and sorted(bundle.namelist())==sorted(['TRANSFER-MANIFEST.json',*spec])
    selected=[]
    for name,row in spec.items():
        relative=PurePosixPath(name)
        assert not relative.is_absolute() and '..' not in relative.parts and name.startswith(allowed)
        path=root/name
        assert path.resolve().is_relative_to(root) and not path.is_symlink()
        value=bundle.read(name)
        assert (len(value),hashlib.sha256(value).hexdigest())==(row['bytes'],row['sha256'])
        if path.exists():
            assert path.is_file() and path.read_bytes()==value, 'Existing input differs; preserve for reviewed recovery: '+name
        selected.append((path,value))
    for path,value in selected:
        path.parent.mkdir(parents=True,exist_ok=True)
        if not path.exists():
            with path.open('xb') as stream: stream.write(value)
        assert path.read_bytes()==value
print(json.dumps({'literal_build_input_files':len(selected),'imports_or_builds_executed':False}))
