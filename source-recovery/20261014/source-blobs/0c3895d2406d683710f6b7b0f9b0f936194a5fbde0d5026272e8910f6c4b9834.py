"""One root-dispatched diagnostic: eight software controls then four workers.

Starts its single clock before preflight/cold imports. No render, source analysis,
separation, network, retry, model substitution or public activation.
"""
import time
STARTED=time.monotonic()
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
INPUT_BYTES=88481
INPUT_SHA='9f448a2ddfa466d8ccf44ca24f6c0b0606440d0d4b0a69764c5abbb8ed4993f0'
CASES=(
    'test_p1_existing_retain_preserves_original_digest_and_one_terminal_full_pass',
    'test_p2_changed_content_with_restored_mtime_is_refused',
    'test_p3_same_bytes_foreign_inode_never_becomes_original',
    'test_p4_replaced_ancestor_is_refused_without_rebasing',
    'test_p5_semantic_and_source_membership_mutation_are_refused',
    'test_p6_caller_digest_claim_cannot_replace_captured_digest',
    'test_p7_last_clock_semantic_mutation_is_caught_before_full_proof',
    'test_p8_original_analysis_deadline_and_terminal_publication_are_enforced',
)


def main():
    # All checks/tests/imports consume the original runner start, never a fresh
    # per-phase clock. The enclosing original guard owns resource interruption.
    from djai.automatic_analysis import _queue_file_identity,_queue_publish
    import psutil
    from djai.mix_execution import ExecutionContext
    from beat_observation import NaturalEntryObservation
    root=psutil.Process();birth=root.create_time();known={root.pid:birth}
    def resource_guard():
        current=psutil.Process(root.pid)
        if current.create_time()!=birth or not current.is_running():
            raise RuntimeError('Original diagnostic process identity changed.')
        for node in [current,*current.children(recursive=True)]:
            try:known.setdefault(node.pid,node.create_time())
            except psutil.NoSuchProcess:pass
        rss=0
        for pid,owner in known.items():
            try:
                node=psutil.Process(pid)
                if node.create_time()==owner and node.is_running():rss+=node.memory_info().rss
            except psutil.NoSuchProcess:pass
        if rss>3072*1024**2 or psutil.virtual_memory().available<256*1024**2:
            raise RuntimeError('Original diagnostic memory/floor policy breached.')
    context=ExecutionContext(started_monotonic=STARTED,deadline_monotonic=STARTED+600,
        supervisor_guard=resource_guard,memory_mib=3072,available_floor_mib=256)
    result={'schema':'natural-entry-diagnostic-runner-v1','status':'not_complete',
        'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,
        'analysis_deadline_monotonic':STARTED+510,'original_customer_run_complete':False,
        'render_performed':False,'natural_acceptance':False,'production_activation':False}
    observer=None
    try:
        input_path=HERE/'BRANCH-INPUTS.json'
        original_input=_queue_file_identity(input_path);raw=input_path.read_bytes()
        if ((len(raw),hashlib.sha256(raw).hexdigest())!=(INPUT_BYTES,INPUT_SHA)
                or _queue_file_identity(input_path)!=original_input):
            raise ValueError('Original branch input changed before diagnostic admission.')
        inputs=json.loads(raw)
        context.guard()
        junit=HERE/'proof-controls.xml'
        if os.path.lexists(junit) or os.path.lexists(HERE/'proof-controls-temp'):
            raise ValueError('One-use software control output already exists.')
        command=[sys.executable,'-B','-m','pytest','-q','-vv','-c',str(HERE/'pytest.ini'),
            '--rootdir='+str(HERE),str(HERE/'test_retained_proofs.py'),
            '--import-mode=importlib','-p','no:cacheprovider',
            '--basetemp='+str(HERE/'proof-controls-temp'),'--junitxml='+str(junit)]
        rc=subprocess.run(command,cwd=HERE,stdin=subprocess.DEVNULL).returncode
        result['software_controls_returncode']=rc
        if rc!=0:raise RuntimeError('Original eight software controls did not all pass; no model call admitted.')
        xml_proof=_queue_file_identity(junit);xml=junit.read_bytes()
        if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():raise ValueError('Unsupported JUnit declaration.')
        cases=ET.fromstring(xml).findall('.//testcase')
        if ([(c.get('classname'),c.get('name')) for c in cases]!=[('test_retained_proofs',n) for n in CASES]
                or any(any(k.tag in ('failure','error','skipped') for k in c) for c in cases)
                or _queue_file_identity(junit)!=xml_proof):
            raise ValueError('Exact eight original software case outcomes are absent.')
        result['software_controls']={'passed':8,'failed':0,'errors':0,'skipped':0}
        context.guard()
        observer=NaturalEntryObservation(inputs,context,HERE/'observations',
            checkpoint_reference=inputs['beat_checkpoint_reference'])
        observer.session.retain(input_path,{'path':str(input_path),'bytes':INPUT_BYTES,'sha256':INPUT_SHA})
        if observer.session.proofs[input_path]!=original_input:raise ValueError('Original input owner changed after control callbacks.')
        observer.session.retain(junit)
        if observer.session.proofs[junit]!=xml_proof:raise ValueError('Original control XML owner changed before observations.')
        value=observer.run()
        result.update(status='complete_diagnostic_observations_only',observations_reference={
            'path':str(HERE/'observations/natural-entry-observations.json'),
            'bytes':observer.session.proofs[HERE/'observations/natural-entry-observations.json'][0][4],
            'sha256':observer.session.proofs[HERE/'observations/natural-entry-observations.json'][2]},
            completed_obligations=observer.cursor,obligation_order=value['obligation_order'],
            complete_model_observations=sum(x['status'] in ('model_observations_only','residual_detector_observations_only') for x in observer.outputs),
            original_sources_repeated=False,original_pair_failure_preserved=True)
        # Callback-free after the full terminal content proof. The guard still
        # owns this process; this saved result is never product completion.
        observer.pure();observer.session.terminal_continuity()
    except BaseException as primary:
        result.update(status='failed_diagnostic',error={'type':type(primary).__name__,
            'message':str(primary),'traceback':traceback.format_exc()[-16000:]},
            completed_obligations=observer.cursor if observer is not None else 0,
            reached_observations=observer.outputs if observer is not None else [])
    output=HERE/'DIAGNOSTIC-RESULT.json'
    proof=_queue_publish(output,result)
    if observer is not None and result['status']=='complete_diagnostic_observations_only':
        try:
            observer.session.proofs[output]=proof
            observer.pure();observer.session.terminal_continuity()
        except BaseException as primary:
            try:
                if _queue_file_identity(output)==proof:output.unlink()
            except BaseException as secondary:primary.add_note('Owned runner result cleanup failed: '+repr(secondary))
            raise
    print(json.dumps({'result_path':str(output),'bytes':proof[0][4],'sha256':proof[2],
        'status':result['status']}),flush=True)
    return 0 if result['status']=='complete_diagnostic_observations_only' else 1


if __name__=='__main__':raise SystemExit(main())
