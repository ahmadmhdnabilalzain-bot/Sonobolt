from pathlib import Path
import ast, hashlib, json
root=Path.cwd()
base=root/'.runtime/discovery-fullsuite-tmp-mirror-preparation'
pins={'prepare_and_run_once.py':(14821,'4dee55105f6d973201a71f1d62c8b247a3b976809a70ba8ff19ea18a239f2d8a'),'INTAKE-MANIFEST.json':(71797,'7d7f1721b6a474f3dbfede718c42297540c76c73f8cbe579b30fcd4dcf781d80'),'SOURCE-PROPOSAL.json':(3655,'9ca75676b27f8fd2f4ba8bab5581246fbe45f1452841e3fdfa86f79981fff692')}
for name,pin in pins.items():
    raw=(base/name).read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==pin
source=(base/'prepare_and_run_once.py').read_text(encoding='utf-8');ast.parse(source)
manifest=json.loads((base/'INTAKE-MANIFEST.json').read_bytes())
rows=manifest['rows'];assert len(rows)==len({r['path'] for r in rows})==324
assert sum(r['bytes'] for r in rows)==2834742
checked=0
for row in rows:
    if row['path']=='models/basic-pitch/nmp.onnx':
        assert (row['bytes'],row['sha256'])==(230444,'2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec')
        continue
    raw=(root/row['path']).read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256']);checked+=1
assert checked==323
for prefix,count in [('src/djai',116),('tests',126),('scripts',53)]:
    assert sorted(p.relative_to(root).as_posix() for p in (root/prefix).rglob('*.py'))==manifest['membership'][prefix]
    assert len(manifest['membership'][prefix])==count
assert manifest['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
assert len(manifest['required_skips'])==5
assert not any(x=='-k' or x.startswith('--deselect') or x.startswith('--ignore') for x in manifest['child_command'])
assert '--import-mode=importlib' not in manifest['child_command']
assert 'tests'==manifest['child_command'][-1]
out={'status':'independent_root_source_review_clear_not_invoked','pins':pins,'nonmodel_local_input_rows_verified':323,'model_body_read_locally':False,'total_input_rows':324,'source_test_scripts_members':manifest['membership'],'scope':manifest['scope'],'tests_or_cloud_executed':False,'limits':manifest['limits'],'assertions_or_skips_changed':False,'operator_AST_parsed':True,'bounded_original_owner_terminal_cleanup_reviewed':True,'external_runtime_closure_not_exhaustive':True}
path=base/'ROOT-SOURCE-REVIEW.json';assert not path.exists();path.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='')
print(json.dumps({'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'status':out['status']}))
create=base/'root_create_metadata_directory_once.py';assert not create.exists()
body="from pathlib import Path\nimport json\np=Path('/tmp/djai-discovery-fullsuite-mirror-preparation-5f6d237914344d9384047af9fbe1108f')\nassert p.parent.resolve(strict=True)==p.parent\np.mkdir()\nassert p.resolve(strict=True)==p and not p.is_symlink()\nprint(json.dumps({'created':str(p),'workspace_writes':0,'tests_executed':False}))\n"
ast.parse(body);create.write_text(body,encoding='utf-8',newline='')
