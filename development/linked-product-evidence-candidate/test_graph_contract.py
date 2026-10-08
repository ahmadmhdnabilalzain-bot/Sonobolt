"""Bounded graph/projection contracts; no decoded audio or numerical model."""
from copy import deepcopy
import importlib.util
import json
import os
from pathlib import Path

import pytest

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('_linked_graph_fixture',HERE/'harness.py')
f=importlib.util.module_from_spec(spec);spec.loader.exec_module(f)


@pytest.fixture
def item(tmp_path):
    return f.fixture(tmp_path/'owned')


def test_original_metadata_fixture_is_finite_and_unchanged_control(item):
    assert f.reference(Path(item['artifact_ref']['path']))==item['artifact_ref']
    assert item['record']['canonical_frames']==88200
    assert len(item['rows'])==37
    assert item['record']['outside_model_band']=='unknown'


def test_index_retains_every_original_row_order_and_full_collection_identity(item):
    original=f.digest(item['rows'])
    ref=f.subject.publish_dependency_index(iter(item['rows']),item['root']/'published',maximum_chunk_bytes=1024)
    assert list(f.subject.read_dependency_rows(ref,owned_root=item['root']))==item['rows']
    saved=json.loads(Path(ref['path']).read_bytes())
    assert saved['row_count']==len(item['rows']) and saved['rows_sha256']==original
    assert len(saved['chunks'])>1 and all(row['bytes']<=1024 for row in saved['chunks'])
    assert f.digest(item['rows'])==original


@pytest.mark.parametrize('damage',['missing','reorder','duplicate','last-byte'])
def test_index_never_accepts_missing_reordered_duplicated_or_changed_chunks(item,damage):
    ref=f.subject.publish_dependency_index(item['rows'],item['root']/'published',maximum_chunk_bytes=1024)
    index=json.loads(Path(ref['path']).read_bytes())
    if damage=='last-byte':
        target=Path(index['chunks'][-1]['path']);raw=target.read_bytes();target.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    elif damage=='missing':Path(index['chunks'][-1]['path']).unlink()
    else:
        if damage=='reorder':index['chunks'].reverse()
        else:index['chunks'].append(index['chunks'][-1])
        ref=f.write(Path(ref['path']),index)
    with pytest.raises(ValueError):list(f.subject.read_dependency_rows(ref,owned_root=item['root']))


def test_index_contradictory_same_path_cannot_be_rebased(item):
    changed={**item['rows'][0],'sha256':'f'*64}
    with pytest.raises(ValueError):
        f.subject.publish_dependency_index([*item['rows'],changed],item['root']/'published')


def test_projection_keeps_geometry_gain_upper_band_and_exact_original(item):
    ref=item['artifact_ref'];original=Path(ref['path']).read_bytes()
    view=f.subject.project_source_view(ref['path'],selection_reference=item['selection_ref'],owned_root=item['root'])
    assert view['source_sha256']==item['source_sha256']
    for name in ['source_geometry','duration_seconds','canonical_frames','canonical_path','canonical_sha256','stems','configuration','model','outside_model_band']:
        assert view[name]==item['record'][name]
    assert view['artifact_reference']==ref
    assert view['selection_reference']==item['selection_ref']
    assert 'runtime' not in view and 'isolated_execution' not in view
    assert len(json.dumps(view,ensure_ascii=False).encode())<32*1024
    f.subject.verify_source_view(view,owned_root=item['root'],expected_source_sha256=item['source_sha256'])
    assert Path(ref['path']).read_bytes()==original


@pytest.mark.parametrize('damage',['source','frames','stem','gain','upper-band','artifact','foreign-selection'])
def test_projection_cannot_invent_or_silently_downgrade_original_evidence(item,damage):
    view=f.subject.project_source_view(item['artifact_ref']['path'],selection_reference=item['selection_ref'],owned_root=item['root'])
    if damage=='source':view['source_sha256']='f'*64
    elif damage=='frames':view['canonical_frames']-=1
    elif damage=='stem':view['stems'][0]['sha256']='f'*64
    elif damage=='gain':view['configuration']['independent_normalization']=True
    elif damage=='upper-band':view['outside_model_band']='verified_absent'
    elif damage=='artifact':Path(item['artifact_ref']['path']).write_bytes(Path(item['artifact_ref']['path']).read_bytes()+b' ')
    else:
        other=deepcopy(item['selection']);other['model']['sha256']='f'*64
        view['selection_reference']=f.write(item['root']/'foreign.json',other)
    with pytest.raises(ValueError):
        f.subject.verify_source_view(view,owned_root=item['root'],expected_source_sha256=item['source_sha256'])


def test_twenty_track_envelope_shares_originals_without_omitting_track_occurrences(item):
    view=f.subject.project_source_view(item['artifact_ref']['path'],selection_reference=item['selection_ref'],owned_root=item['root'])
    viewref=f.write(item['root']/'view.json',view)
    index=f.subject.publish_dependency_index(item['rows'],item['root']/'published')
    # Repeated upload of the same file is valid: identities repeat but upload
    # occurrences and their unique track IDs must not disappear in deduplication.
    tracks=[{'track_id':f'track-{i+1:03d}','source_sha256':item['source_sha256'],
             'source_view_reference':viewref,'dependency_index_reference':index} for i in range(20)]
    expected=[row['track_id'] for row in tracks]
    ref=f.subject.publish_job_evidence(tracks,item['root']/'job',shared_selection_reference=item['selection_ref'])
    assert Path(ref['path']).stat().st_size<=2*1024**2
    result=f.subject.verify_job_evidence(ref,owned_root=item['root'],expected_track_ids=expected)
    assert result['track_ids']==expected and result['shared_selection_reference']==item['selection_ref']
    assert result['dependency_rows_verified']==20*len(item['rows'])


@pytest.mark.skipif(os.environ.get('DJAI_LINKED_GENUINE_METADATA')!='1',reason='Exact owned ignored metadata opt-in; no media/model')
def test_genuine_20286_asset_and_ten_megabyte_record_projection_is_lossless(tmp_path):
    # The original receipts remain ignored and unchanged. This is replay of
    # metadata fields, not another native-supervision or leaf-byte qualification.
    base=f.ROOT/'.runtime/cloud-reports'
    request=base/'spleeter-stem-v3-first-request.json'
    artifact=base/'spleeter-stem-v3-first-separation.json'
    import hashlib
    assert (request.stat().st_size,hashlib.sha256(request.read_bytes()).hexdigest())==(10158242,'1812632e30577e78dc78cf35fd6c912ba36f90d138f81a5f62066bac07b8eefc')
    assert (artifact.stat().st_size,hashlib.sha256(artifact.read_bytes()).hexdigest())==(10011681,'c7e5ea9e7458cdd9aa025adeb3af15e85670ecf8ddd8dbd4a0830d20f44dd662')
    selected=json.loads(request.read_bytes())['selection']
    record=json.loads(artifact.read_bytes())
    assert len(selected['local_assets'])==20286
    selectionref=f.write(tmp_path/'original-selection.json',selected)
    # Retain a byte-identical physical metadata copy in this owned test folder.
    target=tmp_path/'original-separation.json';target.write_bytes(artifact.read_bytes())
    original=f.reference(target)
    view=f.subject.project_source_view(target,selection_reference=selectionref,owned_root=tmp_path)
    f.subject.verify_source_view(view,owned_root=tmp_path,expected_source_sha256=record['source_sha256'])
    assert view['source_geometry']==record['source_geometry'] and view['stems']==record['stems']
    assert view['artifact_reference']==original and f.reference(target)==original
    ref=f.subject.publish_dependency_index(iter(selected['local_assets']),tmp_path/'index')
    returned=f.subject.read_dependency_rows(ref,owned_root=tmp_path)
    count=0
    for wanted,actual in zip(selected['local_assets'],returned,strict=True):
        assert actual==wanted;count+=1
    assert count==20286 and Path(ref['path']).stat().st_size<16*1024**2
    assert len(json.dumps({'analysis':{'sources':view},'processing':{'selection_reference':selectionref,'dependency_indexes':[ref]}},ensure_ascii=False,indent=2).encode())<16*1024**2
