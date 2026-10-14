from pathlib import Path
exec(compile(Path('/tmp/djai-el-haraka-diagnose-handoff-20261014.py').read_text().split('full = next')[0].replace("/tmp/djai-el-haraka-phase-20261014", "/tmp/djai-el-haraka-phase-final-20261014"), '<diagnosis setup>', 'exec'))
import math
import tempfile
import numpy as np
from djai.intro_audio import assemble_prefix, fade_melody_preroll
base,effect,matching = match_intro_levels(base,effect,reference,header.samplerate)
width = len(base)-construction['final_bar_start_frame']
cue = selection['cue_source_frame']
begin = max(0,cue-width)
with sf.SoundFile(canonical) as reader:
    reader.seek(begin);preroll = reader.read(cue-begin,dtype='float32',always_2d=True)
with sf.SoundFile(stems['other']) as reader:
    reader.seek(begin);other = reader.read(cue-begin,dtype='float32',always_2d=True)
tail = min(len(preroll),max(selection['cue_selection']['vocal_pickup_frames'],math.ceil(len(preroll)/selection['beats_per_bar'])))
preroll,_ = fade_melody_preroll(preroll,other,header.samplerate,protected_tail_frames=tail)
rows = []
with tempfile.TemporaryDirectory() as folder:
    for fade in [width,round(width/4),round(width/8),round(width/16)]:
        prefix,_ = assemble_prefix(base,effect,preroll,construction['final_bar_start_frame'],base_fade_frames=fade)
        path = Path(folder)/(str(fade)+'.wav')
        sf.write(path,np.concatenate((prefix,reference)),header.samplerate,subtype='FLOAT')
        review = audit_intro_handoff(path,len(prefix))
        rows.append({'fade_frames':fade,'fade_seconds':fade/header.samplerate,'sample_peak':float(np.max(np.abs(prefix))),
                     'M':review['momentary_delta_lu'],'S':review['short_term_delta_lu'],
                     'true_peak':review['meter']['summary']['true_peak_dbfs'],'status':review['status']})
print(json.dumps(rows,indent=2))
