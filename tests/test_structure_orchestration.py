from pathlib import Path
import hashlib
import json
import pytest
from djai import structure, separation


def test_structure_propagates_explicit_context_without_reseparation(monkeypatch,tmp_path):
    seen={}
    monkeypatch.setattr(structure,'probe',lambda p:{'duration_seconds':200})
    monkeypatch.setattr(structure,'installed_structure_model',lambda:{'sha256':'a'})
    source=tmp_path/'source.wav'
    source.write_bytes(b'synthetic source identity; decoder is substituted')
    identity=hashlib.sha256(source.read_bytes()).hexdigest()
    def worker(path, output, **kwargs):
        seen.update(kwargs)
        folder=tmp_path/'worker';folder.mkdir()
        result_path=folder/'structure.json'
        result={'status':'complete','source_sha256':identity,
                'result_path':str(result_path),'resources':{},
                'supervision':{'cleanup_complete':True}}
        result_path.write_text(json.dumps(result),encoding='utf-8')
        (folder/'job-status.json').write_text(json.dumps({
            'status':'complete','cleanup_complete':True,
            'result_sha256':hashlib.sha256(result_path.read_bytes()).hexdigest()}),encoding='utf-8')
        return result
    monkeypatch.setattr(structure,'run_worker',worker)
    result=structure.analyze_structure(source,tmp_path,separation_path=tmp_path/'separation.json',window_seconds=60)
    assert seen['parameters']['window_seconds']==60
    assert seen['module']=='djai.structure_worker'
    assert result['separation_resources'] is None
    assert Path(result['result_path'])!=Path(result['supervised_worker_artifact']['path'])


@pytest.mark.parametrize('window',[0,29,181,float('nan'),float('inf')])
def test_bad_context_rejected_before_source_access(window):
    with pytest.raises(ValueError,match='window'):
        structure.analyze_structure(Path('absent'),Path('absent'),window_seconds=window)


def test_htdemucs_dispatch_is_explicit_and_bounded(monkeypatch,tmp_path):
    from djai import htdemucs_model
    monkeypatch.setattr(htdemucs_model,'installed_htdemucs',lambda:{'name':'test'})
    seen={}
    def worker(path,root,**kwargs):
        seen.update(kwargs)
        return {'status':'complete'}
    monkeypatch.setattr(separation,'run_worker',worker)
    separation.separate(tmp_path/'source',tmp_path,model='htdemucs',memory_mib=2048,timeout_seconds=60)
    assert seen['module']=='djai.htdemucs_worker'
    assert seen['memory_mib']==2048
    assert seen['timeout_seconds']==60
    assert seen['parameters']=={'overlap':.25}
