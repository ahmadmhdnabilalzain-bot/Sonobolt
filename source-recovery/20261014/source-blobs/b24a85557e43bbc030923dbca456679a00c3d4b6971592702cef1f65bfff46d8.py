import os,sys,json,subprocess
from pathlib import Path
root=Path('/tmp/djai-el-haraka-correction-git-v4-20261014');sys.path.insert(0,str(root/'src'))
from djai.quality import loudness
from djai.cache import file_hash,atomic_json
from djai.audio import executable
import soundfile as sf
result=json.loads((root/'NATURAL-RESULT.json').read_text());full=Path(result['audio']['full']);target=root/'El Haraka de - corrected vocal entry intro.mp3'
subprocess.run([executable('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-n','-i',str(full),'-map','0:a:0','-vn','-map_metadata','-1','-c:a','libmp3lame','-b:a','320k',str(target)],check=True,timeout=180)
info=sf.info(target);levels=loudness(target,info.duration)
receipt={'status':'passed_engineering_policy' if levels['true_peak_dbfs']<=-1.1 else 'failed','sha256':file_hash(target),'source_wav_sha256':file_hash(full),'levels':levels,'professional_qualified':False}
atomic_json(root/'MP3-EXPORT.json',receipt);print(json.dumps(receipt))
