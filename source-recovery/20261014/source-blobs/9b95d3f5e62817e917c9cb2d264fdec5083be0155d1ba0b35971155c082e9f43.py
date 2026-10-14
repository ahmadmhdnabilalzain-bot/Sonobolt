import pathlib,json,hashlib,ast
root=pathlib.Path(__file__).absolute().parent.parent
old=root/'.runtime/current-library_sixteen-c3f32a1dee54448281b25fadfc385086'
new=root/'.runtime/current-library_sixteen-f389e01cb712453f9b67cf2960d0a616'
a=(old/'run.py').read_bytes();b=(new/'run.py').read_bytes()
x=b"environment.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1')"
y=b"environment.update(PYTHONPATH=str(root/'development/adjacent-tempo-set-performance-candidate')+os.pathsep+str(root/'src'),PYTHONDONTWRITEBYTECODE='1')"
assert a.count(x)==1 and b==a.replace(x,y)
m=json.loads((new/'manifest.json').read_bytes());p=json.loads((old/'manifest.json').read_bytes())
assert m['before']==m['after']==p['before']==p['after'] and m['selection']==p['selection'] and m['limits']==p['limits'] and m['changes']==[]
assert len(m['before'])==574 and hashlib.sha256(b).hexdigest()==m['operator_sha256']
ast.parse(b)
errors=[]
for row in m['before']:
 body=(root/row['path']).read_bytes()
 if (len(body),hashlib.sha256(body).hexdigest())!=(row['bytes'],row['sha256']):errors.append(row['path'])
assert not errors,errors
v={'status':'source_clear_root_independent','operator_bytes':len(b),'operator_sha256':hashlib.sha256(b).hexdigest(),'rows':574,'same_ordered_selection':True,'same_limits':True,'changes':[],'source_errors':errors,'test_execution':False}
with (new/'ROOT-SOURCE-REVIEW.json').open('x',encoding='utf-8') as f:f.write(json.dumps(v,indent=2)+'\n')
print(json.dumps(v))
