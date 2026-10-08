"""Same-host child admission for the original supervisor's fixed JAM route.

RED stub only; no numerical, media, model or launcher execution here.
"""
import argparse
from pathlib import Path
import time
import psutil

GRANT_LIMIT = 64 * 1024
POLICY = 'jam-alt-original-supervisor-grant-v1'


def consume_grant(path, expected_sha256):
    """Validate bound original start/deadline, issuer birth, command and sources.

    Reuse genuine ExecutionContext.from_launch and its exact original schema,
    policy, live owner/tree guard and complete source/runtime/archive identities.
    Return (genuine ExecutionContext, immutable launch). The same absolute deadline
    precedes child preflight; all guard callbacks retain original byte authorities.
    """
    raise NotImplementedError('Bound original supervisor grant admission is not implemented.')


def run_child(path, expected_sha256, *, operation=None):
    """Consume original grant then delegate fixed launcher with default adapters.

    The operation boundary is explicit in tests, never a serialized code callback.
    Original source/grant authority and deadline must remain proved at return.
    """
    raise NotImplementedError('Original-grant child delegation is not implemented.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--grant',required=True,type=Path)
    parser.add_argument('--sha256',required=True)
    args=parser.parse_args(argv)
    result=run_child(args.grant,args.sha256)
    return 0 if result.get('status')=='complete_technical_diagnostic' else 2


if __name__=='__main__':
    raise SystemExit(main())
