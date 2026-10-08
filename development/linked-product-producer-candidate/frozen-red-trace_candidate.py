"""Filtered observation-only subject for the earned trace recovery RED.

Original context/schema/descriptor instrumentation remains unchanged. This file
does not change the product harness, source, worker or any model boundary.
"""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location('_product_trace_original_fixture',
    ROOT/'development/spleeter-optimized-connected-candidate/test_connected_verifier.py')
original = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(original)


class Trace(original.Trace):
    """Delegate every meaningful event to the unchanged original collector."""

    def profile(self, frame, event, arg):
        if event == 'call':
            name = frame.f_code.co_name
            if name not in {'installed_selection', '__init__', 'assert_frozen'}:
                return
            filename = frame.f_code.co_filename
            expected = ('runtime_candidate.py' if name == 'installed_selection'
                        else 'selection_verifier_candidate.py')
            if filename != expected and not filename.endswith(('/'+expected, '\\'+expected)):
                return
        elif event == 'return':
            # Only an active original assert_frozen frame can change the
            # original collector's active list on return. Numerical/C events
            # and unrelated frames need no Path construction or list rewrite.
            if not self.active or not any(owner is frame for owner, _ in self.active):
                return
        else:
            return
        return super().profile(frame, event, arg)
