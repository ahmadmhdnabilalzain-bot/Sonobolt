"""Independently inspect seven retained records per fresh control run; stdlib only."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import stat
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
BASE = '.runtime/jamalt-discovery-prerequisite-recovery/fresh-controls/'
HELD = {}
LIMITS = {'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
GUARDS = {'discovery10':'7af1bec8b57e40b98d0fba573df3ddc2','pyin28':'6b1f622b1e9141c78bc0087e67f58d04'}

def stamp(path):
    s = path.lstat()
    assert stat.S_ISREG(s.st_mode) and not path.is_symlink()
    parents = []
    for p in path.parents:
        t = p.lstat()
        assert stat.S_ISDIR(t.st_mode) and not p.is_symlink()
        parents.append((str(p),t.st_dev,t.st_ino,t.st_mode))
    return ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns),tuple(parents))

def hold(relative):
    path = ROOT / relative
    before = stamp(path)
    with path.open('rb') as stream:
        f = os.fstat(stream.fileno())
        fd = (f.st_dev,f.st_ino,f.st_mode,f.st_nlink,f.st_size,f.st_mtime_ns,f.st_ctime_ns)
        assert fd[:6] == before[0][:6]
        raw = stream.read()
        f = os.fstat(stream.fileno())
        assert fd == (f.st_dev,f.st_ino,f.st_mode,f.st_nlink,f.st_size,f.st_mtime_ns,f.st_ctime_ns)
    assert stamp(path) == before and len(raw) == before[0][4]
    assert HELD.setdefault(relative,(before,raw)) == (before,raw)
    return raw

def ref(relative, remote=None):
    raw = hold(relative)
    return {'path':remote or relative,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def obj(relative):
    return json.loads(hold(relative))

def members(prefix):
    return sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/prefix).rglob('*.py'))

def exact(row, relative=None):
    assert set(row) == {'path','bytes','sha256'}
    rel = relative or row['path']
    p = PurePosixPath(rel)
    assert not p.is_absolute() and '..' not in p.parts and '\\' not in rel
    actual = ref(rel)
    assert (actual['bytes'],actual['sha256']) == (row['bytes'],row['sha256']), rel

def prove():
    for relative in list(HELD):
        hold(relative)

def publish(relative, value):
    raw = (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
    path = ROOT/relative
    owner = None
    try:
        with path.open('xb') as stream:
            owner = os.fstat(stream.fileno())
            owner = (owner.st_dev,owner.st_ino)
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
            final = os.fstat(stream.fileno())
            final = (final.st_dev,final.st_ino,final.st_mode,final.st_nlink,final.st_size,final.st_mtime_ns,final.st_ctime_ns)
            assert final[:2] == owner
            saved = stamp(path)
            assert final[:6] == saved[0][:6]
        assert hold(relative) == raw and stamp(path) == saved
        prove()
    except BaseException as primary:
        try:
            s=path.lstat()
            if (s.st_dev,s.st_ino)==owner and stat.S_ISREG(s.st_mode) and not path.is_symlink():
                path.unlink()
        except BaseException as secondary:
            primary.add_note('Qualification cleanup also failed: '+repr(secondary))
        raise
    print(json.dumps({'path':relative,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}))

def main():
    manifest_path = BASE+'packet/COMMAND-MANIFEST.json'
    manifest_ref=ref(manifest_path)
    assert (manifest_ref['bytes'],manifest_ref['sha256']) == (105840,'a2abed4bc6a50c0cc24b8ce09834501cdbb7d6be75894681ab863bbed939fc27')
    plan=obj(manifest_path)
    operator_ref=ref(BASE+'packet/prepare_and_run_once.py')
    assert (operator_ref['bytes'],operator_ref['sha256']) == (12083,'f5e91b998a47d03d07f8ed905ee9943102687d256c7624927d63aff45dc7e048')
    source_review=ref('.runtime/jamalt-discovery-prerequisite-recovery/fresh-controls-independent/SOURCE-REVIEW.json')
    assert source_review['sha256']=='aa76d4ffcfe8b50a9fa5dfcc7f4f645024494ac894bb4c428fe5ca96d2bd8a11'
    assert plan['limits']==LIMITS and len(plan['root_rows'])==268 and len(plan['payload_rows'])==7
    assert plan['old_receipts_are_historical_only'] is True
    for row in plan['root_rows']:
        exact(row)
    for row in plan['payload_rows']:
        exact(row,BASE+'packet/'+row['path'])
    rows=plan['canonical_epoch_rows']
    assert len(rows)==242 and len({r['path'] for r in rows})==242
    for prefix,count in [('src/djai',116),('tests',126)]:
        assert members(prefix)==plan['membership'][prefix] and len(members(prefix))==count
    assert set(r['path'] for r in rows)==set(sum(plan['membership'].values(),[]))
    subject=next(r for r in rows if r['path']=='src/djai/automatic_analysis.py')
    assert subject=={'path':'src/djai/automatic_analysis.py','bytes':85159,'sha256':'2837e63f6a6e14e7ed281788516f7075cfa500abe783327f44ec6b2cc70d9114'}
    outputs=[]
    for selection,guard_id in GUARDS.items():
        run=plan['selections'][selection]
        folder=BASE+'actual-'+selection+'/'
        names=('result.json','stdout.txt','stderr.txt','tests.xml','TERMINAL.json','DISPATCH.json','CURRENT-EPOCH.json')
        local={name:ref(folder+name) for name in names}
        g=obj(folder+'result.json');d=obj(folder+'DISPATCH.json');t=obj(folder+'TERMINAL.json');e=obj(folder+'CURRENT-EPOCH.json')
        guardroot='/tmp/djai-guarded-verification/guarded-'+guard_id
        assert g['status']=='complete' and g['returncode']==0 and g['output_directory']==guardroot
        assert g['limits']==LIMITS and g['command']==run['child_argv']
        assert 0<=g['elapsed_seconds']<=600 and 0<=g['peak_process_tree_rss_mib']<=3072
        assert g['minimum_sampled_available_memory_mib']>=256 and g['source_inventory_unchanged'] is True
        expected_source={'/workspaces/djai-engine/'+r['path']:r['sha256'] for r in rows if r['path'].startswith('src/djai/')}
        assert len(expected_source)==116 and g['source_hashes_at_launch']==expected_source
        for n in ('stdout','stderr'):
            assert g[n+'_sha256']==local[n+'.txt']['sha256']
        assert hold(folder+'stderr.txt')==b''
        assert d['schema']=='fresh-canonical-controls-dispatch-v1' and d['status']=='prepared_before_guard'
        assert d['selection']==selection and d['attempt']==run['attempt']
        assert d['command']==run['guard_argv'] and d['environment']==run['environment']
        assert d['command'][6:]==g['command'] and d['limits']==LIMITS
        assert d['root_no_jobs_asserted'] is True and d['current242_verified'] is True
        remote_manifest=ref(manifest_path,plan['metadata_root']+'/COMMAND-MANIFEST.json')
        assert d['source_manifest_reference']==remote_manifest
        epoch_remote=run['run_root']+'/attempt-'+run['attempt']+'/CURRENT-EPOCH.json'
        assert d['epoch_reference']==ref(folder+'CURRENT-EPOCH.json',epoch_remote)
        assert e['schema']=='discovery-retention-current-canonical-epoch-v1' and e['status']=='retained_current_canonical_epoch'
        assert e['row_count']==242 and e['rows']==rows and e['changed_rows']==[subject]
        assert e['production_source_members']==plan['membership']['src/djai'] and e['permanent_test_members']==plan['membership']['tests']
        assert set(e['original_owners'])==set(r['path'] for r in rows)
        for row in rows:
            o=e['original_owners'][row['path']]
            assert len(o)==8 and all(type(v) is int for v in o[:7]) and stat.S_ISREG(o[2]) and o[3]==1 and o[4]==row['bytes']
            ancestors=[str(p) for p in PurePosixPath('/workspaces/djai-engine/'+row['path']).parents]
            assert [p[0] for p in o[7]]==ancestors
            assert all(len(p)==4 and all(type(v) is int for v in p[1:]) and stat.S_ISDIR(p[3]) for p in o[7])
        assert t['schema']=='fresh-canonical-controls-terminal-v1' and t['status']=='closed_guard_returned'
        assert t['selection']==selection and t['attempt']==run['attempt'] and t['returncode']==0
        assert t['source_postflight']=={'current242_rows':242,'production_source_members':116,'permanent_test_members':126,'errors':[]}
        assert t['qualification_claimed'] is False and t['case_counts_not_inferred'] is True
        assert set(t['original_guard_parent_streams'])=={'guard-parent-stdout.txt','guard-parent-stderr.txt'}
        for n,r in t['original_guard_parent_streams'].items():
            assert set(r)=={'path','bytes','sha256'} and r['path']==run['run_root']+'/'+n
            assert type(r['bytes']) is int and r['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',r['sha256'])
        x=ET.fromstring(hold(folder+'tests.xml'));suites=list(x.iter('testsuite'));cases=list(x.iter('testcase'))
        count=run['expected_count'];assert count==(10 if selection=='discovery10' else 28)
        assert len(suites)==1 and {k:int(suites[0].get(k)) for k in ('tests','failures','errors','skipped')}=={'tests':count,'failures':0,'errors':0,'skipped':0}
        actual=[{'classname':c.get('classname'),'name':c.get('name')} for c in cases]
        assert actual==run['expected_cases'] and len(cases)==len({(c['classname'],c['name']) for c in actual})==count
        assert all(len(c)==0 for c in cases)
        assert re.search((str(count)+r' passed in [0-9]+(?:\.[0-9]+)?s').encode(),hold(folder+'stdout.txt'))
        originals={n:ref(folder+n,run['run_root']+'/tests.xml' if n=='tests.xml' else guardroot+'/'+n) for n in names[:4]}
        additional={n:ref(folder+n,epoch_remote if n=='CURRENT-EPOCH.json' else run['run_root']+'/'+n) for n in names[4:]}
        common={
            'local_transport_records':local,'original_additional_cloud_records':additional,
            'command':g['command'],'limits':LIMITS,'source_review_reference':source_review,
            'new_installation_performed':False,'fresh_execution_requires_historical_installer_receipt':False,
            'source_epoch_reference':additional['CURRENT-EPOCH.json'],
            'producer_ownership_scope':'Fresh original cloud FD/path/ancestor capture and final full source proofs are reported by the pinned dispatcher and retained in CURRENT-EPOCH/TERMINAL. Reviewer re-proved local source and transport bytes/physical identities; no cloud physical re-observation or prior physical continuity is claimed.',
            'parent_stream_scope':'The two guard-parent stream references in TERMINAL are producer-reported only; their bodies were not among these seven downloaded records. The original guard child stdout/stderr bodies were downloaded and independently hash-checked.',
            'producer_fields_absent':sorted({'status','returncode','command','output_directory','limits','source_hashes_at_launch','source_inventory_unchanged','stdout_sha256','stderr_sha256','elapsed_seconds','peak_process_tree_rss_mib','minimum_sampled_available_memory_mib'}-set(g)),
            'reviewer_method':'Stdlib metadata/source reads and original JUnit parsing only. No engine imports, target execution, DSP, cloud calls or model/audio reads.',
            'runtime_flags_source_attribution':{'declared_environment':d['environment'],'scope':'Mandatory flags and CPU2 are source-bound dispatcher declarations; the guard does not record an environment observation field. Reached fixture assertions verify real canonical module paths and full current source association.'},
        }
        if selection=='discovery10':
            history=ref('.runtime/discovery-canonical10-actual-independent/QUALIFIED.json')
            old=obj(history['path']);assert old['case_names']==[c['name'] for c in actual]
            testrow=next(r for r in plan['payload_rows'] if r['path'].endswith('/test_discovery_proof_reuse.py'))
            common.update(schema=old['schema'],status=old['status'],canonical_subject_reference=subject,
                case_names=[c['name'] for c in actual],observed_classname='test_discovery_proof_reuse',
                command_declaration_reference=remote_manifest,launcher_reference={**operator_ref,'path':plan['metadata_root']+'/prepare_and_run_once.py'},
                original_cloud_records=originals,test_reference={**testrow,'path':run['run_root']+'/controls/test_discovery_proof_reuse.py'},
                installation={'new_installation_performed':False,'historical_qualification_reference':history,'cloud_current_epoch_original_reference':additional['CURRENT-EPOCH.json'],'scope':'Status spelling is retained for admission compatibility. This fresh run verifies already-installed canonical source; historical installation remains in the immutable referenced prior qualification and is not re-qualified here.'},
                manifest_difference='None: actual child command, declared guard command, exact JUnit identities and explicit rootdir match the fresh manifest.',
                outcome={'counts':{'passed':10,'failed':0,'errors':0,'skipped':0},'guard_status':g['status'],'guard_returncode':g['returncode'],'elapsed_seconds':g['elapsed_seconds'],'peak_process_tree_rss_mib':g['peak_process_tree_rss_mib'],'pytest_seconds':float(suites[0].get('time'))},
                source_audit={'before_after_changed_rows':[subject],'cloud_launch_source116_matches_current_epoch':True,'complete_epoch_rows':242,'local_all_current_bytes_and_membership_reproved':True,'permanent_python_count':126,'producer_source_inventory_unchanged':True,'production_count':116},
                evidence_limits=old['evidence_limits'])
            common['runtime_flags_source_attribution']['mandatory_current_epoch_flags']={'DJAI_DISCOVERY_EPOCH_PATH':epoch_remote,'DJAI_DISCOVERY_EPOCH_BYTES':str(additional['CURRENT-EPOCH.json']['bytes']),'DJAI_DISCOVERY_EPOCH_SHA256':additional['CURRENT-EPOCH.json']['sha256']}
        else:
            history=ref('.runtime/discovery-current-pyin28-actual-independent/QUALIFIED.json');old=obj(history['path'])
            assert [{k:c[k] for k in ('classname','name')} for c in old['actual_cases']]==actual
            association=ref('development/pyin-production-integration-candidate/CURRENT-SOURCE-ASSOCIATION.json')
            assert association['bytes']==132606 and association['sha256']=='ee93fd8b1d4c7311e4d3e651bb2d6e919accce1795388a83820e3e492c4e537a'
            common.update(schema=old['schema'],status=old['status'],passed=28,failures=0,errors=0,skips=0,
                actual_cases=[{**c,'status':'passed'} for c in actual],guard_id=guard_id,
                elapsed_seconds=g['elapsed_seconds'],peak_process_tree_rss_mib=g['peak_process_tree_rss_mib'],minimum_sampled_available_memory_mib=g['minimum_sampled_available_memory_mib'],pytest_seconds=float(suites[0].get('time')),
                command_manifest_reference=remote_manifest,source_association_reference=association,
                original_cloud_records={k:originals[n] for k,n in [('guard','result.json'),('stdout','stdout.txt'),('stderr','stderr.txt'),('junit','tests.xml')]},
                installation_review_reference=old['installation_review_reference'],original_cloud_installation_reference=old['original_cloud_installation_reference'],
                installation_scope='Both installation-named references are literal historical fields from the retained prior qualification, not fresh prerequisites, fresh proofs or restored original paths. The current 268 source rows and fresh 242-source epoch were admitted directly by the reviewed dispatcher.',historical_qualification_reference=history,
                source_audit={'canonical_subject':subject,'local_current116_source_bytes_and_membership_reproved':True,'original_launch_hashes_match':True,'original_source_inventory_unchanged':True,'permanent_python_members':126,'production_members':116,'selected_whole_epoch':'integrated','source_rows_at_guard_launch':116,'source_rows_checked_by_reviewed_dispatcher':268,'unchanged_expected_28_case_rows_match_historical_manifest':True,'unchanged_selected_test_and_fixture_source_reference_rows_reproved_locally':True},
                CI_acceptance=False,activation=False,fullsuite_acceptance=False,merge_clearance=False,natural_completion=False,speedup=False,
                scope='Fresh actual canonical Linux28 software controls only; seven original records retained. Cloud owner continuity is producer-reported for this fresh run, not locally re-observed. No fullsuite, natural accuracy/completion, speedup, CI, merge or activation credit.')
            assert d['environment']['DJAI_PYIN_CANONICAL']=='1'
            common['runtime_flags_source_attribution']['mandatory_canonical_flag']={'DJAI_PYIN_CANONICAL':'1'}
        outputs.append((folder+'QUALIFIED.json',common))
    for prefix in ('src/djai','tests'):
        assert members(prefix)==plan['membership'][prefix]
    prove()
    for relative,value in outputs:
        publish(relative,value)

if __name__=='__main__':
    main()
