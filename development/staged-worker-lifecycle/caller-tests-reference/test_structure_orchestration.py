from pathlib import Path
import pytest
from djai import structure, separation


def test_structure_propagates_explicit_context_without_reseparation(monkeypatch,tmp_path):
    seen={}
    monkeypatch.setattr(structure,'probe',lambda p:{'duration_seconds':200})
    monkeypatch.setattr(structure,'installed_structure_model',lambda:{'sha256':'a'})
    def worker(path, output, **kwargs):
        seen.update(kwargs)
        return {'result_path':str(tmp_path/'structure.json'),'resources':{}}
    monkeypatch.setattr(structure,'run_worker',worker)
    result=structure.analyze_structure(tmp_path/'source.wav',tmp_path,separation_path=tmp_path/'separation.json',window_seconds=60)
    assert seen['parameters']['window_seconds']==60
    assert seen['module']=='djai.structure_worker'
    assert result['separation_resources'] is None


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
