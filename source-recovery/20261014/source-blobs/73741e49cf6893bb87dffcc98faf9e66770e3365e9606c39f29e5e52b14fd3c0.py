"""Cloud stdlib exact container identities, no sample decoding or DSP."""
from pathlib import Path
import hashlib,json,struct,os,stat
ROOT=Path('/workspaces/djai-engine')
assert Path.cwd()==ROOT
ROWS=[{'bytes': 16934488, 'channels': 2, 'frames': 2116800, 'path': '/workspaces/djai-engine/.runtime/temp/pytest-of-vscode/pytest-291/test_actual_two_originals_shar0/sources/original-0.wav', 'sample_rate_hz': 44100, 'sha256': 'e9affeccf49d7819c10400118ab051154ce1794a40e519aeeee981ba6bc0dcac', 'subtype': 'FLOAT'}, {'bytes': 16934488, 'channels': 2, 'frames': 2116800, 'path': '/workspaces/djai-engine/.runtime/temp/pytest-of-vscode/pytest-291/test_actual_two_originals_shar0/sources/original-1.wav', 'sample_rate_hz': 44100, 'sha256': 'fddd7963bdf297d1e93865f2babd2ea605287c3e4ddceba36694656ff36aaccb', 'subtype': 'FLOAT'}, {'path': '/workspaces/djai-engine/.runtime/verification-workspaces/constrained-positive-a75c69cf438f4daca343b8c715e29d55/test_actual_two_originals_shar0/sources/original-0.wav', 'bytes': 16934488, 'sha256': '37c32ecc5b5414d114e3ce8f79b35fde1bac2ed26c0baf7e4a7c54cb27414d34'}, {'path': '/workspaces/djai-engine/.runtime/verification-workspaces/constrained-positive-a75c69cf438f4daca343b8c715e29d55/test_actual_two_originals_shar0/sources/original-1.wav', 'bytes': 16934488, 'sha256': '5a3ee9aa7821d335d22df7362bc71b6806997c05a25e907f6a590c0246f24ffe'}]
result=[]
for row in ROWS:
 p=Path(row['path']);before=p.stat();assert p.resolve()==p and not p.is_symlink() and stat.S_ISREG(before.st_mode)
 body=p.read_bytes();assert len(body)==row['bytes'] and hashlib.sha256(body).hexdigest()==row['sha256']
 assert body[:4]==b'RIFF' and body[8:12]==b'WAVE' and int.from_bytes(body[4:8],'little')+8==len(body)
 chunks=[];offset=12
 while offset<len(body):
  tag=body[offset:offset+4];length=int.from_bytes(body[offset+4:offset+8],'little');payload=body[offset+8:offset+8+length];assert len(payload)==length
  record={'tag':tag.decode('ascii'),'offset':offset,'bytes':length,'sha256':hashlib.sha256(payload).hexdigest()}
  if tag!=b'data':record['payload_hex']=payload.hex()
  if tag==b'PEAK':record['version'],record['timestamp']=struct.unpack('<II',payload[:8])
  chunks.append(record);offset+=8+length+(length%2)
 assert offset==len(body);after=p.stat();assert (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns)
 result.append({'source_reference':row,'chunks':chunks})
output=ROOT/'.runtime/constrained-public-riff-identity.json';output.open('x').write(json.dumps({'schema':'exact-riff-container-identity-v1','samples_decoded':False,'records':result},indent=2)+'\n');print(json.dumps({'path':str(output),'bytes':output.stat().st_size,'sha256':hashlib.sha256(output.read_bytes()).hexdigest()}))
