import shlex,subprocess
code='import sys; value=sys.stdin.buffer.read(128); print(len(value))'
command='/workspaces/djai-engine/.venv/bin/python -I -B -c '+shlex.quote(code)
r=subprocess.run(['gh','codespace','ssh','-c','djai-development-6v9g59vpxqjj25jg9','--',command],
 input=b'djai-metadata-stdin-probe',stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30)
if r.returncode or r.stdout.strip()!=b'25':raise RuntimeError(str((r.returncode,r.stdout,r.stderr)))
print('stdin metadata transport verified; no filesystem mutation')
