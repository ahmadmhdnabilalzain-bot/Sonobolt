from pathlib import Path
import ast, hashlib, json, zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
BASE=ROOT/'.runtime/natural-contract-five-dispatch-preparation'
def sha(b):return hashlib.sha256(b).hexdigest()
def reference(p):
    b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
proposal=json.loads((BASE/'SOURCE-PROPOSAL.json').read_bytes())
for key in ('operator_reference','original_operator_reference','source_archive_reference','source_freeze_reference','source_manifest_reference','source_proposal_reference','wrapper_reference'):
    row=proposal[key];assert reference(ROOT/row['path'])==row
operator=ROOT/proposal['operator_reference']['path']
source=operator.read_text(); tree=ast.parse(source);compile(tree,str(operator),'exec')
oldtree=ast.parse((ROOT/proposal['original_operator_reference']['path']).read_bytes())
functions=lambda t:{n.name:ast.dump(n,include_attributes=False) for n in t.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
current,old=functions(tree),functions(oldtree)
assert len(proposal['helper_functions_ast_exact'])==10
assert all(current[n]==old[n] for n in proposal['helper_functions_ast_exact'])
freeze=json.loads((ROOT/proposal['source_freeze_reference']['path']).read_bytes())
assert (len(freeze['owned_files']),len(freeze['external_files']),freeze['row_count'])==(138,314,452)
archive=ROOT/proposal['source_archive_reference']['path']
with zipfile.ZipFile(archive) as z:
    assert len(z.namelist())==len(set(z.namelist()))==139 and z.testzip() is None
    literal_names=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='ZIP_NAMES' for x in n.targets))
    assert z.namelist()==literal_names
    for row in freeze['owned_files']:
        b=z.read(row['candidate_path']);assert (len(b),sha(b))==(row['bytes'],row['sha256'])
        p=ROOT/row['path'];assert p.read_bytes()==b
    b=z.read('SOURCE-FREEZE.json');assert b==(ROOT/proposal['source_freeze_reference']['path']).read_bytes()
for row in freeze['external_files']:
    b=(ROOT/row['path']).read_bytes();assert (len(b),sha(b))==(row['bytes'],row['sha256'])
manifest=json.loads((ROOT/proposal['source_manifest_reference']['path']).read_bytes())
assert manifest['case_names']==proposal['case_names'] and manifest['expected_cases']==proposal['expected_count']==5
assert manifest['maximum_create_mix_calls']==1 and manifest['maximum_optional_model_workers']==manifest['maximum_renders']==0
for key,directory,count in [('production_members','src/djai',116),('permanent_test_members','tests',126),('script_members','scripts',53)]:
    assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/directory).rglob('*.py'))==freeze[key]
    assert len(freeze[key])==count
wrapper=ROOT/proposal['wrapper_reference']['path'];compile(ast.parse(wrapper.read_bytes()),str(wrapper),'exec')
receipt={'schema':'natural-contract-five-dispatch-source-review-v1','status':'clear_source_only',
 'operator_reference':reference(operator),'proposal_reference':reference(BASE/'SOURCE-PROPOSAL.json'),
 'source_archive_reference':reference(archive),'source_freeze_reference':proposal['source_freeze_reference'],
 'manifest_reference':proposal['source_manifest_reference'],'source_peer_reference':reference(ROOT/'.runtime/natural-contract-pair-fixture-independent/SOURCE-REVIEW.json'),
 'verified':{'helper_AST_exact':10,'source_rows':452,'packet_members':139,'cases':proposal['case_names'],'canonical_members':[116,126,53],'private_recursive_production_members':130},
 'finite_source_read':['Exact self/archive/manifest pins and literal archive order plus member CRC/size/hash are checked before exclusive TMP creation.',
 'Original canonical314 bodies and recursive116/126/53 plus private130/test membership are held through guard and metadata/footer.',
 'One genuine pair create_mix control, zero optional learned workers and renders. Private five cases use unchanged corrected author packet.',
 'Guard child argv/limits and inherited streams are checked; complete requires recorded stream hashes and unchanged launch inventory. Failed omissions stay literal.',
 'Collector bounds32 leaves/4MiB per leaf/16MiB total. Fixed inputs+at most one genuine manifest; core-referenced maps/closures confined to job folder, original owners retained.',
 'Existing generated records cannot be rebased; terminal publication followed by full checks before/after stream footer. Conditional cleanup preserves foreign terminal and original exception.'],
 'limits':proposal['limits'],'no_execution':True,'canonical_activation':False,'natural_positive_acceptance':False}
target=Path(__file__).parent/'SOURCE-REVIEW.json'
with target.open('xb') as f:f.write((json.dumps(receipt,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(reference(target)))
