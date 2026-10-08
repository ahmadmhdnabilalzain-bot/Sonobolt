"""Real private capture/context/customer-core consumers must resolve linked leaves.

No subject helper is called before the real consumer. Independent expected index
fixtures prevent NotImplementedError from masking the existing connected gap.
"""
import importlib.util
import json
from pathlib import Path
import wave

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_linked_consumer_fixture',HERE/'harness.py')
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)


@pytest.fixture
def consumers(tmp_path):
    return f.private_consumers(tmp_path)


def test_actual_capture_retains_and_resolves_linked_collection_contract(consumers,tmp_path):
    automatic,context,core,controller=consumers
    c=f.fixture(tmp_path/'job');report=f.saved_map(c,c['root'],automatic)
    closure=automatic.capture_dependency_closure(report,source_path=c['source'],owned_root=c['root'])
    assert closure.get('dependency_indexes')==[c['index_ref']], 'Real capture must not silently ignore linked dependency authority.'


def test_actual_context_rejects_changed_last_linked_leaf(consumers,tmp_path):
    automatic,context,core,controller=consumers
    c=f.fixture(tmp_path/'job');report=f.saved_map(c,c['root'],automatic)
    ctx=context.ExecutionContext(started_monotonic=1.,deadline_monotonic=601.,supervisor_guard=lambda:None,clock=lambda:1.)
    ctx.retain_analysis(report,source_path=c['source'],owned_root=c['root'])
    # Input/mapping must complete before this damage. Old inline-only context
    # ignores every indexed leaf while still returning a purported file proof.
    target=Path(c['rows'][-1]['path']);raw=target.read_bytes();target.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    with pytest.raises(Exception,match='[Cc]hang|[Ii]dent|[Dd]ependen|[Aa]uthor'):
        ctx.verify_dependencies()


def test_actual_controller_rejects_changed_indexed_leaf_after_canonical_copy(consumers,tmp_path):
    automatic,context,core,controller=consumers
    owned=tmp_path/'job';c=f.fixture(owned);report=f.saved_map(c,c['root'],automatic)
    closure=automatic.capture_dependency_closure(report,source_path=c['source'],owned_root=owned)
    marker={'policy_version':controller.EXECUTION_POLICY,'canonical_maps':[],'planning':None}
    value={'status':'unsupported','execution':marker,'automatic_analysis':[],'map_paths':[]}
    source={'path':str(c['source']),'sha256':c['source_sha256']}
    for i in range(2):
        track=f'track-{i+1:03d}';copy=f.write(owned/'maps'/(track+'.json'),report)
        marker['canonical_maps'].append({'track_id':track,'path':copy['path'],'sha256':copy['sha256'],
            'semantic_sha256':copy['semantic_sha256'],'automatic_map_path':closure['map_path'],
            'automatic_map_sha256':next(row['sha256'] for row in closure['dependencies'] if row['role']=='automatic_map')})
        value['automatic_analysis'].append({'track_id':track,'closure':closure})
        value['map_paths'].append(copy['path'])
    owner=controller.MixController.__new__(controller.MixController);owner._sources=[source,source]
    owner._state={};owner._inventory=[]
    # Genuine canonical copy and old authority checks must pass first.
    owner._verify_context_publication(value,owned/'result.json')
    target=Path(c['rows'][-1]['path']);target.write_bytes(target.read_bytes()+b'!')
    with pytest.raises(Exception,match='[Cc]hang|[Ii]dent|[Dd]ependen|[Aa]uthor'):
        owner._verify_context_publication(value,owned/'result.json')


@pytest.mark.parametrize('damage',[False,True])
def test_actual_customer_core_never_publishes_output_after_linked_leaf_changes(consumers,tmp_path,monkeypatch,damage):
    automatic,context,core,controller=consumers
    inputs=[f.fixture(tmp_path/f'input-{i}',number=1)['source'] for i in range(2)]
    evidence=[];reached={'render':False,'damage':False}
    def analysis(path,*,output_root,**kwargs):
        c=f.fixture(Path(output_root)/('controlled-'+str(len(evidence))),source_path=path)
        evidence.append(c)
        return f.saved_map(c,c['root'],automatic)
    monkeypatch.setattr(core,'analyze_automatic',analysis)
    def render(plan,destination):
        from djai.scheduled_render import _validate_plan
        from djai.technique_controls import POLICY
        target,tracks,edges,fades,controls=_validate_plan(plan)
        assert target==plan['target_frames'] and len(tracks)==2
        reached['render']=True;destination=Path(destination);destination.mkdir(parents=True)
        output=destination/'mix.wav'
        with wave.open(str(output),'wb') as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100);w.writeframes(b'\0'*(plan['target_frames']*4))
        result={'status':'complete','path':str(output.resolve()),'frames':target,
                'sample_rate_hz':44100,'plan_sha256':f.digest(plan),'output_sha256':f.reference_bytes(output),
                'transitions':edges,'effect_execution_policy':POLICY,
                'effect_automation':[{**control,'prepared_return_sha256':'a'*64} for control in controls]}
        if damage:
            changed=Path(evidence[0]['rows'][-1]['path'])
            changed.write_bytes(changed.read_bytes()+b'!');reached['damage']=True
        return result
    monkeypatch.setattr(core,'render_scheduled_plan',render)
    ctx=context.ExecutionContext(started_monotonic=1.,deadline_monotonic=601.,supervisor_guard=lambda:None,clock=lambda:1.)
    result=core.create_mix(inputs,duration_seconds=2.5,output_root=tmp_path/'output',execution_context=ctx)
    assert reached['render'], 'Real planner/control validator/core must reach the numerical render boundary.'
    if damage:
        assert reached['damage']
        assert result['status']=='failed', 'A changed earlier indexed authority cannot leave a completed customer mix.'
        message=result['error']['message'].lower()
        assert any(term in message for term in ('linked','index','dependenc')), message
        assert result['output_cleanup']['status']=='removed'
        assert not list(Path(result['output_directory']).rglob('mix.wav'))
    else:
        assert not reached['damage']
        assert result['status']=='complete', result.get('error')
        assert json.loads(Path(result['manifest_path']).read_bytes())==result
        assert len(result['map_paths'])==2 and result['render']['frames']==110250
        assert Path(result['render']['path']).is_file()
        assert f.reference_bytes(Path(result['render']['path']))==result['render']['output_sha256']


def test_actual_parent_reader_small_twenty_track_reference_envelope_control(consumers,tmp_path):
    automatic,context,core,controller=consumers
    c=f.fixture(tmp_path/'job')
    value={'status':'complete','linked_evidence_policy':'linked-product-evidence-v1',
           'track_graphs':[{'track_id':f'track-{i+1:03d}','source_sha256':c['source_sha256'],
                           'dependency_index_reference':c['index_ref']} for i in range(20)]}
    path=tmp_path/'envelope.json';f.write(path,value)
    assert path.stat().st_size<2*1024**2
    assert controller._read_json(path)==value
