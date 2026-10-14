from pathlib import Path
import json,os,sys
root=Path('/workspaces/djai-engine')
info=os.statvfs(root)
assert info.f_bavail*info.f_frsize>=86016+16384,'Insufficient canonical stage plus filesystem headroom.'
os.chdir(root)
print(json.dumps({'operation':'sole_canonical_discovery_source_installation','available_workspace_bytes':info.f_bavail*info.f_frsize,'numerical_work':False}),flush=True)
os.execv(sys.executable,[sys.executable,'-I','-B','/tmp/djai-discovery-retention-63c74c9931c14472b6014290c90b6e79/install_once.py','--root','/workspaces/djai-engine','--self-bytes','20803','--self-sha256','02aac56bf9651be8291a4ded7ad91d8a72aee5a633774e80dfa13cda6aede461','--before-epoch-path','inputs/BEFORE-EPOCH.json','--before-epoch-bytes','48122','--before-epoch-sha256','beb9c251ce43f278fa14e5614b943bddd3288f2c469d9a33fc03d562fcf3bea6','--install'])
