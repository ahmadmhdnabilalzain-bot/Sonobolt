"""Real supervisor grant -> genuine controlled runner -> child final boundary.

No JAM corpus, model or real child process. The two synthetic WAVs are the
SAME original rows bound by the actual grant and consumed by the genuine runner.
A repair may decline redundant post-return observers rather than invoke them;
if it invokes one, corrupted authority must fail and saved completion retract.
"""
from copy import deepcopy
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import subprocess
from types import SimpleNamespace
import uuid

import pytest

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]


def load(path,label):
    spec=importlib.util.spec_from_file_location(label+uuid.uuid4().hex,path)
    module=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=module
    spec.loader.exec_module(module)
    return module


def case(tmp_path,monkeypatch,target):
    original=load(HERE/'test_supervisor_child_grant.py','_original_child_grant_fixture_')
    real_popen=subprocess.Popen
    grant=original.Fixture(tmp_path,monkeypatch)
    # The inherited fixture patches the SHARED subprocess module. Keep only
    # the supervisor's original fake Popen in a private namespace, restoring
    # the genuine runner's original subprocess/probe path. No header stub.
    parent_subprocess=SimpleNamespace(**vars(grant.parent.subprocess))
    monkeypatch.setattr(grant.parent,'subprocess',parent_subprocess)
    monkeypatch.setattr(subprocess,'Popen',real_popen)
    origin=ROOT/'development/jam-alt-transition-diagnostic-candidate'
    harness=load(origin/'harness.py','_child_genuine_diagnostic_fixture_')
    private=tmp_path/'private-earned-driver';private.mkdir()
    for name in ('driver_candidate.py','scorer_candidate.py','SOURCE-PINS.json','FIXED-PROTOCOL.json'):
        shutil.copyfile(origin/name,private/name)
    monkeypatch.setattr(harness,'HERE',private)
    driver,protocol,unused_context,adapters,unused_reader,state=harness.connected(grant.root,monkeypatch)
    driver.ROOT=ROOT
    originals=tuple(Path(row['path']) for row in protocol['source_rows'])
    grant.sources=list(originals)
    monkeypatch.setattr(grant.parent,'SOURCE_PATHS',originals)
    assert all(path.is_relative_to(grant.root) for path in originals)
    real_child=grant.child.run_child
    observed={'returned':None,'saved':None,'late':0,'mutations':[],'identities':{},'external_reads':0}
    external=grant.root/'installed-support.bin'
    external.write_bytes(b'opaque original support dependency; not model inference')
    support={'path':str(external),'bytes':external.stat().st_size,
        'sha256':hashlib.sha256(external.read_bytes()).hexdigest(),'role':'model_asset_sound'}
    from djai import automatic_analysis
    actual_digest=automatic_analysis.file_digest

    def digest(path):
        result=actual_digest(path)
        if observed['returned'] is not None and Path(path)==external:
            if not observed['mutations']:assert result==support['sha256']
            observed['external_reads']+=1
        return result
    monkeypatch.setattr(automatic_analysis,'file_digest',digest)

    def identity(path):
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()

    def corrupt():
        if target is None or observed['mutations']:return
        path=Path(observed['identities'][target]['path'])
        before=identity(path)
        assert before==observed['identities'][target]['sha256']
        with path.open('ab') as stream:stream.write(b'\n')
        after=identity(path);assert after!=before
        observed['mutations'].append({'target':target,'path':str(path),'before':before,'after':after})

    def operation(project_root,output_root,*,execution_context):
        from djai.mix_execution import ExecutionContext
        assert isinstance(execution_context,ExecutionContext)
        assert project_root==grant.root and output_root.parent.name.startswith('guarded-')
        assert output_root.name=='worker'
        assert execution_context._launch[2]['paths']==[str(path) for path in originals]
        assert execution_context.started==grant.started and execution_context.deadline==grant.deadline
        closure={'policy_version':automatic_analysis.POLICY,'source_sha256':protocol['source_rows'][0]['sha256'],
            'full_music_understanding':False,'dependencies':[deepcopy(support)]}
        automatic_analysis.verify_dependency_closure(closure)
        execution_context._closures.append(closure)
        result=driver.run_pair(protocol,output_root,execution_context=execution_context,
            adapters=adapters,reference_reader=None)
        assert result['status']=='complete_technical_diagnostic',result.get('error')
        assert len(state['analysis'])==len(state['render'])==2
        assert len(state['plan'])==len(state['select'])==1
        assert result['evaluated_transitions']==1 and set(result['scores'])=={'baseline','candidate'}
        summary=Path(result['summary_path'])
        assert summary.is_relative_to(output_root) and json.loads(summary.read_bytes())==result
        observed['saved']=deepcopy(result)
        paths={'render':Path(state['render'][0]['value']['path']),
            'prediction':Path(result['prediction_references']['baseline']['path']),
            'summary':summary,'automatic-map':Path(result['analysis_paths'][0]),'external':external}
        observed['identities']={key:{'path':str(path),'sha256':identity(path)} for key,path in paths.items()}
        original_clock=execution_context.clock
        original_guard=execution_context._supervisor_guard
        def supervisor():
            original_guard()
            if observed['returned'] is not None:
                observed['late']+=1
                if target in ('render','prediction','summary'):corrupt()
        def clock():
            if observed['returned'] is not None and observed['external_reads']:
                observed['late']+=1
                if target in ('automatic-map','external'):corrupt()
            return original_clock()
        execution_context._supervisor_guard=supervisor
        execution_context.clock=clock
        observed['returned']=result
        return result

    def child(path,sha,*,operation=None):
        return real_child(path,sha,operation=controlled_operation)
    controlled_operation=operation
    monkeypatch.setattr(grant.child,'run_child',child)
    return grant,state,observed


@pytest.mark.parametrize('target',['render','prediction','summary','automatic-map','external'])
def test_child_after_trusted_operation_never_accepts_late_corrupted_completion(tmp_path,monkeypatch,target):
    grant,state,observed=case(tmp_path,monkeypatch,target)
    status=grant.run()
    assert observed['returned'] is not None and len(state['analysis'])==len(state['render'])==2
    assert len(grant.calls)==len(grant.grants)==1
    saved=Path(observed['saved']['summary_path'])
    if observed['mutations']:
        assert observed['late']>=1 and len(observed['mutations'])==1
        assert observed['mutations'][0]['target']==target
        assert status!=0 and grant.output['status']!='complete', 'Child accepted corrupt terminal authority.'
        if saved.exists():
            record=json.loads(saved.read_bytes())
            assert record['status']!='complete_technical_diagnostic', 'Saved completion must independently retract.'
            assert record['evaluated_transitions']==0 and record['scores']=={}
    else:
        # Declining redundant callbacks after genuine terminal proof is valid.
        assert observed['late']==0 and status==0 and grant.output['status']=='complete'
        for row in observed['identities'].values():
            assert hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()==row['sha256']
        assert json.loads(saved.read_bytes())==observed['saved']


def test_child_no_mutation_control_retains_genuine_two_render_completion(tmp_path,monkeypatch):
    grant,state,observed=case(tmp_path,monkeypatch,None)
    assert grant.run()==0,grant.output
    assert observed['returned'] is not None and not observed['mutations']
    assert len(state['analysis'])==len(state['render'])==2 and len(grant.calls)==1
    for row in observed['identities'].values():
        assert hashlib.sha256(Path(row['path']).read_bytes()).hexdigest()==row['sha256']
    assert json.loads(Path(observed['saved']['summary_path']).read_bytes())==observed['saved']
