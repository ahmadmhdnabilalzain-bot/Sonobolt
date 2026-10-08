"""No real worker retry: current v3 readiness must defer within original grant."""
import importlib.util
import sys
from pathlib import Path

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_linked_admission_fixture',HERE/'harness.py')
f=importlib.util.module_from_spec(spec);sys.modules[spec.name]=f;spec.loader.exec_module(f)
case,parent=f.connected.case,f.connected.parent


@pytest.fixture
def product(parent,tmp_path,monkeypatch):
    return f.ProductCase(parent,tmp_path,monkeypatch)


@pytest.mark.parametrize('track_count',[2,20])
def test_current_unqualified_v3_defers_before_any_isolated_launch(product,track_count):
    product.adapter.STEM_READINESS={'readiness_schema':'stem-startup-readiness-v1',
        'status':'unqualified', 'minimum_startup_seconds':None,
        'runtime_manifest_sha256':product.adapter.RUNTIME_MANIFEST_PIN[1],
        'observed_inner_pre_final_seconds':317.067027503,
        'scope':'One observed PJS inner marker; full cold return unqualified.'}
    report=product.automatic.analyze_automatic(product.sources[0],output_root=product.root/'deferred',
        budget=product.context.analysis_budget(),remaining_tracks=track_count-1,
        adapters=product.context.analysis_adapters())
    states=f.branches(report)
    assert not product.calls, 'Current unqualified cold profile must not start inside 62.5/4-second grants.'
    assert not product.sections
    assert states['stems']['status']=='deferred_budget'
    assert 'qualif' in states['stems']['reason'].lower()
    assert states['sections']['status']=='dependency_unavailable'
    assert 'sources' not in report['analysis']
    assert report['processing']['full_music_understanding'] is False
    assert product.context.analysis_budget().deadline==700.


def test_discovery_cost_cannot_reset_original_synthetic_startup_grant(product,monkeypatch):
    product.adapter.STEM_READINESS={'readiness_schema':'stem-startup-readiness-v1',
        'status':'synthetic_admitted_boundary','minimum_startup_seconds':50.,
        'runtime_manifest_sha256':None,'scope':'Controlled admission predicate, not real qualification.'}
    adapters=product.context.analysis_adapters();original=adapters.discover;reached=[]
    def discovery(branch):
        answer=original(branch)
        if branch.name=='stems': product.parent.clock+=80.;reached.append(branch.name)
        return answer
    monkeypatch.setattr(adapters,'discover',discovery)
    report=product.automatic.analyze_automatic(product.sources[0],output_root=product.root/'spent',
        budget=product.context.analysis_budget(),remaining_tracks=1,adapters=adapters)
    assert reached==['stems']
    assert not product.calls,'The post-discovery grant is below the declared synthetic startup need.'
    assert f.branches(report)['stems']['status']=='deferred_budget'
    assert product.parent.clock==180. and product.context.deadline==700.
