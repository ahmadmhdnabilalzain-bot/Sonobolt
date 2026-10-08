"""Unoptimized observation-only subject for the earned trace recovery RED.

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
    """RED subject: identical original observer, including unrelated-event cost."""
