"""Bounded caller instruction syntax; parsing does not establish compliance."""
import hashlib
import json
import re

POLICY_VERSION = 'mix-instruction-syntax-v1'
_SEPARATORS = re.compile(r'[;\r\n.]|\band\b', re.IGNORECASE)
_SECOND_CHORUS = re.compile(r'(?:switch )?after the (?:2nd|second) chorus(?: of each song)?')

def parse_mix_instructions(text):
    """Parse fixed English whole clauses from explicit caller-supplied text.

    Unknown clauses stay pending. A recognized section constraint supplies no
    chorus evidence or assurance that a subsequent plan can satisfy it. This
    pure function neither executes text nor reads instructions from audio/lyrics.
    Offsets are Python Unicode code-point indices into the unchanged input.
    """
    if text is None:
        text = ''
    if not isinstance(text, str) or len(text) > 8192:
        raise ValueError('Optional instructions must be text, at most 8192 characters.')
    try:
        text.encode('utf-8')
    except UnicodeEncodeError:
        raise ValueError('Optional instructions must contain valid Unicode text.') from None
    clauses, constraints, unresolved = [], [], []
    start = 0
    spans = []
    for separator in _SEPARATORS.finditer(text):
        spans.append((start, separator.start()))
        start = separator.end()
    spans.append((start, len(text)))
    for start, end in spans:
        original = text[start:end]
        normalized = ' '.join(original.split()).casefold()
        if not normalized:
            continue
        constraint = None
        if _SECOND_CHORUS.fullmatch(normalized):
            constraint = {'kind': 'exit_after_section', 'section': 'chorus', 'ordinal': 2, 'scope': 'all_tracks'}
        elif normalized == 'keep upload order':
            constraint = {'kind': 'preserve_upload_order'}
        clause = {'text': original, 'start_offset': start, 'end_offset': end,
                  'status': 'recognized_syntax' if constraint else 'unresolved_syntax'}
        if constraint:
            if constraint not in constraints:
                constraints.append(constraint)
            clause['constraint_index'] = constraints.index(constraint)
        else:
            unresolved.append(original)
        clauses.append(clause)
    # Nonempty separator-only input is not an empty request or a recognized
    # constraint. Retain it rather than silently treating it as resolved.
    if text.strip() and not clauses:
        unresolved.append(text)
        clauses.append({'text': text, 'start_offset': 0, 'end_offset': len(text),
                        'status': 'unresolved_syntax'})
    result = {'policy_version': POLICY_VERSION, 'text': text,
              'status': 'none_requested' if not text.strip() else 'unresolved_syntax' if unresolved else 'syntax_parsed',
              'constraints': constraints, 'clauses': clauses, 'unresolved_clauses': unresolved}
    payload = json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    result['semantic_sha256'] = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    return result
