from pathlib import Path
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8')
s=s.replace("            'vocals_sha256': evidence['vocals_sha256'],\n            'limitations':", "            'vocals_sha256': evidence['vocals_sha256'], 'intervals': intervals,\n            'limitations':")
a=s.index('\ndef _first_vocal_cue(')
s=s[:a]+'''
def _bound_vocal_phrase(evidence, path, frames, rate):
    """Cross-check estimated words against an independent sustained voice timeline.

    This contract makes acoustic stem amplitude insufficient to choose an entry.
    It does not qualify either model, identify the lead singer, or certify that
    earlier quiet singing was absent. The pipeline must additionally validate
    both underlying reports against the unchanged original/canonical source.
    """
    if not isinstance(evidence, dict) or evidence.get('evidence_kind') != 'corroborated_vocal_phrase':
        raise ValueError('A source-bound corroborated vocal phrase with independent voice and word timing is required.')
    activity = _bound_voice_activity(evidence, path, frames, rate)
    transcription = evidence.get('transcription')
    if (not isinstance(transcription, dict)
            or not isinstance(transcription.get('method'), str) or not transcription['method'].strip()
            or not _integer(transcription.get('coverage_start_frame'))
            or transcription['coverage_start_frame'] != 0
            or not _integer(transcription.get('coverage_end_frame'))
            or not 0 < transcription['coverage_end_frame'] <= frames):
        raise ValueError('Word evidence must cover the unchanged source opening on its native frame clock.')
    words = transcription.get('words')
    if not isinstance(words, list) or not 1 <= len(words) <= 10000:
        raise ValueError('Positive bounded original-script word evidence is required; activity alone is insufficient.')
    previous = -1
    for word in words:
        if not isinstance(word, dict):
            raise ValueError('Word evidence must contain mappings.')
        first, end, score = word.get('start_frame'), word.get('end_frame'), word.get('score')
        if (not _integer(first) or not _integer(end)
                or not 0 <= first < end <= transcription['coverage_end_frame']
                or first < previous or not isinstance(word.get('text'), str)
                or not word['text'].strip() or len(word['text']) > 8192
                or isinstance(score, bool) or not isinstance(score, (int, float))
                or not np.isfinite(score) or not 0 <= score <= 1):
            raise ValueError('Word text, score and ordered contained source-frame timing are invalid.')
        previous = end
    sustained = [interval for interval in activity['intervals']
                 if interval['end_frame'] - interval['start_frame'] >= round(.15 * rate)]
    if not sustained:
        raise ValueError('No independent sustained voice interval corroborates the first word.')
    voice, word = sustained[0], words[0]
    if not (voice['start_frame'] < word['end_frame'] and word['start_frame'] < voice['end_frame']):
        raise ValueError('Earliest sustained voice and earliest recognized word do not overlap; first vocal phrase is unsupported.')
    disagreement = abs(voice['start_frame'] - word['start_frame'])
    bound = round(.75 * rate)
    if disagreement > bound:
        raise ValueError('Independent voice and word onset estimates disagree beyond the bounded timing tolerance.')
    return {'status': 'estimated', 'onset_frame': word['start_frame'],
            'evidence_kind': 'corroborated_vocal_phrase',
            'onset_basis': 'corroborated_word_timestamp', 'method': evidence['method'],
            'vocals_sha256': evidence['vocals_sha256'],
            'first_word': word, 'corroborating_voice_interval': voice,
            'transcription_method': transcription['method'],
            'transcription_coverage_frames': [0, transcription['coverage_end_frame']],
            'onset_disagreement_frames': disagreement,
            'onset_disagreement_bound_frames': bound,
            'onset_disagreement_bound_kind': 'engineering_tolerance_not_certified_model_error',
            'minimum_sustained_voice_frames': round(.15 * rate),
            'lead_phrase_established': False,
            'limitations': ['Two model estimates agree temporally; agreement is not professional listening qualification.',
                            'Word scores are uncalibrated and are not a probability of correct lyrics or cue timing.',
                            'Lead lyrics, adlibs and background singing are not differentiated by this contract.',
                            'No absence of earlier quiet or unrecognized singing is established.']}

''' + s[a:]
s=s.replace("    activity = (_bound_voice_activity(evidence, path, reader.frames, rate)\n                if evidence is not None else _vocal_activity(reader, rate))", "    activity = _bound_vocal_phrase(evidence, path, reader.frames, rate)")
s=s.replace("            'evidence_kind': activity['evidence_kind'], 'vocal_activity': activity,", "            'evidence_kind': activity['evidence_kind'], 'vocal_activity': activity,\n            'onset_basis': activity['onset_basis'],\n            'lead_phrase_established': activity['lead_phrase_established'],")
s=s.replace("    names = ('drums', 'bass', 'other', 'vocals')\n    try:", "    names = ('drums', 'bass', 'other', 'vocals')\n    vocal_activity_diagnostic = None\n    try:")
s=s.replace("            cue_selection = (_opening_cue", "            if cue_policy == 'first_vocal' and vocal_evidence is None:\n                try:\n                    vocal_activity_diagnostic = _vocal_activity(readers['vocals'], rate)\n                except ValueError as diagnostic_error:\n                    vocal_activity_diagnostic = {'status': 'unsupported', 'reason': str(diagnostic_error),\n                        'evidence_kind': 'separated_vocals_activity_heuristic'}\n            cue_selection = (_opening_cue")
s=s.replace("                metrics['melody_to_rhythm_ratio'] = metrics['other_rms'] / max(rhythm, 1e-160)", "                metrics['melody_to_rhythm_ratio'] = metrics['other_rms'] / max(rhythm, 1e-160)\n                metrics['source_vocal_to_rhythm_ratio'] = metrics['vocals_rms'] / max(rhythm, 1e-160)")
s=s.replace("admitted.sort(key=lambda row: (row['metrics']['melody_to_rhythm_ratio'],\n                                          row['source_start_frame']))", "admitted.sort(key=lambda row: (row['metrics']['melody_to_rhythm_ratio'],\n                                          row['metrics']['source_vocal_to_rhythm_ratio'],\n                                          row['source_start_frame']))")
s=s.replace("                                    'Other-stem RMS is a melody proxy, not perceptual melody prominence.',", "                                    'Other-stem RMS is a melody proxy, not perceptual melody prominence.',\n                                    'Source vocal RMS tie-break is separation workload evidence, not residual-voice or artifact certification.',")
s=s.replace("        return _unsupported(str(error))", "        result = _unsupported(str(error))\n        if vocal_activity_diagnostic is not None:\n            result['vocal_activity_diagnostic'] = vocal_activity_diagnostic\n        return result")
p.write_text(s,encoding='utf-8')
