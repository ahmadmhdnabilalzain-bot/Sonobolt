import ast,hashlib,json,pathlib
root=pathlib.Path(__file__).absolute().parent.parent
source=root/'.runtime/transfer_frozen_source_ci_packet.py'
body=source.read_bytes()
old=b"'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp')"
new=b"'development/adjacent-tempo-set-performance-candidate/actual-failed212/state.tmp', '.runtime/natural-analysis-queue-preparation/current-red/pytest.ini')"
assert body.count(old)==1
successor=body.replace(old,new);ast.parse(successor)
path=root/'.runtime/transfer_queue_red_source_packet.py'
with path.open('xb') as f:f.write(successor)
assert path.read_bytes().replace(new,old)==body
print(json.dumps({'helper':str(path),'bytes':len(successor),'sha256':hashlib.sha256(successor).hexdigest(),'sole_delta':'one explicitly frozen pytest.ini source path','target_imports':False}))
