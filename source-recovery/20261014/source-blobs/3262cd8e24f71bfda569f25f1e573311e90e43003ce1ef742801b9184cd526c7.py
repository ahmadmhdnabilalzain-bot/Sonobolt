"""Local stdlib metadata review only. Never imports or invokes project code."""
from pathlib import Path, PurePosixPath
from datetime import datetime
import ast
import hashlib
import io
import json
import math
import os
import stat
import subprocess
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[2]
PACKET = ROOT / '.runtime/ci-96c1e07-review/selected-37937753591-attempt1'
DEST = Path(__file__).resolve().parent / 'QUALIFIED.json'
SHA = '96c1e07c34925614801fabf9b7c168e2de0d67b8'
RUN = 37937753591
LIMITS = dict(process_tree_mib=3072, available_floor_mib=256, deadline_seconds=600, minimum_launch_mib=1536)
HELD = {}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stamp(path):
    s = path.lstat()
    require(stat.S_ISREG(s.st_mode) and not path.is_symlink() and not getattr(s, 'st_file_attributes', 0) & 0x400, str(path))
    return s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def read(path):
    before = stamp(path)
    raw = path.read_bytes()
    require(stamp(path) == before, 'Changed while reading ' + str(path))
    original = HELD.setdefault(path, (raw, before))
    require(original == (raw, before), 'Original local metadata replaced')
    return raw


def decode(raw):
    return json.loads(raw, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def load(path):
    return decode(read(path))


def reference(path):
    raw = read(path)
    return dict(path=path.relative_to(ROOT).as_posix(), bytes=len(raw), sha256=sha(raw))


def finite(v):
    return type(v) in (int, float) and math.isfinite(v)


def normalize_sources(rows, script=None):
    result = {}
    for name, value in rows.items():
        n = name.replace('\\', '/')
        if '/src/djai/' in n:
            key = 'src/djai/' + n.split('/src/djai/', 1)[1]
        else:
            require(script is not None and n.endswith('/' + script), 'Undeclared implementation leaf ' + n)
            key = script
        require(key not in result, 'Duplicate code row')
        result[key] = value
    return result


def git_bytes():
    command = ['git', 'ls-tree', '-r', SHA, '--', 'src/djai', 'tests', 'scripts/verify_native_mix.py', 'scripts/verify_autonomous_mix.py', 'scripts/run_guarded_check.py', '.github/workflows/verify.yml', 'development/adjacent-set-ci-qualification-candidate/POLICY.json', 'development/adjacent-set-ci-qualification-candidate/qualify.py']
    got = subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
    rows = []
    for line in got.stdout.decode().splitlines():
        head, name = line.split('\t', 1)
        mode, kind, oid = head.split()
        if name.startswith(('src/djai/', 'tests/')) and not name.endswith('.py'):
            continue
        require(kind == 'blob', 'Unexpected Git object')
        rows.append((name, oid))
    queries = ''.join(oid + '\n' for _, oid in rows).encode()
    result = subprocess.run(['git', 'cat-file', '--batch'], input=queries, cwd=ROOT, capture_output=True, check=True)
    source = io.BytesIO(result.stdout)
    buffers = {}
    for name, oid in rows:
        found, kind, length = source.readline().decode().split()
        require(found == oid and kind == 'blob', 'Git blob association')
        body = source.read(int(length)); require(source.read(1) == b'\n', 'Git framing')
        require(hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest() == oid, 'Git original blob')
        buffers[name] = body
        require(read(ROOT / name) == body, 'Current source differs from fixed commit ' + name)
    require(not source.read(), 'Unexpected Git output')
    require(len([n for n in buffers if n.startswith('src/djai/')]) == 114, 'Source114')
    require(len([n for n in buffers if n.startswith('tests/')]) == 125, 'Tests125')
    return buffers


def constants(raw):
    found = {}
    for node in ast.parse(raw).body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id in ('JOBS', 'FLAGS', 'EFFECTS', 'CPU_REQUIRED', 'NATIVE_CASES'):
                found[node.targets[0].id] = ast.literal_eval(node.value)
    return found


def junit(raw, expected, skips, required=()):
    root = ET.fromstring(raw)
    cases = list(root.iter('testcase'))
    identities = [(c.get('classname'), c.get('name')) for c in cases]
    require(len(cases) == expected and len(set(identities)) == expected, 'Exact JUnit membership/count')
    require(not any(c.find('failure') is not None or c.find('error') is not None for c in cases), 'Unexpected JUnit failure/error')
    excluded = []
    for c in cases:
        s = c.find('skipped')
        if s is not None:
            require(c.get('name') in skips and s.get('message') in skips[c.get('name')], 'Unexpected skip')
            excluded.append(dict(classname=c.get('classname'), name=c.get('name'), reason=s.get('message')))
    for name in required:
        selected = [c for c in cases if c.get('name') == name]
        require(len(selected) == 1 and selected[0].find('skipped') is None, 'Required actual case skipped: ' + name)
    suites = list(root.iter('testsuite'))
    require(sum(int(s.get('tests', 0)) for s in suites) == expected, 'JUnit suite count')
    require(sum(int(s.get('skipped', 0)) for s in suites) == len(excluded), 'JUnit skip count')
    require(all(int(s.get(k, 0)) == 0 for s in suites for k in ('failures', 'errors')), 'JUnit suite outcome')
    return dict(collected=expected, passed=expected-len(excluded), excluded_skips=excluded, case_ids=[dict(classname=a, name=b) for a,b in identities], xml_sha256=sha(raw))


def relative_remote(name):
    text = name.replace('\\', '/')
    require('/benchmarks/' in text, 'Not a benchmark metadata reference')
    return 'benchmarks/' + text.split('/benchmarks/', 1)[1]


def guard(members, marker, sources):
    choices = [(n,decode(b)) for n,b in members.items() if '.runtime/verification/guarded-' in n and n.endswith('/result.json') and any(marker in x.replace('\\','/') for x in decode(b).get('command', []))]
    require(len(choices) == 1, 'Missing/ambiguous guard ' + marker)
    name, g = choices[0]; folder = name.rsplit('/', 1)[0]
    require(g['status'] == 'complete' and g['returncode'] == 0 and g['source_inventory_unchanged'] is True and g['limits'] == LIMITS, 'Guard complete/caps')
    require(normalize_sources(g['source_hashes_at_launch']) == sources, 'Guard source114')
    for role in ('stdout','stderr'):
        require(sha(members[folder+'/'+role+'.txt']) == g[role+'_sha256'], 'Original stream digest')
    require(finite(g['elapsed_seconds']) and 0 < g['elapsed_seconds'] <= 600, 'Guard time')
    require(finite(g['peak_process_tree_rss_mib']) and 0 <= g['peak_process_tree_rss_mib'] <= 3072, 'Guard RSS')
    require(finite(g['minimum_sampled_available_memory_mib']) and g['minimum_sampled_available_memory_mib'] >= 256, 'Guard floor')
    return dict(path=name, sha256=sha(members[name]), command=g['command'], elapsed_seconds=g['elapsed_seconds'], peak_process_tree_rss_mib=g['peak_process_tree_rss_mib'], source114_matches=True, original_streams_match=True)


def native(members, sources, buffers, required_cases):
    choices = [(n, decode(raw)) for n,raw in members.items() if n.startswith('benchmarks/native-mix/') and n.count('/') == 3 and n.endswith('/result.json')]
    require(len(choices)==1, 'Native terminal')
    name,v = choices[0];folder=name.rsplit('/',1)[0];praw=members[folder+'/protocol.json'];protocol=decode(praw)
    require(v['status']=='complete' and v['frozen_inputs_unchanged'] is True and sha(praw)==v['protocol_sha256'], 'Native protocol')
    require(normalize_sources(protocol['code_hashes'], 'scripts/verify_native_mix.py') == {**sources,'scripts/verify_native_mix.py':sha(buffers['scripts/verify_native_mix.py'])}, 'Native115 exact commit')
    require({c['case'] for c in v['cases']}==required_cases and len(v['cases'])==4, 'Native four cases')
    expected={'files_duration_generate_export':'complete','unresolved_instruction':'unsupported','cancel_observed_analysis':'cancelled','generate_after_verified_cancellation':'complete'}
    cases=[]
    for c in v['cases']:
        s=c['supervisor'];require(c['status']=='complete' and s['status']==expected[c['case']] and s['cleanup_complete'] is True, 'Native intended lifecycle')
        require(decode(members[relative_remote(s['manifest_path'])])==s, 'Original controller body')
        launchraw=members[relative_remote(s['worker_launch_path'])];require(sha(launchraw)==s['worker_launch_sha256'], 'Original native launch')
        launch=decode(launchraw);e=launch['execution'];require(e['deadline_monotonic']==e['started_monotonic']+600 and e['memory_mib']==3072 and e['available_floor_mib']==256 and e['supervisor_pid']>0 and e['supervisor_birth']>0, 'Native original grant')
        inv=e['implementation']['source_inventory'];require(normalize_sources({x['path']:x['sha256'] for x in inv})==sources, 'Native original source archive inventory')
        if c['case']=='cancel_observed_analysis':require(any(o.get('event')=='cancel_widget_invoked' and o.get('observed_stage')=='analyzing' for o in c['observations']), 'Reached native cancellation')
        if c['case']=='generate_after_verified_cancellation':require(c['previous_cancelled_manifest']==next(x['supervisor']['manifest_path'] for x in v['cases'] if x['case']=='cancel_observed_analysis'), 'After-cancel lineage')
        cases.append(dict(case=c['case'], validation_status=c['status'], actual_terminal_status=s['status'], cleanup_complete=True))
    require(len(v['final_cleanup'])==4 and not v.get('secondary_errors'), 'Native final cleanup count')
    for c in v['final_cleanup']:
        require(c['cleanup_complete'] is True and c['supervisor_thread_stopped'] is True and all(x['same_identity_alive'] is False for x in c['remembered_owned_processes']), 'Native actual process cleanup')
    return dict(path=name,sha256=sha(members[name]),cases=cases,original_protocol_sha256=sha(praw),source115_matches=True,final_cleanup_complete=True,media_not_locally_opened=True)


def public(members, sources, buffers):
    choices=[(n,decode(raw)) for n,raw in members.items() if n.startswith('benchmarks/autonomous-mix/') and n.count('/')==3 and n.endswith('/results.json')]
    require(len(choices)==1,'Public terminal');name,v=choices[0];folder=name.rsplit('/',1)[0];pr=members[folder+'/protocol.json'];p=decode(pr)
    require(v['status']=='complete' and v['frozen_inputs_unchanged'] is True and sha(pr)==v['protocol_sha256'],'Public protocol')
    require(normalize_sources(p['code_hashes'],'scripts/verify_autonomous_mix.py')=={**sources,'scripts/verify_autonomous_mix.py':sha(buffers['scripts/verify_autonomous_mix.py'])} and p['archived_code_hashes']==p['code_hashes'],'Public115')
    require(p['limits']==dict(timeout_seconds=600,process_tree_rss_mib=3072,available_floor_mib=256),'Public caps')
    require(sha(members[folder+'/worker-results.json'])==v['worker_results_sha256'],'Public worker summary')
    require(v['cleanup']['cleanup_complete'] is True and v['cleanup']['errors']==[] and v['cleanup']['remaining_observed_pids']==[],'Public cleanup')
    require({x['case'] for x in v['cases']}=={'2-source','3-source','20-source'} and len(v['cases'])==3,'Public exactcases')
    result=[]
    for c in v['cases']:
        count=int(c['case'].split('-')[0]);require(c['status']==c['validation_status']=='complete' and c['returncode']==0,'Public complete case')
        expected_frames={2:534624,3:807956,20:5312110}[count]
        require(c['actual_frames']==c['requested_frames']==expected_frames and c['sample_rate_hz']==44100 and c['channels']==2 and c['gain_application_count']==1,'Public exact output geometry')
        require(c['planned_source_count']==c['prepared_source_count']==count,'Public all-source count')
        require(len(c['actual_source_carrier_checks'])==count and len({a['track_id'] for a in c['actual_source_carrier_checks']})==count,'Original measured carrier membership')
        require(all(finite(a['peak_power_over_background_median']) and a['peak_power_over_background_median']>0 for a in c['actual_source_carrier_checks']),'Original finite carrier evidence')
        stdout_name=relative_remote(c['stdout_path']);stderr_name=relative_remote(c['stderr_path'])
        require(sha(members[stdout_name])==c['stdout_sha256'],'Public original CLI stdout')
        # The frozen workflow uploads public JSON and worker.log, not public-stderr.log.
        # Preserve this evidence limit rather than manufacture a downloaded empty leaf.
        require(stderr_name not in members and stderr_name.endswith('/public-stderr.log')
                and c['stderr_sha256']==sha(b'')
                and c['artifact_identities'][c['stderr_path']]==dict(bytes=0,sha256=sha(b'')),
                'Exact declared but unarchived empty public stderr reference')
        worker_raw=members[relative_remote(c['manifest_path'])];require(sha(worker_raw)==c['manifest_sha256'],'Public original worker result')
        worker=decode(worker_raw);require(worker['status']=='complete' and len(worker['map_paths'])==count,'Public map count')
        require(worker['render']['frames']==c['actual_frames'] and worker['render']['output_sha256']==c['output_sha256'],'Public render record')
        pe=c['public_execution'];controller_raw=members[relative_remote(pe['controller_manifest_path'])];launchraw=members[relative_remote(pe['worker_launch_path'])]
        require(sha(controller_raw)==pe['controller_manifest_sha256'] and sha(launchraw)==pe['worker_launch_sha256'],'Original public controller/launch refs')
        controller,launch=decode(controller_raw),decode(launchraw);e=launch['execution']
        require(controller['status']=='complete' and controller['cleanup_complete'] is True and pe['cleanup_complete'] is True,'Public controller complete')
        require(e['deadline_monotonic']==e['started_monotonic']+600 and e['memory_mib']==3072 and e['available_floor_mib']==256 and e['supervisor_pid']>0 and e['supervisor_birth']>0,'Public original launch grant')
        inv=e['implementation']['source_inventory'];require(normalize_sources({x['path']:x['sha256'] for x in inv})==sources,'Public source archive inventory')
        require(len(e['source_identities'])==len(launch['paths'])==count,'Public original source count')
        for src in e['source_identities']:require(p['source_hashes'][src['path']]==src['sha256'],'Public original source association')
        checked=0;media=0
        for path,ref in c['artifact_identities'].items():
            normalized=path.replace('\\','/')
            if '/src/djai/' in normalized:
                n='src/djai/'+normalized.split('/src/djai/',1)[1];require(ref==dict(bytes=len(buffers[n]),sha256=sha(buffers[n])),'Public dependency source bytes')
            elif path==c['stderr_path']:
                require(ref==dict(bytes=0,sha256=sha(b'')),'Declared public stderr identity')
            elif normalized.endswith('.wav'):
                media+=1
            else:
                raw=members[relative_remote(path)];require(ref==dict(bytes=len(raw),sha256=sha(raw)),'Public retained artifact identity');checked+=1
        require(len(pe['automatic_analysis'])==count,'Public automatic receipts count')
        for a in pe['automatic_analysis']:
            raw=members[relative_remote(a['automatic_manifest_path'])];require(sha(raw)==a['automatic_manifest_sha256'],'Automatic original manifest')
            require(a['shared_deadline_monotonic']==e['deadline_monotonic'],'Shared original automatic deadline')
        result.append(dict(case=c['case'],planned_and_prepared_sources=count,actual_frames=c['actual_frames'],gain_applications=1,retained_metadata_identity_count=checked,unopened_output_media_references=media,original_controller_and_worker_complete=True,source_and_launch_associations=True,public_stderr=dict(path=c['stderr_path'],original_record=dict(bytes=0,sha256=sha(b'')),literal_uploaded=False,qualification='original_driver_record_only_not_local_stream_reproof'),automatic_branch_statuses=[x['branch_statuses'] for x in pe['automatic_analysis']]))
    return dict(path=name,sha256=sha(members[name]),cases=result,elapsed_seconds=v['elapsed_seconds'],peak_process_tree_rss_mib=v['peak_process_tree_rss_mib'],cleanup=v['cleanup'],measurements_are_original_driver_records_not_local_audio_recomputation=True)


def main():
    require(not DEST.exists(),'Exclusive receipt required')
    buffers=git_bytes();sources={n:sha(b) for n,b in buffers.items() if n.startswith('src/djai/')}
    policy=decode(buffers['development/adjacent-set-ci-qualification-candidate/POLICY.json']);const=constants(buffers['development/adjacent-set-ci-qualification-candidate/qualify.py'])
    intake=load(PACKET/'INTAKE.json');run=load(PACKET/'run.json');jobs=load(PACKET/'jobs.json');arts=load(PACKET/'artifacts.json')
    require(run['id']==RUN and run['head_sha']==SHA and run['run_attempt']==1 and run['event']=='workflow_dispatch' and run['path']=='.github/workflows/verify.yml' and run['status']=='completed' and run['conclusion']=='success','Exact original run')
    require(run['repository']['full_name']=='ahmadmhdnabilalzain-bot/djai-engine','Repo')
    for n,v in [('run',run),('jobs',jobs),('artifacts',arts)]:require(load(PACKET/(n+'-post.json'))==v,'Original API post differs')
    require(len(jobs['jobs'])==jobs['total_count']==11 and len(arts['artifacts'])==arts['total_count']==9,'API completepages')
    require(len(intake['reports'])==9 and intake['head_sha']==SHA and intake['run_id']==RUN and intake['run_attempt']==1,'Intake scope')
    reports={};transport=[];total=0
    for rep in intake['reports']:
        a=next(x for x in arts['artifacts'] if x['id']==rep['artifact_id']);require(a['name']==rep['name'] and not a['expired'] and a['workflow_run']['id']==RUN and a['workflow_run']['head_sha']==SHA,'Artifact association')
        raw=read(ROOT/rep['archive']['path']);require(len(raw)==rep['archive']['bytes'] and sha(raw)==rep['archive']['sha256'] and a['digest']=='sha256:'+sha(raw),'Original ZIP digest')
        require(load(ROOT/rep['artifact_api_post']['path'])==a,'Artifact post API')
        extracted=PACKET/'extracted'/rep['name'];members={}
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            files=[x for x in z.infolist() if not x.is_dir()];require(len(files)==len(rep['leaves']),'ZIP/extract membership')
            for item,row in zip(files,rep['leaves']):
                require(Path(row['path'])==extracted.relative_to(ROOT)/item.filename,'ZIP original leaf path')
                body=z.read(item);local=read(ROOT/row['path']);require(body==local and len(body)==row['bytes'] and sha(body)==row['sha256'],'ZIP literal extraction')
                members[item.filename]=body;total+=1
        transport.append(dict(name=rep['name'],artifact_id=a['id'],archive_sha256=sha(raw),metadata_leaves=len(members),all_literal_members_match=True))
        if rep['name'].startswith('adjacent-set-'):continue
        label=next(k for k,v in const['JOBS'].items() if v[0]==rep['name']);job=next(x for x in jobs['jobs'] if x['id']==rep['job_id'])
        require(job['name']==label and job['head_sha']==SHA and job['run_id']==RUN and job['run_attempt']==1 and job['status']=='completed' and job['conclusion']=='success','Selected actual job')
        steps=[]
        for step in ['Capture selected verification input authority']+const['JOBS'][label][1]:
            found=[x for x in job['steps'] if x['name']==step];require(len(found)==1 and found[0]['status']=='completed' and found[0]['conclusion']=='success','Required actualstep '+step)
            require(datetime.fromisoformat(found[0]['completed_at'].replace('Z','+00:00'))>=datetime.fromisoformat(found[0]['started_at'].replace('Z','+00:00')),'Step time');steps.append(step)
        def one(suffix):
            found=[raw for n,raw in members.items() if n.endswith(suffix)];require(len(found)==1,'Unique '+suffix);return found[0]
        flags=decode(one('selected-inputs.json'));require(flags==dict(schema='selected-verification-input-authority-v1',repository='ahmadmhdnabilalzain-bot/djai-engine',event='workflow_dispatch',run_id=RUN,run_attempt=1,head_sha=SHA,inputs=const['FLAGS']),'Exact seven typed flags')
        item=dict(artifact_id=a['id'],archive_sha256=sha(raw),job_id=job['id'],required_steps=steps,inputs_sha256=sha(one('selected-inputs.json')))
        if label.startswith('Base software'):
            item['tests']=junit(one('base-tests.xml'),1573,policy['base_excluded_skips'],const['EFFECTS'])
            item['native']=native(members,sources,buffers,const['NATIVE_CASES']);item['native_guard']=guard(members,'scripts/verify_native_mix.py',sources)
            require(item['native_guard']['command'][1:]==['scripts/verify_native_mix.py','--run'],'Native exactcommand')
            if 'ubuntu' in label:item['public']=public(members,sources,buffers)
        elif label.startswith('Repair'):
            item['tests']=junit(one('candidate-tests.xml'),1464,policy['candidate_excluded_skips'])
            item['direct']=junit(one('direct-publication-tests.xml'),16,{})
            item['direct_guard']=guard(members,'test_publication_contract.py',sources)
            red=ET.fromstring(one('receipt-portability-original.xml'));cs=list(red.iter('testcase'));require(len(cs)==4 and sum(c.find('failure') is not None for c in cs)==3 and not any(c.find('error') is not None or c.find('skipped') is not None for c in cs),'Deliberate originalRED')
            item['intentional_historical_reproduction']=dict(failed=3,passed=1,qualified_as_pass=False)
            item['adjacent_software_53']='Separate Architecture semantic qualification; transport bytes verified here.'
        elif label.startswith('Connected'):
            item['tests']=junit(one('connected-candidate-tests.xml'),128,{})
            require({tuple(x.values()) for x in item['tests']['case_ids']}=={(x['classname'],x['name']) for x in policy['connected_case_identities']},'Exact connected128 identities')
            item['guard']=guard(members,'connected-candidate-tests.xml',sources);require('-p' in item['guard']['command'] and item['guard']['command'][item['guard']['command'].index('-p')+1]=='current_admission_plugin','Actual current plugin')
        else:
            item['tests']=junit(one('torch-tests.xml'),41,policy['cpu_excluded_skips'],const['CPU_REQUIRED']);item['torch_package_record_sha256']=sha(one('torch-packages.txt'))
        reports[label]=item
    require(total==465,'Exact allnine transport leafcount')
    exclusions=[j for j in jobs['jobs'] if j['name'] not in const['JOBS'] and not j['name'].startswith('Adjacent set (')]
    require({j['name'] for j in exclusions}=={'Development container smoke check (manual)','Unfinished staged software (manual)'} and all(j['conclusion']=='skipped' and j['status']=='completed' for j in exclusions),'Exact excluded scopes')
    summary={'schema':'ci-five-scope-independent-literal-qualification-v1','status':'qualified_exact_five_selected_software_scopes','head_sha':SHA,'run_id':RUN,'run_attempt':1,'intake':reference(PACKET/'INTAKE.json'),'jobs_api':reference(PACKET/'jobs.json'),'run_api':reference(PACKET/'run.json'),'all_nine_archive_transport':transport,'five_scopes':reports,'committed_authority':{'source_count':114,'permanent_test_count':125,'current_full_bytes_equal_fixed_commit':True,'source_hashes':sources,'test_hashes':{n:sha(b) for n,b in buffers.items() if n.startswith('tests/')},'policy_sha256':sha(buffers['development/adjacent-set-ci-qualification-candidate/POLICY.json']),'workflow_sha256':sha(buffers['.github/workflows/verify.yml'])},'excluded_jobs':[j['name'] for j in exclusions],'other_four_adjacent_and_53_controls':'Architecture independently owns semantic qualification.','limitations':['Skipped cases are explicit exclusions, never passes; deliberate receipt reproduction remains three failures and one pass.','Only original retained metadata, XML, ZIP contents and read-only fixed Git blobs inspected; no project module imports, tests, cloud/network or audio opened.','Native/public audio statistics and process-cessation observations are original actual-driver records, not independently rerendered or measured locally.','This receipt does not independently verify GitHub check app identity, current branch protection, qualifier rerun artifacts or authorize merge; root handles those separate live authorities.','Synthetic customer flow execution is not natural music accuracy, automatic bar/stem eligibility or artistic quality.'],'local_original_metadata_before_after':{'errors':[],'meaningful_physical_stamps_retained':True},'all_scopes_or_merge_claim':False}
    for path,(raw,s) in HELD.items():require(stamp(path)==s and path.read_bytes()==raw and stamp(path)==s,'Final original local proof '+str(path))
    payload=(json.dumps(summary,indent=2,sort_keys=True)+'\n').encode()
    with DEST.open('xb') as stream:stream.write(payload);stream.flush();os.fsync(stream.fileno())
    require(DEST.read_bytes()==payload,'Receipt readback')
    for path,(raw,s) in HELD.items():require(stamp(path)==s and path.read_bytes()==raw and stamp(path)==s,'Postpublication local proof')
    print(json.dumps(dict(path=DEST.relative_to(ROOT).as_posix(),bytes=len(payload),sha256=sha(payload),status=summary['status'],held_original_files=len(HELD))))


if __name__=='__main__':
    main()
