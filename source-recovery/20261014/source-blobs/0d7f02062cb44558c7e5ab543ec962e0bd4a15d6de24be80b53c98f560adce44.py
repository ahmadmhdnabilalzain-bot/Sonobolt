"""Install the pinned retained archive after its contract gates; no inference."""
from pathlib import Path
import importlib.util
import json
import sys
root = Path('/workspaces/djai-engine')
spec = importlib.util.spec_from_file_location('offline_acquire',root/'development/spleeter-evaluation-candidate/acquire_candidate.py')
subject = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = subject
spec.loader.exec_module(subject)
archive = root/'.runtime/spleeter-archive-inspection/official-4stems.tar.gz'
with archive.open('rb') as stream:
    receipt = subject.install_archive(stream,root/'.runtime/spleeter-4stems-verified')
print(json.dumps(receipt,indent=2,allow_nan=False))
