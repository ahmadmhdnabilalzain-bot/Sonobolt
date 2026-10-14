"""Freeze already earned role inputs; leave the fullsuite role absent until earned."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path('C:/Users/Opera/Projects/DJAI')
PREP=ROOT/'.runtime/jamalt-discovery-successor-launch-preparation'
OUT=PREP/'current-family-draft'
state=json.loads((OUT/'DRAFT.json').read_bytes());FAMILY=state['fixed_family_root'];WORK='/workspaces/djai-engine'
LIMITS={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
def encoded(value):return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def row(name,body):return {'path':name,'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
def ref(path):return row(path.relative_to(ROOT).as_posix(),path.read_bytes())
def predicate(keys,value):return {'keys':keys,'value':value}
def pin(body,reference):assert {k:row('',body)[k] for k in ('bytes','sha256')}=={k:reference[k] for k in ('bytes','sha256')}
contracts={};transfers=[];origins={};tmp_refs={}
current_codes=json.loads((OUT/'CODE-PINS.json').read_bytes())
old_codes=json.loads((ROOT/'development/jamalt-queued-pair-current126-candidate/CODE-PINS.json').read_bytes())
prior_admission=json.loads((ROOT/'development/jamalt-queued-pair-current126-candidate/CURRENT-ADMISSION.json').read_bytes())
roles=[
 ('canonical_queue_ten_history','.runtime/natural-analysis-queue-preparation/canonical-verification-preparation/canonical_ten/QUALIFIED.json',None),
 ('canonical_discovery_ten','.runtime/discovery-canonical10-actual-independent/QUALIFIED.json','.runtime/DISCOVERY-CANONICAL10-'),
 ('canonical_pyin_twenty_eight','.runtime/discovery-current-pyin28-actual-independent/QUALIFIED.json','.runtime/DISCOVERY-PYIN28-')]
for role,relative,prefix in roles:
    qpath=ROOT/relative;qbody=qpath.read_bytes();q=json.loads(qbody)
    origins[role]=ref(qpath)
    if role=='canonical_queue_ten_history':
        qref=ref(qpath);actual={}
        with zipfile.ZipFile(ROOT/q['archive']['path']) as archive:
            for name,reference in q['original_cloud_records'].items():
                body=archive.read(name);pin(body,reference);actual[name]=body
        keys={'guard_key':'result.json','stdout_key':'stdout.txt','stderr_key':'stderr.txt','xml_key':'tests.xml'}
        requirements=prior_admission['actual_qualification_contract'][role]['required_equalities']
        expected_codes=old_codes
        extra=[q['command_manifest_reference'],q['source_epoch_reference']]
    else:
        destination='qualifications/'+role+'.json';path=OUT/destination;path.parent.mkdir(exist_ok=True)
        with path.open('xb') as stream:stream.write(qbody)
        qref=row(FAMILY+'/'+destination,qbody);transfers.append(qref);tmp_refs[qref['path']]=qref
        mapping={'guard':'result.json','stdout':'stdout.txt','stderr':'stderr.txt','junit':'tests.xml'} if role=='canonical_pyin_twenty_eight' else {n:n for n in ('result.json','stdout.txt','stderr.txt','tests.xml')}
        actual={}
        for name,reference in q['original_cloud_records'].items():
            body=(ROOT/(prefix+mapping[name])).read_bytes();pin(body,reference);actual[name]=body
            assert reference['path'].startswith('/tmp/')
            tmp_refs[reference['path']]=reference
        keys={'guard_key':'guard','stdout_key':'stdout','stderr_key':'stderr','xml_key':'junit'} if role=='canonical_pyin_twenty_eight' else {'guard_key':'result.json','stdout_key':'stdout.txt','stderr_key':'stderr.txt','xml_key':'tests.xml'}
        expected_codes=current_codes
        if role=='canonical_pyin_twenty_eight':
            assert len(qbody)==10669 and hashlib.sha256(qbody).hexdigest()=='b98538643101d941f8c5facc0d81b8bb86ec4e85c238184a3125d7252431b7bb'
            assert [q[k] for k in ('passed','failures','errors','skips')]==[28,0,0,0]
            requirements=prior_admission['actual_qualification_contract'][role]['required_equalities']
            requirements += [predicate(['actual_cases'],q['actual_cases']),predicate(['source_audit','canonical_subject'],q['source_audit']['canonical_subject']),predicate(['runtime_flags_source_attribution','mandatory_canonical_flag'],{'DJAI_PYIN_CANONICAL':'1'})]
            assert len(q['actual_cases'])==28 and all(x['status']=='passed' for x in q['actual_cases'])
            extra=[q['command_manifest_reference'],q['original_cloud_installation_reference']]
        else:
            assert q['outcome']['counts']=={'passed':10,'failed':0,'errors':0,'skipped':0} and len(q['case_names'])==10
            requirements=[predicate(['outcome','counts'],q['outcome']['counts']),predicate(['case_names'],q['case_names']),predicate(['canonical_subject_reference'],q['canonical_subject_reference']),predicate(['source_audit','cloud_launch_source116_matches_current_epoch'],True),predicate(['source_audit','complete_epoch_rows'],242)]
            extra=[q['installation']['cloud_current_epoch_original_reference']]
        for reference in extra:
            if reference['path'].startswith('/tmp/'):tmp_refs[reference['path']]=reference
    g=json.loads(actual[keys['guard_key']])
    assert g['status']=='complete' and g['returncode']==0 and g['limits']==LIMITS and g['source_inventory_unchanged'] is True
    expected_hashes={WORK+'/'+name:expected_codes['files'][name]['sha256'] for name in expected_codes['production_source_members']}
    assert g['source_hashes_at_launch']==expected_hashes
    for field in ('stdout','stderr'):
        assert g[field+'_sha256']==hashlib.sha256(actual[keys[field+'_key']]).hexdigest()
    command=g['command'];scratch=[s.split('=',1)[1] for s in command if s.startswith('--basetemp=')]
    assert len(scratch)==1 and '--junitxml='+q['original_cloud_records'][keys['xml_key']]['path'] in command
    assert not any(s=='-k' or s.startswith('--deselect') for s in command)
    contracts[role]={'qualification_reference':qref,'schema':q['schema'],'status':q['status'],'required_equalities':requirements,'original_cloud_records':q['original_cloud_records'],**keys,'command':command,'scratch':scratch[0],'guard_source_root':WORK,'supplementary_json_references':extra,'historical_only':role=='canonical_queue_ten_history'}
record={'schema':'jamalt-discovery-earned-role-inputs-v1','status':'partial_only_fullsuite_role_missing','contracts':contracts,'qualification_document_transfers':transfers,'qualification_document_original_local_references':origins,'exact_tmp_references':tmp_refs,'current_qualified_roles':['canonical_discovery_ten','canonical_pyin_twenty_eight'],'historical_role':'canonical_queue_ten_history','pending_role':'canonical_full_suite','family_root':FAMILY,'cloud_execution':False,'target_imports':False,'tests_executed':False,'operator_issued':False}
path=OUT/'EARNED-ROLE-INPUTS.json'
with path.open('xb') as stream:stream.write(encoded(record))
print(json.dumps(ref(path)))
