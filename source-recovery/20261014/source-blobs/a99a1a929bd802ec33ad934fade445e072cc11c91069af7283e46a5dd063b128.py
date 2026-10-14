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
    from .private_prepared_control import bind_worker
    bind_worker(launch, context)
    result = create_mix(launch['paths'], duration_seconds=launch['duration_seconds'],
        instructions=launch['instructions'], output_root=launch['output_root'], execution_context=context)
    # The private TEST gate reads only the already bound scope labels. Parent
    # receipt verification remains mandatory before it publishes TEST success.
    is_test=result['status']=='complete_TEST_set'
    if is_test:
        from .private_prepared_control import require_test_result_scope
        require_test_result_scope(result,launch['private_prepared_control'])
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result['status'] == 'complete' or is_test else 2


if __name__ == '__main__':
    raise SystemExit(main())
