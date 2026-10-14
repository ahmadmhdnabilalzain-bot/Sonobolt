"""Revalidate frozen primary evidence before comparing the single policy change.

No inference, source rewrites, alternative onset selection or new word projection.
The installed source/model/supervision validators remain in the compatible
baseline repository, rather than being disabled to admit old model reports.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

CASES = ('jamendo-264835-track-01', 'jamendo-217762-track-01', 'jamendo-167867-track-02',
         'jamendo-271537-track-01', 'archive-uyirinvali')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def load_module(path, label):
    spec = importlib.util.spec_from_file_location('djai.'+label, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def execute(repository, cohort, candidate, output):
    sys.path.insert(0, str(repository/'src'))
    from djai.intro_preparation import _inputs, _vocal_entry_input
    from djai.cache import file_hash
    old = load_module(candidate/'base-intro_selection.py', '_old_phrase_policy')
    new = load_module(candidate/'src/djai/intro_selection.py', '_new_phrase_policy')
    assert sha(candidate/'base-intro_selection.py') == '43adf8cfdde94fb292f3eae0ddf8634095c98284960c6b70dbb7e81cb791be70'
    assert sha(candidate/'src/djai/intro_selection.py') == 'c9bc972bed9f06a42fbf340ed71c8e59cc69773e8e25ac7b106adcb31462eff8'
    rows = []
    for name in CASES:
        case = cohort/'cases'/name
        primary = []
        for path in (case/'output/analysis').glob('job-*/intro.json'):
            d = json.loads(path.read_text())
            if d.get('evidence_kind') == 'corroborated_vocal_phrase':
                primary.append(path)
        if len(primary) != 1:
            raise ValueError('Expected exactly one preserved primary vocal report per case.')
        separation = list((case/'output/analysis').glob('job-*/separation.json'))
        grid = list((case/'output').glob('intro-grid-*/grid.json'))
        if len(separation) != 1 or len(grid) != 1:
            raise ValueError('Expected the unchanged source-bound separation and grid.')
        watched = [case/'source.mp3', primary[0], separation[0], grid[0]]
        before = {str(p): sha(p) for p in watched}
        # Existing typed supervision/projection/native-clock/model validators,
        # including original and both mono-decode comparisons, must succeed.
        source, canonical, stems, _, info, dependencies = _inputs(watched[0], separation[0], grid[0])
        admitted = _vocal_entry_input(primary[0], source, canonical, stems, info, dependencies)
        if admitted is None:
            raise ValueError('Preserved primary report was not admitted.')
        before_words = json.dumps(admitted['transcription']['words'], ensure_ascii=False, sort_keys=True)
        outcomes = {}
        for label, module in (('original', old), ('scoped', new)):
            try:
                result = module._bound_vocal_phrase(admitted, stems['vocals'], info.frames, info.samplerate, .6)
                outcomes[label] = {'status': 'supported_model_estimate',
                                   'onset_frame': result['onset_frame'],
                                   'onset_seconds': result['onset_frame']/info.samplerate,
                                   'overlapping_word_spans': result.get('overlapping_word_spans', []),
                                   'onset_disagreement_frames': result['onset_disagreement_frames'],
                                   'phrase_anchor_scores': [r['score'] for r in result['phrase_anchor_words']],
                                   'lead_phrase_established': result['lead_phrase_established']}
            except ValueError as error:
                outcomes[label] = {'status': 'refused', 'reason': str(error)}
        if json.dumps(admitted['transcription']['words'], ensure_ascii=False, sort_keys=True) != before_words:
            raise ValueError('Policy comparison changed original words.')
        if any(sha(p) != before[str(p)] for p in watched):
            raise ValueError('Frozen input changed during replay.')
        rows.append({'case_id': name, 'source_sha256': file_hash(source),
                     'primary_sha256': before[str(primary[0])], 'native_rate': info.samplerate,
                     'native_frames': info.frames, 'complete_original_words_retained': True,
                     'original_word_count': len(admitted['transcription']['words']),
                     'typed_primary_evidence_admitted': True, 'outcomes': outcomes,
                     'new_inference_performed': False, 'professional_qualified': False})
    if any(row['outcomes']['scoped']['status'] != 'refused' for row in rows if row['case_id'] != 'archive-uyirinvali'):
        raise ValueError('Uncertain non-Tamil opening unexpectedly gained admission.')
    tamil = next(row for row in rows if row['case_id'] == 'archive-uyirinvali')
    if tamil['outcomes']['original']['status'] != 'refused' or tamil['outcomes']['scoped']['status'] != 'supported_model_estimate':
        raise ValueError('Observed later-overlap scope correction was not reproduced.')
    report = {'status': 'verified_existing_evidence_logic_replay_not_render_acceptance',
              'cohort_unchanged': True, 'source_or_reports_rewritten': False,
              'minimum_word_score': .6, 'onset_bound_seconds': .75,
              'new_model_inference': False, 'professional_qualified': False, 'cases': rows}
    with output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repository', type=Path, required=True)
    parser.add_argument('--cohort', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    execute(args.repository.resolve(strict=True), args.cohort.resolve(strict=True),
            args.candidate.resolve(strict=True), args.output.absolute())


if __name__ == '__main__':
    main()
