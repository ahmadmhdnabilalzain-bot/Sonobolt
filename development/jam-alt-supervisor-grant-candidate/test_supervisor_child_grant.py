"""Actual copied supervisor main -> one fake Popen -> real child grant boundary.

Only process/resource/clock observations and the costly launcher operation are
facades. Fresh journals, source bytes, grant buffers and hashes are genuine.
No kernel containment, recording, model or actual child process claim follows.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import sys
import time
import uuid
import pytest

HERE=Path(__file__).resolve().parent


def load(name,filename):
    spec=importlib.util.spec_from_file_location(name+'_'+uuid.uuid4().hex,HERE/filename)
    module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
    return module


class Fixture:
    def __init__(self,tmp_path,monkeypatch,damage=None):
        self.parent=load('_jam_grant_supervisor','supervisor_candidate.py')
        self.child=load('_jam_grant_child','child_candidate.py')
        self.root=tmp_path/'project';(self.root/'src/djai').mkdir(parents=True)
        self.source=self.root/'src/djai/__init__.py';self.source.write_bytes(b'# original byte authority\n')
        self.sources=[]
        for index in range(2):
            path=self.root/('original-'+str(index)+'.mp3');path.write_bytes(('opaque original '+str(index)).encode())
            self.sources.append(path)
        self.runtime=self.root/'runtime-anchor';self.runtime.write_bytes(b'opaque runtime identity only')
        self.calls=[];self.delegated=[];self.errors=[];self.grants=[];self.damage=damage;self.phase='parent'
        self.parent_pid=12345;self.parent_birth=5.5
        # Same-machine monotonic domain required by genuine from_launch. The
        # parent's clock boundary presents an original start sixty seconds old.
        self.started=time.monotonic()-60.;self.deadline=self.started+600.
        from djai import audio
        monkeypatch.setattr(audio,'ROOT',self.root)
        def process(pid=None):
            if pid is None:
                return SimpleNamespace(pid=self.parent_pid if self.phase=='parent' else 54321,ppid=lambda:self.parent_pid,
                    parent=lambda:process(self.parent_pid),create_time=lambda:self.parent_birth,
                    is_running=lambda:True,children=lambda recursive:[],memory_info=lambda:SimpleNamespace(rss=1024))
            return SimpleNamespace(pid=pid,create_time=lambda:self.parent_birth,is_running=lambda:True,
                children=lambda recursive:[],memory_info=lambda:SimpleNamespace(rss=1024),
                cmdline=lambda:[sys.executable,str(HERE/'supervisor_candidate.py'),'--jam-alt-launcher'])
        for module in (self.parent,self.child):
            monkeypatch.setattr(module.psutil,'Process',process)
            monkeypatch.setattr(module.psutil,'virtual_memory',lambda:SimpleNamespace(available=4096*1024**2))
        # Separate namespaces avoid rebasing the parent's clock when child shares time.
        monkeypatch.setattr(self.parent,'time',SimpleNamespace(monotonic=lambda:self.started,sleep=lambda value:None))
        monkeypatch.setattr(self.parent,'PROJECT_ROOT',self.root)
        monkeypatch.setattr(self.parent,'CHILD_ENTRY',HERE/'child_candidate.py')
        monkeypatch.setattr(self.parent,'SOURCE_PATHS',tuple(self.sources))
        monkeypatch.setattr(self.parent,'RUNTIME_PATHS',{key:self.runtime for key in ('python','supervisor_python','ffmpeg','ffprobe')})
        self.output=None
        fixture=self
        class Process:
            pid=54321
            returncode=0
            def __init__(self,command,**kwargs):
                fixture.calls.append(list(command))
                if '--grant' not in command:
                    assert command==['controlled-original-command']
                    return
                assert kwargs['cwd']==fixture.root and kwargs['stdin']==fixture.parent.subprocess.DEVNULL
                gp=Path(command[command.index('--grant')+1]);sha=command[command.index('--sha256')+1]
                value=json.loads(gp.read_bytes());fixture.grants.append((gp,sha,value))
                execution=value['execution']
                assert value['launch_schema_version']=='1.0' and execution['policy_version']=='supervised-automatic-mix-v1'
                assert execution['started_monotonic']==fixture.started and execution['deadline_monotonic']==fixture.deadline
                assert execution['memory_mib']==3072 and execution['available_floor_mib']==256
                assert execution['supervisor_pid']==fixture.parent_pid and execution['supervisor_birth']==fixture.parent_birth
                if fixture.damage is not None:sha=fixture.damage(fixture,gp,sha,value)
                def operation(project_root,output_root,*,execution_context):
                    from djai.mix_execution import ExecutionContext
                    assert isinstance(execution_context,ExecutionContext)
                    assert project_root==fixture.root and output_root==gp.parent/'worker'
                    assert execution_context.started==fixture.started and execution_context.deadline==fixture.deadline
                    assert 530. < execution_context.deadline-execution_context.clock() <= 540., 'Child must retain consumed original allowance, not reset600.'
                    execution_context.guard()
                    fixture.delegated.append(execution_context)
                    return {'status':'complete_technical_diagnostic','evaluated_transitions':0,'scores':{}}
                fixture.phase='child'
                try:
                    result=fixture.child.run_child(gp,sha,operation=operation)
                    assert result['status']=='complete_technical_diagnostic'
                    kwargs['stdout'].write(json.dumps(result).encode());kwargs['stdout'].flush()
                except Exception as error:
                    fixture.errors.append(error);self.returncode=2
                finally:fixture.phase='parent'
            def poll(self):return self.returncode
            def wait(self,timeout=None):return self.returncode
        monkeypatch.setattr(self.parent.subprocess,'Popen',Process)
    def run(self,linked=True):
        code=self.parent.main(['--jam-alt-launcher'] if linked else ['--','controlled-original-command'])
        paths=list((self.root/'.runtime/verification').glob('guarded-*/result.json'))
        assert len(paths)==1
        self.output=json.loads(paths[0].read_bytes())
        return code


def rewrite(path,value):
    raw=json.dumps(value,allow_nan=False,sort_keys=True).encode();path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def test_original_guard_generic_command_control(tmp_path,monkeypatch):
    case=Fixture(tmp_path,monkeypatch)
    assert case.run(False)==0 and case.output['status']=='complete'
    assert case.calls==[['controlled-original-command']] and not case.grants and not case.delegated
    assert case.output['source_inventory_unchanged'] is True


def test_actual_supervisor_launch_transports_original_start_and_remaining_allowance(tmp_path,monkeypatch):
    case=Fixture(tmp_path,monkeypatch)
    assert case.run()==0,case.output
    assert len(case.calls)==len(case.grants)==len(case.delegated)==1 and not case.errors
    gp,sha,value=case.grants[0]
    assert hashlib.sha256(gp.read_bytes()).hexdigest()==sha
    assert case.output['supervisor_grant']['sha256']==sha
    assert value['jam_supervisor']['policy_version']=='jam-alt-original-supervisor-grant-v1'
    assert value['jam_supervisor']['project_root']==str(case.root) and value['output_root']==str(gp.parent/'worker')
    assert value['paths']==[str(path) for path in case.sources] and value['duration_seconds']==60.
    assert [row['sha256'] for row in value['execution']['source_identities']]==[hashlib.sha256(path.read_bytes()).hexdigest() for path in case.sources]
    assert case.output['elapsed_seconds']==0. and case.output['source_inventory_unchanged'] is True


@pytest.mark.parametrize('field,new_value',[
    ('deadline_monotonic',660.),('started_monotonic',61.),
    ('memory_mib',4096),('available_floor_mib',128),
    ('supervisor_pid',99999),('supervisor_birth',6.5)])
def test_real_child_never_delegates_reset_future_or_foreign_owner_grant(tmp_path,monkeypatch,field,new_value):
    def damage(case,path,sha,value):
        value['execution'][field] = (case.started+new_value if field in ('started_monotonic','deadline_monotonic') else new_value)
        return rewrite(path,value)
    case=Fixture(tmp_path,monkeypatch,damage)
    assert case.run()!=0 and case.output['status']=='failed'
    assert len(case.calls)==len(case.grants)==1 and not case.delegated
    from djai.jobs import WorkerFatalError
    assert len(case.errors)==1 and isinstance(case.errors[0],(ValueError,WorkerFatalError))


@pytest.mark.parametrize('target',['source-bytes','grant-hardlink','foreign-command','output-escape'])
def test_actual_launch_source_physical_and_command_authorities_fail_before_operation(tmp_path,monkeypatch,target):
    def damage(case,path,sha,value):
        if target=='source-bytes':case.sources[0].write_bytes(b'# changed original source authority\n');return sha
        if target=='grant-hardlink':
            import os
            os.link(path,tmp_path/'grant-alias');return sha
        if target=='foreign-command':value['jam_supervisor']['command']=[sys.executable,str(tmp_path/'foreign.py')]
        else:value['output_root']=str(tmp_path/'foreign-output')
        return rewrite(path,value)
    case=Fixture(tmp_path,monkeypatch,damage)
    assert case.run()!=0 and case.output['status']=='failed'
    assert len(case.grants)==len(case.calls)==1 and not case.delegated
    from djai.jobs import WorkerFatalError
    assert case.errors and isinstance(case.errors[0],(ValueError,WorkerFatalError))


def test_grant_reference_contains_original_source_not_current_rebaseline(tmp_path,monkeypatch):
    case=Fixture(tmp_path,monkeypatch)
    original=hashlib.sha256(case.source.read_bytes()).hexdigest()
    assert case.run()==0,case.output
    assert case.grants[0][2]['jam_supervisor']['source_hashes'][str(case.source)]==original
    assert case.output['source_hashes_at_launch']==case.grants[0][2]['jam_supervisor']['source_hashes']


def test_unrequested_child_command_is_not_a_grant_mode_alias(tmp_path,monkeypatch):
    case=Fixture(tmp_path,monkeypatch)
    with pytest.raises(SystemExit) as error:
        case.parent.main(['--jam-alt-launcher','--','foreign-child'])
    assert error.value.code==2 and not case.calls and not case.delegated
