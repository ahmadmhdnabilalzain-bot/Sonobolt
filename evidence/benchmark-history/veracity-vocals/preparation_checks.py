"""Pure/saved-output checks for the diagnostic driver. No inference or protocol freeze."""
from copy import deepcopy
import importlib.util
import json
import math
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('veracity_comparison_driver', ROOT / 'scripts/evaluate_veracity_vocals.py')
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


def main():
    checks = []
    cases, baseline, hashes, _ = d.parent_inputs()
    d.additional_inputs(cases, hashes)
    assert len(cases) == 22 and len(baseline) == 14
    assert [sum(c['stratum'] == s for c in cases) for s in
            ('mixed_song', 'solo_vocal', 'arabic_speech', 'guitar_control', 'silence_control')] == [8, 6, 2, 4, 2]
    checks.append('22-source manifest/header/parent identity and separate-stratum preflight')
    saved = d.read(d.read(d.RESOURCE_RESULTS)['result_path'])
    protocol = {'identity': {'models': {'veracity': saved['model']},
                            'expected_worker_fingerprint': saved['implementation_fingerprint']},
                'configuration': d.CONFIGURATION, 'cases': cases, 'baseline': baseline}
    observed = d.metrics(saved, cases[0], protocol)
    assert observed['frame_count'] == 106 and observed['passing_frame_count'] == 76
    checks.append('saved resource logits/sigmoid/upper-median/clock/context recomputation')
    mutations = [lambda v: v.update(source_sha256='0' * 64),
                 lambda v: v['raw_logits'].__setitem__(0, float('nan')),
                 lambda v: v['raw_scores'].pop(),
                 lambda v: v['author_smoothed_scores'].__setitem__(0, .123),
                 lambda v: v['frame_centers_seconds'].__setitem__(1, .3),
                 lambda v: v['configuration'].update(threshold=.2),
                 lambda v: v.update(author_threshold_pass_frames=True)]
    for mutate in mutations:
        bad = deepcopy(saved)
        mutate(bad)
        try:
            d.metrics(bad, cases[0], protocol)
        except ValueError:
            pass
        else:
            raise AssertionError('Malformed worker payload accepted.')
    checks.append('seven malformed source/nonfinite/truncated/smoothing/clock/policy/count payloads rejected')

    def mock_payload(case, folder, score=.51):
        frames = round(case['duration_seconds'] * 22050)
        count = frames // 315 + 1
        canonical = folder / 'canonical.wav'
        canonical.write_bytes(b'SYNTHETIC MOCK BYTES, NOT AUDIO')
        return {'status': 'complete', 'source_sha256': case['sha256'],
                'source_duration_seconds': case['duration_seconds'],
                'canonical': {'path': str(canonical), 'sha256': d.file_hash(canonical),
                              'frames': frames, 'sample_rate_hz': 22050, 'channels': 1,
                              'duration_seconds': frames / 22050},
                'configuration': deepcopy(d.CONFIGURATION), 'model': saved['model'],
                'implementation_fingerprint': saved['implementation_fingerprint'],
                'raw_logits': [math.log(score / (1 - score))] * count, 'raw_scores': [score] * count,
                'author_smoothed_scores': [score] * count,
                'frame_centers_seconds': [i / 70 for i in range(count)],
                'zero_spectrum_context_frames': [115 - (min(count, i + 58) - max(0, i - 57)) for i in range(count)],
                'raw_max': score, 'smoothed_max': score, 'author_threshold_pass_frames': count if score > .51 else 0,
                'state_tensor_count': 54, 'state_scalar_count': 1853833,
                'resources': {'elapsed_seconds': .001, 'peak_process_tree_rss_mib': 1.}}

    with tempfile.TemporaryDirectory(prefix='pure-check-', dir=Path(__file__).parent) as temporary:
        temp = Path(temporary)
        threshold_folder = temp / 'threshold'
        threshold_folder.mkdir()
        assert not d.metrics(mock_payload(cases[0], threshold_folder), cases[0], protocol)['any_pass']
        assert d.metrics(mock_payload(cases[0], threshold_folder, .510001), cases[0], protocol)['any_pass']
        checks.append('strict author threshold excludes .51 and includes .510001')
        d.OUT = temp
        d.PROTOCOL = temp / 'mock-protocol.json'
        d.atomic_json(d.PROTOCOL, protocol)
        d.check = lambda p: None
        original_hash = d.file_hash
        def failing_hash(path):
            if Path(path).name == 'unhashable.mock':
                raise PermissionError('mock hash denial')
            return original_hash(Path(path))
        d.file_hash = failing_hash
        calls = []
        def runner(source, folder, **kwargs):
            assert kwargs == {'module': 'djai.veracity_probe_worker', 'result_name': 'veracity-probe.json',
                              'parameters': {}, 'timeout_seconds': 600, 'memory_mib': 3072}
            index = len(calls)
            calls.append(str(source))
            if index == 0:
                initial = d.read(folder.parent / 'results.json')
                assert len(initial['cases']) == 22 and all(r['status'] == 'not_attempted' for r in initial['cases'][1:])
            job = folder / 'job-mock'
            job.mkdir()
            if index == 0:
                (job / 'job-status.json').write_text('{malformed', encoding='utf-8')
                raise RuntimeError('original worker failure survives')
            value = mock_payload(cases[index], job)
            value['result_path'] = str(job / 'veracity-probe.json')
            d.atomic_json(Path(value['result_path']), value)
            d.atomic_json(job / 'job-status.json', {'status': 'complete', 'resources': value['resources']})
            if index == 1:
                (job / 'unhashable.mock').write_bytes(b'mock artifact')
            return value
        result = d.read(d.run(protocol, runner=runner))
        assert len(calls) == 22 and result['cases'][0]['error']['message'] == 'original worker failure survives'
        assert result['cases'][1]['status'] == 'complete' and result['cases'][1]['score_status'] == 'integrity_unavailable'
        assert result['status'] == 'complete_with_integrity_gaps' and result['final_freeze_verified'] is False
        assert result['summary']['strata']['mixed_song']['scored_count'] == 6
        assert result['summary']['strata']['solo_vocal']['scored_count'] == 6
        assert result['summary']['strata']['arabic_speech']['scored_count'] == 2
        assert result['summary']['matched_parent']['vocal_positive']['veracity_scored_count'] == 6
        assert result['summary']['matched_parent']['negative_control']['veracity_scored_count'] == 6
        assert len(result['summary']['matched_parent']['vocal_positive']['all_five_policy_common_ids']) == 6
        checks.append('all22 initial rows; original failure retained; independent cases continue; incomplete evidence unverified')
        checks.append('failed/unverifiable IDs excluded from exact14 matched comparisons without pooling added vocal/speech strata')
        healthy = result['cases'][2]
        # Named output must still be checked when capture inventory is absent.
        absent = deepcopy(healthy)
        absent['job_evidence'] = []
        Path(absent['result_path']).write_text('{}', encoding='utf-8')
        assert d.verify_evidence([absent])['status'] == 'mismatch'
        checks.append('final named-output mutation detected even without directory evidence')
    print(json.dumps({'status': 'passed', 'checks': checks, 'checks_count': len(checks),
                      'inference': False, 'actual_protocol_frozen': False}, indent=2))


if __name__ == '__main__':
    main()
