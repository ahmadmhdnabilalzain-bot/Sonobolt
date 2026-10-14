"""Read retained metadata shapes; no waveform/model/target imports."""
import json
from pathlib import Path
C=Path('C:/Users/Opera/Projects/DJAI/.runtime/prepared-mix-render4-stream-actual-1236fdd6279745889e5d7a56ab7e64f7/metadata')
print(json.dumps({'names':[p.relative_to(C).as_posix() for p in C.rglob('*') if p.is_file()]}))
for path in sorted((C/'jobs').glob('*/result.json')):
    core=json.loads(path.read_bytes());prepared=core['prepared_entry_policy'];render=prepared['rendered'];clock=prepared['planning']['program']
    print(json.dumps({'member':path.relative_to(C).as_posix(),'core_keys':list(core),'prepared_keys':list(prepared),
        'render':{k:v for k,v in render.items() if k not in ('assets','retained_dependencies','original_output_owner')},
        'clock_keys':list(clock),'asset_count':len(render['assets']),'first_asset_keys':list(render['assets'][0]),
        'transitions':clock['transitions'],'planning':core['execution']['planning']},sort_keys=True))
for path in (C/'jobs').glob('*/ORDER-CONNECTED-PCM-OBSERVATION.json'):
    print(path.read_text())
