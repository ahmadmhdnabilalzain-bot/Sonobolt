from pathlib import Path
import ast,hashlib,json,zipfile
base=Path('.runtime/full-repair-six-cloud-sync-stage-release-successor');a=json.loads((base/'SOURCE-ASSOCIATION.json').read_bytes());rows=a['transfer_allowlist'];assert len(rows)==10
z=base/'source-packet.zip';assert not z.exists()
with zipfile.ZipFile(z,'x',compression=zipfile.ZIP_DEFLATED) as opened:
 for row in rows:
  raw=(base/'packet'/row['path']).read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256']);opened.writestr(row['path'],raw)
oldbase=Path('.runtime/discovery-retention-tmp-installation-successor');old=(oldbase/'root_unpack_tmp_packet.py').read_text(encoding='utf-8')
newroot=a['metadata_root'];oldroot='/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79'
body=old.replace(oldroot,newroot).replace("(62496,'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e')",repr((z.stat().st_size,hashlib.sha256(z.read_bytes()).hexdigest())))
start=body.index('ROWS=json.loads(');end=body.index("\nrequire(sys.version_info",start);body=body[:start]+'ROWS=json.loads('+repr(json.dumps(rows))+')'+body[end:]
body=body.replace('len(infos)==16 and len({x.filename for x in infos})==16','len(infos)==10 and len({x.filename for x in infos})==10').replace('Exact sixteen members required.','Exact ten members required.').replace('created_exact_sixteen_metadata_files','created_exact_ten_metadata_files')
ast.parse(body);p=base/'root_unpack_tmp_packet.py';p.write_text(body,encoding='utf-8',newline='')
j={'status':'root_exact_named_transfer_source_clear_not_executed','transfer_rows':10,'archive':{'bytes':z.stat().st_size,'sha256':hashlib.sha256(z.read_bytes()).hexdigest()},'unpacker':{'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()},'metadata_root':newroot,'workspace_mutations':0};(base/'ROOT-TRANSFER-SOURCE-REVIEW.json').write_text(json.dumps(j,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(j))
