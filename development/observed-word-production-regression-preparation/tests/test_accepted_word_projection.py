"""Source-bound public projection controls; no audio, analyzer or model fixture.

All lexical tokens are invented. Status-bearing rows are deliberately supplied
through the genuine report validator. They are not claimed to be the current
lyric worker's accepted output: that worker keeps rejected diagnostics separate.
"""
from copy import deepcopy
import hashlib
import importlib
import json
from pathlib import Path

import pytest

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent/'src/djai/__init__.py').is_file() and (parent/'pyproject.toml').is_file())
HERE = Path(__file__).resolve().parent
SOURCE_ID = hashlib.sha256(b'owned opaque accepted-word projection source identity; no media').hexdigest()


def pin(path):
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


@pytest.fixture(scope='module', autouse=True)
def original_source_epoch():
    # Capture current production membership and full bytes before subject imports.
    # This includes newly added modules; no historical source-count pin is used.
    source_root = ROOT/'src/djai'
    before = {path.relative_to(source_root).as_posix(): path.read_bytes()
              for path in source_root.rglob('*.py')}
    digests = {name: hashlib.sha256(raw).hexdigest() for name, raw in before.items()}
    assert before and '__init__.py' in before
    def verify():
        current = {path.relative_to(source_root).as_posix(): path.read_bytes()
                   for path in source_root.rglob('*.py')}
        assert current.keys() == before.keys(), 'Production source membership changed.'
        for name, raw in current.items():
            assert raw == before[name] and hashlib.sha256(raw).hexdigest() == digests[name], name
    verify()
    try:
        yield
    finally:
        # Module scope finishes after all function-scoped monkeypatch restoration.
        verify()



@pytest.fixture(scope='module')
def cuts(original_source_epoch):
    # The subject is the actual production module, never a candidate copy.
    module = importlib.import_module('djai.cut_boundaries')
    path = ROOT/'src/djai/cut_boundaries.py'
    assert Path(module.__file__).resolve() == path.resolve()
    assert Path(module.prepare_cut_evidence.__code__.co_filename).resolve() == path.resolve()
    assert Path(module.observe_cut_boundaries.__code__.co_filename).resolve() == path.resolve()
    yield module



def word(start, end, text='owned-token'):
    return {'start_seconds': start, 'end_seconds': end, 'text': text}


def segment(words, *, start=0., end=4., status='estimated'):
    return {'start_seconds': start, 'end_seconds': end, 'status': status, 'words': words}


def window(segments, *, start=0., end=4., status='transcribed_candidate'):
    return {'start_seconds': start, 'end_seconds': end, 'status': status, 'segments': segments}


def report(windows=None):
    value = {
        'schema_version': '0.2.0',
        'source': {'sha256': SOURCE_ID, 'duration_seconds': 10.,
                   'name': 'owned-projection-control', 'sample_rate_hz': 44100, 'channels': 2},
        'analysis': {
            'rhythm': {'status': 'unavailable', 'bpm': None, 'beats_seconds': [], 'downbeats_seconds': []},
            'structure': {'status': 'unavailable', 'boundary_candidates': []},
            'timbre': {'status': 'unavailable', 'frames': []}},
        'warnings': [], 'capabilities': {}, 'evidence': [],
        'processing': {'purpose': 'projection_contract_control_only'}}
    if windows is not None:
        value['analysis']['lyrics'] = {
            'status': 'complete', 'source_sha256': SOURCE_ID, 'duration_seconds': 10.,
            'method': 'owned-word-timing-control', 'score_kind': 'uncalibrated_model',
            'windows': windows}
    return value


def observe(cuts, value, *times):
    from djai.contracts import validate_report
    original = canonical(value)
    validate_report(value)  # Public grammar must accept the fixture first.
    context = cuts.prepare_cut_evidence(value)
    assert context.source_sha256 == SOURCE_ID and context.duration_seconds == 10.
    result = cuts.observe_cut_boundaries(context, [
        {'id': 'boundary-'+str(index), 'time_seconds': time} for index, time in enumerate(times)])
    assert canonical(value) == original
    assert result['status'] == 'complete' and result['source_sha256'] == SOURCE_ID
    assert result['analysis_inputs_sha256'] == context.analysis_inputs_sha256
    assert [row['time_seconds'] for row in result['cuts']] == list(times)
    assert all(row['notes']['status'] == 'unknown' and row['notes']['count'] is None for row in result['cuts'])
    return result


@pytest.mark.parametrize('status', ['rejected', 'uncertain'])
def test_unaccepted_window_words_do_not_borrow_other_accepted_coverage(cuts, status):
    rejected = window([segment([word(1.5, 2.5, 'unaccepted-window-token')])], status=status)
    accepted = window([segment([word(.5, 1., 'accepted-first'), word(2.75, 3.5, 'accepted-second')])])
    value = report([rejected, accepted])
    result = observe(cuts, value, 2., 3.)
    # Another accepted segment covers2s, but it has no word crossing there.
    words = [row['words'] for row in result['cuts']]
    assert [(row['status'], row['count']) for row in words] == [('estimated', 0), ('estimated', 1)]
    assert [row['event_indices'] for row in words] == [[], [1]]
    # Rejected retained rows still bind provenance even though they cannot count.
    changed = deepcopy(value)
    changed['analysis']['lyrics']['windows'][0]['segments'][0]['words'][0]['text'] += '-changed'
    assert observe(cuts, changed, 2.)['analysis_inputs_sha256'] != result['analysis_inputs_sha256']


@pytest.mark.parametrize('status', ['rejected', 'uncertain'])
def test_unaccepted_segment_words_do_not_borrow_sibling_accepted_coverage(cuts, status):
    value = report([window([
        segment([word(1.5, 2.5, 'unaccepted-segment-token')], status=status),
        segment([word(.5, 1., 'accepted-first'), word(2.75, 3.5, 'accepted-second')])])])
    words = [row['words'] for row in observe(cuts, value, 2., 3.)['cuts']]
    assert [(row['status'], row['count']) for row in words] == [('estimated', 0), ('estimated', 1)]
    assert [row['event_indices'] for row in words] == [[], [1]]


def test_accepted_word_count_order_and_exact_endpoints_are_preserved(cuts):
    value = report([window([segment([
        word(1., 2., 'first'), word(1.5, 2.5, 'second'), word(3., 4., 'third')])])])
    words = [row['words'] for row in observe(cuts, value, 1., 1.75, 2., 2.5, 3., 4.)['cuts']]
    assert [row['count'] for row in words] == [0, 2, 1, 0, 0, 0]
    assert [row['event_indices'] for row in words] == [[], [0, 1], [1], [], [], []]
    assert all(row['status'] == 'estimated' and row['omitted_count'] == 0 for row in words)


def test_missing_empty_and_only_unaccepted_timing_remain_unknown(cuts):
    values = [report(), report([]), report([window([segment([])])]),
              report([window([segment([word(1., 3.)])], status='uncertain')])]
    for value in values:
        result = observe(cuts, value, 2., 8.)
        assert all(row['words'] == {'status': 'unknown', 'count': None, 'event_indices': [],
            'reported_limit': 128, 'omitted_count': None} for row in result['cuts'])


def test_gaps_between_accepted_segments_remain_unknown(cuts):
    value = report([window([
        segment([word(.5, 1.5)], start=0., end=2.),
        segment([word(4.5, 5.5)], start=4., end=6.)], end=6.)])
    words = [row['words'] for row in observe(cuts, value, 1., 2., 3., 4., 5., 6., 6.01)['cuts']]
    assert [(row['status'], row['count']) for row in words] == [
        ('estimated', 1), ('estimated', 0), ('unknown', None), ('estimated', 0),
        ('estimated', 1), ('estimated', 0), ('unknown', None)]


def test_legacy_omitted_status_fields_keep_existing_accepted_semantics(cuts):
    value = report([window([segment([word(1., 3.)])])])
    row = value['analysis']['lyrics']['windows'][0]
    row.pop('status'); row['segments'][0].pop('status')
    words = observe(cuts, value, 2.)['cuts'][0]['words']
    assert words['status'] == 'estimated' and words['count'] == 1 and words['event_indices'] == [0]


def test_separate_decoder_diagnostics_are_retained_without_becoming_words(cuts):
    value = report([window([segment([word(.5, 1.)])])])
    original = observe(cuts, value, 2.)
    row = value['analysis']['lyrics']['windows'][0]
    row['decoder_segments'] = [{'decoder_index': 0, 'acceptance': 'rejected',
        'text': 'invented decoder diagnostic', 'start_seconds': 1.5, 'end_seconds': 2.5,
        'reasons': ['low_avg_logprob']}]
    row['rejected_segments'] = deepcopy(row['decoder_segments'])
    saved = deepcopy(value)
    result = observe(cuts, value, 2.)
    assert value == saved and row['rejected_segments'] == row['decoder_segments']
    assert result == original
    assert result['cuts'][0]['words']['count'] == 0


def test_wrong_source_branch_is_rejected_by_report_and_public_projection(cuts):
    from djai.contracts import validate_report
    value = report([window([segment([word(1., 3.)])])])
    value['analysis']['lyrics']['source_sha256'] = hashlib.sha256(b'different owned identity').hexdigest()
    with pytest.raises(ValueError, match='another recording'):
        validate_report(value)
    with pytest.raises(ValueError, match='another source'):
        cuts.prepare_cut_evidence(value)
