from pathlib import Path
import json,subprocess,ast
root=Path.cwd();folder=root/'.runtime/el-haraka-correction-20261014'
names=json.loads((folder/'ci121131-publish-allowlist.json').read_text())
print(type(names).__name__)
if isinstance(names,dict): print(list(names));raise SystemExit('Inspect structured allowlist first')
names+=['.github/workflows/verify.yml','src/djai/intro_preparation.py','src/djai/intro_selection.py','tests/test_intro_preparation.py']
names=sorted(set(names))
for name in names:
    path=root/name;assert path.is_file() and not path.is_symlink();raw=path.read_text(encoding='utf-8')
    assert all(line==line.rstrip() for line in raw.splitlines()),name
    if name.endswith('.py'):ast.parse(raw,filename=name)
subprocess.run(['git','add','--',*names],check=True);subprocess.run(['git','diff','--cached','--check'],check=True)
(folder/'final-publication-allowlist.json').write_text(json.dumps(names,indent=2));print(json.dumps({'allowlisted_leaves':len(names),'syntax_and_whitespace':'passed'}))
