"""Eight abstract invariants for the actual successor relation; no audio facts.

These do not qualify the choice or calibration of the musical support scores.
The original eight blind end-to-end controls remain in their exact source file.
"""
from itertools import permutations
import pytest

from test_audit_controls import source_epoch, subjects


def test_one_coordinate_improvement_with_other_ties_dominates(subjects):
    a = [0.75, 0.4, 0.4, 0.8]
    b = [0.5, 0.4, 0.4, 0.8]
    assert subjects.audit.pareto_dominates(a, b) is True
    assert subjects.audit.pareto_dominates(b, a) is False
    assert subjects.audit.pareto_frontier({'a': a, 'b': b}, ['b', 'a']) == ['a']


def test_exact_ties_remain_distinct(subjects):
    value = [0.5, 0.25, 0.75, 1.0]
    assert subjects.audit.pareto_dominates(value, list(value)) is False
    assert subjects.audit.pareto_frontier({'first': value, 'second': list(value)},
                                          ['second', 'first']) == ['second', 'first']


def test_genuine_tradeoff_is_not_outvoted_by_other_gains(subjects):
    a = [1.0, 1.0, 1.0, 0.4]
    b = [0.0, 0.0, 0.0, 0.5]
    assert subjects.audit.pareto_dominates(a, b) is False
    assert subjects.audit.pareto_dominates(b, a) is False
    assert subjects.audit.pareto_frontier({'a': a, 'b': b}, ['a', 'b']) == ['a', 'b']


def test_relation_is_irreflexive_asymmetric_and_transitive(subjects):
    a, b, c = [0.9, 0.8, 0.7, 0.6], [0.8, 0.8, 0.7, 0.6], [0.7, 0.7, 0.7, 0.6]
    for value in (a, b, c):
        assert subjects.audit.pareto_dominates(value, value) is False
    assert subjects.audit.pareto_dominates(a, b) is True
    assert subjects.audit.pareto_dominates(b, c) is True
    assert subjects.audit.pareto_dominates(a, c) is True
    assert subjects.audit.pareto_dominates(b, a) is False
    assert subjects.audit.pareto_dominates(c, b) is False
    assert subjects.audit.pareto_dominates(c, a) is False


def test_candidate_and_coordinate_permutation_preserves_membership(subjects):
    values = {'a': [0.8, 0.4, 0.4, 0.8], 'b': [0.5, 0.4, 0.4, 0.8],
              'c': [0.6, 0.5, 0.4, 0.8]}
    for order in permutations(values):
        expected = [name for name in order if name in {'a', 'c'}]
        assert subjects.audit.pareto_frontier(values, order) == expected
        permuted = {name: [row[k] for k in (3, 1, 0, 2)] for name, row in values.items()}
        assert subjects.audit.pareto_frontier(permuted, order) == expected


def test_partially_unknown_support_is_not_zero_or_eliminated(subjects):
    unknown = [None, 0.0, 0.0, 0.0]
    known = [1.0, 1.0, 1.0, 1.0]
    assert subjects.audit.pareto_dominates(known, unknown) is False
    assert subjects.audit.pareto_dominates(unknown, known) is False
    assert subjects.audit.pareto_frontier({'known': known, 'unknown': unknown},
                                         ['unknown', 'known']) == ['unknown', 'known']


def test_unknown_common_domain_retains_every_candidate(subjects):
    values = {name: None for name in subjects.audit.ORDER}
    assert subjects.audit.pareto_frontier(values, subjects.audit.ORDER) == list(subjects.audit.ORDER)
    assert subjects.audit.pareto_dominates(None, None) is False
    assert subjects.audit.pareto_dominates([1.0]*4, None) is False
    assert subjects.audit.pareto_dominates(None, [1.0]*4) is False


def test_nonfinite_and_boolean_coordinates_refuse(subjects):
    for invalid in (float('nan'), float('inf'), float('-inf'), True):
        malformed = [invalid, 0.0, 0.0, 0.0]
        with pytest.raises(ValueError, match='finite'):
            subjects.audit.pareto_dominates(malformed, [0.0]*4)
        with pytest.raises(ValueError, match='finite'):
            subjects.audit.pareto_frontier({'invalid': malformed}, ['invalid'])
