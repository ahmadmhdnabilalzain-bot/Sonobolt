"""Actual nested forward audit against genuine selected context and file bytes.

The function AST is extracted unchanged solely to supply its enclosing locals.
No duplicate audit implementation or original validator no-op is used. The full
selected verifier runs before each deliberately late observer mutation.
"""
import ast
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import shutil
from types import SimpleNamespace as NS

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


fixture=load('_v3_forward_real_context_fixture',
    ROOT/'development/spleeter-optimized-connected-candidate/test_connected_verifier.py')
case=fixture.case


@pytest.fixture
def audit_case(case,tmp_path):
    source=HERE/'forward_candidate.py'
    forward=load('_v3_forward_actual_identity',source)
    admission=load('_v3_forward_actual_admission',HERE/'stem_admission.py')
    main=next(n for n in ast.parse(source.read_bytes()).body
              if isinstance(n,ast.FunctionDef) and n.name=='main')
    nested=next(n for n in ast.walk(main)
                if isinstance(n,ast.FunctionDef) and n.name=='audit_stem_input')
    selected=deepcopy(case.job['selection'])
    context=fixture.context(case,selected)
    genuine=case.entry._BACKEND.bind_verifier(context,selected)
    paths={'source':Path(case.job['source']),'canonical':tmp_path/'canonical.wav',
           'receipt':tmp_path/'original-receipt.json','helper':tmp_path/'original-helper.py'}
    shutil.copyfile(paths['source'],paths['canonical'])
    paths['receipt'].write_bytes(b'{"original_fixture_receipt":true}\n')
    paths['helper'].write_bytes(b'# Original fixture helper identity; never executed.\n')
    originals=[forward.identity(path) for path in paths.values()]
    admitted={'selection':selected,'fixture_scope':'Metadata/file proof only; no forward geometry claim.'}
    namespace={'admission':admission,'admission_configuration':admission._json({
        'paths':admission.RECEIPT_PATHS,'pins':admission.RECEIPT_PINS}),
        'selected':selected,'selection_buffer':admission._json(selected),
        'admitted':admitted,'admitted_buffer':admission._json(admitted),
        'input_original_buffer':admission._json(originals),'identity':forward.identity,
        'Path':Path,'json':json,'time':NS(monotonic=lambda:100.),'started':100.,
        'verify_selected':genuine}
    actual_ast=ast.Module(body=[deepcopy(nested)],type_ignores=[])
    exec(compile(actual_ast,str(source),'exec'),namespace)
    return NS(call=namespace['audit_stem_input'],namespace=namespace,paths=paths,
              genuine=genuine,selected=selected,context=context,hook=False)


def assert_full_selected_bytes(observed,case):
    wanted={row['path']:row['bytes'] for row in case.selected['local_assets']}
    assert observed.repeats
    for repeat in observed.repeats:
        assert repeat['object'] is case.context
        assert wanted.keys()<=repeat['files']
        assert all(repeat['bytes'][path]==size for path,size in wanted.items())


def test_unchanged_actual_nested_audit_executes_real_full_selected_context_control(audit_case):
    case=audit_case
    with fixture.Trace() as observed:case.call()
    assert_full_selected_bytes(observed,case)


@pytest.mark.parametrize('role',['source','canonical','receipt','helper'])
def test_late_selected_verifier_observer_cannot_change_an_earlier_nonselected_proof(audit_case,role):
    case=audit_case
    def changed(value):
        case.genuine(value)
        case.hook=True
        path=case.paths[role];raw=path.read_bytes()
        path.write_bytes(raw[:-1]+bytes([raw[-1]^1]))
    case.namespace['verify_selected']=changed
    with fixture.Trace() as observed:
        with pytest.raises(ValueError):case.call()
    assert case.hook,'Rejection must follow the genuine full selected proof and late observer.'
    assert_full_selected_bytes(observed,case)
