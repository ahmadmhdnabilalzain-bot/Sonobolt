import json
from pathlib import Path
import sys
import soundfile as sf
root = Path('/tmp/djai-el-haraka-phase-20261014')
sys.path.insert(0,str(root/'src'))
from djai.intro_preparation import audit_intro_handoff, _inputs, match_intro_levels
from djai.intro_selection import select_intro
from djai.intro_audio import make_intro
previous = Path('/tmp/djai-el-haraka-intro-20261014')
sep = next((previous/'output/analysis').rglob('separation.json'))
source,canonical,stems,grid,header,deps = _inputs(previous/'source.mp3',sep,root/'grid.json')
selection = select_intro(stems,grid,cue_policy='first_vocal')
start,end = selection['source_start_frame'],selection['source_end_frame']
passages = {}
for name,path in stems.items():
    with sf.SoundFile(path) as reader:
        reader.seek(start)
        passages[name] = reader.read(end-start,dtype='float32',always_2d=True)
base,effect,construction = make_intro(passages['drums'],passages['bass'],passages['other'],
                                     header.samplerate,selection['bar_offsets_frames'])
with sf.SoundFile(canonical) as reader:
    reader.seek(selection['cue_source_frame'])
    reference = reader.read(len(base)//2,dtype='float32',always_2d=True)
_,_,matching = match_intro_levels(base,effect,reference,header.samplerate)
full = next((root/'output').rglob('prepared-song.wav'))
intro = full.parent/'intro.wav'
report = audit_intro_handoff(full,sf.info(intro).frames)
print(json.dumps({'selection':selection,'matching':matching,
                  'handoff':{k:v for k,v in report.items() if k!='meter'},
                  'output_levels':report['meter']['summary']},indent=2))
