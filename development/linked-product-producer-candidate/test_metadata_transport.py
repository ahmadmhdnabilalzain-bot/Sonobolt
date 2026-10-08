"""Exact owned metadata replay; no foreign leaf or actual music execution."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path

import pytest

HERE=Path(__file__).resolve().parent
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

producer=load('_metadata_producer_subject',HERE/'producer_contract.py')
linked=load('_metadata_original_linked',HERE/'linked_evidence.py')
worker=load('djai._linked_metadata_serializer',HERE/'mix_job_worker.py')
ROOT=HERE.parents[1]


@pytest.fixture
def originals(tmp_path):
    base=ROOT/'.runtime/cloud-reports'
    names={'request':('spleeter-stem-v3-first-request.json',10158242,'1812632e30577e78dc78cf35fd6c912ba36f90d138f81a5f62066bac07b8eefc'),
           'artifact':('spleeter-stem-v3-first-separation.json',10011681,'c7e5ea9e7458cdd9aa025adeb3af15e85670ecf8ddd8dbd4a0830d20f44dd662')}
    frozen={}
    for key,(name,size,sha) in names.items():
        path=base/name;raw=path.read_bytes()
        assert len(raw)==size and hashlib.sha256(raw).hexdigest()==sha
        frozen[key]=(path,sha)
    with frozen['request'][0].open('rb') as stream:selected=json.load(stream)['selection']
    target=tmp_path/'original-separation.json';target.write_bytes(frozen['artifact'][0].read_bytes())
    with target.open('rb') as stream:record=json.load(stream)
    yield selected,record,target
    for path,sha in frozen.values():assert hashlib.sha256(path.read_bytes()).hexdigest()==sha
    assert hashlib.sha256(target.read_bytes()).hexdigest()==names['artifact'][2]


@pytest.mark.skipif(os.environ.get('DJAI_LINKED_GENUINE_METADATA')!='1',reason='Exact ignored owned metadata opt-in; no recording/model/foreign leaves')
@pytest.mark.parametrize('track_count',[2,20])
def test_genuine_metadata_attachment_and_private_serialization_stays_lossless(originals,tmp_path,monkeypatch,capsys,track_count):
    selected,record,target=originals
    assert len(selected['local_assets'])==20286
    # This API is the same producer attachment seam used by the admitted small
    # actual automatic route. The historical original has foreign paths; this
    # replay asserts metadata correspondence, not another native publication.
    links=producer.publish_selection_links(selected,tmp_path/'links')
    report={'schema_version':'0.2.0','source':{'sha256':record['source_sha256'],
        'duration_seconds':record['duration_seconds']},
        'analysis':{'rhythm':{'status':'unavailable','bpm':None,'beats_seconds':[]},'structure':{'boundary_candidates':[],
        'repetition':{'pairs':[]}},'timbre':{'frames':[]}},
        'processing':{'implementation_fingerprint':'d'*64},'warnings':[],'capabilities':[],'evidence':[]}
    actual=producer.attach_linked_source(report,target,selection_links=links,owned_root=tmp_path)
    view=actual['analysis']['sources']
    linked.verify_source_view(view,owned_root=tmp_path,expected_source_sha256=record['source_sha256'])
    assert view['source_geometry']==record['source_geometry'] and view['stems']==record['stems']
    assert view['duration_seconds']==record['duration_seconds']
    assert actual['processing']['linked_evidence_policy']=='linked-product-evidence-v1'
    assert len(json.dumps(actual,ensure_ascii=False,allow_nan=False).encode())<16*1024**2
    rows=linked.read_dependency_rows(links['dependency_index_reference'],owned_root=tmp_path)
    assert sum(1 for wanted,found in zip(selected['local_assets'],rows,strict=True) if wanted==found)==20286
    viewpath=tmp_path/'view.json';viewpath.write_text(json.dumps(view,ensure_ascii=False,allow_nan=False),encoding='utf-8')
    viewref=linked._raw_json(viewpath,owned_root=tmp_path)[1]
    graphs=[{'track_id':f'track-{i+1:03d}','source_sha256':record['source_sha256'],
        'source_view_reference':viewref,'dependency_index_reference':links['dependency_index_reference']} for i in range(track_count)]
    graphref=linked.publish_job_evidence(graphs,tmp_path/'job',shared_selection_reference=links['selection_reference'])
    intended={'status':'complete','verification_scope':'historical_metadata_serialization_only',
              'source_audio_read':False,'current_native_producer_verified':False,
              'job_evidence_reference':graphref,'uploaded_occurrences':track_count}
    # Actual worker main and JSON stdout, with the process-launch/core boundary
    # explicitly replaced for this scaling case. The separate small test runs
    # genuine core and full parent admission; this is not a twenty-track mix.
    from djai import mix_execution
    monkeypatch.setattr(mix_execution.ExecutionContext,'from_launch',
        classmethod(lambda cls,path,sha:(None,{'paths':[],'duration_seconds':0.,'instructions':None,'output_root':str(tmp_path)})))
    monkeypatch.setattr(worker,'create_mix',lambda *args,**kwargs:intended)
    assert worker.main(['--launch',str(tmp_path/'controlled.json'),'--sha256','a'*64])==0
    raw=capsys.readouterr().out.encode('utf-8');assert len(raw)<=2*1024**2
    output=tmp_path/'transport.json';output.write_bytes(raw)
    from djai.mix_controller import _read_json
    value=_read_json(output);assert value==intended
    resolved=linked.verify_job_evidence(value['job_evidence_reference'],owned_root=tmp_path,
        expected_track_ids=[row['track_id'] for row in graphs])
    assert resolved['track_ids']==[row['track_id'] for row in graphs]
    assert resolved['dependency_rows_verified']==track_count*20286
    assert resolved['physical_leaf_bytes_verified'] is False
