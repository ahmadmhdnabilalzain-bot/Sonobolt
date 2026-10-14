from pathlib import Path
import ast,hashlib,json
base=Path('.runtime/collect_queued318_pair_metadata.py')
raw=base.read_bytes(); text=raw.decode()
def replace(old,new):
 global text
 assert text.count(old)==1,old[:100]
 text=text.replace(old,new)
replace("FAMILY = ROOT/'development/jamalt-queued-pair-current126-candidate'", "FAMILY = Path('/tmp/djai-jamalt-discovery-family-98ec3b4dc40c4130a11c8b4f03b8e3bd')\nGUARD_PARENT = Path('/tmp/djai-jamalt-discovery-verification')\nSELF = Path('/tmp/collect_jamalt_discovery_metadata.py')")
replace("FREEZE = (FAMILY/'SOURCE-FREEZE.json',65142,'7385084d9bc687ad36f00718e99dec1355efcd6762099685e9bdf999ac68aa9')", "X") if False else None
start=text.index('FREEZE = '); end=text.index('LIMITS = ',start)
text=text[:start]+"""FREEZE = (FAMILY/'SOURCE-FREEZE.json',129374,'7a795dbc0fdc1467a7527a451737bee7fea50af9d6f8a140343238f4ba933ac8')
ADMISSION = (FAMILY/'COMMAND-MANIFEST.json',4020,'31ebee0907e489a90420cc5110d26f4c99158fa991f52d1cff3e0717b584b478')
RUNTIME_INPUT = (FAMILY/'RUNTIME-QUALIFICATIONS.json',1499,'f7aefa714f0b94417cd84a8bc0d53786584e53fe6b94902dba3b7a5c9e3491a9')
"""+text[end:]
replace("Path(__file__)!=ROOT/'.runtime/collect_queued318_pair_metadata.py'",'Path(__file__)!=SELF')
replace("folder.parent!=ROOT/'.runtime/verification'",'folder.parent!=GUARD_PARENT')
replace('name=path.relative_to(ROOT).as_posix()',"name=path.as_posix().lstrip('/')")
replace('name=grant_path.relative_to(ROOT).as_posix()',"name=grant_path.as_posix().lstrip('/')")
a=text.index("    if (len(source_rows)!=318"); b=text.index('    def current_source():',a)
text=text[:a]+'''    if (len(source_rows)!=590 or len(freeze['owned_files'])!=18
            or len(freeze['external_files'])!=572
            or freeze.get('schema')!='jamalt-discovery-fixed-tmp-source-freeze-v1'
            or freeze.get('status')!='held_source_only_actual_prerequisites_pinned_natural_unexecuted'
            or admission.get('schema')!='jamalt-discovery-fixed-tmp-one-use-command-v1'
            or admission.get('status')!='source_proposal_not_invoked'
            or admission.get('attempt_id')!='bd28f87b36584fa0ba1bf1b31dfc9965'
            or admission.get('maximum_attempts')!=1 or admission.get('retry') is not False
            or admission.get('activation') is not False or admission.get('merge_clearance') is not False):
        raise ValueError('Discovery fixed-family source/command admission differs')
    for row in source_rows.values(): hold(ROOT/row['path'],row)
    current_ref=source_rows[str(FAMILY/'CURRENT-ADMISSION.json')]
    raw,_=hold(ROOT/current_ref['path'],current_ref)
    current=parse(raw)
    if (current.get('schema')!='jamalt-discovery-current116126-source-admission-v1'
            or current.get('status')!='source_proposed_runtime_actual_qualifications_required'
            or current.get('current_source_epoch')!={'production_python_members':116,
                'permanent_python_members':126,'historical_source114_continuity_claimed':False}
            or current.get('activation') is not False or current.get('merge_clearance') is not False):
        raise ValueError('Current116126 source authority differs')
    raw,runtime_row=add(RUNTIME_INPUT[0],{'bytes':RUNTIME_INPUT[1],'sha256':RUNTIME_INPUT[2]})
    runtime=parse(raw)
    contracts=current['actual_qualification_contract']
    if (runtime.get('schema')!='jamalt-discovery-pair-root-qualification-input-v1'
            or runtime.get('status')!='root_selected_actual_prerequisites'
            or runtime.get('activation') is not False
            or runtime.get('source_admission_subject')!=str(FAMILY/'CURRENT-ADMISSION.json')
            or runtime.get('full_suite_execution_scope')!='byte_exact_mirror'
            or runtime.get('historical_queue_role_has_no_current_source_credit') is not True
            or set(runtime.get('qualifications',{}))!=set(contracts) or len(contracts)!=4):
        raise ValueError('Actual runtime qualification input differs')
    for role,reference in runtime['qualifications'].items():
        contract=contracts[role]
        if (set(reference)!={'path','bytes','sha256'}
                or reference!=contract['qualification_reference']):
            raise ValueError('Qualification differs from the literal fixed contract')
        raw,_=hold(ROOT/reference['path'],reference)
        qualification=parse(raw)
        if (qualification.get('schema')!=contract['schema']
                or qualification.get('status')!=contract['status']
                or qualification.get('original_cloud_records')!=contract['original_cloud_records']):
            raise ValueError('Original actual software qualification scope differs')
        for requirement in contract['required_equalities']:
            value=qualification
            for key in requirement['keys']: value=value[key]
            if value!=requirement['value']: raise ValueError('Actual qualification predicate differs')
    protocol_ref=source_rows[str(FAMILY/'FIXED-PROTOCOL.json')]
    raw,_=hold(ROOT/protocol_ref['path'],protocol_ref)
    protocol=parse(raw)
    source_records=protocol['source_rows']
    if (len(source_records)!=2 or protocol['duration_seconds']!=60 or protocol['maximum_renders']!=2
            or admission['limits']!=LIMITS or admission['duration_seconds']!=60
            or admission['maximum_renders']!=2 or admission['render_reserve_seconds']!=90
            or admission['original_assets']!=source_records or admission['wait_seconds']!=0
            or admission['supervisor_sets_cpu_threads']!={'MKL_NUM_THREADS':'2','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2'}
            or admission['output_root']!=str(GUARD_PARENT) or admission['additional_outer_guard'] is not False
            or admission['argv']!=[str(ROOT/'.venv/bin/python'),str(FAMILY/'supervisor_candidate.py'),'--jam-alt-launcher']):
        raise ValueError('Original fixed pair/protocol/limits differ')
''' + text[b:]
replace("        if not path.is_relative_to(ROOT/'.runtime'):", "        if not (path.is_relative_to(worker) or path.parent==folder or path.is_relative_to(ROOT/'.runtime')):")
replace("'schema':'jamalt-queued318-fixed-word-pair-metadata-intake-v1'", "'schema':'jamalt-discovery-fixed-tmp-pair-metadata-intake-v1'")
replace("'Collection-time full318 source rows, current116/permanent126 membership, runtime input and three earned qualification JSONs retained before collection and terminally reproved; no complete runtime/model rehash or historical producer-field backfill.'", "'Collection-time full590 source rows, current116/permanent126 membership, runtime input and four literal qualification JSONs retained before collection and terminally reproved. The queue10 role remains historical; fullsuite is byte-exact mirror scope. No complete runtime/model rehash or historical producer-field backfill.'")
replace("'collection_source_rows_checked':318", "'collection_source_rows_checked':590")
replace("target=ROOT/'.runtime/cloud-reports'/('jamalt-queued318-fixed-pair-'+folder.name[8:]+'-metadata.zip')", "target=Path('/tmp')/('djai-jamalt-discovery-'+folder.name[8:]+'-metadata.zip')")
replace('under .runtime, with the same fixed source association.', 'under the canonical .runtime, with the same fixed source association. The\nowned worker is confined to this one explicit guard below the fixed TMP parent.')
# AST-only validation. No import or invocation of the collector.
a=ast.parse(raw); b=ast.parse(text)
af={n.name:ast.dump(n,include_attributes=False) for n in a.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
bf={n.name:ast.dump(n,include_attributes=False) for n in b.body if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
assert set(af)==set(bf)
assert [n for n in af if af[n]!=bf[n]]==['main']
p=Path('.runtime/jamalt-discovery-actual-review-preparation/collect_metadata.py')
with p.open('xb') as f:f.write(text.encode())
print(json.dumps({'path':str(p),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'exact_helpers':[n for n in af if af[n]==bf[n]]}))
