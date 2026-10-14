"""Run frozen public candidate and audit the actual saved natural-song bytes."""
from pathlib import Path
import os,sys,json,traceback,subprocess,importlib.util
root=Path('/tmp/djai-intro-combined-candidate-20261014')
prior=Path('/tmp/djai-aaliyah-intro-20261014')
os.chdir(root);sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
from djai.cache import file_hash,atomic_json
from djai.intro_preparation import prepare_intro
from djai.audio import executable
from djai.quality import loudness
import soundfile as sf
freeze=json.loads((root/'SOURCE-FREEZE.json').read_text())
assert freeze['published'] is False
assert all(file_hash(root/name)==expected for name,expected in freeze['source_files_sha256'].items())
source=prior/'source.mp3'
assert file_hash(source)=='53c648f797a75004e3ed932a22690ede1c4f02c2245fba5ae866ec6bd10b6e47'
seps=list((prior/'output/analysis').glob('*/separation.json'));assert len(seps)==1
try:
    result=prepare_intro(source,root/'aaliyah-output',separation_path=seps[0],**freeze['policies'])
    atomic_json(root/'AALIYAH-CANDIDATE-RESULT.json',result)
    if result.get('preparation_status')!='prepared_experimental':raise ValueError('Candidate refused: '+json.dumps(result.get('selection',{})))
    spec=importlib.util.spec_from_file_location('independent_gain_audit',root/'independent_audit.py')
    observer=importlib.util.module_from_spec(spec);spec.loader.exec_module(observer)
    separation=json.loads(seps[0].read_text());construction=result['construction']
    audit=observer.audit_intro(result['audio']['full'],result['audio']['intro'],separation['canonical_path'],
                              result['cue_source_frame'],construction['phrase_frames'],construction['final_bar_start_frame'],
                              body_gain_linear=result['verification']['body_gain_linear'])
    atomic_json(root/'AALIYAH-INDEPENDENT-AUDIT.json',audit)
    assert audit['technical_contract_passed'] is True,audit
    full=Path(result['audio']['full']);target=root/'Aaliyah - One In A Million - eight bar intro.mp3'
    subprocess.run([executable('ffmpeg'),'-nostdin','-hide_banner','-v','error','-xerror','-n','-protocol_whitelist','file,pipe',
                    '-i',str(full),'-map','0:a:0','-vn','-map_metadata','-1','-c:a','libmp3lame','-b:a','320k',str(target)],check=True,timeout=180)
    meter=loudness(target,sf.info(target).duration)
    export={'status':'passed_engineering_policy' if meter['true_peak_dbfs']<=-1.1 else 'failed',
            'sha256':file_hash(target),'source_wav_sha256':file_hash(full),'levels':meter,'professional_qualified':False}
    atomic_json(root/'MP3-EXPORT.json',export)
    assert export['status']=='passed_engineering_policy',export
    assert all(file_hash(root/name)==expected for name,expected in freeze['source_files_sha256'].items())
    print(json.dumps({'status':'rendered_and_independently_audited','intro_seconds':result['cue_output_frame']/44100,
                      'source_cue_seconds':result['cue_source_frame']/44100,'body_gain':result['verification']['body_gain_linear'],
                      'levels':meter,'professional_qualified':False}),flush=True)
except Exception as error:
    atomic_json(root/'AALIYAH-CANDIDATE-FAILURE.json',{'error':str(error),'type':type(error).__name__,'professional_qualified':False})
    traceback.print_exc();raise
