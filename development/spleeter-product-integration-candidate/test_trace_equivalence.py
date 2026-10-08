"""One genuine 32-frame pipeline, exact paired observations, no model imports."""
from copy import deepcopy
import importlib.util
import os
from pathlib import Path
import sys

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('_product_trace_candidate', HERE/'trace_candidate.py')
subject = importlib.util.module_from_spec(spec)
spec.loader.exec_module(subject)
case = subject.original.case
parent = subject.original.parent


def test_candidate_ignores_unrelated_events_before_constructing_paths(monkeypatch):
    # This actual deepcopy work resembles the numerical facade's inner loops.
    # It has no selection/schema frames, so filesystem-path parsing is needless.
    # No numerical/source/checkpoint validator is replaced by this observation.
    seen = []
    original_path = subject.original.Path
    def counted_path(value, *args, **kwargs):
        if sys._getframe(1).f_code.co_name == 'profile': seen.append(value)
        return original_path(value, *args, **kwargs)
    monkeypatch.setattr(subject.original, 'Path', counted_path)
    source = [[.25, -.125] for _ in range(32)]
    with subject.Trace() as observed:
        answer = deepcopy(source)
        assert answer == source and answer is not source
    assert not observed.schemas and not observed.constructors and not observed.repeats
    assert not seen, 'Unrelated numerical/profile events must be rejected before Path construction.'


def test_original_and_candidate_collect_exact_same_real_pipeline_observations(parent):
    original_profile, original_read = sys.getprofile(), os.read
    with subject.original.Trace() as left:
        with subject.Trace() as right:
            candidate_profile = sys.getprofile()
            def both(frame, event, arg):
                left.profile(frame, event, arg)
                right.profile(frame, event, arg)
            sys.setprofile(both)
            try:
                parent.verifier = subject.original.context(parent.case)
                result = subject.original.run_parent(parent)
            finally:
                sys.setprofile(candidate_profile)
    assert sys.getprofile() is original_profile and os.read is original_read
    assert result['status'] == 'complete' and result['supervision']['cleanup_complete'] is True
    assert len(parent.commands) == 1 and parent.unrelated.kill_calls == 0
    assert left.schemas and left.schemas == right.schemas
    assert len(left.constructors) == len(right.constructors) == 2
    assert all(a is b for a, b in zip(left.constructors, right.constructors))
    assert left.repeats and left.repeats == right.repeats
    wanted = {row['path']: row['bytes'] for row in parent.selection['local_assets']}
    for row in right.repeats:
        assert wanted.keys() <= row['files']
        assert all(row['bytes'][path] == size for path, size in wanted.items())
        assert row['ancestors']
    assert not left.active and not right.active


@pytest.mark.parametrize('failure', [False, True])
def test_real_pipeline_success_and_failure_restore_profile_and_descriptor_reader(parent, failure):
    original_profile, original_read = sys.getprofile(), os.read
    if failure:
        importer = parent.case.options['module_loader']
        def damaged(name):
            if name == 'spleeter.separator': raise RuntimeError('explicit trace numerical-boundary failure')
            return importer(name)
        parent.case.options['module_loader'] = damaged
    if failure:
        with pytest.raises(Exception, match='explicit trace numerical-boundary failure'):
            with subject.Trace() as observed:
                subject.original.run_parent(parent)
    else:
        with subject.Trace() as observed:
            result = subject.original.run_parent(parent)
        assert result['status'] == 'complete'
    assert observed.repeats, 'The real original selected audit must execute in both paths.'
    assert len(parent.commands) == 1
    assert sys.getprofile() is original_profile and os.read is original_read
    assert not observed.active
