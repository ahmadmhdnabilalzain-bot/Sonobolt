"""Source-only derivative of the reviewed saved-entry stream dispatcher."""
import ast,hashlib,json,pathlib,zipfile
ROOT=pathlib.Path('C:/Users/Opera/Projects/DJAI');OWN=pathlib.Path(__file__).resolve().parent
OLD=ROOT/'.runtime/natural-saved-entry-dispatch-preparation'
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(v):return (json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(ROOT).as_posix(),'bytes':len(b),'sha256':sha(b)}
def put(p,b):
 with p.open('xb') as f:f.write(b)
plan=json.loads((OWN/'payload/COMMAND-MANIFEST.json').read_bytes());oldplan=json.loads((OLD/'payload/COMMAND-MANIFEST.json').read_bytes())
attempt=plan['attempt'];remote=plan['candidate_metadata_root'];selfpath='/tmp/dispatch_native_canonical_map_once_'+attempt+'.py';archive='/tmp/native-canonical-map-source-'+attempt+'.zip'
original=(OLD/'dispatch_once.py').read_text();s=original;changes=[]
def replace(a,b,count=1):
 global s
 assert s.count(a)==count,(a,s.count(a),count);s=s.replace(a,b);changes.append({'old':a,'new':b,'count':count})
replace('"""Root-only four software controls then two saved-entry preparations; no inference or render."""','"""Root-only complete native/canonical PCM observation on the fixed two natural sources."""')
replace(oldplan['candidate_metadata_root'],remote)
replace('/tmp/dispatch_natural_saved_entry_once_'+oldplan['attempt']+'.py',selfpath)
replace('/tmp/natural-saved-entry-source-'+oldplan['attempt']+'.zip',archive)
for label,oldrel,newrel in [('FREEZE','payload/SOURCE-FREEZE.json','payload/SOURCE-FREEZE.json'),('MANIFEST','payload/COMMAND-MANIFEST.json','payload/COMMAND-MANIFEST.json'),('ARCHIVE','SOURCE13.zip','SOURCE7.zip')]:
 a=ref(OLD/oldrel);b=ref(OWN/newrel);replace(label+'_BYTES='+str(a['bytes']),label+'_BYTES='+str(b['bytes']));replace(label+"_SHA='"+a['sha256']+"'",label+"_SHA='"+b['sha256']+"'")
replace('natural-saved-entry-diagnostic-source-freeze-v1','natural-native-canonical-map-source-freeze-v1')
replace("freeze['row_count']==308 and len(freeze['owned_files'])==12","freeze['row_count']==302 and len(freeze['owned_files'])==6")
replace("len(rows)==13 and len({row['path'] for row in rows})==13","len(rows)==7 and len({row['path'] for row in rows})==7")
replace('len(z.infolist())==13','len(z.infolist())==7')
replace('natural-saved-entry-diagnostic-command-v1','natural-native-canonical-map-command-v1')
replace("plan['expected_software_count']==4","plan['expected_software_count']==0")
replace("plan['attempt']=='"+oldplan['attempt']+"'","plan['attempt']=='"+attempt+"'")
replace("plan['maximum_prepared_assets']==2","plan['maximum_prepared_assets']==0 and plan['maximum_source_comparisons']==2")
first=s.index("    assert plan['expected_cases']==");last=s.index("    for row in freeze['external_files']:",first)
replace(s[first:last],"    assert plan['expected_cases']==[]\n")
first=s.index('        # Exclude only the declared control basetemp;');last=s.index('        originals();prove(generated)',first)
replace(s[first:last],"        assert sorted(p.relative_to(HERE).as_posix() for p in HERE.rglob('*.py'))==expected_python\n")
replace("str(HERE/'run_diagnostic.py')","str(HERE/'run_measurement.py')")
replace('natural-saved-entry-dispatch-v1','native-canonical-map-dispatch-v1')
replace("post={'rows':308","post={'rows':302")
replace('natural-saved-entry-terminal-v1','native-canonical-map-terminal-v1')
first=s.index("    fixed=[(HERE/'proof-controls.xml'");last=s.index("    for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):",first)
replace(s[first:last],"""    for name in ('INPUTS-SEALED.json','RESULT.json'):
        path=HERE/name
        if os.path.lexists(path):retain_metadata(path,name)
        else:omissions.append({'path':str(path),'reason':'original_measurement_did_not_publish_leaf'})
    if 'RESULT.json' in metadata:
        value=json.loads(metadata['RESULT.json'])
        assert value['schema']=='natural-native-canonical-pcm-measurement-v1'
        assert value['deadline_monotonic']==value['started_monotonic']+600 and value['analysis_deadline_monotonic']==value['started_monotonic']+510
        assert value['model_calls']==value['separation_calls']==value['renders']==value['new_audio_files']==0
        assert value['production_activation'] is False and value['musical_entry_qualified'] is False and value['beat_phase_qualified'] is False and value['container_timestamp_mapping_qualified'] is False
        if value['status']=='complete_two_source_pcm_measurement_only':
            assert len(value['tracks'])==2 and value['all_original_bytes_and_owners_reproved'] is True
            assert value['exact_coordinate_mapping_tracks']==sum(t['full_decoded_pcm_equal'] for t in value['tracks'])
            seal=metadata['INPUTS-SEALED.json'];row=value['input_seal_reference']
            assert (row['path'],row['bytes'],row['sha256'])==(str(HERE/'INPUTS-SEALED.json'),len(seal),hashlib.sha256(seal).hexdigest())
            protocol=json.loads(payload['PROTOCOL.json'])
            for index,track in enumerate(value['tracks']):
                assert track['source_index']==index and len(track['saved_entry_boundaries'])==9
                assert [r['canonical_frame'] for r in track['saved_entry_boundaries']]==protocol['tracks'][index]['canonical_boundary_frames']
                assert track['source_reference']==protocol['tracks'][index]['source_reference']
                assert track['mapping']['phase_offset_fitted'] is False and track['mapping']['tempo_or_beat_scores_used'] is False
                if track['full_decoded_pcm_equal']:
                    assert track['different_float32_sample_values']==0 and track['native_pcm_sha256']==track['canonical_pcm_sha256']
                    assert track['mapping']['status']=='exact_decoded_pcm_coordinate_identity' and track['mapping']['native_frames_per_canonical_frame']==[1,1] and track['mapping']['native_origin_frame']==0
                else:assert track['mapping']['status']=='unqualified_observed_difference' and track['mapping']['native_frames_per_canonical_frame'] is None and track['mapping']['native_origin_frame'] is None
""")
replace('natural-saved-entry-original-metadata-stream-v1','native-canonical-map-original-metadata-stream-v1')
replace('NATURAL_SAVED_ENTRY_METADATA','NATIVE_CANONICAL_MAP_METADATA',2)
def helpers(x):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(x).body if isinstance(n,ast.FunctionDef) and n.name!='main'}
assert helpers(s)==helpers(original) and len(helpers(s))==10
reverse=s
for row in reversed(changes):assert reverse.count(row['new'])==row['count'];reverse=reverse.replace(row['new'],row['old'])
assert reverse==original
freeze=json.loads((OWN/'payload/SOURCE-FREEZE.json').read_bytes());fr=ref(OWN/'payload/SOURCE-FREEZE.json')
rows=freeze['owned_files']+[{'path':'SOURCE-FREEZE.json','bytes':fr['bytes'],'sha256':fr['sha256']}]
with zipfile.ZipFile(OWN/'SOURCE7.zip') as z:
 assert z.namelist()==[r['path'] for r in rows] and len(z.namelist())==len(set(z.namelist()))==7 and z.testzip() is None
 for r in rows:
  b=z.read(r['path']);assert (len(b),sha(b))==(r['bytes'],r['sha256']) and b==(OWN/'payload'/r['path']).read_bytes()
put(OWN/'dispatch_once.py',s.encode());put(OWN/'OPERATOR-DELTA.json',enc({'predecessor':ref(OLD/'dispatch_once.py'),'ten_helper_ASTs_exact':True,'reverse_exact':True,'changes':changes}))
op=ref(OWN/'dispatch_once.py')
proposal={'schema':'natural-native-canonical-map-operator-source-v1','status':'source_only_peer_required','operator_reference':op,'source_proposal_reference':ref(OWN/'SOURCE-PROPOSAL.json'),'source_packet_reference':ref(OWN/'SOURCE7.zip'),'source_freeze_reference':fr,'command_manifest_reference':ref(OWN/'payload/COMMAND-MANIFEST.json'),'operator_delta_reference':ref(OWN/'OPERATOR-DELTA.json'),'source_rows':302,'owned':6,'external':296,'zip_members':7,'exact_zip_order_crc_and_body_preflight':True,'ten_helper_ASTs_exact':True,'comparisons':2,'models':0,'separation':0,'renders':0,'new_audio_files':0,'limits':plan['limits'],'CPU_threads':2,'metadata_bounds':plan['metadata_bounds'],'transport':{'operator_remote':selfpath,'archive_remote':archive,'cwd':'/workspaces/djai-engine','frame':'NATIVE_CANONICAL_MAP_METADATA_BEGIN/END bytes sha256'},'root_only_invocation':['/workspaces/djai-engine/.venv/bin/python','-B',selfpath,'--no-jobs-asserted','--archive',archive,'--operator-bytes',str(op['bytes']),'--operator-sha256',op['sha256']],'scope':'Technical native decoded PCM identity on fixed whole sources if exact; otherwise fixed correlation observations only. No fitted offset, musical eligibility, container timestamp or voice-absence authority.','author_numeric_cloud_target_imports':False}
put(OWN/'OPERATOR-PROPOSAL.json',enc(proposal))
print(json.dumps({'operator':op,'proposal':ref(OWN/'OPERATOR-PROPOSAL.json')}))
