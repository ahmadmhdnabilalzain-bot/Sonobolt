from pathlib import Path
import json,os,sys
root=Path('/workspaces/djai-engine')
info=os.statvfs(root)
assert info.f_bavail*info.f_frsize>=94208+32768,'Insufficient stage plus filesystem headroom.'
os.chdir(root)
print(json.dumps({'operation':'exact_six_source_sync','available_workspace_bytes':info.f_bavail*info.f_frsize,'numerical_work':False}),flush=True)
os.execv(sys.executable,[sys.executable,'-I','-B','/tmp/djai-full-repair-six-sync-db51107be7884df188d8a76abecd15f5/install_once.py','--self-bytes','15907','--self-sha256','29a8b99e275d34739de608f2e07cb6488008b7350f4078fbdf7a452e25070947'])
