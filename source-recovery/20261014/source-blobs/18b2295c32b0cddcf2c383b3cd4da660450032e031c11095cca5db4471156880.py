"""Pack four reviewed absent metadata payload leaves; never import targets."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
root = Path(r'C:\Users\Opera\Projects\DJAI')
specs = [
    ('.runtime/selector-current247-delegate-admission-successor/CURRENT-SOURCE-ORIGIN.json', 46500, 'dbdf102e96d048008cc51bb617d745968a026d37a279f1b343cecaf5a7344728'),
    ('.runtime/SELECTOR-CLOUD-OLD-CONFTEST.py', 2586, '96db6632519200f8b45692f7cff87803c9faa3af7c8af1fb2c07efc9cd2275c9'),
    ('.runtime/selector-current247-cloud-admission/conftest.py.txt', 2680, '45ad616858cc56e4a08a31b09340f931a679513405935999a288536fa7a3ba1b'),
    ('.runtime/selector-current247-installer-preparation/install_selector_cloud_admission_once.py', 13717, '892ecf330cb2d02516ba72d6e7d817d11e9db94b254eba89046e99733fbaffe5')]
rows = []
for name, size, digest in specs:
    body = (root/name).read_bytes()
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    rows.append({'path': name, 'bytes': size, 'sha256': digest})
folder = root/'.runtime/selector-current247-transfer-preparation'
folder.mkdir(exist_ok=False)
name = '.runtime/selector-current247-transfer-preparation/SOURCE-FREEZE.json'
raw = (json.dumps({'schema': 'four-reviewed-selector-admission-payloads-v1', 'owned_files': rows, 'external_files': [], 'row_count': 4, 'activation': False, 'scope': 'Literal source metadata transfer only; installer performs separate current247 admission and source writes.'}, sort_keys=True, indent=2)+'\n').encode()
with (root/name).open('xb') as stream:
    stream.write(raw)
size, digest = len(raw), hashlib.sha256(raw).hexdigest()
archive = folder/'source5.zip'
subprocess.run([sys.executable, '-I', '-B', str(root/'.runtime/transfer_frozen_metadata_packet_owned.py'), 'pack', str(root), name, str(size), digest, str(archive)], check=True)
print(json.dumps({'freeze': name, 'bytes': size, 'sha256': digest, 'archive': str(archive)}))
