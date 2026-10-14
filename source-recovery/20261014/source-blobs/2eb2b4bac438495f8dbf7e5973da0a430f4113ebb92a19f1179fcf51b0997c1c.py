"""Real separate private worker using the controller's exact original launch."""
import argparse
import json
import os
from pathlib import Path
import sys
import time


def main():
    # Establish a private package without substituting any production objects.
    here=Path(__file__).resolve().parent
    from types import ModuleType
    name='_adjacent_set_subprocess_worker'
    if name in sys.modules:raise ValueError('Worker private namespace occupied.')
    package=ModuleType(name);package.__path__=[str(here)];sys.modules[name]=package
    from importlib import import_module
    a=import_module(name+'.authority');proofs=a.verify_origin()+a.verify_prerequisite()
    parser=argparse.ArgumentParser();parser.add_argument('--launch',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args()
    launch_ref=a.reference(Path(args.launch))
    if launch_ref['sha256']!=args.sha256:raise ValueError('Original argv launch digest differs.')
    original,launch_proof=a.read(launch_ref);proofs.append(launch_proof)
    for row in original['set_connection']['private_authorities']:
        proofs.append(a.prove(row))
    from djai.mix_execution import ExecutionContext
    import psutil
    context,launch=ExecutionContext.from_launch(args.launch,args.sha256)
    if launch!=original:raise ValueError('Typed launch differs from original transport buffer.')
    if psutil.Process().ppid()!=launch['execution']['supervisor_pid']:
        raise ValueError('Actual worker is not the controller-owned child.')
    mode=launch['set_connection']['mode'];provider=None;adapters=None;backend=None
    if mode=='explicit_owned_TEST_control':
        controls=import_module(name+'.controlled_provider')
        descriptor,proof=controls.validate_descriptor(launch['set_connection']['test_reference'],launch['paths'])
        proofs.append(proof);provider=controls.Control(descriptor) if descriptor['render_control'] else None
        adapters=controls.adapter();backend=descriptor['backend_reference'] if provider else None
    elif mode!='automatic_unknown':raise ValueError('Unknown private controller mode.')
    connection=import_module(name+'.connection')
    context.guard();context.verify_dependencies();a.verify(proofs)
    result,wave_owner,manifest_owner=connection.create_mix(launch['paths'],duration_seconds=launch['duration_seconds'],
        instructions=launch['instructions'],output_root=launch['output_root'],execution_context=context,
        test_control_provider=provider,backend_reference=backend,test_adapters=adapters,_return_transport_owners=True)
    owners={'output':wave_owner,'manifest':manifest_owner}
    try:
        return finish(context,launch,launch_ref,proofs,result,owners,mode,adapters,a,psutil)
    except BaseException:
        a.remove_connection_owners(owners);raise


def finish(context,launch,launch_ref,proofs,result,owners,mode,adapters,a,psutil):
    transport={'schema':'adjacent-set-subprocess-worker-envelope-v1','status':result['status'],'core_result':result,
        'core_result_reference':a.reference(Path(result['manifest_path'])),
        'execution':{'started_monotonic':context.started,'deadline_monotonic':context.deadline,
            'supervisor_pid':launch['execution']['supervisor_pid'],'supervisor_birth':launch['execution']['supervisor_birth'],
            'worker_pid':os.getpid(),'worker_birth':psutil.Process().create_time(),
            'launch_reference':launch_ref,'production_source_count':len(launch['execution']['implementation']['source_inventory'])},
        'mode':mode,'optional_inference_scope':'unavailable_TEST_only' if adapters else 'actual_registry_discovery',
        'original_publication_owners':owners,
        'production_activation':False,'automatic_eight_bar_qualification':'unknown'}
    context.guard();context.verify_dependencies();a.verify(proofs)
    receipt=a.publish(Path(launch['output_root'])/'transport-result.json',transport)
    observed=context.clock();started=time.monotonic()
    try:
        context.verify_dependencies();context.check_deadline();a.verify(proofs+[receipt])
        if observed+time.monotonic()-started>=context.deadline:raise TimeoutError('Original deadline expired during transport proof.')
        print(json.dumps(transport,ensure_ascii=False,allow_nan=False),flush=True)
        a.verify(proofs+[receipt])
        if observed+time.monotonic()-started>=context.deadline:raise TimeoutError('Original deadline expired after transport footer.')
    except BaseException:
        a.remove_owned(receipt);raise
    return 0 if result['status']=='complete_TEST_set' else 2


if __name__=='__main__':
    raise SystemExit(main())
