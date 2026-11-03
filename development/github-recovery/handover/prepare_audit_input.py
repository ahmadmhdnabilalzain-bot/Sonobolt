"""Construct an explicit reviewed cleanup-audit input. Never upload, delete or run app code."""
import argparse
import ast
import hashlib
from types import ModuleType
import json
from pathlib import Path

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PUBLISHER=ROOT/'.runtime/handover-cleanup-audit-publication-source/publish_cleanup_audit.py'
PUBLISHER_SHA='0879a424ea82fe58410c7d39d745910af5ddb76d562c532dd4f59845e1a37fb0'
REQUIRED=(
    ('.runtime/banquet-query-bass-metadata-audit/primary/core/models/e2e/bandit/bandit.py',
     'inactive-upstream/bandit.py',19256,'4bc60d09c567e83539ca5b51422c5ebf158971a3af3a8519c74ffea456004dcb'),
    ('.runtime/banquet-query-bass-metadata-audit/primary/core/models/ebase.py',
     'inactive-upstream/ebase.py',15378,'2affe6a215db5127cb2b2afcf7aa772636efd1461d01a8d85f8e0c37dc2b6dcd'),
    ('.runtime/handover-final-independent/inactive-supplement-v3/assembled/third_party/handover-recovery-research/query-bandit-LICENSE.txt',
     'inactive-upstream/LICENSE.md',1075,'e576293554d80cdf92be8dde5da8a665d09ce2b78ef666bfd6c5b752c2b39ae8'),
)


def require(value,reason):
    if not value:raise ValueError(reason)


def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def checked_publisher():
    raw=PUBLISHER.read_bytes()
    require(hashlib.sha256(raw).hexdigest()==PUBLISHER_SHA,'approved_publisher_changed')
    ast.parse(raw.decode('utf-8'))
    # Import only this exact independently reviewed metadata utility. No publish/
    # gh/network function is invoked by input construction.
    module=ModuleType('approved_cleanup_audit_metadata_only');module.__file__=str(PUBLISHER)
    exec(compile(raw,str(PUBLISHER),'exec'),module.__dict__)
    return module,raw


def prepare(allowlist_path,allowlist_sha,output_path):
    publisher,publisher_raw=checked_publisher()
    require(type(allowlist_sha) is str and publisher.SHA.fullmatch(allowlist_sha),'invalid_allowlist_SHA')
    allowlist_path=publisher.no_links(allowlist_path)
    require(allowlist_path.resolve().is_relative_to(ROOT.resolve()),'allowlist_outside_project')
    allowlist_raw=publisher.read_exact(allowlist_path,{'bytes':allowlist_path.stat().st_size,'sha256':allowlist_sha})
    request=json.loads(allowlist_raw)
    require(request.get('schema')=='djai-cleanup-audit-root-allowlist-v1'
        and request.get('independent_content_review_approved') is True,'root_allowlist_not_reviewed')
    original=request.get('files');require(type(original) is list and original,'explicit_allowlisted_files_required')
    rows=[dict(row) for row in original]
    for relative,logical,size,sha in REQUIRED:
        expected={'source_path':str(ROOT/relative),'logical_path':logical,'bytes':size,'sha256':sha}
        exact=[row for row in rows if row.get('logical_path','').casefold()==logical.casefold()
            or str(row.get('source_path','')).replace('\\','/').casefold()==str(ROOT/relative).replace('\\','/').casefold()]
        if exact:
            require(len(exact)==1 and exact[0].get('logical_path')==logical
                and Path(exact[0]['source_path']).resolve()==(ROOT/relative).resolve()
                and exact[0].get('bytes')==size and exact[0].get('sha256')==sha,
                'required_upstream_identity_or_mapping_conflict')
        else:rows.append(expected)
    require(len(rows)<=publisher.MAX_FILES,'audit_file_count_including_required_sources')
    seen=set();retained=[];readbacks=[];total=0
    for row in rows:
        logical=publisher.safe_logical(row['logical_path'])
        require(logical.casefold() not in seen,'duplicate_logical_path');seen.add(logical.casefold())
        path=publisher.no_links(row['source_path'])
        require(path.resolve().is_relative_to(ROOT.resolve()),'explicit_source_outside_project')
        raw=publisher.read_exact(path,row)
        if logical.endswith('.json'):json.loads(raw)
        if logical.endswith('.py'):ast.parse(raw.decode('utf-8-sig'))
        if logical=='inactive-upstream/LICENSE.md':
            require(b'Permission is hereby granted' in raw and b'THE SOFTWARE IS PROVIDED' in raw,'required_MIT_notice_missing')
        total+=len(raw);require(total<=publisher.MAX_TOTAL,'audit_logical_total')
        kept={'source_path':str(path),'logical_path':logical,**pin(raw)}
        retained.append(kept);readbacks.append((kept,raw))
    output=publisher.no_links(output_path)
    require(output.resolve().is_relative_to(ROOT.resolve()) and output.parent.is_dir()
        and not output.exists(),'output_must_be_fresh_inside_project')
    require(output.suffix.lower()=='.json','output_must_be_JSON')
    data={'schema':'djai-cleanup-metadata-audit-input-v1','independent_content_review_approved':True,
        'files':retained,'construction_provenance':{'root_allowlist_identity':pin(allowlist_raw),
            'approved_publisher_identity':pin(publisher_raw),'required_exact_inactive_upstream_files_and_MIT_notice':3,
            'no_discovery_or_app_activation':True,'does_not_authorize_upload':True}}
    encoded=(json.dumps(data,indent=2,allow_nan=False)+'\n').encode('utf-8')
    for row,raw in readbacks:require(publisher.read_exact(row['source_path'],row)==raw,'source_changed_before_input_finalization')
    require(publisher.read_exact(allowlist_path,pin(allowlist_raw))==allowlist_raw,'allowlist_changed_before_finalization')
    require(PUBLISHER.read_bytes()==publisher_raw,'publisher_changed_before_finalization')
    with output.open('xb') as stream:stream.write(encoded)
    return {'status':'reviewed_cleanup_audit_input_prepared_not_uploaded','output_path':str(output),
        **pin(encoded),'files':len(retained),'logical_bytes':total,
        'required_inactive_upstream_logicals':[row[1] for row in REQUIRED],
        'original_sources_modified':False,'Git_network_upload_deletion_or_app_execution':False}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allowlist',required=True);parser.add_argument('--allowlist-sha256',required=True)
    parser.add_argument('--output',required=True);args=parser.parse_args()
    print(json.dumps(prepare(args.allowlist,args.allowlist_sha256,args.output),indent=2))
