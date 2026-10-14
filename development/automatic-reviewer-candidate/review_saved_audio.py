"""Source-bound saved-audio review candidate; no generator or model authority.

Hard physical contradictions can reject a render. Missing musical calibration
must hold it as uncertain; a technical pass never means professional approval.
"""
import argparse
import hashlib
import importlib.util
import json
import math
from pathlib import Path

AUDITOR_SHA256 = '686be7ddfc570891d42346e8282e93fc62ff8eada0c6e4b592d18bd8c63fde69'
MODEL_SHA256 = 'a5a3c2412649cc2384ec525ffd5180ce6c4778f43bed6108e0a1303de04d014e'
UNQUALIFIED_DIMENSIONS = ('first_vocal_cue', 'drum_identity_and_timing', 'voice_leakage',
                          'melody_abruptness', 'codec_fidelity', 'musical_smoothness')


def _hash(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _auditor():
    path = Path(__file__).with_name('independent_audit.py')
    if _hash(path) != AUDITOR_SHA256:
        raise ValueError('Frozen independent auditor bytes changed.')
    spec = importlib.util.spec_from_file_location('frozen_saved_pcm_auditor', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _score_observations(receipt, full, source_hash):
    """Bind optional raw PQ observations to actual saved segments, never vote."""
    import numpy as np
    import soundfile as sf
    if (not isinstance(receipt, dict) or receipt.get('status') != 'diagnostic_scored'
            or receipt.get('source_sha256') != source_hash
            or receipt.get('model_sha256') != MODEL_SHA256
            or receipt.get('professional_qualified') is not False):
        raise ValueError('Diagnostic model receipt is not bound to the saved output.')
    segments = receipt.get('segments')
    if not isinstance(segments, list) or not 1 <= len(segments) <= 8:
        raise ValueError('Diagnostic model segments are missing or unbounded.')
    observed, ids = [], set()
    with sf.SoundFile(full) as reader:
        for row in segments:
            first, last = row.get('source_start_frame'), row.get('source_end_frame')
            identifier = row.get('id')
            if (not isinstance(identifier, str) or not 1 <= len(identifier) <= 64 or identifier in ids
                    or type(first) is not int or type(last) is not int
                    or not 0 <= first < last <= len(reader)
                    or not .25 <= (last-first)/reader.samplerate <= 10):
                raise ValueError('Diagnostic model segment geometry is invalid.')
            ids.add(identifier)
            reader.seek(first)
            pcm = reader.read(last-first, dtype='float32', always_2d=True)
            identity = hashlib.sha256(np.ascontiguousarray(pcm).tobytes()).hexdigest()
            scores = row.get('scores')
            if (row.get('native_pcm_sha256') != identity or not isinstance(scores, dict)
                    or set(scores) != {'CE', 'CU', 'PC', 'PQ'}
                    or any(type(v) not in (int, float) or not math.isfinite(v) for v in scores.values())):
                raise ValueError('Diagnostic score/PCM identity is invalid.')
            observed.append({'id': identifier, 'source_start_frame': first,
                             'source_end_frame': last, 'native_pcm_sha256': identity,
                             'scores': scores, 'decision_authority': False})
    return observed


def review_saved_intro(full, intro, canonical, *, expected_file_sha256,
                       cue_source_frame, phrase_frames, final_bar_start_frame,
                       body_gain_linear=1., encoded_path=None,
                       true_peak_ceiling_dbfs=-1.15, diagnostic_receipt=None):
    """Inspect actual audio with the frozen PCM audit and existing level gates.

    Existing -1.15 dBTP render policy is unchanged. A mastered derivative can
    explicitly supply -3 dBTP; its rounded fresh readings require a .1 dB guard.
    Uncalibrated cue, groove, voice, melody and codec judgments remain uncertain.
    """
    from djai.quality import loudness, _meter_duration
    from djai.intro_preparation import audit_intro_handoff
    import soundfile as sf
    reasons, evidence = [], {}
    result = {'status': 'uncertain', 'technical_classification': 'uncertain',
              'release_decision': 'hold', 'professional_qualified': False,
              'musical_acceptance_claimed': False, 'technical_contract_passed': False,
              'hard_fail_reasons': reasons, 'evidence': evidence,
              'uncertain_dimensions': list(UNQUALIFIED_DIMENSIONS),
              'human_accepted_reference_promotes_unseen_cases': False,
              'limitations': ['Technical pass does not certify musical judgment.',
                              'Raw PQ is diagnostic; current gain/gap controls reveal blind spots.',
                              'Accepted song examples cannot be both calibration and withheld evaluation.']}
    try:
        if (type(true_peak_ceiling_dbfs) not in (int, float)
                or not math.isfinite(true_peak_ceiling_dbfs)
                or true_peak_ceiling_dbfs not in (-1.15, -3.)):
            raise ValueError('Only frozen render or explicit mastered peak policy is admitted.')
        paths = {name: Path(path).resolve(strict=True) for name, path in
                 (('full', full), ('intro', intro), ('canonical', canonical))}
        if encoded_path is not None:
            paths['encoded'] = Path(encoded_path).resolve(strict=True)
        if (not isinstance(expected_file_sha256, dict) or set(expected_file_sha256) != set(paths)
                or any(not isinstance(v, str) or len(v) != 64
                       or any(c not in '0123456789abcdef' for c in v)
                       for v in expected_file_sha256.values())):
            raise ValueError('Exact expected saved/canonical/encoded file identities are required.')
        before = {name: _hash(path) for name, path in paths.items()}
        evidence['file_sha256'] = before
        if before != expected_file_sha256:
            reasons.append('saved_audio_identity_mismatch')
        audit = _auditor().audit_intro(paths['full'], paths['intro'], paths['canonical'],
                                      cue_source_frame, phrase_frames, final_bar_start_frame,
                                      body_gain_linear=body_gain_linear)
        evidence['independent_pcm_audit'] = audit
        if audit.get('technical_contract_passed') is not True:
            reasons.extend('pcm_contract:'+reason for reason in audit.get('reasons', ['unknown_failure']))
        if reasons:
            result.update(status='hard_fail', technical_classification='hard_fail')
            return result
        header = sf.info(paths['full'])
        full_levels = loudness(paths['full'], header.duration)
        evidence['fresh_full_levels'] = full_levels
        ceiling = true_peak_ceiling_dbfs-.1 if true_peak_ceiling_dbfs == -3. else true_peak_ceiling_dbfs
        peak = full_levels.get('true_peak_dbfs')
        if type(peak) not in (int, float) or not math.isfinite(peak):
            evidence['level_uncertainty'] = 'complete_true_peak_unavailable'
            return result
        if peak > ceiling:
            reasons.append('saved_wav_peak_policy_violation')
        handoff = audit_intro_handoff(paths['full'], sf.info(paths['intro']).frames)
        evidence['fresh_handoff_levels'] = handoff
        if handoff.get('status') != 'passed_engineering_policy':
            deltas = [handoff.get(k) for k in ('momentary_delta_lu', 'short_term_delta_lu')]
            if all(type(v) in (int, float) and math.isfinite(v) for v in deltas):
                reasons.append('saved_handoff_level_step_policy_violation')
            else:
                evidence['level_uncertainty'] = 'complete_handoff_windows_unavailable'
        if 'encoded' in paths:
            duration = _meter_duration(paths['encoded'], header.duration)
            encoded = loudness(paths['encoded'], duration)
            evidence['fresh_encoded_levels'] = encoded
            encoded_peak = encoded.get('true_peak_dbfs')
            if type(encoded_peak) not in (int, float) or not math.isfinite(encoded_peak):
                evidence['codec_uncertainty'] = 'complete_encoded_peak_unavailable'
            elif encoded_peak > ceiling:
                reasons.append('encoded_peak_policy_violation')
        else:
            evidence['codec_uncertainty'] = 'encoded_delivery_not_submitted'
        if diagnostic_receipt is not None:
            evidence['diagnostic_model_observations'] = _score_observations(
                diagnostic_receipt, paths['full'], before['full'])
        if any(_hash(path) != before[name] for name, path in paths.items()):
            reasons.append('saved_audio_changed_during_review')
        if reasons:
            result.update(status='hard_fail', technical_classification='hard_fail')
        elif 'level_uncertainty' not in evidence and 'codec_uncertainty' not in evidence:
            result.update(technical_classification='technical_pass', technical_contract_passed=True)
            # Musical dimensions have no admitted independent decision authority.
            result['status'] = 'uncertain'
        return result
    except (OSError, ValueError, RuntimeError, TypeError, OverflowError) as error:
        reasons.append('review_input_or_provenance_failure')
        evidence['input_error'] = str(error)
        result.update(status='hard_fail', technical_classification='hard_fail')
        return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    request, output = Path(args.request), Path(args.output)
    if request.stat().st_size > 2*1024**2 or output.exists():
        raise ValueError('Bounded request and a new output file are required.')
    def pairs(rows):
        result = {}
        for key, value in rows:
            if key in result:
                raise ValueError('Duplicate reviewer request key.')
            result[key] = value
        return result
    data = json.loads(request.read_text(encoding='utf-8'), object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('Nonfinite JSON.')))
    result = review_saved_intro(**data)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
