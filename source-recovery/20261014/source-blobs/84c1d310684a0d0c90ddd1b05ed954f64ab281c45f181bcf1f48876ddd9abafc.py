"""Review actual standard-pip resolution through the tested read-only contract."""
from pathlib import Path
import importlib.util
import json
root = Path('/workspaces/djai-engine')
spec = importlib.util.spec_from_file_location('review_environment',root/'development/spleeter-environment-candidate/environment_candidate.py')
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)
folder = root/'.runtime/spleeter-setup'
report = json.loads((folder/'pip-resolution.json').read_text())
reviewed = subject.review_report(report)
with (folder/'reviewed.json').open('x') as stream:
    json.dump(reviewed,stream,indent=2,allow_nan=False)
with (folder/'requirements.lock').open('x') as stream:
    stream.write(reviewed['requirements'])
print(json.dumps({'wheel_count':len(reviewed['wheels']),'core_pins':subject.PINNED_PACKAGES,
                  'environment':reviewed['environment'],'report_sha256':reviewed['report_sha256']}))
