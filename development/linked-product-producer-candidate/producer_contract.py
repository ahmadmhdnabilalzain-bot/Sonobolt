"""Lossless producer links; genuine cold readiness remains unqualified."""
from copy import deepcopy
import importlib.util
import math
from pathlib import Path

if __package__:
    from . import linked_evidence as linked
else:
    spec = importlib.util.spec_from_file_location('_producer_links', Path(__file__).with_name('linked_evidence.py'))
    linked = importlib.util.module_from_spec(spec); spec.loader.exec_module(linked)


def publish_selection_links(selection, destination):
    if not isinstance(selection, dict) or not isinstance(selection.get('local_assets'), list):
        raise ValueError('Complete original selection and ordered assets required.')
    folder = Path(destination).absolute(); folder.mkdir(parents=True, exist_ok=False)
    ref = linked._write(folder/'selection.json', selection)
    index = linked.publish_dependency_index(selection['local_assets'], folder/'assets')
    if linked.read_reference(ref, owned_root=folder) != selection or list(linked.read_dependency_rows(index, owned_root=folder)) != selection['local_assets']:
        raise ValueError('Original selection/index evidence changed.')
    return {'selection_reference': ref, 'dependency_index_reference': index}


def attach_linked_source(report, artifact_path, *, selection_links, owned_root):
    selected = linked.read_reference(selection_links['selection_reference'], owned_root=owned_root)
    if list(linked.read_dependency_rows(selection_links['dependency_index_reference'], owned_root=owned_root)) != selected['local_assets']:
        raise ValueError('Original linked selected order/count changed.')
    view = linked.project_source_view(artifact_path, selection_reference=selection_links['selection_reference'], owned_root=owned_root)
    linked.verify_source_view(view, owned_root=owned_root, expected_source_sha256=report['source']['sha256'])
    if abs(view['duration_seconds']-report['source']['duration_seconds']) > .1:
        raise ValueError('Linked source timeline differs from actual baseline.')
    result = deepcopy(report); result['analysis']['sources'] = view
    result['processing'].update(linked_evidence_policy=linked.POLICY, linked_dependency_indexes=[deepcopy(selection_links['dependency_index_reference'])])
    return result


def stem_admission(readiness, *, available_seconds):
    if (not isinstance(readiness, dict) or readiness.get('readiness_schema') != 'stem-startup-readiness-v1'
            or isinstance(available_seconds, bool) or not isinstance(available_seconds, (int, float)) or not math.isfinite(available_seconds)):
        raise ValueError('Invalid original stem readiness/grant.')
    if readiness.get('status') == 'unqualified':
        return {'admitted': False, 'reason': 'Current cold startup readiness is unqualified; no isolated worker launched.'}
    minimum = readiness.get('minimum_startup_seconds')
    if (readiness.get('status') != 'synthetic_admitted_boundary' or readiness.get('runtime_manifest_sha256') is not None
            or isinstance(minimum, bool) or not isinstance(minimum, (int, float)) or not math.isfinite(minimum) or minimum < 1):
        raise ValueError('No genuine cold runtime qualification exists.')
    return {'admitted': available_seconds >= minimum, 'reason': 'Controlled synthetic startup grant unavailable after discovery.' if available_seconds < minimum else 'Synthetic boundary only; actual cold runtime unqualified.'}


def publish_publication_links(record_path, dependencies, destination, *, selection_links, owned_root):
    record, ref = linked._raw_json(record_path, owned_root=owned_root)
    folder = Path(destination).absolute(); folder.mkdir(parents=True, exist_ok=False)
    index = linked.publish_dependency_index(dependencies, folder/'dependencies')
    result = linked._write(folder/'publication.json', {'publication_schema': 'linked-isolated-publication-v1', 'artifact_reference': ref, **selection_links, 'publication_dependency_index': index})
    verify_publication_links(result, owned_root=owned_root, expected_source_sha256=record['source_sha256'])
    return result


def verify_publication_links(reference, *, owned_root, expected_source_sha256):
    value = linked.read_reference(reference, owned_root=owned_root)
    if set(value) != {'publication_schema','artifact_reference','selection_reference','dependency_index_reference','publication_dependency_index'} or value['publication_schema'] != 'linked-isolated-publication-v1':
        raise ValueError('Invalid linked native publication.')
    record = linked.read_reference(value['artifact_reference'], owned_root=owned_root)
    selected = linked.read_reference(value['selection_reference'], owned_root=owned_root)
    view = linked._projection(record,value['artifact_reference'],value['selection_reference'],selected)
    linked.verify_source_view(view,owned_root=owned_root,expected_source_sha256=expected_source_sha256)
    selected_rows = list(linked.read_dependency_rows(value['dependency_index_reference'], owned_root=owned_root))
    if selected_rows != selected['local_assets']: raise ValueError('Linked publication selected order/count changed.')
    rows = list(linked.read_dependency_rows(value['publication_dependency_index'], owned_root=owned_root))
    found = {row['path']: row for row in rows}
    if len(found) != len(rows): raise ValueError('Duplicate native publication dependency.')
    def require(path, sha, role=None):
        row = found.get(path)
        if row is None or row['sha256'] != sha or role is not None and row.get('role') != role:
            raise ValueError('Linked native publication omitted/contradicted original authority: '+str(path))
        return row
    for row in selected_rows:
        if require(row['path'],row['sha256'])['bytes'] != row['bytes']: raise ValueError('Selected size changed.')
    path=Path(value['artifact_reference']['path']);require(str(path),value['artifact_reference']['sha256'],'isolated_result')
    request_row=require(str(path.with_name('job.json')),record['supervision']['request_sha256'],'isolated_request')
    status_row=found[str(path.with_name('job-status.json'))]
    if status_row.get('role')!='isolated_status':raise ValueError('Native journal role changed.')
    request,request_ref=linked._raw_json(request_row['path'],owned_root=owned_root)
    status,status_ref=linked._raw_json(status_row['path'],owned_root=owned_root)
    if (request_ref['sha256']!=request_row['sha256'] or status_ref['sha256']!=status_row['sha256']
            or request.get('selection')!=selected or request.get('source')!=record['source'] or request.get('source_sha256')!=expected_source_sha256
            or request.get('destination')!=str(path.parent) or request.get('configuration')!=record['configuration']
            or status.get('status')!='complete' or status.get('cleanup_complete') is not True or record['supervision'].get('cleanup_complete') is not True
            or status.get('request_sha256')!=request_row['sha256'] or status.get('source_sha256')!=expected_source_sha256 or status.get('result_sha256')!=value['artifact_reference']['sha256']):
        raise ValueError('Linked original request/status/result chain changed.')
    raw={k:v for k,v in record.items() if k not in {'isolated_execution','resources','supervision'}}
    raw_sha=linked._digest(raw)
    if raw_sha!=record['supervision']['worker_result_sha256_before_supervisor_fields'] or raw_sha!=status.get('worker_result_sha256_before_supervisor_fields'):raise ValueError('Native raw/decorated identity changed.')
    require(record['source'],expected_source_sha256,'original_source')
    require(record['canonical_path'],record['canonical_sha256'])
    for stem in record['stems']:require(stem['path'],stem['sha256'])
    execution=record['isolated_execution']; original=execution['dependencies']
    expected={r['path'] for r in selected_rows}|{record['source'],record['canonical_path'],*(s['path'] for s in record['stems'])}
    if (execution.get('selection_sha256')!=linked._digest(selected) or execution.get('source_geometry')!=record['source_geometry']
            or execution.get('policy_version')!='direct-installed-spleeter-v1' or len(original)!=len(expected) or {r['path'] for r in original}!=expected):raise ValueError('Native selected/full-source dependency membership changed.')
    for row in original:
        if require(row['path'],row['sha256'])['bytes']!=row['bytes']:raise ValueError('Native dependency size changed.')
    code=record['supervision']['implementation_hashes']
    if not isinstance(code,dict) or not code:raise ValueError('Native supervising code missing.')
    for name,sha in code.items():require(name,sha)
    allowed=expected|{str(path),request_row['path'],status_row['path'],*code}
    if any(row['path'] not in allowed and row.get('role')!='isolated_adapter_implementation' for row in rows):raise ValueError('Native publication includes undeclared dependency.')
    linked.verify_dependency_leaves(rows)
    return value
