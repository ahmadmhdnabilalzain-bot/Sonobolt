"""Actual guard FD binding + literal main boundary/capture; no model execution.

Run under the original cloud guard with pytest -s, so FD1 is the actual retained
guard stdout rather than pytest's temporary capture file. Each real dup2 change
is restored in finally. Only the expensive selected-model audit is a no-op at
this declared stream-authority boundary; original guard identity is genuine.
"""
import ast
from contextlib import contextmanager
import hashlib
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace

import pytest


HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
FIRST_REPAIR_SHA='7847a987e7266844664ef6291eb39e599f7bf53ecb53aeb41be501228a654c82'


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def literal(nodes,name):
    return compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),name,'exec')


@pytest.fixture
def genuine_stream_case(tmp_path):
    private=tmp_path/'direct_candidate.py'
    private.write_bytes((HERE/'direct_candidate.py').read_bytes())
    subject=load('_direct_stdout_subject',private)
    main=next(n for n in ast.parse(private.read_bytes()).body
              if isinstance(n,ast.FunctionDef)and n.name=='main')
    # The real unmodified stdlib-only guard helper discovers the actual parent.
    probe=load('_direct_stdout_original_guard',ROOT/'development/spleeter-performance-candidate/measure_audits.py')
    namespace=dict(subject.__dict__)
    namespace.update(ROOT=ROOT,probe=probe,started=subject.time.monotonic(),original_pins=[],phases=[])
    first=next(i for i,n in enumerate(main.body)if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Tuple)and any(isinstance(k,ast.Name)and k.id=='owner'for k in t.elts)
                for t in n.targets))
    stop=next(i for i,n in enumerate(main.body)if isinstance(n,ast.FunctionDef)and n.name=='boundary')
    exec(literal(main.body[first:stop+1],str(private)),namespace)
    measured=next(n for n in main.body if isinstance(n,ast.FunctionDef)and n.name=='measured')
    exec(literal([measured],str(private)),namespace)
    outer=next(n for n in main.body if isinstance(n,ast.Try))
    begin=next(i for i,n in enumerate(outer.body)if isinstance(n,ast.Expr)
        and isinstance(n.value,ast.Call)and isinstance(n.value.func,ast.Name)
        and n.value.func.id=='measured'and n.value.args
        and isinstance(n.value.args[0],ast.Constant)
        and n.value.args[0].value=='original_final_full_assert_frozen')
    end=next(i for i,n in enumerate(outer.body)if isinstance(n,ast.Assign)
        and any(isinstance(t,ast.Name)and t.id=='native_deadline'for t in n.targets))
    namespace.update(contract=SimpleNamespace(assert_frozen=lambda value:None),selection={})
    namespace['_capture_code']=literal(outer.body[begin:end+1],str(private))
    return namespace


@contextmanager
def replaced_stdout(path,*,same_original=False):
    original=os.dup(1)
    try:
        if same_original:
            os.dup2(original,1)
            yield
        else:
            with path.open('xb')as output:
                os.dup2(output.fileno(),1)
                yield
    finally:
        os.dup2(original,1)
        os.close(original)


def test_genuine_initial_guard_stdout_and_original_boundary_are_valid(genuine_stream_case):
    case=genuine_stream_case
    case['boundary']()
    original=case['fd_details'];current=os.fstat(1)
    assert (original.st_dev,original.st_ino,original.st_mode,original.st_nlink)==(
        current.st_dev,current.st_ino,current.st_mode,current.st_nlink)
    exec(case['_capture_code'],case)
    assert case['stdout_owner']==(original.st_dev,original.st_ino,original.st_mode,original.st_nlink)


def test_fresh_regular_fd1_cannot_rebase_original_main_boundary(genuine_stream_case,tmp_path):
    case=genuine_stream_case
    with replaced_stdout(tmp_path/'foreign-boundary.txt'):
        assert os.fstat(1).st_ino!=case['fd_details'].st_ino
        with pytest.raises(ValueError):case['boundary']()


def test_fresh_regular_fd1_cannot_be_admitted_at_terminal_capture(genuine_stream_case,tmp_path):
    case=genuine_stream_case
    with replaced_stdout(tmp_path/'foreign-terminal.txt'):
        assert os.fstat(1).st_ino!=case['fd_details'].st_ino
        with pytest.raises(ValueError):exec(case['_capture_code'],case)


def test_dup_of_original_open_stream_retains_valid_authority(genuine_stream_case,tmp_path):
    case=genuine_stream_case
    with replaced_stdout(tmp_path/'unused.txt',same_original=True):
        case['boundary']();exec(case['_capture_code'],case)
    assert not(tmp_path/'unused.txt').exists()


def test_first_repair_source_is_preserved_byte_exact():
    raw=(HERE/'frozen-first-repair-direct_candidate.py').read_bytes()
    assert len(raw)==32751
    assert hashlib.sha256(raw).hexdigest()==FIRST_REPAIR_SHA
