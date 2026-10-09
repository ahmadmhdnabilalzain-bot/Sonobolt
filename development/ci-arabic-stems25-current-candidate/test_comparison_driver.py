"""Connected paired-run RED; real bridge, budgets, profile adapter and closure.

No real corpus/weights needed. Six independently verified tiny reference
protocols use the unchanged original Arabic verifier/scorer. The new acquired
batch compatibility is separately exercised by test_reference_batch.py.
"""
from copy import deepcopy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import struct
import sys
from types import SimpleNamespace

import pytest

ROOT=Path(__file__).resolve().parents[2]
HERE=ROOT/'development/arabic-comparison-driver-candidate'
from current_fixture_policy import declare_cheap_stub_startup


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[name]=module
    spec.loader.exec_module(module)
    return module


BACKEND_FIXTURE=load('paired_backend_fixture',ROOT/'development/arabic-backend-comparison-candidate/test_backend_selection.py')
REFERENCE_FIXTURE=load('paired_reference_fixture',ROOT/'development/arabic-diagnostic-candidate/test_arabic_contract.py')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(json.dumps(value,ensure_ascii=False,allow_nan=False),encoding='utf-8')


def read(path):return json.loads(Path(path).read_bytes())


@pytest.fixture
def run_case(tmp_path,monkeypatch):
    from djai import automatic_analysis as bridge,lyrics
    base=tmp_path/'model-fixtures';base.mkdir()
    models=BACKEND_FIXTURE.case.__wrapped__(base,monkeypatch)
    # The inherited classifier is a tiny file-writing stub, not installed CNN6.
    declare_cheap_stub_startup(monkeypatch,bridge,'sound_candidates')
    root=tmp_path/'project';candidate=root/'development/arabic-comparison-driver-candidate'
    candidate.mkdir(parents=True)
    for name in ('driver_candidate.py','publication.py','reference_candidate.py'):
        shutil.copyfile(HERE/name,candidate/name)
    for relative in ('development/arabic-backend-comparison-candidate/backend_candidate.py',
                     'development/arabic-diagnostic-candidate/arabic_candidate.py',
                     'src/djai/text_evaluation.py'):
        target=root/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/relative,target)
    driver=load('paired_driver_subject',candidate/'driver_candidate.py')
    backend=driver.load_backend(root)
    monkeypatch.setattr(backend,'MODEL_SPECS',deepcopy(BACKEND_FIXTURE.subject.MODEL_SPECS))
    monkeypatch.setattr(driver,'load_backend',lambda supplied:backend)
    helper=load('paired_original_reference_helper',root/'development/arabic-diagnostic-candidate/arabic_candidate.py')
    state=SimpleNamespace(root=root,driver=driver,backend=backend,models=models,bridge=bridge,
        now=100.,calls=[],budgets=[],reports=[],closures=[],score_calls=[],verify_calls=0,
        guard_calls=0,events=[],failure_index=None,abstention_index=None,step_seconds=0.,
        worker_hook=None,terminal_hook=None,score_hook=None,hook_fired=False,terminal_written=False)
    references=[];specs=[]
    for index in range(6):
        item_root,spec=REFERENCE_FIXTURE.fixture(root/'reference-fixtures'/str(index))
        source=item_root/spec['source']['relative_path']
        raw=bytearray(source.read_bytes());raw[-64:]=struct.pack('<16f',*([.125+index/64]*16))
        source.write_bytes(raw);spec['source']['sha256']=sha(source)
        spec.update(item_id=1200+index,id=f'fixture-{index}',recording_family=f'fixture-family-{index}',
                    publisher_filename=f'{1200+index}.wav')
        raw_text=REFERENCE_FIXTURE.RAW+' '+str(index)
        text=REFERENCE_FIXTURE.TEXT+' '+str(index)
        spec['raw_text_sha256']=hashlib.sha256(raw_text.encode()).hexdigest()
        spec['publisher_text_sha256']=hashlib.sha256(text.encode()).hexdigest()
        manifest=read(item_root/spec['manifest']['relative_path'])
        manifest['items'][0].update(id=spec['id'],sha256=spec['source']['sha256'],reference_text=text,
                                  recording_family=spec['recording_family'])
        metadata=read(item_root/spec['metadata']['relative_path'])
        metadata['rows'][0]['row'].update(id=spec['item_id'],path='/publisher/'+spec['publisher_filename'],
                                         raw_transcription=raw_text,transcription=text)
        for role,value in [('manifest',manifest),('metadata',metadata)]:
            path=item_root/spec[role]['relative_path'];save(path,value)
            spec[role].update(bytes=path.stat().st_size,sha256=sha(path))
        references.append(helper.prepare_reference(item_root,spec=spec));specs.append(spec)
    bundle={'schema':'arabic-comparison-references-v1','project_root':str(root),
        'scope':{'domain':'read_speech','local_split':'project_heldout_before_first_comparison',
                 'development_reuse':False,'training_overlap':'unknown','word_timing_reference':False,
                 'arabic_music_accuracy_measured':False},
        'references':references,'authorities':[identity for ref in references for identity in ref['files'].values()]}
    state.bundle=bundle;state.references=references

    def verify(value):
        state.verify_calls+=1
        assert value==bundle
        for ref,spec in zip(value['references'],specs):helper.verify_reference(ref,spec=spec)

    def score(reference,artifact):
        state.score_calls.append((deepcopy(reference),deepcopy(artifact)))
        result=helper.score_lyrics(reference,artifact)
        if state.score_hook:state.score_hook()
        return result

    reference_api=SimpleNamespace(prepare_references=lambda supplied:deepcopy(bundle),
        verify_references=verify,score_reference=score,__file__=str(candidate/'reference_candidate.py'))
    monkeypatch.setattr(driver,'load_references',lambda:reference_api)
    runtime=root/'runtime'/ 'fake-package.py';runtime.parent.mkdir();runtime.write_bytes(b'owned runtime boundary\n')
    state.runtime=runtime
    snapshot={'packages':{'faster-whisper':'fixture','ctranslate2':'fixture'},
              'files':[driver.publication._identity(runtime)]}
    monkeypatch.setattr(driver,'runtime_inventory',lambda:deepcopy(snapshot))
    original_discover=bridge.LocalAdapters.discover
    def discover(self,branch):
        if branch.name=='sound_candidates':return deepcopy(models.sound_selection)
        if branch.name=='lyrics':return original_discover(self,branch)
        return None
    monkeypatch.setattr(bridge.LocalAdapters,'discover',discover)
    monkeypatch.setattr(bridge.LocalAdapters,'baseline',lambda self,path,cache_root:{
        'source':{'sha256':sha(path),'duration_seconds':.001},
        'analysis':{'rhythm':{'status':'unavailable','beats_seconds':[]}},
        'processing':{'implementation_fingerprint':'tiny-baseline'},'warnings':[],'capabilities':[]})
    monkeypatch.setattr(bridge.LocalAdapters,'resources',lambda self:{'available_mib':8192.,'process_tree_mib':32.})
    monkeypatch.setattr(bridge.LocalAdapters,'attach',lambda self,report,branch,artifact:dict(
        deepcopy(report),analysis=dict(report['analysis'],**{branch.argument:deepcopy(artifact)})))
    monkeypatch.setattr(bridge.LocalAdapters,'validate',lambda self,report:None)
    by_path={Path(ref['source']['path']):index for index,ref in enumerate(references)}

    def transcribe(path,folder,**kwargs):
        index=len(state.calls);source_index=by_path[Path(path)]
        state.calls.append({'source_index':source_index,'path':Path(path),**deepcopy(kwargs)})
        state.now+=state.step_seconds
        if index==state.failure_index:raise RuntimeError('bounded fixture worker failure')
        reference=references[source_index]
        artifact=REFERENCE_FIXTURE.artifact(reference,
            state='unintelligible_or_uncertain' if index==state.abstention_index else 'transcribed_candidate',
            text='مقطع تجريبي من حدود النموذج')
        artifact['configuration']['backend']=kwargs['backend']
        artifact['model']=deepcopy(models.models[kwargs['backend']])
        artifact['supervision']={'cleanup_complete':True}
        worker=Path(folder)/'original-worker'/'lyrics.json';worker.parent.mkdir()
        artifact['result_path']=str(worker)
        save(worker,artifact)
        journal=worker.parent/'job-status.json'
        save(journal,{'status':'complete','cleanup_complete':True,
                      'source_sha256':artifact['source_sha256'],'result_sha256':sha(worker)})
        artifact['supervised_worker_artifact']={'path':str(worker),'sha256':sha(worker),
            'status_path':str(journal),'status_sha256':sha(journal)}
        artifact['result_path']=str(Path(folder)/'lyrics-published.json')
        save(artifact['result_path'],artifact)
        if index==0:state.first={'source':Path(path),'raw':worker,'journal':journal,
                                'published':Path(artifact['result_path'])}
        if state.worker_hook:state.worker_hook(index)
        return artifact
    monkeypatch.setattr(lyrics,'transcribe',transcribe)
    original_init=bridge.SharedJobBudget.__init__
    def budget_init(self,**kwargs):
        original_init(self,**kwargs);state.budgets.append(self)
    monkeypatch.setattr(bridge.SharedJobBudget,'__init__',budget_init)
    real_analyze=driver.analyze_automatic
    def analyze(path,**kwargs):
        state.events.append(('analyze',Path(path),kwargs['budget'],kwargs['remaining_tracks']))
        report=real_analyze(path,**kwargs);state.reports.append(report)
        if len(state.reports)==1:
            state.first['automatic']=Path(report['processing']['automatic_manifest_path'])
            state.first['map']=state.first['automatic'].parent/'analysis.json'
        return report
    monkeypatch.setattr(driver,'analyze_automatic',analyze)
    real_capture=driver.capture_dependency_closure
    def capture(*args,**kwargs):
        value=real_capture(*args,**kwargs);state.closures.append(value);return value
    monkeypatch.setattr(driver,'capture_dependency_closure',capture)
    real_save=driver.publication.save
    def writing(path,value):
        real_save(path,value)
        if Path(path).name=='results.json' and value.get('status')=='complete_diagnostic_execution_only':
            state.terminal_written=True
            if state.terminal_hook:
                state.hook_fired=True;state.terminal_hook(Path(path))
    monkeypatch.setattr(driver.publication,'save',writing)
    state.output=root/'output'
    def guard():state.guard_calls+=1
    state.run=lambda:driver.run_comparison(root,output_root=state.output,
                                           supervisor_guard=guard,clock=lambda:state.now)
    return state


def assert_denied(state):
    with pytest.raises((ValueError,RuntimeError,OSError)):state.run()
    if (state.output/'results.json').exists():
        assert read(state.output/'results.json')['status']!='complete_diagnostic_execution_only'


def test_all_six_full_sources_are_paired_once_through_explicit_base_and_turbo(run_case):
    result=run_case.run()
    expected=[(index,backend) for index in range(6) for backend in ('base','turbo-int8')]
    assert [(c['source_index'],c['backend']) for c in run_case.calls]==expected
    assert [(c['source_index'],c['backend']) for c in result['cases']]==expected
    assert all(c['status']=='complete' for c in result['cases'])
    assert len(run_case.reports)==len(run_case.closures)==12


def test_one_budget_instance_and_original_deadline_cover_all_twelve_attempts(run_case):
    run_case.step_seconds=1.
    run_case.run()
    assert len(run_case.budgets)==1
    assert run_case.budgets[0].deadline==700.
    assert len({id(event[2]) for event in run_case.events})==1
    assert [event[3] for event in run_case.events]==list(range(11,-1,-1))
    assert all(call['memory_mib']==3072 and 0<call['timeout_seconds']<=600 for call in run_case.calls)


def test_no_reference_text_or_language_hint_is_passed_to_either_decoder(run_case):
    run_case.run()
    assert len(run_case.calls)==12
    for call in run_case.calls:
        assert set(call)=={'source_index','path','backend','vocal_evidence_path','timeout_seconds','memory_mib'}
        assert isinstance(call['vocal_evidence_path'],str)


def test_short_reference_bundle_is_denied_before_any_decoder(run_case):
    run_case.bundle['references'].pop()
    assert_denied(run_case)
    assert not run_case.calls


def test_claimed_training_disjointness_is_denied_before_any_decoder(run_case):
    run_case.bundle['scope']['training_overlap']='guaranteed disjoint'
    assert_denied(run_case)
    assert not run_case.calls


def test_reference_loading_cannot_rebase_its_own_code_identity(run_case,monkeypatch):
    original=run_case.driver.load_references
    def loading():
        value=original();path=Path(value.__file__)
        path.write_bytes(path.read_bytes()+b'\n# changed during reference loading\n')
        run_case.hook_fired=True
        return value
    monkeypatch.setattr(run_case.driver,'load_references',loading)
    assert_denied(run_case)
    assert run_case.hook_fired and not run_case.calls


def test_worker_failure_and_abstention_remain_in_fixed_order_without_retry(run_case):
    run_case.failure_index=2;run_case.abstention_index=5
    result=run_case.run()
    assert len(run_case.calls)==len(result['cases'])==12
    assert result['cases'][2]['status']=='failed'
    assert result['cases'][2]['diagnostic']['metrics'] is None
    abstention=result['cases'][5]['diagnostic']
    assert abstention['status']=='not_scored_no_accepted_text' and abstention['metrics'] is None
    assert len(run_case.score_calls)==12


def test_whole_comparison_expiry_does_not_create_later_fresh_600_second_jobs(run_case):
    run_case.step_seconds=100.
    assert_denied(run_case)
    assert len(run_case.calls)<=6
    journal=read(run_case.output/'results.json')
    assert len(journal['cases'])==12
    assert any(item['status']=='not_attempted_deadline' for item in journal['cases'])


def target(state,role):
    if role in state.first:return state.first[role]
    return {'profile':state.output/'case-00-base/profile.json',
            'closure':state.output/'case-00-base/closure.json',
            'case':state.output/'case-00-base/case.json',
            'protocol':state.output/'protocol.json',
            'runtime':state.runtime,
            'code':Path(state.backend.__file__),
            'reference_metadata':Path(state.references[0]['files']['metadata']['path']),
            'model':state.models.modules['base'].MODEL_ROOT/'base.pt'}[role]


@pytest.mark.parametrize('role',['source','raw','journal','published','automatic','map',
                                  'profile','closure','case','protocol','runtime','code','reference_metadata'])
def test_earlier_authority_changed_during_later_case_blocks_final_success(run_case,role):
    def later(index):
        if index==6:
            path=target(run_case,role);path.write_bytes(path.read_bytes()+b' ')
            run_case.hook_fired=True
    run_case.worker_hook=later
    assert_denied(run_case)
    assert run_case.hook_fired,'must reach a later real worker before claiming authority rejection'


@pytest.mark.parametrize('role',['source','raw','profile','runtime','code','reference_metadata','model'])
def test_terminal_writer_cannot_mutate_an_earlier_authority_unobserved(run_case,role):
    def terminal(path):
        earlier=target(run_case,role);earlier.write_bytes(earlier.read_bytes()+b' ')
    run_case.terminal_hook=terminal
    assert_denied(run_case)
    assert run_case.hook_fired


def test_terminal_writer_replacement_is_denied_against_intended_bytes(run_case):
    def terminal(path):
        value=read(path);value['scope']['training_overlap']='guaranteed disjoint';save(path,value)
    run_case.terminal_hook=terminal
    assert_denied(run_case)
    assert run_case.hook_fired


def test_deadline_crossed_in_terminal_writer_prevents_success(run_case):
    run_case.terminal_hook=lambda path:setattr(run_case,'now',701.)
    assert_denied(run_case)
    assert run_case.hook_fired


def test_late_scoring_cannot_mutate_earlier_reference_authority(run_case):
    def scoring():
        if len(run_case.score_calls)==12:
            path=target(run_case,'reference_metadata');path.write_bytes(path.read_bytes()+b' ')
            run_case.hook_fired=True
    run_case.score_hook=scoring
    assert_denied(run_case)
    assert run_case.hook_fired


def test_same_buffer_hash_rejects_parsed_artifact_aba(run_case,monkeypatch):
    path=run_case.root/'aba.json';save(path,{'kind':'original'})
    expected=sha(path);original=Path.open;used=[]
    def opened(self,*args,**kwargs):
        if self==path and args and args[0]=='rb' and not used:
            used.append(True);return io.BytesIO(b'{"kind":"modified"}')
        return original(self,*args,**kwargs)
    monkeypatch.setattr(Path,'open',opened)
    with pytest.raises(ValueError,match='Parsed evaluation JSON'):
        run_case.driver.publication._read_bound_json(path,expected)
    assert used and sha(path)==expected
