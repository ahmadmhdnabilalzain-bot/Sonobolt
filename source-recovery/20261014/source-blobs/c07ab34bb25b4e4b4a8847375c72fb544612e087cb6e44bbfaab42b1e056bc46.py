"""Finite nonauthor metadata audit; no project imports or numerical execution."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
import base64
import hashlib
import io
import json
import stat
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[2]
ACT = ROOT / '.runtime/connected-range-refusal-ten-stream-actual-2e4cd6e3876844c499a841c3fcaadcc4'
SOURCE = ROOT / '.runtime/customer-readiness-next-step/prepared-connected-range-refusal-integration'
OUT = Path(__file__).parent
held = {}


def read(path):
    path = Path(path)
    before = path.stat()
    body = path.read_bytes()
    after = path.stat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    assert stamp(before) == stamp(after) and len(body) == before.st_size
    held[path] = (stamp(after), body)
    return body


def digest(body):
    return hashlib.sha256(body).hexdigest()


def reference(path):
    body = read(path)
    return {'path': Path(path).relative_to(ROOT).as_posix(), 'bytes': len(body), 'sha256': digest(body)}


raw = read(ACT / 'SSH.stdout.txt')
assert read(ACT / 'SSH.stderr.txt') == b'' and read(ACT / 'SSH.EXIT.txt').strip() == b'0'
lines = raw.decode('utf-8').splitlines()
begin = [i for i, line in enumerate(lines) if line.startswith('CONNECTED_RANGE_EIGHT_METADATA_BEGIN ')]
end = [i for i, line in enumerate(lines) if line.startswith('CONNECTED_RANGE_EIGHT_METADATA_END ')]
assert len(begin) == len(end) == 1 and begin[0] == 1 and end[0] == len(lines)-1
size, sha = lines[begin[0]].split()[1:]
assert lines[end[0]].split()[1:] == [size, sha]
packed = base64.b64decode(''.join(lines[begin[0]+1:end[0]]), validate=True)
assert len(packed) == int(size) == 181401 and digest(packed) == sha == 'a02b4e66399805768bbc60cafb711a4a94a8109f4d6e936c060d4806c8fd9bda'
assert packed == read(ACT / 'ORIGINAL-METADATA.zip')
with zipfile.ZipFile(io.BytesIO(packed)) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 42 and z.testzip() is None
    assert all(not n.startswith('/') and '..' not in PurePosixPath(n).parts for n in names)
    data = {name: z.read(name) for name in names}
assert sorted(p.relative_to(ACT/'metadata').as_posix() for p in (ACT/'metadata').rglob('*') if p.is_file()) == sorted(names)
for name, body in data.items():
    assert read(ACT/'metadata'/name) == body
load = lambda name: json.loads(data[name])
collection = load('COLLECTION.json')
records = collection['original_records']
assert len(records) == 41 and [r['archive_member'] for r in records] == names[:-1]
assert not collection['original_omissions']
by_name = {r['archive_member']: r for r in records}
for row in records:
    ref, physical = row['original_reference'], row['original_physical']
    body = data[row['archive_member']]
    assert len(body) == ref['bytes'] == physical[4] and digest(body) == ref['sha256']
    assert len(physical) == 8 and stat.S_ISREG(physical[2]) and physical[3] == 1
    assert [p[0] for p in physical[-1]] == [str(p) for p in PurePosixPath(ref['path']).parents]
retention = json.loads(read(ACT/'ROOT-RETENTION.json'))
assert retention['members'] == names and retention['raw_stream_sha256'] == digest(raw)
assert retention['original_zip_sha256'] == digest(packed)
manifest_path = SOURCE/'packet/COMMAND-MANIFEST.json'
freeze_path = SOURCE/'packet/SOURCE-FREEZE.json'
manifest = json.loads(read(manifest_path))
freeze = json.loads(read(freeze_path))
assert freeze['row_count'] == 453 and len(freeze['owned_files']) == 139 and len(freeze['external_files']) == 314
for row in freeze['owned_files'] + freeze['external_files']:
    body = read(ROOT/row['path'])
    assert (len(body), digest(body)) == (row['bytes'], row['sha256']), row['path']
for prefix, field, count in [('src/djai','production_members',116), ('tests','permanent_test_members',126), ('scripts','canonical_script_members',53)]:
    actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))
    assert actual == sorted(freeze[field]) and len(actual) == count
assert len(freeze['candidate_production_members']) == 129
guard = load('guard/result.json')
assert guard['status'] == 'complete' and guard['returncode'] == 0 and guard['source_inventory_unchanged'] is True
assert guard['command'] == manifest['child_argv'] and guard['limits'] == manifest['limits']
assert guard['source_hashes_at_launch'] == {'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in freeze['external_files'] if r['path'] in freeze['production_members']}
assert 0 < guard['elapsed_seconds'] < 600 and guard['peak_process_tree_rss_mib'] < 3072 and guard['minimum_sampled_available_memory_mib'] >= 256
for name in ('stdout','stderr'):
    assert guard[name+'_sha256'] == digest(data['guard/'+name+'.txt'])
assert not data['guard/stderr.txt'] and not data['controller/cli-error.log']
cases = list(ET.fromstring(data['tests.xml']).iter('testcase'))
assert [{'classname':c.get('classname'),'name':c.get('name')} for c in cases] == manifest['expected_cases'] and len(cases) == 10
assert not any(c.find(tag) is not None for c in cases for tag in ('failure','error','skipped'))
post = {'canonical_external_rows':314,'candidate_rows':139,'canonical_production_members':116,'canonical_permanent_members':126,'canonical_script_members':53,'candidate_production_members':129,'errors':[]}
terminal, dispatch = load('operator/TERMINAL.json'), load('operator/DISPATCH.json')
assert terminal['returncode'] == 0 and terminal['source_postflight'] == collection['source_postflight'] == post
assert dispatch['command'] == manifest['guard_argv'] and dispatch['limits'] == manifest['limits']
assert data['operator/guard-parent-stdout.txt'].decode().strip() == guard['output_directory']+'/result.json'
assert not data['operator/guard-parent-stderr.txt']
for field,path in [('source_freeze_reference',freeze_path),('source_manifest_reference',manifest_path)]:
    ref = collection[field]
    assert (ref['bytes'],ref['sha256']) == (len(read(path)),digest(read(path)))
    assert dispatch[field] == ref

observation = load('control/CONNECTED-OBSERVATION.json')
state, launch, core = load('controller/controller-result.json'), load('controller/worker-launch.json'), load('core/result.json')
assert observation['controller_state'] == state
assert observation['public_result'] == core == load('controller/cli-result.json')
assert state['status'] == state['stage'] == core['status'] == 'complete_TEST_set'
assert state['returncode'] == 0 and state['cleanup_complete'] is True and state['cleanup_state'] == 'verified'
assert not any(state.get(k) for k in ('error','cleanup_error','persistence_error'))
assert core['qualification'] == 'independently_composed_TEST_only' and core['production_activation'] is False
assert core['completed_analyses'] == len(core['automatic_analysis']) == len(core['map_paths']) == 3
assert state['worker_launch_sha256'] == digest(data['controller/worker-launch.json'])
grant = launch['execution']
assert grant['deadline_monotonic'] == grant['started_monotonic'] + 600
assert grant['memory_mib'] == 3072 and grant['available_floor_mib'] == 256
assert grant['supervisor_pid'] == observation['parent_pid'] != observation['original_worker_pid']
assert observation['original_worker_birth'] > 0
inventory = grant['implementation']['source_inventory']
assert len(inventory) == 129 and len({r['name'] for r in inventory}) == 129
candidate = {r['path']:r['sha256'] for r in freeze['candidate_files'] if r['path'].startswith('src/djai/')}
assert {r['name']:r['sha256'] for r in inventory} == {p.removeprefix('src/djai/'):sha for p,sha in candidate.items()}
assert inventory == state['implementation']['source_inventory']
control_proof = launch['private_prepared_control']['originals'][0]
assert {k:control_proof[k] for k in ('path','bytes','sha256')} == by_name['control/CONTROL.json']['original_reference']
assert control_proof['physical'] == by_name['control/CONTROL.json']['original_physical']
assert launch['private_prepared_control']['purpose'] == 'independently_composed_TEST_only'
prepared, clock = core['prepared_entry_policy'], load('core/prepared-clock.json')
assert prepared['accepted_instrumental_entry_policy'] is False
assert len(prepared['prepared_entry_references']) == 3 and all(r['prepared_bar_count']==8 and r['audible_occurrence_added'] is False for r in prepared['prepared_entry_references'])
assert all(prepared[k] == v for k,v in load('core/prepared-result.json').items())
for key,member in [('manifest_reference','core/prepared-result.json'),('planning_reference','core/prepared-clock.json')]:
    assert prepared[key] == by_name[member]['original_reference']
assert core['render']['manifest_reference'] == by_name['core/prepared-render.json']['original_reference']
assert core['render']['frames'] == state['frames'] == 3307500 and core['render']['sample_rate_hz'] == 44100 and core['render']['channels'] == 2
assert core['render']['sha256'] == state['output_sha256'] == load('core/prepared-render.json')['sha256']
assert len(clock['prepared_events']) == 5 and len(clock['transitions']) == 2
originals = sorted((e for e in clock['prepared_events'] if e['asset_kind']=='original'),key=lambda e:e['output_start_frame'])
assert len(originals)==3 and originals[0]['output_start_frame']==0 and originals[-1]['output_end_frame']==3307500
assert all(a['output_end_frame']==b['output_start_frame'] for a,b in zip(originals,originals[1:]))
for i,edge in enumerate(clock['transitions']):
    assert edge['incoming_intro_bars']==8 and edge['incoming_intro_beat_count']==32
    expected=[edge['output_start_frame']+round(Fraction(j*60*44100,91+2*i)) for j in range(33)]
    assert edge['shared_beat_frames']==expected

ranges=[]
for i,bars in enumerate((5,6,7)):
    observed=load('observations/whole-bar-observed-'+str(i)+'.json')
    reached=load('observations/whole-bar-pcm-checks-'+str(i)+'.json')
    result=load('case-'+str(bars)+'/result.json')
    assert observed['result']==result and observed['mix_bars']==reached['mix_bars']==bars
    assert result['status']=='complete_TEST_set' and result['completed_analyses']==3
    assert reached['status']=='all_case_oracles_reached' and reached['prepared_asset_bars']==8
    assert reached['pcm_frames']==3307500 and reached['sample_rate_hz']==44100 and reached['bass_handoff_records']==2
    assert reached['natural_or_product_acceptance'] is False and reached['dry_voice_probe_windows']>0
    for j,edge in enumerate(reached['edges']):
        assert edge['incoming_bars']==bars and edge['prepared_bars']==8
        beat=edge['shared_beat_frames']; assert len(beat)==4*bars+1
        assert beat==[beat[0]+round(Fraction(k*60*44100,91+2*j)) for k in range(4*bars+1)]
        assert edge['incoming_original_start_frame']==beat[-1]
    ranges.append({k:reached[k] for k in ('mix_bars','pcm_frames','prepared_asset_bars','dry_voice_probe_windows','bass_handoff_records')})
ratios=[]
for i in range(6):
    item=load('observations/bass-handoff-'+str(i)+'.json')
    assert item['natural_isolation_claim'] is False and len(item['records'])==4
    for row in item['records']:
        lo,hi=row['required_smoothstep_bounds']; a,b=row['linear_counterfactual_bounds']; value=row['observed_ratio']
        assert lo<=value<=hi and (hi<a or lo>b) and not a<=value<=b and row['prepared_bass_amplitude']>0
        ratios.append(value)
refusals=[]
for i in range(2):
    value=load('observations/refusal-route-'+str(i)+'.json'); result=value['result']; policy=load('observations/refusal-policy-'+str(i)+'.json')
    assert policy==value['original_observation'] and value['render_count']==0 and value['natural_acceptance'] is False
    assert len(value['genuine_analysis_calls'])==3 and result['completed_analyses']==3 and 'render' not in result
    assert result['prepared_entry_policy']['observation_reference']==by_name['observations/refusal-policy-'+str(i)+'.json']['original_reference']
    explicit=value['explicit_refusal']
    if explicit:
        assert policy['refuse_playable_output'] is True and result['prepared_entry_policy']['refuse_playable_output'] is True
        assert result['status']=='unsupported' and result['planning']['status']=='unsupported' and value['fallback_calls']==[]
    else:
        assert 'refuse_playable_output' not in policy and 'refuse_playable_output' not in result['prepared_entry_policy']
        assert result['status']=='failed' and result['error']['message']=='controlled_nonrender_fallback_reached' and len(value['fallback_calls'])==1
    refusals.append({'explicit_refusal':explicit,'status':result['status'],'fallback_calls':len(value['fallback_calls']),'genuine_baseline_analyses':3,'renders':0})
assert {v['explicit_refusal'] for v in refusals}=={False,True}

receipt={'schema':'prepared-connected-range-refusal-ten-actual-qualified-v1','status':'qualified_actual_private_TEST_ten_controls_only',
 'reviewer':'architecture_review','reviewer_authored_candidate':False,'counts':{'tests':10,'passed':10,'failed':0,'errors':0,'skipped':0},
 'actual_archive':reference(ACT/'ORIGINAL-METADATA.zip'),'raw_stream':reference(ACT/'SSH.stdout.txt'),
 'collection_reference':reference(ACT/'metadata/COLLECTION.json'),'source_proposal':reference(SOURCE/'SOURCE-PROPOSAL-TRANSPORT-SUCCESSOR.json'),
 'command_manifest':reference(manifest_path),'source_freeze':reference(freeze_path),
 'source_review':reference(ROOT/'.runtime/prepared-connected-range-refusal-independent/SOURCE-REVIEW.json'),
 'source_audit':{'local_rows_verified':453,'candidate_rows':139,'external_rows':314,'candidate_production_members':129,'canonical_production_members':116,'canonical_test_members':126,'canonical_script_members':53,'cloud_before_after_owner_proof':'attributed to reviewed original dispatcher and COLLECTION/TERMINAL; local audit does not claim cloud lstat'},
 'literal_inventory':{'archive_members':42,'original_producer_records':41,'omissions':0,'count_correction':'Reviewer initial manual41/40 narration corrected by explicit stdlib len before qualification; original archive and root retention unchanged.'},
 'guard':{'original_reference':by_name['guard/result.json']['original_reference'],'status':guard['status'],'returncode':0,'elapsed_seconds':guard['elapsed_seconds'],'peak_process_tree_rss_mib':guard['peak_process_tree_rss_mib'],'minimum_sampled_available_memory_mib':guard['minimum_sampled_available_memory_mib'],'limits':guard['limits']},
 'connected':{'controller_status':state['status'],'worker_returncode':0,'cleanup_state':'verified','original_grant_seconds':600,'analyses':3,'full_eight_bar_assets':3,'final_frames':3307500,'final_seconds':75,'fixture_scope_only':True},
 'whole_bar_ranges':ranges,'bass_handoff':{'original_records':6,'ratios':24,'all_smoothstep_intervals_pass':True,'all_linear_counterfactual_intervals_disjoint':True},
 'refusal_routes':refusals,'selected_case_identities':manifest['expected_cases'],
 'scope':['Fresh genuine controller/worker TEST route, four receipt-scope refusals, three composed5/6/7-bar renders and two direct genuine create_mix refusal routes.','Waveform values and physical cloud proofs are attributed to the original unchanged tests/producer; reviewer did no audio reads, DSP or project imports.','Private129 TEST tree only. No canonical128 installation, production default regression, natural bar/voice evidence or customer-positive acceptance.','Four final75-second TEST renders total; explicit refusal and default sentinel cases rendered none.'],
 'original_key_records':{name:by_name[name]['original_reference'] for name in ['guard/result.json','guard/stdout.txt','guard/stderr.txt','tests.xml','control/CONNECTED-OBSERVATION.json','controller/controller-result.json','controller/worker-launch.json','core/result.json','operator/DISPATCH.json','operator/TERMINAL.json']}}
for path,(stamp,body) in list(held.items()):
    assert read(path)==body and held[path][0]==stamp
out=OUT/'QUALIFIED.json'
with out.open('xb') as stream:
    stream.write((json.dumps(receipt,indent=2,sort_keys=True)+'\n').encode())
print(json.dumps(reference(out)))
