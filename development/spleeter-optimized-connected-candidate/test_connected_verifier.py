"""Connected original pipeline: real tiny WAV/JSON and real schema/hash audits.

Only numerical modules, interpreter/version observations and process/resource
boundaries are simulated. Profiling observes genuine audits; it never replaces
them. Private copies contain every intentionally mutated implementation file.
"""
from copy import deepcopy
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace as NS

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
ORIGINAL=ROOT/'development/spleeter-runtime-candidate'
NAMES=('runtime_candidate.py','external_contract.py','isolated_worker.py',
       'isolated_backend.py','isolated_entry.py','isolated_main.py',
       'selection_verifier_candidate.py')


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


backend_fixture=load('_v3_connected_backend_fixtures',ORIGINAL/'test_isolated_backend.py')
external_fixture=load('_v3_connected_external_fixtures',ORIGINAL/'test_external_assets.py')
direct_fixture=load('_v3_connected_parent_fixtures',
    ROOT/'development/jobs-supervisor-isolated-candidate/test_direct_isolated.py')
audio=backend_fixture.fixture


class Trace:
    """Observe context/schema frames and real descriptor-returned byte counts."""
    def __init__(self):
        self.schemas=[];self.constructors=[];self.repeats=[];self.active=[]
    def profile(self,frame,event,arg):
        name=frame.f_code.co_name;filename=Path(frame.f_code.co_filename).name
        if event=='call':
            if name=='installed_selection' and filename=='runtime_candidate.py':
                self.schemas.append((frame.f_locals.get('model_root'),frame.f_locals.get('runtime_root')))
            if filename=='selection_verifier_candidate.py' and name=='__init__':
                self.constructors.append(frame.f_locals['self'])
            if filename=='selection_verifier_candidate.py' and name=='assert_frozen':
                ancestors=[];cursor=frame.f_back
                while cursor is not None:
                    ancestors.append(cursor.f_code.co_name);cursor=cursor.f_back
                row={'object':frame.f_locals['self'],'ancestors':ancestors,
                     'files':set(),'bytes':Counter()}
                self.repeats.append(row);self.active.append((frame,row))
        elif event=='return':
            self.active[:]=[(owner,row) for owner,row in self.active if owner is not frame]
    def __enter__(self):
        self.previous=sys.getprofile();self.previous_read=os.read
        def observed_read(fd,size):
            raw=self.previous_read(fd,size)
            if self.active:
                path=os.readlink('/proc/self/fd/'+str(fd))
                for _,row in self.active:
                    row['files'].add(path);row['bytes'][path]+=len(raw)
            return raw
        os.read=observed_read
        sys.setprofile(self.profile)
        return self
    def __exit__(self,*args):
        try:os.read=self.previous_read
        finally:sys.setprofile(self.previous)


class DeferredEntry:
    """Import the actual entry at public dispatch, not fixture construction.

    The intentionally old backend pin must fail inside the tested action. The
    fixture still prepares its real context against the identical original d50
    contract; it never suppresses the entry's actual source-pin validation.
    """
    def __init__(self,path):
        self.path=path;self.module=None
    def __getattr__(self,name):
        if self.module is None:
            self.module=load('_optimized_connected_private_entry',self.path)
        return getattr(self.module,name)


@pytest.fixture
def case(tmp_path,monkeypatch):
    installation=tmp_path/'installation';installation.mkdir()
    job,modules,options,events,imports,provider,descriptor=backend_fixture.setup(installation,monkeypatch)
    model=Path(job['selection']['model_root']);runtime=Path(job['selection']['runtime_root'])
    _,external=external_fixture.enlarge(model,runtime,installation)
    job['selection']=audio.runtime.installed_selection(model,runtime)
    private=tmp_path/'private-runtime-code';private.mkdir()
    for name in NAMES:shutil.copyfile(HERE/'runtime'/name,private/name)
    entry=DeferredEntry(private/'isolated_entry.py')
    verifier_module=load('_v3_connected_private_verifier',private/'selection_verifier_candidate.py')
    contract=load('_optimized_connected_original_contract',private/'runtime_candidate.py')
    request=tmp_path/'request.json';audio.runtime_tests.write(request,job)
    c=NS(job=job,model=model,runtime=runtime,external=external,code=private,entry=entry,
         verifier_module=verifier_module,contract=contract,modules=modules,options=options,
         events=events,imports=imports,publisher_provider=provider,descriptor=descriptor,
         request=request,request_hash=audio.digest(request),hook=False,providers=[])
    separator=modules['spleeter.separator'].Separator
    class ObservedSeparator(separator):
        def separate(self,*args,**kwargs):
            c.providers.append(provider.default())
            return super().separate(*args,**kwargs)
    modules['spleeter.separator'].Separator=ObservedSeparator
    return c


def loader(c):
    def selected_backend(selection,**handoff):
        return c.entry._BACKEND.load_backend(selection,**c.options,**handoff)
    return selected_backend


def execute(c):
    return c.entry.run_bound_request(c.request,c.request_hash,backend_loader=loader(c))


def context(c,selection=None):
    return c.verifier_module.FrozenSelectionVerifier(
        c.job['selection'] if selection is None else selection,contract=c.contract)


def changed(c,role):
    if role=='runtime-tree':(c.runtime/'unapproved-added.py').write_bytes(b'unknown new runtime member');return
    if role=='model-tree':(c.model/'unapproved-added.meta').write_bytes(b'unknown new model member');return
    path={'model':c.model/'model.index','runtime':c.runtime/'package-code.py',
          'external':Path(c.external[1]['path']),
          'verifier':c.code/'selection_verifier_candidate.py'}[role]
    before=path.stat();raw=path.read_bytes();assert raw
    path.write_bytes(bytes([raw[0]^1])+raw[1:])
    os.utime(path,ns=(before.st_atime_ns,before.st_mtime_ns))


def clean_child(c):
    assert {p.name for p in Path(c.job['destination']).iterdir()}=={'unrelated.txt'}
    assert audio.digest(Path(c.job['source']))==c.job['source_sha256']
    assert c.publisher_provider.__dict__['default'] is c.descriptor


def test_original_connected_output_is_finite_exact_frame_and_preserves_gain(case):
    c=case;result=execute(c)
    assert result['status']=='complete' and result['canonical_frames']==32
    assert result['source_sha256']==c.job['source_sha256']
    assert audio.read_float(Path(result['canonical_path']))==[(.25,-.125)]*32
    for row in result['stems']:
        assert audio.read_float(Path(row['path']))==[(.0625,-.03125)]*32
    assert json.loads(Path(result['result_path']).read_bytes())==result
    assert c.publisher_provider.__dict__['default'] is c.descriptor


def test_child_constructs_one_genuine_context_and_runs_full_schema_once(case):
    with Trace() as seen:result=execute(case)
    assert result['status']=='complete'
    assert len(seen.constructors)==1,'Entry must construct exactly one child baseline.'
    assert len(seen.schemas)==1,'One genuine baseline, no per-stage schema reconstruction.'


def test_same_child_verifier_reaches_entry_worker_backend_and_installed_provider(case):
    with Trace() as seen:execute(case)
    assert len(seen.constructors)==1
    expected=seen.constructors[0]
    assert seen.repeats and all(row['object'] is expected for row in seen.repeats)
    for site in ('run_bound_request','work','_verify','get'):
        assert any(site in row['ancestors'] for row in seen.repeats),site
    assert case.providers and case.providers[0].__class__.__module__!=case.contract.__name__


def test_each_connected_repeat_still_hashes_every_original_selected_file(case):
    with Trace() as seen:execute(case)
    required={row['path'] for row in case.job['selection']['local_assets']}
    assert seen.repeats,'A no-op audit or unchanged original path cannot establish this gate.'
    for row in seen.repeats:assert required<=row['files']


def test_provider_lookup_does_not_reconstruct_schema_or_allow_network(case):
    with Trace() as seen:execute(case)
    assert case.providers
    installed=case.providers[0]
    with Trace() as lookup:
        assert installed.get('4stems')==str(case.model)
    assert lookup.schemas==[] and len(lookup.repeats)==1
    with pytest.raises(ValueError):installed.get('2stems')
    with pytest.raises(RuntimeError,match='disabled'):installed.download('4stems')


@pytest.mark.parametrize('phase,role',[
    ('version','model'),('import','runtime'),('cpu','external'),
    ('resample','runtime-tree'),('provider','model-tree'),('model','model'),
    ('writer','runtime'),('restore','external'),('model','verifier')])
def test_real_callback_mutation_never_retains_completed_child_publication(case,monkeypatch,phase,role):
    c=case
    def damage():
        if not c.hook:c.hook=True;changed(c,role)
    if phase=='version':
        original=c.options['version_reader']
        def observe(name):value=original(name);damage();return value
        c.options['version_reader']=observe
    elif phase=='import':
        original=c.options['module_loader']
        def observe(name):value=original(name);damage();return value
        c.options['module_loader']=observe
    elif phase=='cpu':
        original=c.modules['tensorflow'].config.set_visible_devices
        def observe(*args):value=original(*args);damage();return value
        c.modules['tensorflow'].config.set_visible_devices=observe
    elif phase=='resample':
        audio.wav(Path(c.job['source']),[(.25,-.125)]*32,rate=48000,mode='wb')
        c.job['source_sha256']=audio.digest(Path(c.job['source']))
        audio.runtime_tests.write(c.request,c.job);c.request_hash=audio.digest(c.request)
        original=c.modules['scipy.signal'].resample_poly
        def observe(*args,**kwargs):value=original(*args,**kwargs);damage();return value
        c.modules['scipy.signal'].resample_poly=observe
    elif phase in {'provider','model'}:
        original=c.modules['spleeter.separator'].Separator
        class ChangedSeparator(original):
            def separate(self,*args,**kwargs):
                if phase=='provider':damage()
                value=super().separate(*args,**kwargs)
                if phase=='model':damage()
                return value
        c.modules['spleeter.separator'].Separator=ChangedSeparator
    elif phase=='writer':
        original=c.entry._BACKEND.write_reserved_float
        def observe(*args,**kwargs):value=original(*args,**kwargs);damage();return value
        monkeypatch.setattr(c.entry._BACKEND,'write_reserved_float',observe)
    else:
        original=c.entry._BACKEND._Backend.install_provider
        def observe(self,provider):
            restore=original(self,provider)
            def after():value=restore();damage();return value
            return after
        monkeypatch.setattr(c.entry._BACKEND._Backend,'install_provider',observe)
    with pytest.raises((ValueError,OSError,RuntimeError)):execute(c)
    assert c.hook,'The intended callback must have executed before rejection.'
    clean_child(c)


def test_module_file_read_observer_cannot_be_skipped_by_adjacent_audit_coalescing(case,monkeypatch):
    c=case;contract=c.entry._BACKEND._CONTRACT;original=contract._file
    numpy_path=str(Path(c.modules['numpy'].__file__))
    def observe(path,expected=None):
        answer=original(path,expected)
        if str(Path(path))==numpy_path and c.imports and not c.hook:
            c.hook=True;changed(c,'model-tree')
        return answer
    monkeypatch.setattr(contract,'_file',observe)
    with pytest.raises((ValueError,OSError,RuntimeError)):execute(c)
    assert c.hook and not any(row[0]=='separate' for row in c.events)
    clean_child(c)


@pytest.fixture
def parent(case,tmp_path,monkeypatch):
    monkeypatch.setattr(direct_fixture.lifecycle,'STAGE',HERE)
    parent_root=tmp_path/'parent';parent_root.mkdir()
    h=direct_fixture.harness.__wrapped__(parent_root,monkeypatch)
    h.source=Path(case.job['source']);h.selection=case.job['selection']
    h.original_source=h.source.read_bytes()
    h.verifier=context(case);h.case=case
    def launch(command,**kwargs):
        h.commands.append(list(command));h.environments.append(kwargs['env'])
        request=Path(command[-1]);h.destination=request.parent
        digest=command[command.index('--request-sha256')+1]
        h.record=case.entry.run_bound_request(request,digest,backend_loader=loader(case))
        h.events.append('launch');return h.handle
    monkeypatch.setattr(h.module.subprocess,'Popen',launch)
    return h


def run_parent(h,*,selected_context=True,context_override=None):
    extra={'_verifier':h.verifier if context_override is None else context_override} if selected_context else {}
    return h.module.run_isolated_worker(h.source,h.tmp_path/'outputs',selection=h.selection,
        timeout_seconds=7,memory_mib=3072,scan_audio=h.scan_audio,**extra)


def test_parent_default_route_still_has_one_supervised_launch_and_original_cleanup(parent):
    h=parent;result=run_parent(h,selected_context=False)
    assert result['status']=='complete' and result['supervision']['cleanup_complete'] is True
    assert len(h.commands)==1 and not h.child.is_running() and h.unrelated.kill_calls==0
    assert '-I' in h.commands[0] and '-B' in h.commands[0]
    assert h.source.read_bytes()==h.original_source


def test_connected_parent_reuses_provided_context_and_child_builds_independent_baseline(parent):
    h=parent
    with Trace() as seen:result=run_parent(h)
    assert result['status']=='complete' and len(h.commands)==1
    assert len(seen.schemas)==1,'Only the new child baseline may reconstruct schema in this call.'
    assert len(seen.constructors)==1 and seen.constructors[0] is not h.verifier
    used={id(row['object']) for row in seen.repeats}
    assert used=={id(h.verifier),id(seen.constructors[0])}
    assert any('verify_authorities' in row['ancestors'] and row['object'] is h.verifier for row in seen.repeats)
    assert any('validate_publication' in row['ancestors'] and row['object'] is h.verifier for row in seen.repeats)


@pytest.mark.parametrize('kind',['arbitrary-object','rebased-context','different-selection'])
def test_parent_refuses_unbound_context_before_any_launch(parent,tmp_path,kind):
    h=parent;bad=h.verifier
    if kind=='arbitrary-object':bad=object()
    elif kind=='rebased-context':bad._selection=b'{}'
    else:
        other=tmp_path/'other-installation';other.mkdir()
        model,runtime,_,_=external_fixture.installed(other)
        bad=context(h.case,h.case.contract.installed_selection(model,runtime))
    with pytest.raises((ValueError,RuntimeError)):run_parent(h,context_override=bad)
    assert h.commands==[]


@pytest.mark.parametrize('callback,role',[
    ('scan','model'),('scan','runtime-tree'),('terminal','external'),
    ('terminal','model-tree'),('terminal','verifier')])
def test_parent_real_observers_cannot_publish_changed_original_authority(parent,callback,role):
    h=parent
    def damage():
        if not h.case.hook:h.case.hook=True;changed(h.case,role)
    if callback=='scan':
        original=h.scan_audio;seen=[]
        def observe(path):
            result=original(path);seen.append(path)
            if len(seen)==5:damage()
            return result
        h.scan_audio=observe
    else:
        def observe(path,value):
            if path.name=='job-status.json' and value.get('status')=='complete':damage()
        h.on_write=observe
    with pytest.raises(Exception) as caught:run_parent(h)
    assert h.case.hook,'Rejection must follow the intended real scanner/terminal observer.'
    h.assert_fault_identity(caught.value,'WorkerIntegrityError')
    assert not (h.destination/'separation.json').exists()
    assert not h.child.is_running() and h.unrelated.kill_calls==0
    assert h.source.read_bytes()==h.original_source


def test_parent_request_contains_no_context_or_cached_verification_authority(parent):
    h=parent;result=run_parent(h)
    request=json.loads((h.destination/'job.json').read_bytes())
    assert set(request)=={'selection','configuration','source','source_sha256','destination'}
    assert request['selection']==h.selection
    assert result['isolated_execution']['selection_sha256']==hashlib.sha256(h.case.contract._json(h.selection)).hexdigest()
