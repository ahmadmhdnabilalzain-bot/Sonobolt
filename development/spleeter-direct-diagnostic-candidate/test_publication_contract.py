"""Literal real diagnostic publication/observer AST, controlled costly setup.

The subject main is not invoked: these tests execute its unchanged publication
tail and exception handler after an explicitly simulated preceding model stage.
Real exclusive files, original path/JSON helpers, real streaming SHA checks,
genuine final writer and stdout callbacks expose the final authority boundary.
No TensorFlow, NumPy, model, recording or global contract patch is involved.
"""
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
from types import ModuleType, SimpleNamespace
import typing

import pytest


HERE = Path(__file__).resolve().parent
ORIGINAL_SHA = 'a8cd46311cdddced8ce882b476df560a957c2a613f4d47e2e881495ed50f0ca6'


def load_copy(source,destination,name):
    destination.write_bytes(source.read_bytes())
    spec=importlib.util.spec_from_file_location(name,destination)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def subject(tmp_path):
    private=tmp_path/'private';private.mkdir()
    candidate=load_copy(HERE/'direct_candidate.py',private/'direct_candidate.py','direct_test_subject')
    source=(private/'direct_candidate.py').read_bytes()
    tree=ast.parse(source)
    main=next(node for node in tree.body if isinstance(node,ast.FunctionDef)and node.name=='main')
    return candidate,main


@pytest.fixture
def original_contract(tmp_path):
    private=tmp_path/'contract';private.mkdir()
    source=HERE.parent/'spleeter-runtime-candidate'
    (private/'external_contract.py').write_bytes((source/'external_contract.py').read_bytes())
    return load_copy(source/'runtime_candidate.py',private/'runtime_candidate.py','direct_test_original_contract')


def publication_code(main):
    outer=next(node for node in main.body if isinstance(node,ast.Try))
    # Retain every literal statement from the final preliminary journal write
    # through return/except/finally. No assertion or authority statement is cut.
    marker=next(index for index,node in enumerate(outer.body)
        if isinstance(node,ast.Expr)and isinstance(node.value,ast.Call)
        and isinstance(node.value.func,ast.Name)and node.value.func.id=='measured'
        and node.value.args and isinstance(node.value.args[0],ast.Constant)
        and node.value.args[0].value=='original_final_full_assert_frozen')
    assert marker>0 and isinstance(outer.body[marker-1],ast.Expr)
    assert outer.body[marker-1].value.func.id=='save_journal'
    selected=ast.Try(body=outer.body[marker-1:],handlers=outer.handlers,
                     orelse=outer.orelse,finalbody=outer.finalbody)
    module=ast.Module(body=[selected],type_ignores=[])
    return compile(ast.fix_missing_locations(module),str(HERE/'direct_candidate.py'),'exec')


class PublicationCase:
    """Real file publication; only expensive full-install setup is controlled."""
    def __init__(self,subject,original_contract,tmp_path,*,mutation=None,
                 terminal_failure=False,fail_failed_writer=False):
        self.candidate,self.main=subject
        self.original_contract=original_contract
        self.folder=tmp_path/'outputs';self.folder.mkdir()
        self.asset=tmp_path/'selected-model-member';self.asset.write_bytes(b'original checkpoint bytes')
        self.asset_identity=self.candidate.identity(self.asset)
        self.selection={'selected_assets':[self.asset_identity]}
        self.selection_buffer=original_contract._json(self.selection)
        self.journal=self.folder/'journal.json'
        self.owned=[]
        for name in ['journal.json','canonical.wav','drums.wav','bass.wav','other.wav','vocals.wav']:
            path=self.folder/name
            with path.open('xb')as output:
                output.write(b'original derivative bytes'if name.endswith('.wav')else b'{}')
                info=os.fstat(output.fileno());self.owned.append((path,(info.st_dev,info.st_ino)))
        self.directory_owner=(self.folder.stat().st_dev,self.folder.stat().st_ino)
        self.report={'status':'running_pending_final_closure'}
        self.phases=[];self.printed=[];self.fences=0;self.writes=0
        self.mutation=mutation;self.terminal_failure=terminal_failure
        self.fail_failed_writer=fail_failed_writer
        canonical={'identity':self.candidate.identity(self.folder/'canonical.wav')}
        stems=[{'identity':self.candidate.identity(self.folder/(name+'.wav'))}
               for name in ['drums','bass','other','vocals']]
        contract=SimpleNamespace(_json=original_contract._json,_path=original_contract._path,
                                _tree=original_contract._tree,assert_frozen=self.full_asset_fence)
        self.namespace=dict(self.candidate.__dict__)
        self.namespace.update(contract=contract,selection=self.selection,
            selection_buffer=self.selection_buffer,provider=SimpleNamespace(selection=self.selection),
            report=self.report,phases=self.phases,started=0.0,
            time=SimpleNamespace(monotonic=lambda:1.0),save_journal=self.save_journal,
            measured=self.measured,pins=self.pins,observed_origins=lambda:None,
            canonical_record=canonical,stems=stems,folder=self.folder,journal=self.journal,
            owned=self.owned,owned_directory=self.owned_directory,restore=None,separator=None,
            environment={},cleanup_notes=[],boundary=lambda:None,print=self.stdout)

    def owned_directory(self):
        path=self.original_contract._path(self.folder,directory=True)
        info=path.stat()
        if(info.st_dev,info.st_ino)!=self.directory_owner:
            raise ValueError('Original owned directory changed.')

    def full_asset_fence(self,selection):
        self.fences+=1
        if self.original_contract._json(selection)!=self.selection_buffer:
            raise ValueError('Original selected expectation changed.')
        expected=self.asset_identity
        current=self.candidate.identity(self.asset,(expected['bytes'],expected['sha256']))
        if current!=expected:raise ValueError('Original selected physical asset changed.')

    def measured(self,name,callback):
        value=callback();self.phases.append({'phase':name,'seconds':0.0});return value

    def pins(self):
        # Real subject pins cover code/receipt/source, not every selected asset.
        # This controlled small-pin boundary never silently validates the model.
        if self.terminal_failure and self.printed:
            raise ValueError('Actual terminal small-pin failure.')

    def save_journal(self,value):
        self.writes+=1
        if value.get('status')=='failed'and self.fail_failed_writer:
            raise OSError('Actual failure-journal writer refuses before writing.')
        self.owned_directory()
        if not self.journal.exists():
            with self.journal.open('xb')as stream:
                info=os.fstat(stream.fileno())
                # The repair may create a fresh failure journal after retraction.
                self.owned.append((self.journal,(info.st_dev,info.st_ino)))
        owner=next(row for row in reversed(self.owned)if row[0]==self.journal)[1]
        info=self.original_contract._path(self.journal).stat()
        if(info.st_dev,info.st_ino)!=owner:raise ValueError('Foreign journal replacement retained.')
        raw=self.original_contract._json(value)
        with self.journal.open('r+b')as stream:
            info=os.fstat(stream.fileno())
            if(info.st_dev,info.st_ino)!=owner:raise ValueError('Journal ownership changed.')
            stream.write(raw);stream.truncate()
        result=self.candidate.identity(self.journal)
        if self.writes==2 and self.mutation=='final_writer':self.mutate_asset()
        return result

    def mutate_asset(self):
        with self.asset.open('r+b')as stream:
            stream.write(b'changed! checkpoint bytes');stream.truncate()

    def stdout(self,value,**kwargs):
        self.printed.append(value)
        assert kwargs.get('flush')is True
        if self.mutation=='stdout':self.mutate_asset()

    def run(self):
        exec(publication_code(self.main),self.namespace)

    def journal_status(self):
        if not self.journal.exists():return None
        try:return json.loads(self.journal.read_bytes()).get('status')
        except json.JSONDecodeError:return 'incomplete_failure_journal_unknown'


@pytest.mark.parametrize('where',['final_writer','stdout'])
def test_terminal_callbacks_cannot_mutate_selected_asset(subject,original_contract,tmp_path,where):
    case=PublicationCase(subject,original_contract,tmp_path,mutation=where)
    with pytest.raises(ValueError):case.run()
    assert case.journal_status()!='complete_direct_publisher_technical_execution_only'


@pytest.mark.parametrize('failure',['small_pin','selected_asset'])
def test_late_failure_retracts_complete_journal_before_failed_writer(subject,original_contract,tmp_path,failure):
    case=PublicationCase(subject,original_contract,tmp_path,
        mutation='stdout'if failure=='selected_asset'else None,
        terminal_failure=failure=='small_pin',fail_failed_writer=True)
    with pytest.raises(ValueError):case.run()
    assert case.journal_status()!='complete_direct_publisher_technical_execution_only',\
        'Failed failure-journal callback must not retain a completed publication.'
    assert not any(path.exists()for path,_ in case.owned if path!=case.journal)


def test_valid_positive_retains_complete_journal_and_original_asset(subject,original_contract,tmp_path):
    case=PublicationCase(subject,original_contract,tmp_path)
    case.run()
    assert case.journal_status()=='complete_direct_publisher_technical_execution_only'
    assert case.report['final_full_selected_asset_audit_completed']is True
    assert case.fences>=1
    assert case.candidate.identity(case.asset)==case.asset_identity
    assert all(path.exists()for path,_ in case.owned)


def test_original_early_full_asset_fence_still_rejects_mutation(subject,original_contract,tmp_path):
    case=PublicationCase(subject,original_contract,tmp_path)
    case.mutate_asset()
    with pytest.raises(ValueError):case.run()
    assert case.journal_status()=='failed'
    assert not any(path.exists()for path,_ in case.owned if path!=case.journal)


def test_late_failure_can_create_fresh_failed_journal(subject,original_contract,tmp_path):
    case=PublicationCase(subject,original_contract,tmp_path,terminal_failure=True)
    with pytest.raises(ValueError):case.run()
    assert case.journal_status()=='failed'
    assert not any(path.exists()for path,_ in case.owned if path!=case.journal)


@pytest.mark.parametrize('legacy_name',['typing.io','typing.re'])
def test_genuine_typing_legacy_registry_retains_unknown_not_module_origin(subject,tmp_path,monkeypatch,legacy_name):
    candidate,main=subject
    node=next(n for n in main.body if isinstance(n,ast.FunctionDef)and n.name=='observed_origins')
    tree=ast.Module(body=[node],type_ignores=[])
    # Python3.11 typing intentionally registers actual classes under these names.
    legacy=typing.io if legacy_name=='typing.io'else typing.re
    assert not isinstance(legacy,ModuleType)
    known=tmp_path/'known-module.py';known.write_bytes(b'# authentic declared file\n')
    module=ModuleType('known');module.__file__=str(known)
    row=candidate.identity(known)
    namespace=dict(candidate.__dict__)
    namespace.update(sys=SimpleNamespace(modules={'known':module,legacy_name:legacy}),
        selected_assets={str(known):row},native_origins={},module_origins={},
        registry_non_module_entries={},boundary=lambda:None)
    original=Path.read_text
    def maps(path,*args,**kwargs):
        if str(path)=='/proc/self/maps':return ''
        return original(path,*args,**kwargs)
    monkeypatch.setattr(Path,'read_text',maps)
    exec(compile(ast.fix_missing_locations(tree),str(HERE/'direct_candidate.py'),'exec'),namespace)
    namespace['observed_origins']()
    assert namespace['module_origins']['known']['sha256']==row['sha256']
    assert legacy_name not in namespace['module_origins']
    assert namespace['registry_non_module_entries'][legacy_name]['status']=='non_module_registry_entry_unknown'
    assert 'path'not in namespace['registry_non_module_entries'][legacy_name]


def test_unknown_genuine_module_file_still_rejected(subject,tmp_path,monkeypatch):
    candidate,main=subject
    node=next(n for n in main.body if isinstance(n,ast.FunctionDef)and n.name=='observed_origins')
    rogue=ModuleType('rogue');rogue.__file__=str(tmp_path/'unselected.py')
    namespace=dict(candidate.__dict__)
    namespace.update(sys=SimpleNamespace(modules={'rogue':rogue}),selected_assets={},
        native_origins={},module_origins={},registry_non_module_entries={},boundary=lambda:None)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),
                 str(HERE/'direct_candidate.py'),'exec'),namespace)
    with pytest.raises(ValueError,match='outside original closed authorities'):namespace['observed_origins']()


def test_original_source_snapshot_retained_exact():
    raw=(HERE/'frozen-original-direct_candidate.py').read_bytes()
    assert len(raw)==25771
    assert hashlib.sha256(raw).hexdigest()==ORIGINAL_SHA
