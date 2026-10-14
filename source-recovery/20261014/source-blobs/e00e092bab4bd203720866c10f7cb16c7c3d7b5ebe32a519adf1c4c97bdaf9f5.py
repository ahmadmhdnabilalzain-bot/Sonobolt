"""Prepare the bounded RED metadata-stream derivative without invoking it."""
from pathlib import Path
import ast
import hashlib
import json

ROOT=Path('C:/Users/Opera/Projects/DJAI')
OWN=ROOT/'.runtime/prepared-public-controller-integration-preparation'
BASE=ROOT/'.runtime/prepared-entry-public-seven-controls-stream-successor/dispatch_once.py'
old=BASE.read_bytes()
assert (len(old),hashlib.sha256(old).hexdigest())==(18506,'9392d54fbd90d1297a0642e22f043db2e2a4b80cdd4be24281a74eef8fcc64d4')
s=old.decode().replace('\r\n','\n')
def replace(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b)
def span(a,b,value):
    global s
    assert s.count(a)==s.count(b)==1
    start=s.index(a);end=s.index(b,start)
    s=s[:start]+value+s[end:]
replace('"""Root-only private prepared-entry7 controls; no canonical writes or target imports."""',
        '"""One private connected-controller RED, genuine worker; metadata-only stream."""')
replace("HERE=Path('/tmp/djai-prepared-public-route-4f264bf91436416c9da4afed088eee0b')", "HERE=Path('/tmp/djai-connected-prepared-red-6b3efb4584e545718a54f1e459381607')")
replace("SELF=Path('/tmp/dispatch_prepared_public7_stream_once_4f264bf91436416c9da4afed088eee0b.py')", "SELF=Path('/tmp/dispatch_connected_prepared_red_once_6b3efb4584e545718a54f1e459381607.py')")
for a,b in [('FREEZE_BYTES=104190','FREEZE_BYTES=89929'),('38012486ac6eb8efbffc52ed2eeb334424691acd3d9958e7cd6025c597205419','614c4360852ef3985da4b8d83d7fcccc09d0c97f09dd31ec8fc2a1aa47f2fd3a'),('MANIFEST_BYTES=3713','MANIFEST_BYTES=3115'),('e25e49116f0e30878cdab13e8bf3982bd55e9989255326c1ea7b3f3d844a3317','9b7a8edce681ebb1444bfee54239e1565c82f0e339d6365c247b3fb012174b8c'),('ARCHIVE_BYTES=198067','ARCHIVE_BYTES=413959'),('80ed233e3cc17febd411fde09053ca38a7c2916b53b1f3042ae8bc5fbb9d17b3','4ac7f7dbccba709e304beede07b2f980ec5acc3c6c5c236e7bbc75297b14adcc')]:replace(a,b)
replace("    assert args.archive.is_absolute() and args.archive.parent==Path('/tmp')", "    assert args.archive==Path('/tmp/connected-prepared-red-source-6b3efb4584e545718a54f1e459381607.zip')")
span("        assert freeze['schema']==", "        rows.append(", """        assert freeze['schema']=='connected-prepared-controller-red-source-freeze-v1'
        assert freeze['candidate_root']==str(HERE)
        assert len(freeze['candidate_files'])==134 and len(freeze['canonical_external_files'])==314
        assert len(freeze['canonical_production_members'])==116 and len(freeze['canonical_permanent_test_members'])==126
        assert len(freeze['candidate_production_members'])==129
        rows=list(freeze['candidate_files'])
""")
replace("        assert len(rows)==43 and len({row['path'] for row in rows})==43", "        assert len(rows)==135 and len({row['path'] for row in rows})==135")
replace("        assert z.namelist()==[row['path'] for row in rows] and len(z.infolist())==43", "        assert len(z.infolist())==135 and len(set(z.namelist()))==135\n        assert set(z.namelist())=={row['path'] for row in rows} and z.namelist()[-1]=='SOURCE-FREEZE.json'")
replace("    assert plan['schema']=='prepared-public-seven-controls-command-v2' and plan['expected_count']==7", "    assert plan['schema']=='connected-prepared-controller-red-command-v1' and plan['expected_count']==1")
replace("    assert plan['candidate_metadata_root']==str(HERE) and plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False", "    assert plan['candidate_root']==str(HERE) and plan['canonical_activation'] is False and plan['natural_or_product_acceptance'] is False")
span("    assert plan['maximum_create_mix_calls']", "    for row in freeze['external_files']:", """    assert plan['maximum_renders_this_color']==1 and plan['maximum_renders_RED_and_GREEN_combined']==2
    assert plan['duration_seconds']==75 and plan['source_count']==3
    assert plan['expected_cases']==[{'classname':'tests.test_connected_prepared_controller',
        'name':'test_connected_controller_returns_original_prepared_test_result'}]
""")
replace("    for row in freeze['external_files']:", "    for row in freeze['canonical_external_files']:")
s=s.replace("freeze['production_members']","freeze['canonical_production_members']").replace("freeze['permanent_test_members']","freeze['canonical_permanent_test_members']").replace("freeze['script_members']","freeze['canonical_script_members']")
replace("    expected_python=sorted(row['candidate_path'] for row in freeze['owned_files'] if row['candidate_path'].endswith('.py'))", "    expected_tests=sorted(row['path'] for row in freeze['candidate_files'] if row['path'].startswith('tests/') and row['path'].endswith('.py'))")
replace("        assert sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))==expected_python", "        assert members(HERE,'src/djai')==freeze['candidate_production_members']\n        assert members(HERE,'tests')==expected_tests")
replace("str(HERE/'tests/test_prepared_public_route.py')", "str(HERE/'tests/test_connected_prepared_controller.py')")
replace("        '--basetemp=/tmp/djai-guarded-temp/prepared-public-'+plan['attempt'],\n        '--junitxml=/tmp/djai-guarded-temp/prepared-public-'+plan['attempt']+'.xml']", "        '--basetemp='+str(HERE/'pytest-temp'),'--junitxml='+str(HERE/'tests.xml')]")
s=s.replace('prepared-public7-dispatch-v1','connected-prepared-controller-red-dispatch-v1').replace('prepared-public7-terminal-v1','connected-prepared-controller-red-terminal-v1')
oldpost="{'rows':356,'production_members':116,'permanent_members':126,'script_members':53,'errors':[]}"
assert s.count(oldpost)==2
s=s.replace(oldpost,"{'canonical_external_rows':314,'candidate_rows':134,'canonical_production_members':116,'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':129,'errors':[]}")
span("    basetemp=Path(next(arg.split", "    for leaf in ('DISPATCH.json'", """    # Fixed bounded metadata outputs only; no recursive media/model graph.
    for leaf in ('CONTROL.json','CONNECTED-OBSERVATION.json'):
        path=HERE/leaf
        if os.path.lexists(path):retain_metadata(path,'control/'+leaf)
        else:omissions.append({'path':str(path),'reason':'test_did_not_publish_leaf'})
    observation=metadata.get('control/CONNECTED-OBSERVATION.json')
    if observation is not None:
        observed=json.loads(observation)
        assert observed['schema']=='connected-prepared-controller-observation-v1'
        assert observed['natural_acceptance'] is False and observed['canonical_activation'] is False
        state=observed['controller_state'];job=Path(state['output_directory'])
        assert job.parent==HERE/'jobs' and job.name.startswith('ui-job-') and len(job.name)==39
        declared={'controller-result.json':state['manifest_path'],'cli-result.json':state['stdout_path'],
            'cli-error.log':state['stderr_path']}
        if state.get('worker_launch_path'):declared['worker-launch.json']=state['worker_launch_path']
        for leaf,path in declared.items():
            assert Path(path)==job/leaf
            if os.path.lexists(path):retain_metadata(Path(path),'controller/'+leaf)
            else:omissions.append({'path':path,'reason':'controller_did_not_publish_leaf'})
        if 'controller/worker-launch.json' in metadata:
            launch=json.loads(metadata['controller/worker-launch.json'])
            assert launch['execution']['supervisor_pid']==observed['parent_pid']
            assert len(launch['execution']['implementation']['source_inventory'])==129
            control_original=launch['private_prepared_control']['originals'][0]
            actual=generated[HERE/'CONTROL.json']
            assert (control_original['path'],control_original['bytes'],control_original['sha256'])==(str(HERE/'CONTROL.json'),actual[2],actual[3])
            assert encode(control_original['physical'])==encode(actual[0])
        raw_core=metadata.get('controller/cli-result.json')
        if raw_core:
            try:core=json.loads(raw_core)
            except (ValueError,UnicodeError):core=None
            if isinstance(core,dict) and isinstance(core.get('manifest_path'),str):
                manifest=Path(core['manifest_path'])
                assert manifest.parent.parent==job/'worker' and manifest.parent.name.startswith('mix-job-') and len(manifest.parent.name)==40
                assert manifest.name=='result.json'
                retain_metadata(manifest,'core/result.json')
                assert json.loads(metadata['core/result.json'])==core
                if isinstance(core.get('request_path'),str):
                    assert Path(core['request_path'])==manifest.parent/'request.json'
                    retain_metadata(Path(core['request_path']),'core/request.json')
                prepared=core.get('prepared_entry_policy',{})
                for key,name in (('manifest_reference','prepared-result.json'),('planning_reference','prepared-clock.json')):
                    row=prepared.get(key)
                    if isinstance(row,dict):
                        path=Path(row['path']);assert path.parent==manifest.parent/'prepared-entry' and path.suffix=='.json'
                        retain_metadata(path,'core/'+name)
                        assert (len(metadata['core/'+name]),hashlib.sha256(metadata['core/'+name]).hexdigest())==(row['bytes'],row['sha256'])
                row=prepared.get('rendered',{}).get('manifest_reference')
                if isinstance(row,dict):
                    path=Path(row['path']);assert path==manifest.parent/'prepared-entry/render.json'
                    retain_metadata(path,'core/prepared-render.json')
                    assert (len(metadata['core/prepared-render.json']),hashlib.sha256(metadata['core/prepared-render.json']).hexdigest())==(row['bytes'],row['sha256'])
""")
s=s.replace('prepared-public7-original-metadata-stream-v1','connected-prepared-controller-red-original-metadata-stream-v1')
s=s.replace('PREPARED_PUBLIC7_METADATA_BEGIN','CONNECTED_PREPARED_RED_METADATA_BEGIN').replace('PREPARED_PUBLIC7_METADATA_END','CONNECTED_PREPARED_RED_METADATA_END')
new=s.encode();ast.parse(new)
oldfunc={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(old).body if isinstance(n,ast.FunctionDef)}
newfunc={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(new).body if isinstance(n,ast.FunctionDef)}
helpers=sorted(n for n in oldfunc if n!='main')
assert len(helpers)==10 and all(newfunc[n]==oldfunc[n] for n in helpers)
out=OWN/'operator/dispatch_red_once.py';out.write_bytes(new)
ref=lambda p:{'path':str(p.relative_to(ROOT)).replace('\\','/'),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
proposal={'schema':'connected-prepared-controller-red-stream-operator-proposal-v1','status':'source_only_peer_required',
    'operator_reference':ref(out),'original_operator_reference':ref(BASE),'source_packet_reference':ref(OWN/'RED-SOURCE-PACKET.zip'),
    'source_freeze_reference':ref(OWN/'red/SOURCE-FREEZE.json'),'command_manifest_reference':ref(OWN/'red/COMMAND-MANIFEST.json'),
    'exact_original_helper_ASTs':helpers,'source_caps':{'members':135,'total_bytes':64*1024**2,'leaf_bytes':16*1024**2},
    'metadata_caps':{'members':32,'total_bytes':16*1024**2,'leaf_bytes':4*1024**2},
    'root_command':['/workspaces/djai-engine/.venv/bin/python','-B','/tmp/dispatch_connected_prepared_red_once_6b3efb4584e545718a54f1e459381607.py','--no-jobs-asserted','--archive','/tmp/connected-prepared-red-source-6b3efb4584e545718a54f1e459381607.zip','--operator-bytes',str(len(new)),'--operator-sha256',hashlib.sha256(new).hexdigest()],
    'cwd':'/workspaces/djai-engine','original_caps':{'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536,'CPU_threads':2},
    'expected_RED':'One actual failed assertion after genuine core complete_TEST_set, worker return2, and original controller invalid-final-result refusal. SSH1 is expected only if matched by the complete original metadata frame and exact intended case; no outcome inferred here.',
    'root_mutations':False,'media_or_model_bodies_collected':False,'canonical_activation':False,'natural_acceptance':False,
    'source_inventory_scope':'Canonical116/126/53 and all314 external rows; private129 code and three test files only. Genuine controller frozen-source archives are outputs, not new implementation membership.',
    'qualification_claimed':False,'invoked':False}
raw=(json.dumps(proposal,sort_keys=True,indent=2)+'\n').encode();(OWN/'operator/SOURCE-PROPOSAL.json').write_bytes(raw)
print(json.dumps({'operator':ref(out),'proposal':ref(OWN/'operator/SOURCE-PROPOSAL.json')},indent=2))
