"""Clone the reviewed bounded metadata retainer for the integration run."""
import ast,hashlib,json
from pathlib import Path
root=Path(r'C:\Users\Opera\Projects\DJAI')
old=(root/'.runtime/retain_ci799b_original_archives_owned.py').read_bytes()
text=old.decode()
start=text.index('expected_names = {'); end=text.index("assert artifacts_page['total_count']",start)
text=text[:start]+"expected_names = {'exact-selected-integration-qualification'}\n"+text[end:]
text=text.replace('38037876634','38038773490').replace('.github/workflows/verify.yml','.github/workflows/qualify-integration.yml').replace('ci-799b-original-archives','ci-799b-integration-original-archives')
text=text.replace("== 9", "== 1").replace("== 11", "== 1").replace("'archive_count': 9","'archive_count': 1").replace("'archives': 9","'archives': 1")
body=text.encode()
def funcs(raw):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body if isinstance(n,ast.FunctionDef)}
assert funcs(old)==funcs(body)
dest=root/'.runtime/retain_ci799b_integration_original_archives_owned.py'
with dest.open('xb') as stream:stream.write(body)
proof={'status':'root_source_clear_pinned_integration_metadata_retainer','head':'799b02783963bfb45860f9eb19f8088c885f9ec9','run':38038773490,'archive_count':1,'all_helpers_unchanged':True,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest(),'no_invocation':True}
with (root/'.runtime/CI799B-INTEGRATION-RETAINER-SOURCE-REVIEW.json').open('x',encoding='utf-8') as stream:json.dump(proof,stream,indent=2)
print(json.dumps(proof))
