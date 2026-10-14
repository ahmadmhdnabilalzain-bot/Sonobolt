"""Root source review only; never imports or runs reviewed payload."""
import ast, hashlib, json
from pathlib import Path
p=Path(r'C:\Users\Opera\Projects\DJAI\.runtime\jamalt-discovery-root-transfer-preparation')
raw=(p/'unpack_once.py').read_bytes()
assert (len(raw),hashlib.sha256(raw).hexdigest())==(9913,'d41f142bd2441a1cf83301fb16471458ad2ce40b38f388196a810df1f9eb9e60')
old=(p/'footer-original/unpack_once.py').read_bytes()
assert (len(old),hashlib.sha256(old).hexdigest())==(9629,'ce3a5cd59662ccb9e6fbe8ce6cbebd95ee2d42ad96e2c0024fd13d4035fe26ed')
added=b'rehold()\nassert parents(INTAKE)==intake_ancestry\nassert sorted(p.relative_to(FAMILY).as_posix() for p in FAMILY.rglob(\'*\'))==expected_members\n'
assert raw.count(added)==old.count(added)+2
assert raw.endswith(added)
prefix=b"write_new(INTAKE/'UNPACKED.json',receipt_body)\n"
reversed_body=raw[:-len(added)].replace(prefix+added,prefix,1)
assert reversed_body==old
ast.parse(raw)
proposal=json.loads((p/'SOURCE-PROPOSAL.json').read_bytes())
for row in proposal['transfer_allowlist']:
    data=(Path(r'C:\Users\Opera\Projects\DJAI')/row['local']).read_bytes()
    assert (len(data),hashlib.sha256(data).hexdigest())==(row['destination']['bytes'],row['destination']['sha256'])
out={'status':'root_source_clear', 'unpacker_bytes':len(raw),'unpacker_sha256':hashlib.sha256(raw).hexdigest(),'exact_footer_only_reversal':True,'six_transport_bodies_exact':True,'payload_execution':False}
dest=p/'ROOT-SOURCE-REVIEW.json'
with dest.open('x',encoding='utf-8') as stream:json.dump(out,stream,indent=2)
print(json.dumps(out))
