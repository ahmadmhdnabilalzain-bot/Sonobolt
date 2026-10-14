"""Declared startup cost for already-substituted tiny worker fixtures only.

This changes no production source or allocator. The current installed-model
sound10/stems25 floors are retained in production and its separate admission tests.
"""
from dataclasses import asdict, replace


def declare_cheap_stub_startup(monkeypatch, automatic, name):
    if name not in {'sound_candidates', 'stems'}:
        raise ValueError('Only the two explicitly replaced worker fixtures are supported.')
    original = automatic.BRANCHES
    matches = [branch for branch in original if branch.name == name]
    if len(matches) != 1 or matches[0].minimum_startup_seconds != (10. if name == 'sound_candidates' else 25.):
        raise ValueError('This fixture requires the declared current model-startup policy.')
    changed = replace(matches[0], minimum_startup_seconds=1.)
    expected = asdict(matches[0]); expected['minimum_startup_seconds'] = 1.
    if asdict(changed) != expected:
        raise ValueError('Unexpected fixture branch delta.')
    # Every weight, order, dependency, memory limit and other branch stays exact.
    monkeypatch.setattr(automatic, 'BRANCHES', tuple(
        changed if branch is matches[0] else branch for branch in original))
