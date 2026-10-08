"""Admission of authentic frozen metadata without numerical or model imports.

Semantic negatives deliberately reissue their outer fixture hashes; they must
still fail the internal source/request/result/closure contracts. No audio or
runtime asset is copied, opened or simulated by this metadata-only gate.
"""
import ast
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
SPEC=importlib.util.spec_from_file_location('_v3_forward_admission',HERE/'stem_admission.py')
subject=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(subject)


def encoded(value):return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pins(payloads):return {name:{'bytes':len(raw),'sha256':sha(raw)} for name,raw in payloads.items()}


@pytest.fixture(scope='module')
def payloads():
    result={}
    for role in subject.RECEIPT_PINS:
        retained=ROOT/'.runtime/cloud-reports'/('spleeter-stem-v3-first-'+role+'.json')
        published=ROOT/'evidence/cloud/2026-10-07/post4fede'/retained.name
        path=retained if retained.is_file() else published
        raw=path.read_bytes()
        assert {'bytes':len(raw),'sha256':sha(raw)}==subject.RECEIPT_PINS[role]
        result[role]=raw
    return result


def values(payloads):return {name:json.loads(raw) for name,raw in payloads.items()}


def coherent(value, rebind_worker=True):
    """Reissue fixture chains around a deliberate semantic defect, never a model input."""
    q,r,s,t,g=(value[name] for name in ('request','separation','summary','status','guard'))
    request=encoded(q)
    r['supervision']['request_sha256']=t['request_sha256']=sha(request)
    r['isolated_execution']['selection_sha256']=sha(encoded(q['selection']))
    if rebind_worker:
        worker=encoded({name:item for name,item in r.items()
                        if name not in {'isolated_execution','resources','supervision'}})
        r['supervision']['worker_result_sha256_before_supervisor_fields']=sha(worker)
        t['worker_result_sha256_before_supervisor_fields']=sha(worker)
    separation=encoded(r);t['result_sha256']=sha(separation)
    s['separation']=deepcopy(r);summary=encoded(s)
    g['stdout_sha256']=sha(summary+b'\n')
    return {'guard':encoded(g),'summary':summary,'separation':separation,
            'request':request,'status':encoded(t)}


def test_original_forward_and_four_original_helpers_are_preserved_control():
    raw=(ROOT/'development/structure-forward-diagnostic-candidate/forward_candidate.py').read_bytes()
    assert sha(raw)=='d37a1bd162c1aecfe57f3e04de8997c2834ecc3514c32bf87c446ccc728766ef'
    assert raw==(HERE/'frozen-original-forward_candidate.py').read_bytes()
    original={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(raw).body
              if isinstance(n,ast.FunctionDef) and n.name!='main'}
    current={n.name:ast.dump(n,include_attributes=False)
             for n in ast.parse((HERE/'forward_candidate.py').read_bytes()).body if isinstance(n,ast.FunctionDef)}
    assert len(original)==4 and all(current[name]==node for name,node in original.items())


def test_actual_five_metadata_buffers_match_fixed_published_receipt_identities_control(payloads):
    assert pins(payloads)==subject.RECEIPT_PINS
    assert len(payloads)==5 and sum(len(raw) for raw in payloads.values())<32*1024**2


def test_actual_authenticated_v3_source_stems_selection_and_all_proofs_are_admitted(payloads):
    original=dict(payloads);buffer=subject.admit_stem_metadata(payloads)
    assert type(buffer) is bytes
    result=json.loads(buffer);v=values(payloads);r=v['separation'];q=v['request']
    assert result['schema']=='djai.structure-v3-stem-admission.v1'
    assert result['source_geometry']==subject.GEOMETRY
    assert result['selection']==q['selection']
    assert result['outside_model_band']=='unknown' and result['separation_accuracy_verified'] is False
    assert result['source_identity']==v['summary']['source_identity']
    assert result['source_notice']==v['summary']['source_notice']
    assert result['canonical']['identity']['sha256']==r['canonical_sha256']
    assert {row['name'] for row in result['stems']}=={'drums','bass','other','vocals'}
    assert all(row['identity']['path']==row['path'] and row['identity']['sha256']==row['sha256']
               and row['frames']==488493 for row in result['stems'])
    expected={row['path']:{k:row[k] for k in ('bytes','sha256')}
              for row in r['isolated_execution']['dependencies']}
    expected[v['summary']['source_notice']['path']]=subject.NOTICE_PIN
    expected.update({subject.RECEIPT_PATHS[role]:pin for role,pin in subject.RECEIPT_PINS.items()})
    actual={row['path']:{k:row[k] for k in ('bytes','sha256')} for row in result['proof_rows']}
    assert actual==expected and len(actual)==len(result['proof_rows'])
    assert len(q['selection']['local_assets'])==20286 and len(r['isolated_execution']['dependencies'])==20292
    assert result['implementation_hashes']==r['supervision']['implementation_hashes']
    assert result['derived_worker_result_identity']=={
        'bytes':3630395,'sha256':'e684d14c07232549b045b294df2704098845416deb67d997e0c3c76fce3328d2'}
    assert payloads==original


@pytest.mark.parametrize('role',['guard','summary','separation','request','status'])
def test_actual_parsed_buffer_itself_must_match_original_receipt_hash(payloads,role):
    changed=dict(payloads);raw=changed[role]
    changed[role]=raw[:-1]+bytes([raw[-1]^1])
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed)


@pytest.mark.parametrize('damage',['missing','extra'])
def test_exact_five_original_roles_are_required(payloads,damage):
    changed=dict(payloads)
    if damage=='missing':changed.pop('request')
    else:changed['unrelated']=b'{}'
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed,pins(changed))


@pytest.mark.parametrize('damage',[
    'guard-failed','guard-nonzero','guard-source-changed','guard-cap-widened',
    'cleanup-incomplete','cleanup-truthy-number','raw-worker-chain',
    'source-geometry','duplicate-name','stem-frames','stem-gain','stem-origin','band-widened',
    'missing-selected-dependency','duplicate-dependency','extra-dependency',
    'changed-selected-identity','substituted-model-root','runtime-result-mismatch'])
def test_reissued_outer_fixture_hashes_cannot_legitimize_invalid_original_contract(payloads,damage):
    value=values(payloads);q,r,s,t,g=(value[n] for n in ('request','separation','summary','status','guard'))
    if damage=='guard-failed':g['status']='failed'
    elif damage=='guard-nonzero':g['returncode']=1
    elif damage=='guard-source-changed':g['source_inventory_unchanged']=False
    elif damage=='guard-cap-widened':g['limits']['deadline_seconds']=601
    elif damage=='cleanup-incomplete':t['cleanup_complete']=False
    elif damage=='cleanup-truthy-number':r['supervision']['cleanup_complete']=1
    elif damage=='raw-worker-chain':t['worker_result_sha256_before_supervisor_fields']='0'*64
    elif damage=='source-geometry':s['source_geometry']['frames']-=1
    elif damage=='duplicate-name':r['stems'][0]['name']=r['stems'][1]['name']
    elif damage=='stem-frames':r['stems'][0]['frames']-=1
    elif damage=='stem-gain':r['stems'][0]['normalization_applied']=True
    elif damage=='stem-origin':r['stems'][0]['time_origin_seconds']=1
    elif damage=='band-widened':r['configuration']['model_band_ceiling_hz']=22050;q['configuration']=deepcopy(r['configuration'])
    elif damage=='missing-selected-dependency':r['isolated_execution']['dependencies'].pop(0)
    elif damage=='duplicate-dependency':r['isolated_execution']['dependencies'].append(deepcopy(r['isolated_execution']['dependencies'][0]))
    elif damage=='extra-dependency':r['isolated_execution']['dependencies'].append({'path':subject.WORKER+'/unapproved.wav','bytes':1,'sha256':'0'*64})
    elif damage=='changed-selected-identity':q['selection']['local_assets'][0]['sha256']='0'*64
    elif damage=='substituted-model-root':q['selection']['model_root']=subject.PROJECT_ROOT+'/.runtime/other-model'
    else:r['runtime']['device']='gpu'
    changed=coherent(value,rebind_worker=damage!='raw-worker-chain')
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed,pins(changed))


@pytest.mark.parametrize('damage',['summary-separation','request-hash','result-hash','stdout-hash','selection-hash'])
def test_raw_and_parsed_authorities_must_not_be_interchanged(payloads,damage):
    value=values(payloads)
    if damage=='summary-separation':value['summary']['separation']['duration_seconds']+=.01
    elif damage=='request-hash':value['separation']['supervision']['request_sha256']='0'*64
    elif damage=='result-hash':value['status']['result_sha256']='0'*64
    elif damage=='stdout-hash':value['guard']['stdout_sha256']='0'*64
    else:value['separation']['isolated_execution']['selection_sha256']='0'*64
    changed={name:encoded(item) for name,item in value.items()}
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed,pins(changed))


def test_bound_metadata_size_rejects_over_limit_buffer(payloads):
    changed=dict(payloads);changed['guard']=b' '*(subject.MAX_METADATA_BYTES+1)
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed,pins(changed))


def test_raw_worker_field_tampering_is_rejected_after_outer_result_chains_are_reissued(payloads):
    value=values(payloads);value['separation']['implementation_fingerprint']='0'*64
    changed=coherent(value,rebind_worker=False)
    with pytest.raises(ValueError):subject.admit_stem_metadata(changed,pins(changed))
