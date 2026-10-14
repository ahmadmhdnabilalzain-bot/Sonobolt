"""One shared600 clock: four fixed controls then saved two-source preparation.

Zero inference, separation or render. Transported historical JSON is read as
unchanged evidence content with fresh owners, never as historical continuity.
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
ROOT=Path('/workspaces/djai-engine')
CASES=(
    'test_variable_observed_cycles_keep_counts_and_exact_nine_endpoints',
    'test_unaligned_or_short_cycles_abstain_without_filling_boundaries',
    'test_actual_component_writer_preserves_all_six_channels_and_canonical_slice',
    'test_late_same_byte_component_replacement_refuses_without_adopting_foreign_owner',
)


def main():
    if Path.cwd()!=ROOT or sys.version_info[:2]!=(3,11):raise ValueError('Use the fixed canonical root and Python3.11.')
    from djai.automatic_analysis import _queue_file_identity,_queue_publish
    from djai.mix_execution import ExecutionContext
    from prepare_saved_entries import SavedEntryPreparation
    import psutil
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
    result={'schema':'natural-saved-entry-diagnostic-runner-v1','status':'not_complete',
        'started_monotonic':STARTED,'deadline_monotonic':STARTED+600,'analysis_deadline_monotonic':STARTED+510,
        'original_customer_run_complete':False,'render_performed':False,'new_model_calls':0,'new_separation_calls':0,
        'natural_acceptance':False,'production_activation':False,'entry_eligible':False,
        'transport_scope':'Fresh original owners for exact historical JSON content; no earlier native-path continuity claim.'}
    subject=None
    try:
        manifest_path=HERE/'COMMAND-MANIFEST.json';manifest_proof=_queue_file_identity(manifest_path)
        manifest_raw=manifest_path.read_bytes();manifest=json.loads(manifest_raw)
        if _queue_file_identity(manifest_path)!=manifest_proof:raise ValueError('Original command changed before admission.')
        held={manifest_path:manifest_proof};documents={}
        for name in ('BRANCH-INPUTS.json','SAVED-OBSERVATIONS.json','OBSERVATION-QUALIFIED.json'):
            declared=manifest['transported_inputs'][name];path=HERE/name
            original=_queue_file_identity(path);raw=path.read_bytes()
            if ((len(raw),hashlib.sha256(raw).hexdigest())!=(declared['bytes'],declared['sha256'])
                    or _queue_file_identity(path)!=original):raise ValueError('Original transported input changed.')
            held[path]=original;documents[name]=json.loads(raw)
        context.guard()
        junit=HERE/'proof-controls.xml'
        if os.path.lexists(junit) or os.path.lexists(HERE/'proof-controls-temp'):
            raise ValueError('One-use control output already exists.')
        command=[sys.executable,'-B','-m','pytest','-q','-vv','-c',str(HERE/'pytest.ini'),
            '--rootdir='+str(HERE),str(HERE/'test_saved_entries.py'),'--import-mode=importlib',
            '-p','no:cacheprovider','--basetemp='+str(HERE/'proof-controls-temp'),'--junitxml='+str(junit)]
        rc=subprocess.run(command,cwd=HERE,stdin=subprocess.DEVNULL).returncode
        result['software_controls_returncode']=rc
        if rc!=0:raise RuntimeError('Four original controls did not all pass; no natural packing admitted.')
        xml_proof=_queue_file_identity(junit);xml=junit.read_bytes()
        if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():raise ValueError('Unsupported JUnit declaration.')
        cases=ET.fromstring(xml).findall('.//testcase')
        if ([(c.get('classname'),c.get('name')) for c in cases]!=[('test_saved_entries',n) for n in CASES]
                or any(any(k.tag in ('failure','error','skipped') for k in c) for c in cases)
                or _queue_file_identity(junit)!=xml_proof):raise ValueError('Exact four software outcomes absent.')
        result['software_controls']={'passed':4,'failed':0,'errors':0,'skipped':0};held[junit]=xml_proof
        context.guard()
        for path,original in held.items():
            if _queue_file_identity(path)!=original:raise ValueError('Original input/control owner changed after callbacks.')
        def transport(name):
            p=HERE/name;v=held[p];return {'path':str(p),'bytes':v[0][4],'sha256':v[2]}
        subject=SavedEntryPreparation(documents['BRANCH-INPUTS.json'],context,HERE/'entries',
            observation_reference=transport('SAVED-OBSERVATIONS.json'),qualification_reference=transport('OBSERVATION-QUALIFIED.json'))
        for path,original in held.items():
            subject.session.retain(path)
            if subject.session.proofs[path]!=original:raise ValueError('Original input/control owner changed during constructor.')
        value=subject.run()
        if (value['status']!='conditional_prepared_entries_and_planner_abstention' or len(value['source_entries'])!=2
                or value['new_worker_calls']!=0 or value['separation_repeated'] is not False or value['render_count']!=0
                or value['entry_eligible'] is not False or value['production_activation'] is not False
                or value['render_authorized'] is not False):raise ValueError('Unexpected saved preparation scope.')
        result_path=HERE/'entries/prepared-natural-diagnostic.json';proof=subject.session.proofs[result_path]
        result.update(status='complete_saved_entry_diagnostic_only',preparation_reference={
            'path':str(result_path),'bytes':proof[0][4],'sha256':proof[2]},
            source_entries_considered=2,prepared_assets=sum(row['prepared_entry'] is not None for row in value['source_entries']),
            original_sources_repeated=False,original_pair_failure_preserved=True,
            automatic_candidate_selected=value['automatic_ranking']['selected_candidate'],
            original_branch_reference=transport('BRANCH-INPUTS.json'),saved_observation_reference=transport('SAVED-OBSERVATIONS.json'),
            original_qualification_transport_reference=transport('OBSERVATION-QUALIFIED.json'))
        subject.pure();subject.session.terminal_continuity()
    except BaseException as primary:
        result.update(status='failed_diagnostic',error={'type':type(primary).__name__,
            'message':str(primary),'traceback':traceback.format_exc()[-16000:]},
            reached_entries=subject.outputs if subject is not None else [])
    output=HERE/'DIAGNOSTIC-RESULT.json';proof=None
    try:
        proof=_queue_publish(output,result)
        if result['status']=='complete_saved_entry_diagnostic_only':
            subject.session.proofs[output]=proof;subject.pure();subject.session.terminal_continuity()
        print(json.dumps({'result_path':str(output),'bytes':proof[0][4],'sha256':proof[2],'status':result['status']}),flush=True)
        if result['status']=='complete_saved_entry_diagnostic_only':subject.pure();subject.session.terminal_continuity()
    except BaseException as primary:
        try:
            if proof is not None and _queue_file_identity(output)==proof:output.unlink()
        except BaseException as secondary:primary.add_note('Owned runner publication cleanup failed: '+repr(secondary))
        raise
    return 0 if result['status']=='complete_saved_entry_diagnostic_only' else 1


if __name__=='__main__':raise SystemExit(main())
