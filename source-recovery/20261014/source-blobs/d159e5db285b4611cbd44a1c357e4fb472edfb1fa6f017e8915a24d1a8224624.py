"""Model-free controlled probes of typed report admission; never inference proof."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import pytest
from djai.cache import atomic_json, file_hash
from djai import intro_preparation, intro_worker
root=Path.cwd()
spec=importlib.util.spec_from_file_location('intro_preparation_controls', root/'tests/test_intro_preparation.py')
controls=importlib.util.module_from_spec(spec)
spec.loader.exec_module(controls)
observations={}
with tempfile.TemporaryDirectory(prefix='djai-independent-origin-review-') as folder:
    base=Path(folder)
    mp=pytest.MonkeyPatch()
    try:
        source, owned, result, voice_path, word_path=controls.typed_vocal_reports(base,mp)
        mp.undo()
        actual_voice,actual_words,_,_,backend=intro_worker.installed_vocal_entry_models()
        result['models']={'voice':actual_voice,'words':actual_words}
        for path in (voice_path,word_path):
            report=json.loads(path.read_text())
            key='voice' if path==voice_path else 'words'
            report['model']=actual_voice if key=='voice' else actual_words
            if key=='words': report['backend']=backend
            atomic_json(path,report)
            result['reports'][key]['sha256']=file_hash(path)
            result['evidence_exports_sha256'][str(path)]=file_hash(path)
        intro_preparation.verify_vocal_entry_evidence_publication(result,owned,source)
        observations['typed_fixture_with_actual_installed_manifests']='accepted; synthetic decoded words/scores, actual pinned manifests, no inference'
        request_path=owned/'job.json'
        request={'mode':'vocal_evidence','source_sha256':file_hash(source),'source':str(source),'destination':str(owned)}
        atomic_json(request_path,request)
        invented={'nonexistent-worker.py':'0'*64}
        result.update(result_path=str(owned/'intro.json'),supervision={
            'cleanup_complete':True,'request_sha256':file_hash(request_path),'implementation_hashes':invented})
        atomic_json(owned/'intro.json',result)
        atomic_json(owned/'job-status.json',{'status':'complete','cleanup_complete':True,
            'source_sha256':file_hash(source),'result_sha256':file_hash(owned/'intro.json'),
            'request_sha256':file_hash(request_path),'implementation_hashes':invented})
        src,canonical,stems,grid,info,dependencies=intro_preparation._inputs(
            source,base/'separation.json',base/'grid.json')
        try:
            accepted=intro_preparation._vocal_entry_input(owned/'intro.json',src,canonical,stems,info,dependencies)
            observations['invented_origin_without_worker_or_process']='accepted' if accepted else 'refused'
        except ValueError as error:
            observations['invented_origin_without_worker_or_process']={'status':'refused','reason':str(error)}
        for path in (voice_path,word_path):
            report=json.loads(path.read_text())
            report['source_timeline']['frames']*=2
            report['source_timeline']['sample_rate_hz']*=2
            report['source_timeline']['channels']=1
            atomic_json(path,report)
            key='voice' if path==voice_path else 'words'
            result['reports'][key]['sha256']=file_hash(path)
            result['evidence_exports_sha256'][str(path)]=file_hash(path)
        try:
            intro_preparation.verify_vocal_entry_evidence_publication(result,owned,source)
            observations['same_duration_wrong_native_frame_rate_channels']='accepted'
        except ValueError as error:
            observations['same_duration_wrong_native_frame_rate_channels']={'status':'refused','reason':str(error)}
    finally:
        mp.undo()
output=root/'.runtime/vocal-cue-fix-20261014/independent-origin-probe-result.json'
output.parent.mkdir(parents=True,exist_ok=True)
atomic_json(output,{'head': 'e0cf390eaeb8eb87e571f1cffc18f0a6971d2daa',
    'intro_preparation_sha256':file_hash(root/'src/djai/intro_preparation.py'),
    'scope':'synthetic validator negative controls with actual installed manifests; no model inference or audio acceptance',
    'observations':observations})
print(json.dumps(observations))
