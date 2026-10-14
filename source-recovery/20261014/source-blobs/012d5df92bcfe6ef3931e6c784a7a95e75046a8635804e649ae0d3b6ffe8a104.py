import json,os,pathlib,sys,hashlib
root=pathlib.Path(__file__).absolute().parent.parent
path=root/'.runtime/python311-owned-writer-probe.txt'
def fields(s):return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
with path.open('xb') as f:
 before=fields(os.fstat(f.fileno()));assert before==fields(path.lstat())
 f.write(b'bounded metadata writer probe\n');f.flush();os.fsync(f.fileno())
 after=fields(os.fstat(f.fileno()));assert after==fields(path.lstat()) and after[:4]==before[:4]
 with path.open('rb') as rd:
  assert fields(os.fstat(rd.fileno()))==after
  assert rd.read()==b'bounded metadata writer probe\n'
 assert fields(os.fstat(f.fileno()))==after
assert fields(path.lstat())==after
runtime=pathlib.Path(sys.executable);b=runtime.read_bytes()
result={'runtime':str(runtime),'version':sys.version,'runtime_bytes':len(b),'runtime_sha256':hashlib.sha256(b).hexdigest(),'original_writer':before,'written_writer':after,'full_path_fd_comparison_passed':True,'project_imports':False}
with (root/'.runtime/python311-owned-writer-probe.json').open('x') as f:json.dump(result,f,indent=2)
print(json.dumps(result))
