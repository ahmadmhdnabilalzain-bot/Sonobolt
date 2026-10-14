from pathlib import Path
import ast,hashlib,json
base=Path('.runtime/discovery-retention-tmp-installation-successor');a=json.loads((base/'SOURCE-ASSOCIATION.json').read_bytes());old=(base/'packet/install_once.py').read_text(encoding='utf-8');helpers=old[old.index('def require('):old.index('def main():')]
z=base/'source-packet.zip';assert (z.stat().st_size,hashlib.sha256(z.read_bytes()).hexdigest())==(62496,'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e')
rows=a['transfer_allowlist'];assert len(rows)==16
for row in rows:
 raw=(base/'packet'/row['path']).read_bytes();assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
body='''from pathlib import Path,PurePosixPath
import hashlib,json,os,re,stat,sys,zipfile
MAX_LEAF=16*1024**2
'''+helpers+'''BASE=Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79')
ZIP=Path('/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79-source.zip')
ROWS=json.loads(%r)
require(sys.version_info[:2]==(3,11),'Exact Python3.11 required.')
archive=hold(ZIP,(62496,'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e'))
require(not os.path.lexists(BASE),'One-use metadata root exists.')
BASE.mkdir();require(BASE.resolve(strict=True)==BASE,'Metadata root is indirect.')
held={ZIP:archive};outputs={}
with zipfile.ZipFile(ZIP) as opened:
 infos=opened.infolist();require(len(infos)==16 and len({x.filename for x in infos})==16,'Exact sixteen members required.')
 require({x.filename for x in infos}=={x['path'] for x in ROWS},'Transfer inventory differs.')
 require(opened.testzip() is None,'Archive CRC failure.')
 for row in ROWS:
  path=relative(BASE,row['path']);info=opened.getinfo(row['path'])
  require(not info.is_dir() and info.file_size==row['bytes'] and info.file_size<=MAX_LEAF,'Transfer member length differs.')
  raw=opened.read(info);require(identity(raw)==(row['bytes'],row['sha256']),'Transfer exact bytes differ.')
  path.parent.mkdir(parents=True,exist_ok=True)
  outputs[path]=owned_write(path,raw,ancestry(path))
require(sorted(p.relative_to(BASE).as_posix() for p in BASE.rglob('*') if p.is_file())==sorted(x['path'] for x in ROWS),'Published metadata membership differs.')
reprove(held,{});reprove(outputs,{})
print(json.dumps({'status':'created_exact_sixteen_metadata_files','metadata_root':str(BASE),'workspace_mutations':0,'tests_executed':False}),flush=True)
reprove(held,{});reprove(outputs,{})
''' % json.dumps(rows)
ast.parse(body);p=base/'root_unpack_tmp_packet.py';p.write_text(body,encoding='utf-8',newline='');report={'status':'root_source_review_clear_not_invoked','archive_sha256':'225089ad6f9a5d2da5b911dba86e81115eec93947f0495549a3987d12942fa0e','exact_transfer_rows':16,'inherited_helpers':12,'operator_bytes':p.stat().st_size,'operator_sha256':hashlib.sha256(p.read_bytes()).hexdigest()};(base/'ROOT-TRANSFER-SOURCE-REVIEW.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n',encoding='utf-8');print(json.dumps(report))
