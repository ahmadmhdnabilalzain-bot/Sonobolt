from pathlib import Path
import sys,os,json,zipfile
root=Path('/tmp/djai-el-haraka-correction-git-v4-20261014'); previous=Path('/tmp/djai-el-haraka-correction-git-v2-20261014'); assets=Path('/tmp/djai-el-haraka-correction-assets-20261014')
os.chdir(root);sys.path.insert(0,str(root/'src'))
os.environ.update(PYTHONPATH=str(root/'src'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',PYTHONDONTWRITEBYTECODE='1',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2')
from djai.intro_preparation import prepare_intro
from djai.cache import atomic_json,file_hash
report=json.loads((previous/'VOCAL-RESULT.json').read_text())
result=prepare_intro(assets/'source.mp3',root/'natural-render',separation_path=assets/'separation.json',grid_path=assets/'grid.json',vocal_evidence_path=Path(report['result_path']))
atomic_json(root/'NATURAL-RESULT.json',result)
print(json.dumps({'preparation_status':result['preparation_status'],'cue_source_seconds':result['cue_source_frame']/44100,'cue_output_seconds':result['cue_output_frame']/44100,'first_word_delay_seconds':result['selection']['cue_selection']['onset_within_body_bar_frames']/44100,'selected_candidate_ordinal':result['selection']['selected_candidate_ordinal'],'headroom_attempts':result['construction']['candidate_level_review'],'handoff':result['handoff_levels']['status']},ensure_ascii=False),flush=True)
with zipfile.ZipFile(root/'return.zip','x',compression=zipfile.ZIP_DEFLATED,compresslevel=1) as archive:
    identities={}; paths=[root/'NATURAL-RESULT.json',*(root/'natural-render').rglob('*'),previous/'VOCAL-RESULT.json',*(previous/'natural-output').rglob('*')]
    for p in paths:
        if p.is_file():
            name=('render/' if p.is_relative_to(root) else 'voice/')+p.relative_to(root if p.is_relative_to(root) else previous).as_posix()
            identities[name]=file_hash(p);archive.write(p,name)
    # Small model metadata preserves provider manifests; weights remain installed separately.
    for p in Path('/workspaces/djai-engine/models').rglob('*.json'):
        if p.stat().st_size<1024**2 and any(x in p.parts for x in ('veracity-svd-audit','whisper-large-v3-turbo-int8')):
            name='model-metadata/'+p.relative_to('/workspaces/djai-engine/models').as_posix();identities[name]=file_hash(p);archive.write(p,name)
    archive.writestr('RETURN-HASHES.json',json.dumps(identities,indent=2))
print(json.dumps({'return_sha256':file_hash(root/'return.zip'),'return_bytes':(root/'return.zip').stat().st_size}),flush=True)
