from pathlib import Path
import json
p=Path('/tmp/djai-discovery-fullsuite-mirror-preparation-5f6d237914344d9384047af9fbe1108f')
assert p.parent.resolve(strict=True)==p.parent
p.mkdir()
assert p.resolve(strict=True)==p and not p.is_symlink()
print(json.dumps({'created':str(p),'workspace_writes':0,'tests_executed':False}))
