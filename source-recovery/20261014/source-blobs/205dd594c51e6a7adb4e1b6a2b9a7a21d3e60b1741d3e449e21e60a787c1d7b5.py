"""One root-owned metadata/extraction dispatch; no local audio or project imports."""
import hashlib,json,subprocess,time
from pathlib import Path
root=Path(__file__).resolve().parent.parent
q=root/'.runtime/artbeat-eight-software-actual/QUALIFIED.json';b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(4763,'f0b3332e484692af671880638e398553f0d30a75f88a21c08707706492b1c6cd')
dest=root/'.runtime/artbeat-eight-extraction-actual';dest.mkdir()
argv=['.venv/bin/python','-I','-B','/workspaces/djai-engine/development/artbeat-eight-assessment-candidate/extract_sources.py']
remote='cd /workspaces/djai-engine && '+' '.join(argv)
started=time.monotonic()
result=subprocess.run(['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--',remote],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=150,check=False)
assert len(result.stdout)<=128*1024 and len(result.stderr)<=128*1024
(dest/'stdout.json').write_bytes(result.stdout);(dest/'stderr.txt').write_bytes(result.stderr)
meta={'command':argv,'remote_command':remote,'completed_returncode':result.returncode,'elapsed_wall_seconds':time.monotonic()-started,'metadata_source_extraction_only':True,'local_media_copied':False,'software_qualification':{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}}
(dest/'COMPLETED.json').write_bytes(json.dumps(meta,sort_keys=True,indent=2).encode())
print(json.dumps(meta,sort_keys=True));print(result.stdout.decode('utf-8'))
if result.returncode: print(result.stderr.decode('utf-8'));raise SystemExit(result.returncode)
footer=json.loads(result.stdout);assert footer['terminal_source_extraction_complete'] is True and footer['source_count']==8 and footer['labels_read'] is False and footer['audio_decoded'] is False
