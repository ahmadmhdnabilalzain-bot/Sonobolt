"""Real diagnostic main and stdlib publications; inference/process boundaries fake.

The tiny source/output placeholders are publication fixtures, not audio or model
acceptance. Decoder geometry and installed selection are explicit boundaries.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
from types import ModuleType,SimpleNamespace
import uuid

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load(name,path,monkeypatch):
    spec = importlib.util.spec_from_file_location(name,path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules,name,module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def diagnostic(tmp_path,monkeypatch):
    private = tmp_path/'project'; candidate = private/'development/spleeter-runtime-candidate'
    candidate.mkdir(parents=True)
    driver_path = candidate/'evaluate_pjs.py'
    driver_path.write_bytes((ROOT/'development/spleeter-runtime-candidate/evaluate_pjs_v2.py').read_bytes())
    src = private/'src/djai'; src.mkdir(parents=True)
    for name in ('jobs.py','cache.py','audio.py'):
        (src/name).write_bytes((ROOT/'src/djai'/name).read_bytes())
    for name in ('runtime_candidate.py','isolated_worker.py'):
        (candidate/name).write_bytes((ROOT/'development/spleeter-runtime-candidate'/name).read_bytes())
    token = '_pjs_publication_'+uuid.uuid4().hex
    package = ModuleType(token); package.__path__ = [str(ROOT/'src/djai')]
    monkeypatch.setitem(sys.modules,token,package)
    audio = ModuleType(token+'.audio'); audio.ROOT = private
    def forbidden(name): raise AssertionError('Unexpected decoder/runtime lookup: '+str(name))
    audio.executable = forbidden
    monkeypatch.setitem(sys.modules,token+'.audio',audio)
    load(token+'.contracts',ROOT/'src/djai/contracts.py',monkeypatch)
    cache = load(token+'.cache',ROOT/'src/djai/cache.py',monkeypatch)
    contract = load(token+'_runtime',ROOT/'development/spleeter-runtime-candidate/runtime_candidate.py',monkeypatch)
    driver = load(token+'_driver',driver_path,monkeypatch)
    source = private/'source.wav'; source.write_bytes(b'explicit synthetic source bytes; no decoder runs')
    geometry = {**driver.EXPECTED,'expected_canonical_frames':488493}
    worker = SimpleNamespace(__file__=str(candidate/'isolated_worker.py'),
        inspect_original_wav=lambda path:{**geometry,'samples':[]})
    monkeypatch.setattr(driver,'load',lambda name,filename:contract if filename=='runtime_candidate.py' else worker)
    monkeypatch.setattr(driver,'SOURCE',source)
    monkeypatch.setattr(driver,'SOURCE_IDENTITY',contract._file(source))
    monkeypatch.setattr(sys,'argv',[str(driver_path),'--run'])
    monkeypatch.setattr(sys,'platform','linux')
    clock = SimpleNamespace(now=0.)
    monkeypatch.setattr(driver.time,'monotonic',lambda:clock.now)
    asset = private/'installed-asset'; asset.write_bytes(b'explicit synthetic installed asset')
    selected = {'policy_version':contract.POLICY,'model_root':str(private/'model'),
                'runtime_root':str(private/'runtime'),'local_assets':[contract._file(asset)]}
    h = SimpleNamespace(module=driver,contract=contract,cache=cache,root=private,source=source,
        geometry=geometry,selection=selected,clock=clock,monkeypatch=monkeypatch,
        calls=[],after_summary=None,fail_failure_journal=False,damage_result=None)
    def installed(model,runtime):
        clock.now = max(clock.now,140.)
        for row in selected['local_assets']: contract._file(row['path'],row)
        return deepcopy(selected)
    monkeypatch.setattr(contract,'installed_selection',installed)
    original_writer = cache.atomic_json
    def write(path,value):
        if path.name=='results.json': h.report_path=path
        if value.get('status')=='failed' and h.fail_failure_journal:
            raise OSError('explicit secondary failure-journal refusal')
        original_writer(path,value)
        if value.get('status')=='complete_technical_execution_only' and h.after_summary:
            h.after_summary(path,value)
    monkeypatch.setattr(cache,'atomic_json',write)
    monkeypatch.setitem(sys.modules,'djai.cache',cache)
    jobs = ModuleType('djai.jobs')
    def run(path,output_root,**kwargs):
        h.calls.append((path,output_root,deepcopy(kwargs)))
        destination = output_root/'job-fixture'; destination.mkdir(parents=True)
        request = {'source':str(source),'source_sha256':contract._file(source)['sha256'],
                   'destination':str(destination)}
        request_path = destination/'job.json'; original_writer(request_path,request)
        outputs = []
        for name in ('canonical','drums','bass','other','vocals'):
            audio_path = destination/(name+'.wav'); audio_path.write_bytes((name+' synthetic output').encode())
            outputs.append(contract._file(audio_path))
        implementations = {str(path):contract._file(path)['sha256'] for path in src.glob('*.py')}
        result_path = destination/'separation.json'
        record = {'status':'complete','canonical_frames':488493,'source_geometry':deepcopy(geometry),
            'source_sha256':contract._file(source)['sha256'],'outside_model_band':'unknown',
            'result_path':str(result_path),'reconstruction_relative_rms':.02,'resources':{'elapsed_seconds':1},
            'stems':[{'name':Path(row['path']).stem,**row} for row in outputs[1:]],
            'isolated_execution':{'separation_accuracy_verified':False,
                'dependencies':[contract._file(source),*deepcopy(selected['local_assets']),*outputs]},
            'supervision':{'cleanup_complete':True,'request_sha256':contract._file(request_path)['sha256'],
                'worker_result_sha256_before_supervisor_fields':'a'*64,'implementation_hashes':implementations}}
        original_writer(result_path,record)
        status = {'status':'complete','cleanup_complete':True,'request_sha256':record['supervision']['request_sha256'],
                  'result_sha256':contract._file(result_path)['sha256'],'implementation_hashes':implementations}
        status_path = destination/'job-status.json'; original_writer(status_path,status)
        h.result = record; h.request_path=request_path; h.status_path=status_path; h.output=Path(outputs[-1]['path'])
        if h.damage_result: h.damage_result(record,result_path)
        return record
    jobs.run_isolated_worker = run
    monkeypatch.setitem(sys.modules,'djai.jobs',jobs)
    return h


def summary(h):
    assert h.report_path.parent.parent == h.root/'benchmarks/spleeter-pjs-evaluation'
    return h.report_path


def test_actual_main_baseline_retains_full_geometry_and_remaining_allowance(diagnostic):
    h = diagnostic; h.module.main()
    report,_ = h.contract._read(summary(h))
    assert report['status']=='complete_technical_execution_only'
    assert report['source_geometry']==h.geometry and report['canonical_frames']==488493
    assert report['separation_accuracy_verified'] is False
    assert report['license']=='CC BY-SA 4.0'
    assert h.calls[0][2]['timeout_seconds']==460. and h.calls[0][2]['memory_mib']==3072
    assert h.result['supervision']['worker_result_sha256_before_supervisor_fields']=='a'*64
    assert h.contract._read(h.result['result_path'])[0]==h.result


@pytest.mark.parametrize('target',['primary_code','request','terminal_status'])
def test_postsummary_mutation_of_supervision_authority_rejects_complete(diagnostic,target):
    h = diagnostic
    def damage(path,value):
        victim = {'primary_code':h.root/'src/djai/audio.py','request':h.request_path,
                  'terminal_status':h.status_path}[target]
        victim.write_bytes(b'changed after diagnostic summary publication')
    h.after_summary=damage
    with pytest.raises(ValueError): h.module.main()
    path=summary(h)
    if path.exists(): assert h.contract._read(path)[0]['status']!='complete_technical_execution_only'


def test_summary_writer_cannot_rebase_shared_code_expectations(diagnostic):
    h = diagnostic
    def rebase(path,value):
        victim = h.root/'src/djai/jobs.py'; victim.write_bytes(b'rebased primary code')
        row = next(row for row in value['code_identities'] if row['path']==str(victim))
        row.update(h.contract._file(victim))
        value['status']='complete_technical_execution_only'
        path.write_bytes(h.contract._json(value))
    h.after_summary=rebase
    with pytest.raises(ValueError): h.module.main()


def test_failed_retraction_keeps_primary_audit_error_when_journal_refuses(diagnostic):
    h = diagnostic; h.fail_failure_journal=True
    h.after_summary=lambda path,value:h.output.write_bytes(b'late derivative mutation')
    with pytest.raises(ValueError): h.module.main()


def test_failed_final_audit_retracts_complete_summary_independent_of_failure_journal(diagnostic):
    h = diagnostic; h.fail_failure_journal=True
    h.after_summary=lambda path,value:h.output.write_bytes(b'late derivative mutation')
    with pytest.raises(Exception): h.module.main()
    path=summary(h)
    assert not path.exists() or h.contract._read(path)[0]['status']!='complete_technical_execution_only'


def test_changed_saved_decorated_result_is_rejected(diagnostic):
    h = diagnostic
    h.damage_result=lambda record,path:path.write_bytes(h.contract._json(dict(record,canonical_frames=1)))
    with pytest.raises(ValueError): h.module.main()


def test_consistently_shortened_return_and_saved_geometry_is_rejected(diagnostic):
    h = diagnostic
    def shorten(record,path):
        record['canonical_frames']=1
        record['source_geometry']['expected_canonical_frames']=1
        path.write_bytes(h.contract._json(record))
    h.damage_result=shorten
    with pytest.raises(ValueError): h.module.main()


def test_expired_whole_preflight_does_not_launch_supervised_worker(diagnostic):
    h = diagnostic
    original = h.contract.installed_selection
    def expensive(model,runtime):
        value=original(model,runtime);h.clock.now=600.;return value
    h.monkeypatch.setattr(h.contract,'installed_selection',expensive)
    with pytest.raises(TimeoutError): h.module.main()
    assert not h.calls
