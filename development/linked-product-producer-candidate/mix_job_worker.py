"""Private bound worker entry used by the shared public mix supervisor."""
import argparse
import json
import sys


def create_mix(*args, **kwargs):
    # Load expensive pipeline modules only after the launch authority is checked.
    from .mix_job import create_mix as operation
    return operation(*args, **kwargs)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Private supervised DJAI mix worker')
    parser.add_argument('--launch', required=True)
    parser.add_argument('--sha256', required=True)
    args = parser.parse_args(argv)
    reconfigure = getattr(sys.stdout, 'reconfigure', None)
    if callable(reconfigure): reconfigure(encoding='utf-8')
    from .mix_execution import ExecutionContext
    context, launch = ExecutionContext.from_launch(args.launch, args.sha256)
    result = create_mix(launch['paths'], duration_seconds=launch['duration_seconds'],
        instructions=launch['instructions'], output_root=launch['output_root'], execution_context=context)
    # Core owns the last context/file audit and failure cleanup. No resource,
    # model or caller callbacks run between its verified return and serialization.
    payload = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)
    # References preserve the complete native chain without enlarging transport.
    # A size failure is an explicit unsuccessful protocol, never a truncated JSON.
    marker = result.get('execution')
    linked_transport = (isinstance(marker, dict) and marker.get('linked_evidence_policy') is not None
                        or result.get('job_evidence_reference') is not None)
    if linked_transport and len(payload.encode('utf-8')) > 2*1024**2:
        raise ValueError('Compact supervised worker result exceeds its 2 MiB transport budget.')
    print(payload)
    return 0 if result['status'] == 'complete' else 2


if __name__ == '__main__':
    raise SystemExit(main())
