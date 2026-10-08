"""Unimplemented fixed-pair diagnostic using existing supervised components.

No main/CLI or authentic reference admission is supplied by this initial packet.
The exact publisher/source protocol is frozen separately; synthetic fixture
protocols are explicit metadata, not an authentic recording qualification.
"""
from djai.automatic_analysis import analyze_automatic
from djai.mix_request import prepare_mix_request
from djai.performance_contract import verify_performance_execution
from djai.scheduled_render import _validate_plan, atomic_json, render_scheduled_plan
from djai.set_planner import plan_mix
from djai.technique_selection import select_techniques


def run_pair(protocol, output_root, *, execution_context, adapters=None, reference_reader=None):
    """Analyze twice, plan/select once, render twice, freeze, then open references.

One original 600-second/3072-MiB context covers all work. Unsupported planning or
deadline expiry retains the fixed pair and reports zero evaluated transitions.
The eventual implementation must retain real analysis closures and original
source/plan/output/prediction/reference/code identities through final callbacks.
"""
    raise NotImplementedError('Await the actual frozen connected diagnostic RED gate.')
