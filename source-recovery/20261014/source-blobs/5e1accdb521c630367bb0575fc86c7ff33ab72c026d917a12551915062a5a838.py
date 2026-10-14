import json
from pathlib import Path
import psutil
import shutil
import sys
root = Path('/workspaces/djai-engine')
sys.path.insert(0, str(root/'src'))
from djai.models import installed_model
from djai.stem_model import installed_stem_model
rhythm, stems = installed_model(), installed_stem_model()
report = {'ram_mib': round(psutil.virtual_memory().available/1024**2),
          'workspace_free_gib': round(shutil.disk_usage(root).free/1024**3, 2),
          'tmp_free_gib': round(shutil.disk_usage('/tmp').free/1024**3, 2),
          'rhythm_available': rhythm is not None, 'stems_available': stems is not None}
print(json.dumps(report))
assert report['ram_mib'] >= 4096 and report['workspace_free_gib'] >= 2 and report['tmp_free_gib'] >= 2
assert rhythm and stems
