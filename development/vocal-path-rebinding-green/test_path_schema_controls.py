"""Location-view contract controls; no model, DSP or supervision claims.

Run alongside the five complete-consumer regressions on Ubicloud. These three
tests cover the private location view's field semantics and malformed maps.
"""
from copy import deepcopy

import pytest


OLD = '/original/source.wav'
NEW = '/relocated/source.wav'
DIGEST = 'a' * 64


def test_known_path_slots_preserve_all_other_content():
    from djai.intro_preparation import _rebind_vocal_evidence

    original = {
        'evidence_kind': 'corroborated_vocal_phrase',
        'result_path': OLD,
        'reports': {
            'voice': {'path': OLD, 'sha256': DIGEST, 'annotation': OLD},
            'words': {'path': OLD, 'sha256': DIGEST},
            'annotation': {'path': OLD},
        },
        'dependencies_sha256': {OLD: DIGEST},
        'evidence_exports_sha256': {OLD: DIGEST},
        'supervision': {'implementation_hashes': {OLD: DIGEST}, 'annotation': OLD},
        'source_sha256': DIGEST,
        'models': {'voice': {'name': OLD, 'annotation': {OLD: OLD}}},
        'transcription': {'words': [{'text': OLD, 'score': .8, 'language': 'ar'}]},
        'method': OLD,
        'annotation': {OLD: OLD},
    }
    saved = deepcopy(original)
    expected = deepcopy(original)
    expected['result_path'] = NEW
    for kind in ('voice', 'words'):
        expected['reports'][kind]['path'] = NEW
    for key in ('dependencies_sha256', 'evidence_exports_sha256'):
        expected[key] = {NEW: DIGEST}
    expected['supervision']['implementation_hashes'] = {NEW: DIGEST}
    assert _rebind_vocal_evidence(original, {OLD: NEW}) == expected
    assert original == saved

    for kind in ('dedicated_voice_activity', 'word_timing'):
        report = {
            'evidence_kind': kind,
            'canonical': {'path': OLD, 'sha256': DIGEST, 'annotation': OLD},
            'model': {'name': OLD, 'annotation': {OLD: OLD}},
            'source_sha256': DIGEST,
            'windows': [{'decoded_segments': [{'words': [{'word': OLD}]}]}],
            'method': OLD,
            'annotation': {OLD: OLD},
        }
        preserved = deepcopy(report)
        expected_report = deepcopy(report)
        expected_report['canonical']['path'] = NEW
        assert _rebind_vocal_evidence(report, {OLD: NEW}) == expected_report
        assert report == preserved

    # Lexical Windows paths are legitimate old locations even on a POSIX
    # worker. This helper check does not certify cross-host supervisor reuse.
    windows = {'evidence_kind': 'corroborated_vocal_phrase', 'result_path': r'C:\Old\intro.json'}
    assert _rebind_vocal_evidence(windows, {r'C:\Old\intro.json': '/new/intro.json'})['result_path'] == '/new/intro.json'


def test_malformed_path_maps_refuse_at_the_location_view():
    from djai.intro_preparation import _rebind_vocal_evidence

    document = {'evidence_kind': 'corroborated_vocal_phrase', 'result_path': OLD}
    original = deepcopy(document)
    bad = [
        {DIGEST: 'b' * 64},
        {'مرحبا': 'اهلا'},
        {'relative/source.wav': NEW},
        {OLD: 'relative/destination.wav'},
        {r'C:relative.wav': NEW},
        {'/original/../source.wav': NEW},
        {OLD: '/relocated/./source.wav'},
        {'/original/nu\0l.wav': NEW},
        {OLD: '/relocated/nu\0l.wav'},
    ]
    for mapping in bad:
        with pytest.raises(ValueError):
            _rebind_vocal_evidence(document, mapping)
        assert document == original


def test_identity_map_collisions_refuse_without_losing_rows():
    from djai.intro_preparation import _rebind_vocal_evidence

    document = {
        'evidence_kind': 'corroborated_vocal_phrase',
        'dependencies_sha256': {OLD: DIGEST, NEW: 'b' * 64},
    }
    original = deepcopy(document)
    with pytest.raises(ValueError):
        _rebind_vocal_evidence(document, {OLD: NEW})
    assert document == original

    for field in ('dependencies_sha256', 'evidence_exports_sha256', 'implementation_hashes'):
        values = {OLD: DIGEST, r'C:\Moved\hit.wav': 'b' * 64}
        report = ({'evidence_kind': 'corroborated_vocal_phrase', 'supervision': {field: values}}
                  if field == 'implementation_hashes'
                  else {'evidence_kind': 'corroborated_vocal_phrase', field: values})
        saved = deepcopy(report)
        with pytest.raises(ValueError):
            _rebind_vocal_evidence(report, {OLD: 'c:/MOVED/hit.wav'})
        assert report == saved

    # Two distinct old paths must not acquire the same Windows destination.
    with pytest.raises(ValueError):
        _rebind_vocal_evidence({'evidence_kind': 'corroborated_vocal_phrase'},
                               {OLD: r'C:\Moved\hit.wav', '/another.wav': 'c:/moved/HIT.wav'})
