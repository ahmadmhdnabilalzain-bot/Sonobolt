"""Verify the acquired flat wheelhouse through the tested inventory contract."""
from pathlib import Path
import importlib.util
import json
root = Path('/workspaces/djai-engine')
spec = importlib.util.spec_from_file_location('verify_environment',root/'development/spleeter-environment-candidate/environment_candidate.py')
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)
folder = root/'.runtime/spleeter-setup'
reviewed = json.loads((folder/'reviewed.json').read_text())
receipt = subject.verify_wheels(folder/'wheelhouse',reviewed)
with (folder/'wheel-receipt.json').open('x') as stream:
    json.dump(receipt,stream,indent=2,allow_nan=False)
print(json.dumps({'wheel_count':len(receipt['wheels']),
                  'total_bytes':sum(row['bytes'] for row in receipt['wheels'].values()),
                  'report_sha256':receipt['report_sha256']}))
