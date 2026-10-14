"""Twelve software controls; no authentic media or actual child-process claim.

The default case reaches genuine run_child -> consume_grant/from_launch ->
current launcher/driver/LocalAdapters/planner. Other returned-result cases use
the declared internal operation seam. Parent process/resources are controlled.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import stat
import sys
import uuid

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def physical(path):
    parents = []
    for parent in reversed(path.parents):
        row = parent.lstat()
        assert stat.S_ISDIR(row.st_mode) and not stat.S_ISLNK(row.st_mode)
        assert not getattr(row,'st_file_attributes',0) & 0x400
        parents.append((str(parent),row.st_dev,row.st_ino,row.st_mode))
    row = path.lstat()
    assert stat.S_ISREG(row.st_mode) and row.st_nlink == 1
    assert not getattr(row,'st_file_attributes',0) & 0x400
    return (row.st_dev,row.st_ino,row.st_mode,row.st_nlink,row.st_size,
            row.st_mtime_ns,row.st_ctime_ns,tuple(parents))


@pytest.fixture(scope='module',autouse=True)
def source_epoch():
    path = HERE/'SOURCE-PINS.json'
    before = physical(path)
    raw = path.read_bytes()
    assert physical(path) == before
    origin = json.loads(raw)
    def membership():
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'src/djai').glob('*.py')) == origin['production_source_members']
        assert sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').rglob('*.py')) == origin['permanent_test_members']
        assert len(origin['production_source_members']) == 114
        assert len(origin['permanent_test_members']) == 125
    membership()
    retained = []
    for name,expected in origin['files'].items():
        target = ROOT/name
        assert target.resolve() == target and expected['path'] == name
        prior = physical(target)
        body = target.read_bytes()
        assert (len(body),hashlib.sha256(body).hexdigest()) == (expected['bytes'],expected['sha256'])
        assert physical(target) == prior
        retained.append((target,prior,body))
    assert set(origin['production_source_members']+origin['permanent_test_members']) <= set(origin['files'])
    assert {p.relative_to(ROOT).as_posix() for p in HERE.glob('*.py')} <= set(origin['files'])
    yield
    membership()
    for target,prior,body in retained:
        assert physical(target) == prior and target.read_bytes() == body
        assert physical(target) == prior
    assert physical(path) == before and path.read_bytes() == raw
    assert physical(path) == before


def load(path, label):
    spec = importlib.util.spec_from_file_location(label+uuid.uuid4().hex,path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def fixture():
    return load(HERE/'fixture.py','_child_fixture_')


def admitted_copy(tmp_path):
    h = fixture()
    root = tmp_path/'release-project'
    root.mkdir(parents=True)
    folder = h.install_release(root)
    subject = h.load(HERE/'child_candidate.py','_current_release_child_')
    return h,subject,root,folder


def rewrite_release(subject,folder,value):
    raw = json.dumps(value,sort_keys=True,allow_nan=False).encode()
    (folder/'VERIFIED-RELEASE.json').write_bytes(raw)
    # Explicit coherent hostile fixture pin, never production/source mutation.
    subject.LAUNCHER_RELEASE_PIN = (len(raw),hashlib.sha256(raw).hexdigest())


def assert_transport_refusal(value):
    from djai.jobs import WorkerFatalError
    assert len(value.calls) == len(value.grants) == 1
    assert not value.contexts and not value.delegated and not value.results
    assert len(value.errors) == 1 and isinstance(value.errors[0],(ValueError,WorkerFatalError))


def test_d1_current_loader14_release_admits_only_exact_current_scope(tmp_path):
    h,subject,root,folder = admitted_copy(tmp_path/'positive')
    path,rows = subject._admit_default_release(root)
    assert path == folder/'launcher_candidate.py'
    assert len(rows) == 8
    subject._verify_rows(rows)
    release = json.loads((folder/'VERIFIED-RELEASE.json').read_bytes())
    assert release['loader_cases'] == 14 and release['word_driver_cases'] == 17
    assert release['natural_launch_authorized'] is False
    for variant in ('none-pin','old-status','wrong-driver','wrong-loader-scope'):
        h,subject,root,folder = admitted_copy(tmp_path/variant)
        value = json.loads((folder/'VERIFIED-RELEASE.json').read_bytes())
        if variant == 'none-pin':
            subject.LAUNCHER_PIN = None
        elif variant == 'old-status':
            value['status'] = 'actual10GREEN_immutable_new_default_loader_candidate'
            rewrite_release(subject,folder,value)
        elif variant == 'wrong-driver':
            value['driver_reference']['sha256'] = '0'*64
            rewrite_release(subject,folder,value)
        else:
            row = value['loader_qualification_reference']
            qpath = root/row['path']
            q = json.loads(qpath.read_bytes())
            q['status'] = 'unsupported_not_qualified'
            qpath.write_bytes(json.dumps(q,sort_keys=True).encode())
            row.update(h.identity(qpath))
            rewrite_release(subject,folder,value)
        with pytest.raises(ValueError):
            subject._admit_default_release(root)


def test_d2_genuine_default_child_reaches_current_driver_and_honest_unsupported(tmp_path,monkeypatch):
    h = fixture()
    value = h.GrantCase(tmp_path/'grant',monkeypatch,default=True)
    state,observed = h.prepare_default(value,tmp_path/'default',monkeypatch)
    assert value.run() != 0, (value.output,value.errors)
    assert value.output['status'] == 'failed'
    assert len(value.contexts) == len(value.results) == len(value.calls) == len(value.grants) == 1
    assert not value.delegated, 'No injected operation is allowed on the default route.'
    assert not value.errors
    context = value.contexts[0]
    assert context.started == value.started and context.deadline == value.deadline
    assert context._budget is not None and context._budget.deadline == value.deadline
    assert len(context._closures) == 2
    result = value.results[0]
    assert result['status'] == 'unsupported'
    assert result['evaluated_transitions'] == 0 and result['scores'] == {}
    assert result['planning_status'] == 'unsupported' and result['prediction_references'] == {}
    assert json.loads(Path(result['summary_path']).read_bytes()) == result
    assert not (Path(result['summary_path']).parent/'predictions').exists()
    assert observed['loaded'] == 1 and len(state['baseline']) == len(observed['real_adapter']) == 2
    assert not observed['registry'] and observed['workers'] == 0
    assert len(result['analysis_paths']) == 2
    expected = {'dedicated_voice':'deferred_memory','sound_candidates':'deferred_memory',
        'lyrics':'dependency_unavailable','stems':'deferred_memory','sections':'dependency_unavailable',
        'pitch':'deferred_memory','notes':'deferred_memory'}
    for saved_path in result['analysis_paths']:
        saved = json.loads(Path(saved_path).read_bytes())
        assert {row['name']:row['status'] for row in saved['processing']['automatic_branches']} == expected


def test_d3_original_alias_grant_retains_consumed_allowance(tmp_path,monkeypatch):
    value = fixture().GrantCase(tmp_path,monkeypatch)
    assert value.run() == 0, (value.output,value.errors)
    assert len(value.calls) == len(value.grants) == len(value.contexts) == len(value.delegated) == 1
    assert value.contexts[0] is value.delegated[0]
    assert not value.errors
    context = value.contexts[0]
    assert context.started == value.started and context.deadline == value.started+600.
    assert context.deadline-context.clock() < 541.
    binding = value.grants[0][2]['jam_supervisor']['interpreter_launch']
    assert binding['path'] == str(value.launch_alias)
    assert binding['resolved_path'] == str(value.runtime)
    assert value.calls[0][0] == str(value.launch_alias)
    assert context._launch[2]['jam_supervisor']['interpreter_launch'] == binding
    assert value.output['source_inventory_unchanged'] is True


def test_d4_original_regular_interpreter_grant_retains_target(tmp_path,monkeypatch):
    value = fixture().GrantCase(tmp_path,monkeypatch,alias=False)
    assert value.run() == 0, (value.output,value.errors)
    assert len(value.delegated) == len(value.contexts) == 1 and not value.errors
    binding = value.grants[0][2]['jam_supervisor']['interpreter_launch']
    assert binding['path'] == binding['resolved_path'] == str(value.runtime)
    assert binding['link_target'] is None
    assert value.contexts[0].deadline == value.started+600.


def test_d5_coherent_missing_or_forged_alias_refuses_before_operation(tmp_path,monkeypatch):
    for variant in ('missing','wrong-hash'):
        with monkeypatch.context() as mp:
            h = fixture()
            def damage(value,path,digest,launch):
                if variant == 'missing': del launch['jam_supervisor']['interpreter_launch']
                else: launch['jam_supervisor']['interpreter_launch']['sha256'] = '0'*64
                return h.rewrite_consistent(value,path,launch,physical_command=True)
            value = h.GrantCase(tmp_path/variant,mp,damage=damage)
            assert value.run() != 0
            assert_transport_refusal(value)


def test_d6_same_target_alias_replacement_cannot_rebase_owner(tmp_path,monkeypatch):
    h = fixture()
    original = []
    def damage(value,path,digest,launch):
        original.append(value.launch_alias.lstat().st_ino)
        replacement = value.root/'replacement-alias'
        replacement.symlink_to(value.runtime)
        replacement.replace(value.launch_alias)
        assert value.launch_alias.lstat().st_ino != original[0]
        return h.rewrite_consistent(value,path,launch,physical_command=True)
    value = h.GrantCase(tmp_path,monkeypatch,damage=damage)
    assert value.run() != 0
    assert_transport_refusal(value)
    assert value.launch_alias.resolve() == value.runtime
    assert value.launch_alias.lstat().st_ino != original[0]


def test_d7_unknown_controller_cannot_issue_a_coherent_grant(tmp_path,monkeypatch):
    h = fixture()
    value = h.GrantCase(tmp_path,monkeypatch)
    source = value.root/'unrecognized-controller.py'
    source.write_bytes((HERE/'supervisor_candidate.py').read_bytes()+b'\n# unknown source epoch\n')
    old = value.parent
    value.parent = h.load(source,'_unknown_parent_')
    for name in ('PROJECT_ROOT','CHILD_ENTRY','SOURCE_PATHS','RUNTIME_PATHS','time','sys','subprocess'):
        setattr(value.parent,name,getattr(old,name))
    assert value.run() != 0
    assert_transport_refusal(value)
    assert 'Unknown controller source epoch' in str(value.errors[0])


def test_d8_reset_future_or_foreign_original_grant_refuses(tmp_path,monkeypatch):
    variants = [('deadline_monotonic',660.),('started_monotonic',61.),
                ('supervisor_pid',99999),('supervisor_birth',6.5)]
    for field,new in variants:
        with monkeypatch.context() as mp:
            h = fixture()
            def damage(value,path,digest,launch):
                launch['execution'][field] = value.started+new if field.endswith('_monotonic') else new
                return h.rewrite_consistent(value,path,launch)
            value = h.GrantCase(tmp_path/field,mp,damage=damage)
            assert value.run() != 0
            assert_transport_refusal(value)


def test_d9_genuine_import_cannot_replace_original_release_or_launcher(tmp_path,monkeypatch):
    for target_name,kind in [('VERIFIED-RELEASE.json','same-byte'),('launcher_candidate.py','changed')]:
        with monkeypatch.context() as mp:
            h,subject,root,folder = admitted_copy(tmp_path/target_name)
            target = folder/target_name
            original = target.lstat().st_ino
            raw = target.read_bytes()
            real_spec = subject.importlib.util.spec_from_file_location
            reached = []
            def observed_spec(name,path,*args,**kwargs):
                spec = real_spec(name,path,*args,**kwargs)
                execute = spec.loader.exec_module
                def execute_then_replace(module):
                    execute(module)
                    assert callable(module.launch)
                    replacement = folder/'foreign-replacement'
                    replacement.write_bytes(raw if kind == 'same-byte' else raw+b'\n# foreign\n')
                    replacement.replace(target)
                    reached.append(True)
                spec.loader.exec_module = execute_then_replace
                return spec
            mp.setattr(subject.importlib.util,'spec_from_file_location',observed_spec)
            with pytest.raises(ValueError,match='authority changed'):
                subject._default_operation(root,root/'unused',execution_context=None)
            assert reached == [True]
            assert target.lstat().st_ino != original
            assert target.read_bytes() == (raw if kind == 'same-byte' else raw+b'\n# foreign\n')


def test_d10_typed_noncomplete_results_keep_zero_score_semantics(tmp_path,monkeypatch):
    valid = [{'status':s,'evaluated_transitions':0,'scores':{}} for s in ('unsupported','incomplete','failed')]
    invalid = [{'status':'unknown','evaluated_transitions':0,'scores':{}},
        {'status':'unsupported','evaluated_transitions':1,'scores':{}},
        {'status':'incomplete','evaluated_transitions':0,'scores':{'invalid':True}}]
    for index,expected in enumerate(valid+invalid):
        with monkeypatch.context() as mp:
            h = fixture()
            def operation(value,root,output,context):
                output.mkdir()
                (output/'typed.json').write_bytes(json.dumps(expected).encode())
                return deepcopy(expected)
            value = h.GrantCase(tmp_path/str(index),mp,delegate=operation)
            code = value.run()
            assert len(value.contexts) == len(value.delegated) == 1
            assert value.contexts[0].deadline == value.started+600.
            if index < len(valid):
                assert code == 0 and not value.errors and value.results == [expected]
            else:
                assert code != 0 and not value.results
                assert len(value.errors) == 1 and isinstance(value.errors[0],ValueError)
                assert 'honest zero-score' in str(value.errors[0])


def test_d11_original_resource_error_propagates_without_unsupported_success(tmp_path,monkeypatch):
    from djai.jobs import WorkerResourceError
    error = WorkerResourceError('original deadline/resource control')
    def operation(value,root,output,context): raise error
    value = fixture().GrantCase(tmp_path,monkeypatch,delegate=operation)
    assert value.run() != 0
    assert len(value.contexts) == len(value.delegated) == 1
    assert value.errors == [error] and not value.results


def test_d12_terminal_original_authorities_reject_reached_late_corruption(tmp_path,monkeypatch):
    for variant in ('unchanged','source','grant','journal','budget','native-buffer','membership'):
        with monkeypatch.context() as mp:
            def operation(value,root,output,context):
                if variant == 'source': value.source.write_bytes(b'changed original source')
                elif variant == 'grant':
                    with context._launch[0].open('ab') as stream: stream.write(b'\n')
                elif variant == 'journal':
                    with (context._launch[0].parent/'result.json').open('ab') as stream: stream.write(b'\n')
                elif variant == 'budget': context.deadline += 1
                elif variant == 'native-buffer': context._launch[2]['duration_seconds'] = 59.
                elif variant == 'membership': (root/'src/djai/foreign.py').write_bytes(b'# new module\n')
                return {'status':'complete_technical_diagnostic','evaluated_transitions':0,'scores':{}}
            value = fixture().GrantCase(tmp_path/variant,mp,delegate=operation)
            code = value.run()
            assert len(value.contexts) == len(value.delegated) == 1
            if variant == 'unchanged':
                assert code == 0 and not value.errors and len(value.results) == 1
            else:
                assert code != 0 and not value.results
                assert len(value.errors) == 1 and isinstance(value.errors[0],ValueError)
