from pathlib import Path
for name in ('.github/workflows/verify.yml','.github/workflows/qualify-integration.yml'):
    path=Path(name); raw=path.read_text(encoding='utf-8')
    raw=raw.replace('runs-on: ubuntu-24.04','runs-on: ubicloud-standard-2')
    raw=raw.replace('runs-on: ${{ matrix.os }}',"runs-on: ${{ matrix.os == 'ubuntu-24.04' && 'ubicloud-standard-2' || matrix.os }}")
    path.write_text(raw,encoding='utf-8',newline='\n')
assert 'runs-on: ubuntu-24.04' not in Path('.github/workflows/verify.yml').read_text()
print('Linux runner routing changed; Windows matrix job retained.')
