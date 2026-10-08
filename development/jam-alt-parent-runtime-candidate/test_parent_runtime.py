"""Actual parent main/runtime locator; one bounded real Python prefix probe.

The probe executes only stdlib sys/json, using the executable actually supplied
by the candidate to Popen. No real DJ child/model operation or new environment.
Other cases use tiny opaque runtime/link fixtures and explicit process facade.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
import uuid

import pytest

HERE=Path(__file__).resolve().parent


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Case:
    def __init__(self,tmp_path,monkeypatch,*,alias=None,change=None,probe=False,headroom=4096):
        spec=importlib.util.spec_from_file_location('_parent_runtime_'+uuid.uuid4().hex,HERE/'supervisor_candidate.py')
        self.parent=importlib.util.module_from_spec(spec);sys.modules[spec.name]=self.parent;spec.loader.exec_module(self.parent)
        root=tmp_path/'project';(root/'src/djai').mkdir(parents=True)
        (root/'src/djai/__init__.py').write_bytes(b'# original primary code as data\n')
        self.root=root;self.calls=[];self.observed=None;self.reached=False;self.grant=None
        sources=[]
        for i in range(2):
            f=root/('source-'+str(i)+'.mp3');f.write_bytes(b'opaque input; no media decode'+bytes([i]));sources.append(f)
        runtime=root/'primary-target';runtime.write_bytes(b'original opaque interpreter identity')
        other=root/'different-target';other.write_bytes(b'different original runtime identity')
        self.target=runtime;self.other=other
        if alias is None:
            alias=root/'python-alias';alias.symlink_to(runtime)
        self.alias=Path(alias);self.resolved=self.alias.resolve()
        tools={}
        for role in ('ffmpeg','ffprobe'):
            f=root/(role+'-identity');f.write_bytes(('original '+role+' runtime; no decoder').encode());tools[role]=f
        self.tools=tools
        from djai import audio
        monkeypatch.setattr(audio,'executable',lambda name:str(tools[name]))
        self.parent.sys=SimpleNamespace(executable=str(self.alias))
        self.parent.PROJECT_ROOT=root;self.parent.SOURCE_PATHS=tuple(sources)
        # Existing child entry is inert data for this parent-only admission gate.
        self.parent.CHILD_ENTRY=HERE/'frozen-original-supervisor_candidate.py'
        assert self.parent.RUNTIME_PATHS is None, 'Exercise real default locator, not an injected certificate.'
        self.parent.time=SimpleNamespace(monotonic=lambda:100.,sleep=lambda seconds:None)
        self.parent.psutil=SimpleNamespace(Process=lambda pid=None:SimpleNamespace(pid=pid or 12345,
            create_time=lambda:5.5,is_running=lambda:True,children=lambda recursive:[],kill=lambda:None),
            virtual_memory=lambda:SimpleNamespace(available=headroom*1024**2),NoSuchProcess=RuntimeError)
        real_prepare=self.parent.prepare_launch_grant
        def prepare(*args,**kwargs):
            result=real_prepare(*args,**kwargs)
            self.reached=True
            self.grant=json.loads(Path(result['reference']['path']).read_bytes())
            if change is not None:change(self)
            return result
        self.parent.prepare_launch_grant=prepare
        case=self
        class Process:
            pid=54321;returncode=0
            def __init__(self,command,**kwargs):
                case.calls.append(list(command))
                if probe:
                    # Transparent executable-selection observation; original
                    # subprocess is not globally monkeypatched.
                    result=subprocess.run([command[0],'-B','-c',
                        'import json,sys; print(json.dumps({"prefix":sys.prefix,"base_prefix":sys.base_prefix,"executable":sys.executable}))'],
                        capture_output=True,text=True,timeout=15,check=True)
                    case.observed=json.loads(result.stdout)
                kwargs['stdout'].write(b'parent-runtime selection probe only; no DJ child protocol')
            def poll(self):return self.returncode
            def wait(self,timeout=None):return self.returncode
        # Private namespace: never intercept subprocess used by the probe.
        facade=dict(vars(subprocess));facade['Popen']=Process
        self.parent.subprocess=SimpleNamespace(**facade)
    def run(self):
        result=self.parent.main(['--jam-alt-launcher'])
        files=list((self.root/'.runtime/verification').glob('guarded-*/result.json'))
        assert len(files)==1
        self.saved=json.loads(files[0].read_bytes())
        return result


@pytest.mark.skipif(os.name!='posix',reason='Actual installed primary venv symlink/prefix is a Linux-specific gate.')
def test_real_primary_venv_alias_launch_preserves_existing_environment(tmp_path,monkeypatch):
    alias=Path(sys.executable).absolute()
    assert alias.is_symlink() and sys.prefix!=sys.base_prefix, 'Run in existing guarded primary venv; do not create an environment.'
    case=Case(tmp_path,monkeypatch,alias=alias,probe=True)
    assert case.run()==0,case.saved
    assert case.reached and len(case.calls)==1 and case.observed is not None
    assert case.observed['prefix']==sys.prefix, 'Resolving argv loses the existing primary venv package context.'
    assert case.calls[0][0]==str(alias)
    implementation=case.grant['execution']['implementation']
    assert implementation['python_path']==str(alias.resolve())
    assert implementation['python_sha256']==digest(alias.resolve())
    binding=case.grant['jam_supervisor']['interpreter_launch']
    assert binding['path']==str(alias) and binding['resolved_path']==str(alias.resolve())
    assert binding['sha256']==digest(alias.resolve())


@pytest.mark.parametrize('change',['replace-target','remove-alias','replace-link-same-target'])
def test_original_alias_change_after_capture_refuses_before_popen(tmp_path,monkeypatch,change):
    def damage(case):
        if change=='replace-target':
            case.alias.unlink();case.alias.symlink_to(case.other)
        elif change=='remove-alias':case.alias.unlink()
        else:
            replacement=case.root/'replacement-link';replacement.symlink_to(case.target)
            os.replace(replacement,case.alias)
    case=Case(tmp_path,monkeypatch,change=damage)
    assert case.run()!=0 and case.saved['status']=='failed'
    assert case.reached, 'Original source/runtime capture must complete before the alias mutation.'
    assert case.calls==[], 'Alias must remain bound immediately before the actual one Popen.'


def test_original_physical_runtime_bytes_changed_after_capture_refuses_before_popen(tmp_path,monkeypatch):
    case=Case(tmp_path,monkeypatch,change=lambda c:c.target.write_bytes(b'changed interpreter target'))
    assert case.run()!=0 and case.saved['status']=='failed'
    assert case.reached and case.calls==[]


def test_default_locator_retains_all_four_original_physical_hash_roles(tmp_path,monkeypatch):
    case=Case(tmp_path,monkeypatch,alias=None)
    assert case.run()==0,case.saved
    assert case.reached and len(case.calls)==1
    rows=case.grant['execution']['implementation']
    for role in ('python','supervisor_python'):
        assert rows[role+'_path']==str(case.resolved) and rows[role+'_sha256']==digest(case.resolved)
    for role,path in case.tools.items():
        assert rows[role+'_path']==str(path.resolve()) and rows[role+'_sha256']==digest(path)


def test_missing_launch_headroom_refuses_before_locator_or_popen(tmp_path,monkeypatch):
    case=Case(tmp_path,monkeypatch,headroom=512)
    assert case.run()!=0 and case.saved['status']=='failed'
    assert not case.reached and not case.calls
