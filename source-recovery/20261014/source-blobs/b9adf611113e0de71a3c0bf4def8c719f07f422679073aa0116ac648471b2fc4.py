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
    name='_original_source_local_tempo_worker'
    if name in sys.modules:raise ValueError('Worker private namespace occupied.')
    package=ModuleType(name);package.__path__=[str(here)];sys.modules[name]=package
    from importlib import import_module
    a=import_module(name+'.authority');proofs=a.verify_origin()
    parser=argparse.ArgumentParser();parser.add_argument('--launch',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args()
    launch_ref=a.reference(Path(args.launch))
    if launch_ref['sha256']!=args.sha256:raise ValueError('Original argv launch digest differs.')
    original,launch_proof=a.read(launch_ref);proofs.append(launch_proof)
    for row in original['local_connection']['private_authorities']:
        proofs.append(a.prove(row))
    from djai.mix_execution import ExecutionContext
    import psutil
    context,launch=ExecutionContext.from_launch(args.launch,args.sha256)
    if launch!=original:raise ValueError('Typed launch differs from original transport buffer.')
    if psutil.Process().ppid()!=launch['execution']['supervisor_pid']:
        raise ValueError('Actual worker is not the controller-owned child.')
    mode=launch['local_connection']['mode']
    if mode!='actual_automatic_estimated_pulses':raise ValueError('No TEST/manual evidence mode is admitted.')
    connection=import_module(name+'.pipeline')
    context.guard();context.verify_dependencies();a.verify(proofs)
    result,owners=connection.create_local_mix(launch['paths'],duration_seconds=launch['duration_seconds'],
        instructions=launch['instructions'],output_root=launch['output_root'],execution_context=context)
    try:
        return finish(context,launch,launch_ref,proofs,result,owners,mode,a,psutil)
    except BaseException:
        a.remove_connection_owners(owners);raise


def finish(context,launch,launch_ref,proofs,result,owners,mode,a,psutil):
    transport={'schema':'original-source-local-tempo-subprocess-worker-envelope-v1','status':result['status'],'core_result':result,
        'core_result_reference':a.reference(Path(result['manifest_path'])),
        'execution':{'started_monotonic':context.started,'deadline_monotonic':context.deadline,
            'supervisor_pid':launch['execution']['supervisor_pid'],'supervisor_birth':launch['execution']['supervisor_birth'],
            'worker_pid':os.getpid(),'worker_birth':psutil.Process().create_time(),
            'launch_reference':launch_ref,'production_source_count':len(launch['execution']['implementation']['source_inventory'])},
        'mode':mode,'optional_inference_scope':'actual_registry_discovery',
        'original_publication_owners':owners,
        'production_activation':False,'music_quality':'unknown','meter':'unknown','phrase':'unknown','generated_intro':False}
    context.guard();context.verify_dependencies();a.verify(proofs)
    receipt=a.publish(Path(launch['output_root'])/'transport-result.json',transport)
    observed=context.clock();started=time.monotonic()
    try:
        context._verify_dependencies_files();a.verify(proofs+[receipt]+[owner for owner in owners.values() if owner])
        from importlib import import_module
        verify_native_authority=import_module('_original_source_local_tempo_worker.native_admission').verify_native_authority
        for ref in result.get('asset_references',[]):
            asset,_=a.read(ref);verify_native_authority(asset['native_runtime_authority'])
        if observed+time.monotonic()-started>=context.deadline:raise TimeoutError('Original deadline expired during transport proof.')
        print(json.dumps(transport,ensure_ascii=False,allow_nan=False))
    except BaseException:
        a.remove_owned(receipt);raise
    return 0 if result['status']=='complete_estimated_pulse_clock' else 2


if __name__=='__main__':
    raise SystemExit(main())
