"""Read-only reproof of two held source packets, using stdlib only."""
import ast,hashlib,json,zipfile
from pathlib import Path
R=Path('C:/Users/Opera/Projects/DJAI');out=[]
for name in ('natural-learned-selection-successor','natural-automatic-order-preparation'):
 folder=R/'.runtime/customer-readiness-next-step'/name
 freeze=json.loads((folder/'SOURCE-FREEZE.json').read_bytes())
 for row in freeze['owned_files']:
  file=R/row['path'];body=file.read_bytes()
  assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256']),file
  if file.suffix=='.py':compile(ast.parse(body),str(file),'exec')
 with zipfile.ZipFile(folder/'SOURCE.zip') as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
  for name_in_zip in z.namelist():assert z.read(name_in_zip)==(folder/name_in_zip).read_bytes(),name_in_zip
  out.append({'packet':name,'owned_rows':len(freeze['owned_files']),'archive_members':len(z.namelist()),'changed':0})
print(json.dumps(out))
