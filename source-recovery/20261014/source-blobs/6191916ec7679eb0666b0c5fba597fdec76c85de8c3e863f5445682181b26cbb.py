"""Reconstruct a two-original clock from retained actual request and reports."""
from copy import deepcopy
from pathlib import Path
from . import authority as a
from .reuse import load


def rebuild_clock(reference):
    from djai.contracts import validate_report
    from djai.automatic_analysis import verify_dependency_closure
    from .clock.local_clock import build_local_clock
    C=load(); value,input_proof=a.read(reference)
    if value.get('schema')!='original-source-local-clock-inputs-v1':
        raise ValueError('Unknown original-source clock inputs.')
    request,request_proof=a.read(value['request_reference'])
    reports=[]
    if len(value['report_references'])!=2 or len(value['original_closures'])!=2 or len(value['source_references'])!=2:
        raise ValueError('Clock must retain both original reports, sources and closures.')
    for row,closure,track,source in zip(value['report_references'],value['original_closures'],request['tracks'],value['source_references']):
        report,proof=a.read(row);validate_report(report);verify_dependency_closure(closure)
        if (report['source']['sha256']!=track['source_sha256'] or closure['source_sha256']!=track['source_sha256']
                or source['path']!=track['source_path'] or source['sha256']!=track['source_sha256']):
            raise ValueError('Original clock source/report/closure association changed.')
        reports.append(report)
    model_refs=value.get('grid_model_references')
    if not isinstance(model_refs,list) or len(model_refs)!=2:
        raise ValueError('Clock reconstruction requires both prepublished models.')
    models=[];model_proofs=[]
    for row in model_refs:
        model,proof=a.read(row);models.append(model);model_proofs.append(proof)
    proofs=[]
    for row in value['original_contract_proofs']:
        checked=C._proof(row)
        if C._buffer(checked['physical'])!=C._buffer(row['physical']):
            raise ValueError('Original retained clock dependency changed; no rebaseline.')
        proofs.append(checked)
    minimal={k:reference[k] for k in ('path','bytes','sha256')}
    result=build_local_clock(deepcopy(request),deepcopy(reports),source_references=deepcopy(value['source_references']),
                             clock_input_reference=minimal,grid_models=models,grid_model_references=model_refs)
    # The pure clock digest deliberately excludes this original physical ledger.
    result['retained_dependencies']=proofs+[C._proof(minimal)]+[C._proof(r) for r in model_refs]
    a.prove(input_proof);a.prove(request_proof);a.verify(model_proofs);C._verify(result['retained_dependencies'])
    return result


def verify_assets(clock,assets,*,request,reports,original_observation):
    from .clock.word_projection import verify_execution_maps
    from .native_admission import verify_native_authority
    C=load();expected=rebuild_clock(clock['clock_input_reference'])
    if C._buffer(expected)!=C._buffer(clock):raise ValueError('Original complete clock changed.')
    verify_execution_maps(request,reports,clock,assets,original_observation)
    for asset,event in zip(assets,clock['prepared_events']):
        verify_native_authority(asset['native_runtime_authority'])
        a.prove(asset['original_publication_owner'])
        if C._buffer(asset['event'])!=C._buffer(event):raise ValueError('Prepared actual original event changed.')
        for row in asset['retained_dependencies']:
            checked=C._proof(row) if row['bytes'] else __import__(__package__+'.backend',fromlist=['_receipt_proof'])._receipt_proof(Path(row['path']))
            if C._buffer(checked['physical'])!=C._buffer(row['physical']):raise ValueError('Original native or prepared dependency changed.')
