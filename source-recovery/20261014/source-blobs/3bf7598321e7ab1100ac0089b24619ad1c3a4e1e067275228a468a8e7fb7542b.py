from pathlib import Path
p=Path('src/djai/intro_selection.py')
s=p.read_text(encoding='utf-8').replace('from pathlib import Path\n', 'from pathlib import Path\nimport unicodedata\n')
a=s.index('\ndef _bound_vocal_phrase(')
s=s[:a]+'''
# Exact whole-segment captions only. This does not classify arbitrary text as
# non-lyrics, and never removes the same word from a longer lyrical segment.
_NON_LYRICAL_CAPTIONS = frozenset({
    'music', 'instrumental', 'musique', 'música', 'musica', 'musik',
    'музыка', '音乐', '音樂', '音楽', '음악', 'संगीत', 'موسيقى', 'الموسيقى',
})


def _caption_text(text):
    if not isinstance(text, str):
        return None
    normalized = unicodedata.normalize('NFKC', text).casefold().strip()
    normalized = ''.join(character for character in normalized
                         if unicodedata.category(character) not in ('Mn', 'Cf'))
    return normalized.strip(' [](){}<>♪♫.,!?:;_-—。،؛؟').strip()


def lexical_word_projection(words):
    """Retain raw rows and audit narrowly excluded whole music annotations."""
    if not isinstance(words, list) or len(words) > 10000:
        raise ValueError('Caption projection needs a bounded raw word list.')
    kept, excluded = [], []
    for index, word in enumerate(words):
        if not isinstance(word, dict) or not isinstance(word.get('text'), str):
            raise ValueError('Caption projection needs original word mappings and text.')
        text = _caption_text(word['text'])
        segment = _caption_text(word.get('segment_text'))
        if text in _NON_LYRICAL_CAPTIONS and segment == text:
            excluded.append({'word_index': index, 'word': dict(word),
                'reason': 'explicit_known_non_lyrical_whole_segment_annotation',
                'normalized_caption': text})
        else:
            kept.append(word)
    return {'words': kept, 'excluded': excluded,
            'policy': {'kind': 'exact_known_whole_segment_annotation',
                       'captions': sorted(_NON_LYRICAL_CAPTIONS),
                       'normalization': 'NFKC casefold, combining-mark removal, boundary punctuation stripping',
                       'unknown_words_retained': True,
                       'raw_words_preserved': True,
                       'limitations': ['A literal caption token can also be sung; this narrow textual rule is not acoustic proof.',
                                       'Unknown annotations remain words and can make the cue unsupported.']}}

''' + s[a:]
s=s.replace("    voice, word = sustained[0], words[0]", "    projection = lexical_word_projection(words)\n    lexical = projection['words']\n    if len(lexical) < 3:\n        raise ValueError('At least three contiguous lexical word estimates are required to support a first vocal phrase.')\n    word = lexical[0]\n    voice = next((interval for interval in sustained\n                  if interval['start_frame'] < word['end_frame']\n                  and word['start_frame'] < interval['end_frame']), None)\n    if voice is None:\n        raise ValueError('The earliest lexical word does not overlap a sustained independent voice interval.')")
s=s.replace("    if not (voice['start_frame'] < word['end_frame'] and word['start_frame'] < voice['end_frame']):\n        raise ValueError('Earliest sustained voice and earliest recognized word do not overlap; first vocal phrase is unsupported.')", "    anchor_words = lexical[:3]\n    for anchor in anchor_words:\n        if anchor['score'] < minimum_word_score:\n            raise ValueError('The first lexical phrase includes a word below the declared engineering score minimum.')\n        if not (voice['start_frame'] < anchor['end_frame']\n                and anchor['start_frame'] < voice['end_frame']):\n            raise ValueError('The first three lexical words do not share an independent sustained voice interval.')\n    maximum_gap = round(1.5 * rate)\n    if any(right['start_frame'] - left['end_frame'] > maximum_gap\n           for left, right in zip(anchor_words, anchor_words[1:])):\n        raise ValueError('The first lexical word estimates are not a contiguous phrase under the declared engineering gap limit.')")
s=s.replace("            'first_word': word, 'corroborating_voice_interval': voice,", "            'first_word': word, 'corroborating_voice_interval': voice,\n            'phrase_anchor_words': anchor_words,\n            'minimum_phrase_anchor_words': 3,\n            'maximum_phrase_word_gap_frames': maximum_gap,\n            'phrase_coherence_kind': 'engineering_temporal_filter_not_verified_semantic_coherence',\n            'excluded_non_lyrical_annotations': projection['excluded'],\n            'caption_projection_policy': projection['policy'],\n            'earlier_unmatched_voice_intervals': [interval for interval in sustained\n                if interval['end_frame'] <= word['start_frame']],")
s=s.replace("'No absence of earlier quiet or unrecognized singing is established.'", "'No absence of earlier quiet or unrecognized singing is established; unmatched earlier voice scores remain unknown.',\n                            'Three temporally adjacent words are a development coherence filter, not language or lyrical accuracy qualification.'")
p.write_text(s,encoding='utf-8')
