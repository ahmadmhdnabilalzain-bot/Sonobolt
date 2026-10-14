"""Clone the reviewed metadata archive retainer for one exact new run."""
import ast,hashlib,json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
old=(root/'.runtime/retain_ci_ccba_original_archives_owned.py').read_bytes()
new=old.replace(b'38023576119',b'38037876634').replace(b'ccba761a9873da6a04a98e4c34831a05f66442c0',b'799b02783963bfb45860f9eb19f8088c885f9ec9').replace(b'ci-ccba-original-archives',b'ci-799b-original-archives')
assert new!=old
before=ast.parse(old); after=ast.parse(new)
funcs=lambda tree:{n.name:ast.dump(n,include_attributes=False) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
assert funcs(before)==funcs(after)
dest=root/'.runtime/retain_ci799b_original_archives_owned.py'
with dest.open('xb') as stream:stream.write(new)
receipt={'status':'source_clear_exact_run_successor_only','run_id':38037876634,'head':'799b02783963bfb45860f9eb19f8088c885f9ec9','all_helper_asts_unchanged':True,'bytes':len(new),'sha256':hashlib.sha256(new).hexdigest(),'no_invocation':True,'numerical_execution':False}
with (root/'.runtime/CI799B-RETAINER-SOURCE-REVIEW.json').open('x',encoding='utf-8') as stream:json.dump(receipt,stream,indent=2)
print(json.dumps(receipt))
