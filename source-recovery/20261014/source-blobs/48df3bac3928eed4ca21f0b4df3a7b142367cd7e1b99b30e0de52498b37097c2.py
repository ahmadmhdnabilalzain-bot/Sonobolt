"""Diagnostic render using observed independent metrical anchors, no manual cue."""
from pathlib import Path
import json,os,sys,subprocess,zipfile
ROOT=Path('/tmp/djai-aaliyah-intro-20261014')
os.chdir(ROOT);sys.path.insert(0,str(ROOT/'src'))
os.environ.update(PYTHONPATH=str(ROOT/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1')
from djai.intro_preparation import prepare_intro
from djai.cache import file_hash,atomic_json
from djai.audio import executable
from djai.quality import loudness
import soundfile as sf
source=ROOT/'source.mp3'
assert file_hash(source)=='53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
seps=list((ROOT/'output/analysis').glob('*/separation.json'));assert len(seps)==1
voices=[]
for p in (ROOT/'output/analysis').glob('*/intro.json'):
    r=json.loads(p.read_text())
    if r.get('status') in ('complete','estimated') and r.get('evidence_kind')=='corroborated_vocal_phrase':voices.append(p)
assert len(voices)==1
grid=ROOT/'ALLINONE-GRID-BOUND.json'
assert json.loads(grid.read_text())['status']=='estimated'
try:
    result=prepare_intro(source,ROOT/'recovered-output-v3',separation_path=seps[0],grid_path=grid,vocal_evidence_path=voices[0])
    result['diagnostic_rhythm_basis']={'report_path':str(ROOT/'ALLINONE-RHYTHM-BOUND.json'),'sha256':file_hash(ROOT/'ALLINONE-RHYTHM-BOUND.json'),
                                     'coverage_seconds':[0,90],'automatic_default_integrated':False}
    atomic_json(ROOT/'RECOVERED-RESULT.json',result)
    if result.get('preparation_status')!='prepared_experimental':raise ValueError('Recovered grid still unsupported: '+json.dumps(result.get('selection',{})))
    full=Path(result['audio']['full']);target=ROOT/'One In A Million - eight bar intro.mp3'
    subprocess.run([executable('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-n','-protocol_whitelist','file,pipe',
                    '-i',str(full),'-map','0:a:0','-vn','-map_metadata','-1','-c:a','libmp3lame','-b:a','320k',str(target)],check=True,timeout=180)
    meter=loudness(target,sf.info(target).duration)
    receipt={'status':'passed_engineering_policy' if meter['true_peak_dbfs']<=-1.1 else 'failed',
             'sha256':file_hash(target),'source_wav_sha256':file_hash(full),'levels':meter,'professional_qualified':False}
    atomic_json(ROOT/'MP3-EXPORT.json',receipt)
    assert receipt['status']=='passed_engineering_policy'
    print(json.dumps({'status':'rendered_with_independent_grid','intro_seconds':result['cue_output_frame']/44100,
                      'source_cue_seconds':result['cue_source_frame']/44100,
                      'first_word_delay_seconds':result['selection']['cue_selection']['onset_within_body_bar_frames']/44100,
                      'levels':meter,'automatic_default_integrated':False,'professional_qualified':False}),flush=True)
finally:
    files=list((ROOT/'output').rglob('*'))+list((ROOT/'recovered-output-v3').rglob('*'))
    files += [ROOT/p for p in ('RECOVERED-RESULT.json','ALLINONE-GRID.json','ALLINONE-RHYTHM.json','ALLINONE-GRID-BOUND.json','ALLINONE-RHYTHM-BOUND.json','MP3-EXPORT.json','One In A Million - eight bar intro.mp3') if (ROOT/p).exists()]
    identities={}
    with zipfile.ZipFile(ROOT/'return-recovered-v3.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
        for p in files:
            if p.is_file():
                name=p.relative_to(ROOT).as_posix();identities[name]=file_hash(p);z.write(p,name)
        z.writestr('RETURN-HASHES.json',json.dumps(identities,indent=2))
    closed={'status':'return_ready','path':str(ROOT/'return-recovered-v3.zip'),'bytes':(ROOT/'return-recovered-v3.zip').stat().st_size,
            'sha256':file_hash(ROOT/'return-recovered-v3.zip'),'returned_files':len(identities)}
    atomic_json(ROOT/'RETURN-RECOVERED-v3.json',closed);print(json.dumps(closed),flush=True)
