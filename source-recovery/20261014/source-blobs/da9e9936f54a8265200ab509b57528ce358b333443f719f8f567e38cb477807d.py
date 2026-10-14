from pathlib import Path
path=Path('.github/workflows/verify.yml');raw=path.read_text(encoding='utf-8')
old='os: [ubuntu-24.04, windows-2022]'
new="os: ${{ fromJSON(github.event_name == 'workflow_dispatch' && '[\"ubuntu-24.04\",\"windows-2022\"]' || '[\"ubuntu-24.04\"]') }}"
assert raw.count(old)==1;path.write_text(raw.replace(old,new),encoding='utf-8',newline='\n')
print('Automatic CI uses Ubicloud Linux; selected qualification keeps required Linux and Windows.')
