"""Model-free bounded projection of lazy CTranslate2 lyric output."""
import math
import re

def _field(value, name, default=None):
    return value.get(name, default) if isinstance(value, dict) else getattr(value, name, default)


def collect_segments(segments, progress, *, max_segments=1024, max_words=10000, max_text_characters=1024*1024, max_segment_text_characters=65536):
    """Project only fields consumed by existing lyric policy; never copy tokens."""
    budgets = {'max_segments':max_segments,'max_words':max_words,'max_text_characters':max_text_characters,'max_segment_text_characters':max_segment_text_characters}
    for name,value in budgets.items():
        if isinstance(value,bool) or not isinstance(value,int) or not 1<=value<=100000000:
            raise ValueError(name+' must be a positive bounded integer')
    if not callable(progress):raise ValueError('progress must be callable')
    rows, words_seen, characters = [], 0, 0
    for index, segment in enumerate(segments):
        if index >= max_segments:
            raise ValueError(f'CT2 decoder exceeded the {max_segments}-segment probe budget')
        row = {key: _field(segment, key) for key in ('start', 'end', 'text', 'avg_logprob', 'no_speech_prob')}
        text = row['text']
        if isinstance(text, str):
            if len(text) > max_segment_text_characters:
                raise ValueError(f'CT2 segment text exceeded the {max_segment_text_characters}-character budget')
            characters += len(text)
        raw_words = _field(segment, 'words')
        if raw_words is None:
            raw_words = []
        if not isinstance(raw_words, (list, tuple)) or words_seen + len(raw_words) > max_words:
            raise ValueError('CT2 word output exceeded its bounded list contract')
        row['words'] = []
        for word in raw_words:
            item = {key: _field(word, key) for key in ('start', 'end', 'word', 'probability')}
            if not isinstance(item['word'], str):
                raise ValueError('CT2 word text must be a string')
            characters += len(item['word'])
            # Existing bounded_words validates numeric finiteness/timing. Numeric
            # values that cannot be converted fail explicitly instead of being
            # silently coerced into successful word timing.
            try:
                for key in ('start', 'end', 'probability'):
                    float(item[key])
            except (ValueError, TypeError, OverflowError) as error:
                raise ValueError('Malformed CT2 word numeric metadata') from error
            row['words'].append(item)
        words_seen += len(raw_words)
        if characters > max_text_characters:
            raise ValueError('CT2 text exceeded the aggregate character budget')
        rows.append(row)
        if (index + 1) % 16 == 0:
            progress('decoding', observed_segments=index + 1, observed_words=words_seen)
    return rows, {'segments': len(rows), 'words': words_seen, 'text_characters': characters}


def language_metadata(info):
    """Bound language diagnostics without inventing probabilities or valid codes."""
    def row(code, score):
        invalid = []
        if not isinstance(code, str) or not re.fullmatch('[a-z]{2,3}', code):
            code = None
            invalid.append('code')
        if isinstance(score, bool):
            number = None
        else:
            try:
                number = float(score)
            except (ValueError, TypeError, OverflowError):
                number = None
        if number is None or not math.isfinite(number) or not 0 <= number <= 1:
            number = None
            invalid.append('score')
        return {'code': code, 'score': number, 'invalid_metadata_fields': invalid}
    detected = row(_field(info, 'language'), _field(info, 'language_probability'))
    values = _field(info, 'all_language_probs')
    malformed = values is not None and not isinstance(values, (list, tuple))
    if malformed or not values:
        hypotheses = [detected]
        total = 1
    else:
        total = len(values)
        if total > 256:
            raise ValueError('Turbo language hypotheses exceeded the 256-entry probe budget')
        hypotheses = []
        for value in values[:5]:
            if not isinstance(value, (list, tuple)) or len(value) != 2:
                hypotheses.append({'code': None, 'score': None, 'invalid_metadata_fields': ['hypothesis_pair']})
            else:
                hypotheses.append(row(*value))
    return detected, hypotheses, {'reported_count': total, 'retained_count': len(hypotheses),
        'omitted_count': max(0, total - len(hypotheses)), 'maximum_retained': 5,
        'malformed_all_language_probs': malformed, 'order': 'upstream reported order; no renormalization'}

