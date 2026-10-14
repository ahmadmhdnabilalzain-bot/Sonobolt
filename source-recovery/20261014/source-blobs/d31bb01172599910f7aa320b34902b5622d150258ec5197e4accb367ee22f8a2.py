from pathlib import Path
import ast,hashlib
source=Path('.runtime/transfer_frozen_source_ci_packet.py').read_bytes().replace(b'\r\n',b'\n')
source=source.replace(b"'.xml', '.yml')",b"'.xml', '.yml', '.patch')")
source=source.replace(b"'development/adjacent-set-ci-admission-candidate/Dockerfile',",b"'.runtime/pyin-full300-failed-actual/metadata.zip', 'development/adjacent-set-ci-admission-candidate/Dockerfile',")
needle=b'    return raw\ndef identity'
replacement=b'''    if path.relative_to(root).as_posix() == '.runtime/pyin-full300-failed-actual/metadata.zip':
        if len(raw) != 40092 or hashlib.sha256(raw).hexdigest() != '87f54440aac2ef831e503c269e6a333da4d1dec37aa7a3623ae86945b0983a59':
            raise ValueError('Exact original failed metadata ZIP required')
        with zipfile.ZipFile(path) as metadata:
            if set(metadata.namelist()) != {'result.json','stdout.txt','stderr.txt','tests.xml','ROOT-CLOUD-POSTFLIGHT.json'} or len(metadata.infolist()) != 5 or sum(i.file_size for i in metadata.infolist()) > 1024*1024:
                raise ValueError('Only five bounded original metadata leaves permitted')
    return raw

def identity'''
assert source.count(needle)==1
source=source.replace(needle,replacement)
ast.parse(source)
p=Path('.runtime/transfer_frozen_source_ci_failed_metadata_packet.py')
with p.open('xb') as f:f.write(source)
print(len(source),hashlib.sha256(source).hexdigest())
