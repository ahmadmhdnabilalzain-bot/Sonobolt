"""Actual automatic producer/customer/worker/parent route; explicit signal facade."""
import importlib.util
import sys
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_linked_producer_fixture', HERE/'harness.py')
f = importlib.util.module_from_spec(spec); sys.modules[spec.name] = f; spec.loader.exec_module(f)
case, parent = f.connected.case, f.connected.parent


@pytest.fixture
def product(parent, tmp_path, monkeypatch):
    return f.ProductCase(parent, tmp_path, monkeypatch)


def linked_maps(product, result):
    assert result['status'] == 'complete', result.get('error')
    assert len(product.calls) == 2 and len(result['map_paths']) == 2
    assert product.renders, 'Real automatic/core/planner must reach rendering.'
    for path in result['map_paths']:
        report = f.read(path)
        assert report['processing'].get('linked_evidence_policy') == 'linked-product-evidence-v1'
        assert report['analysis']['sources'].get('source_view_schema') == 'linked-sources-v1'
        assert 'runtime' not in report['analysis']['sources']
        assert 'isolated_execution' not in report['analysis']['sources']
        assert report['analysis']['sources']['separation_accuracy_verified'] is False
        assert report['analysis']['sources']['outside_model_band'] == 'unknown'
        assert Path(path).stat().st_size < 16*1024**2
        branch = f.branches(report)['stems']
        assert 'isolated_selection' not in branch['selection']
        assert 'local_assets' not in branch['selection']
        assert branch['selection']['selection_reference'] == report['analysis']['sources']['selection_reference']
        assert branch.get('publication_reference'), 'The original adapter/native closure must remain bound through a compact publication reference.'
    for path, call in zip(result['map_paths'],product.calls):
        view=f.read(path)['analysis']['sources']
        assert view['artifact_reference']['path']==call['result']['result_path']
        assert f.read(view['artifact_reference']['path'])==call['result']
    return result


def test_actual_automatic_adapter_projects_before_customer_capture(product):
    result = linked_maps(product, product.run())
    assert f.read(result['manifest_path']) == result
    assert result['render']['frames'] == 110250
    assert len(product.context._closures) == 2
    assert all(row['closure']['dependency_indexes'] for row in result['automatic_analysis'])
    assert len({id(call['context']) for call in product.calls}) == 1
    # Downstream numerical fixture receives complete original stems; reference
    # attachment must not rewrite the persisted worker's source/dependency record.
    assert len(product.sections) == 2
    for section, call in zip(product.sections, product.calls):
        assert section['separation'] == call['result']


def test_admitted_synthetic_original_route_reaches_boundaries_control(product):
    result=product.run()
    assert result['status']=='complete',result.get('error')
    assert len(product.calls)==2 and len(product.sections)==2 and product.renders
    assert len(product.context._closures)==2 and len(result['map_paths'])==2
    assert f.read(result['manifest_path'])==result
    assert result['render']['frames']==110250


def test_actual_private_worker_serialization_reaches_actual_parent_reader(product, monkeypatch, capsys):
    launch = {'paths':[str(path) for path in product.sources], 'duration_seconds':2.5,
              'instructions':None, 'output_root':str(product.root/'product-output')}
    # Only parent process-launch authority is controlled here. Actual main,
    # context, core, producer, serializers and parent publication validators run.
    monkeypatch.setattr(product.execution.ExecutionContext, 'from_launch',
                        classmethod(lambda cls, path, sha: (product.context, launch)))
    assert product.worker.main(['--launch',str(product.root/'controlled-launch.json'),'--sha256','a'*64]) == 0
    raw = capsys.readouterr().out.encode('utf-8'); value = linked_maps(product, json.loads(raw))
    assert len(raw) <= 2*1024**2
    stdout = product.root/'controlled-worker-stdout.json'; stdout.write_bytes(raw)
    owner = f.parent_controller(product, stdout)
    assert owner._result(0) == 'complete'
    assert owner._pending_linked_closures
    assert owner._pending_completion['output_sha256'] == value['render']['output_sha256']


@pytest.mark.parametrize('phase',['later-source','render','complete'])
def test_created_index_mutation_rejects_actual_customer_publication(product, phase):
    reached = []
    def damage():
        assert product.calls and product.context._closures
        original = product.context._closures[0]
        assert original.get('linked_evidence_policy') == 'linked-product-evidence-v1', 'Producer must create linked authority before this mutation.'
        reference = original['dependency_indexes'][0]
        index = f.read(reference['path']); path = Path(index['chunks'][-1]['path'])
        path.write_bytes(path.read_bytes()+b' '); reached.append(str(path))
    if phase == 'later-source':
        product.on_baseline = lambda path: damage() if Path(path) == product.sources[1] else None
    elif phase == 'render': product.on_render = lambda result: damage()
    else: product.on_complete = lambda state: damage()
    result = product.run()
    assert reached, 'The actual created linked index must precede the mutation.'
    assert result['status'] == 'failed'
    assert any(word in result['error']['message'].lower() for word in ('linked','index','dependenc','authority'))
    assert not list(Path(result['output_directory']).rglob('mix.wav'))
    if phase != 'later-source': assert result['output_cleanup']['status'] == 'removed'


def test_parent_rejects_changed_created_link_after_worker_return(product):
    result = linked_maps(product, product.run())
    stdout = product.root/'returned.json'; stdout.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
    owner = f.parent_controller(product, stdout)
    assert owner._result(0) == 'complete', 'Unchanged real parent admission must precede damage.'
    reference = product.context._closures[-1]['dependency_indexes'][-1]
    index = f.read(reference['path']); target = Path(index['chunks'][-1]['path'])
    target.write_bytes(target.read_bytes()+b'!')
    with pytest.raises(Exception,match='[Ll]ink|[Ii]ndex|[Dd]ependen|[Aa]uthor'):
        owner._verify_context_publication(result,Path(result['manifest_path']))


def test_context_free_original_customer_default_remains_compatible(product):
    result = product.run(supervised=False)
    assert result['status'] == 'complete', result.get('error')
    assert f.read(result['manifest_path']) == result
    assert not product.calls and not product.analyses and not product.sections
    assert 'automatic_analysis' not in result
