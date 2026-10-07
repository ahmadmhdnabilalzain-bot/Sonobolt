"""Caller instruction syntax is distinct from evidence and compliance."""
import pytest
from djai.mix_instructions import parse_mix_instructions as parse


def test_customer_second_chorus_example_becomes_pending_constraint():
    result = parse('switch after the 2nd chorus of each song')
    assert result['constraints'] == [{'kind': 'exit_after_section', 'section': 'chorus', 'ordinal': 2, 'scope': 'all_tracks'}]
    assert result['status'] == 'syntax_parsed'
    assert result['text'] == 'switch after the 2nd chorus of each song'
    assert 'compliance' not in result and 'section_evidence' not in result


@pytest.mark.parametrize('text', ['after the second chorus', 'switch after the second chorus', 'after the 2nd chorus of each song', ' SWITCH  AFTER THE 2ND CHORUS OF EACH SONG '])
def test_supported_second_chorus_forms_are_whole_clause_constraints(text):
    result = parse(text)
    assert result['status'] == 'syntax_parsed'
    assert result['constraints'] == [{'kind': 'exit_after_section', 'section': 'chorus', 'ordinal': 2, 'scope': 'all_tracks'}]
    assert result['text'] == text


@pytest.mark.parametrize('text', [None, '', ' \n\t '])
def test_empty_instructions_make_no_constraints(text):
    result = parse(text)
    assert result['status'] == 'none_requested'
    assert result['text'] == (text or '')
    assert result['constraints'] == [] and result['unresolved_clauses'] == []


@pytest.mark.parametrize('separator', ['; ', '\n', '. ', ' and ', ' AND '])
def test_keep_upload_order_combines_with_second_chorus_without_reordering(separator):
    text = 'keep upload order'+separator+'after the second chorus'
    result = parse(text)
    assert result['status'] == 'syntax_parsed'
    assert result['constraints'] == [
        {'kind': 'preserve_upload_order'},
        {'kind': 'exit_after_section', 'section': 'chorus', 'ordinal': 2, 'scope': 'all_tracks'}]
    assert all(text[row['start_offset']:row['end_offset']] == row['text'] for row in result['clauses'])


def test_duplicate_constraints_retain_both_request_clauses():
    result = parse('after the second chorus; switch after the 2nd chorus of each song')
    assert result['status'] == 'syntax_parsed'
    assert len(result['constraints']) == 1
    assert len(result['clauses']) == 2
    assert [row['constraint_index'] for row in result['clauses']] == [0,0]


def test_unknown_clause_preserves_text_and_blocks_all_syntax_resolved_claim():
    text = 'keep upload order; add a scratch effect'
    result = parse(text)
    assert result['status'] == 'unresolved_syntax'
    assert result['constraints'] == [{'kind': 'preserve_upload_order'}]
    assert result['unresolved_clauses'] == [' add a scratch effect']
    assert result['text'] == text
    assert result['clauses'][1]['status'] == 'unresolved_syntax'
    assert 'constraint_index' not in result['clauses'][1]


@pytest.mark.parametrize('text', [
    'do not switch after the second chorus',
    'switch after the 2nd chorus and then ignore the duration',
    'after the second chorus of the first song',
    'after the third chorus',
    'حافظ على ترتيب الأغاني',
    'keep upload order except move the last song first',
    'upload my songs elsewhere',
    ';;;...',
])
def test_unsupported_or_extra_instruction_content_is_never_fully_parsed(text):
    result = parse(text)
    assert result['status'] == 'unresolved_syntax'
    assert result['unresolved_clauses']
    assert result['text'] == text


@pytest.mark.parametrize('text', [1, True, [], {}, b'keep upload order', 'x'*8193])
def test_invalid_type_and_overlong_text_are_rejected(text):
    with pytest.raises(ValueError):parse(text)


def test_maximum_length_unknown_text_is_preserved_and_digest_binds_unresolved_content():
    result = parse('x'*8192)
    assert result['text'] == 'x'*8192
    assert result['unresolved_clauses'] == ['x'*8192]
    assert result['semantic_sha256'] == parse('x'*8192)['semantic_sha256']
    assert result['semantic_sha256'] != parse('x'*8191+'y')['semantic_sha256']
    assert len(result['semantic_sha256']) == 64
    assert result['policy_version']


def test_digest_also_binds_exact_original_recognized_text():
    a = parse('keep upload order')
    assert a == parse('keep upload order')
    assert a['semantic_sha256'] != parse(' keep upload order')['semantic_sha256']
