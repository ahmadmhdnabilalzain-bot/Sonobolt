import ast
import json
from pathlib import Path
import zipfile
import numpy as np
from djai import intro_preparation as api
from djai.cache import file_hash
archive = Path('.runtime/el-haraka-intro-20261014/delivery-job.zip')
with zipfile.ZipFile(archive) as bundle:
    source = bundle.read('src/djai/intro_preparation.py').decode()
tree = ast.parse(source)
function = next(node for node in tree.body if isinstance(node,ast.FunctionDef)
                and node.name == 'prepare_prefix_with_level_review')
namespace = vars(api).copy()
exec(compile(ast.Module(body=[function],type_ignores=[]),'<preserved pre-quarter helper>','exec'),namespace)
def tone(amplitude,seconds):
    t = np.arange(seconds*8000)/8000
    return np.column_stack((amplitude*np.sin(2*np.pi*1000*t),)*2).astype(np.float32)
base = tone(.1,8)
base[-8000:] *= np.float32(.55)
args = (base,np.zeros_like(base),tone(.005,2),8000,48000,4,tone(.1,4))
try:
    namespace['prepare_prefix_with_level_review'](*args)
except ValueError:
    rejected = True
else:
    rejected = False
assert rejected,'Preserved pre-quarter helper must reject this case.'
prefix,junction = api.prepare_prefix_with_level_review(*args)
assert junction['level_review']['accepted_base_fade_frames'] == 1000
print(json.dumps({'status':'passed','previous_helper_rejected':rejected,
                  'preserved_archive_sha256':file_hash(archive),'current_review':junction['level_review']}))
