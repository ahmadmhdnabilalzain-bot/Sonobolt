"""Initial RED subject: genuine performance checks, protection not implemented.

The missing source-interval/effect-read comparisons are intentional until the
connected RED gate establishes them. This is not a completed control verifier.
"""
from .control_contract import ControlReferenceAuthority
from .performance_contract import verify_performance_execution


def verify_control_execution(plan, rendered, control_reference):
    if type(control_reference) is not ControlReferenceAuthority:
        raise ValueError('Control execution requires the sealed TEST-ONLY authority.')
    verify_performance_execution(plan, rendered)
    control_reference.verify()
