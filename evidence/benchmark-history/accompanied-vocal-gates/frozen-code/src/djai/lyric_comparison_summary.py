"""Coverage-aware summaries of paired transcription experiments, without inference."""
def _count(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError('Expected a nonnegative integer count.')
    return value


def _usable(row, scope):
    if row is None or row.get('status') != 'complete':
        return False
    data = row.get(scope, {})
    return data.get('diagnostic_truncated') is False and isinstance(data.get('metrics'), dict)


def _aggregate(rows, scope):
    result = {'scored': len(rows)}
    for metric in ('raw_characters', 'normalized_characters'):
        errors = references = 0
        for row in rows:
            values = row[scope]['metrics'][metric]
            errors += _count(values['errors'])
            references += _count(values['reference_codepoints'])
        if rows and references == 0:
            raise ValueError('Positive cases require a nonempty reference denominator.')
        result[metric] = {'errors': errors, 'reference_codepoints': references,
                          'micro_cer': errors / references if references else None}
    return result


def summarize_matched_transcriptions(rows, backends=('small-int8', 'turbo-int8')):
    """Compare only common scored recordings; truncated empty negatives are unknown."""
    if not isinstance(rows, list) or not 1 <= len(rows) <= 512:
        raise ValueError('Expected one through 512 experiment rows.')
    if len(backends) != 2 or len(set(backends)) != 2:
        raise ValueError('Exactly two distinct backends are required.')
    indexed = {backend: {} for backend in backends}
    identities = {}
    for row in rows:
        backend, identifier = row['backend'], row['id']
        if backend not in indexed or not isinstance(identifier, str) or not identifier:
            raise ValueError('Invalid case or backend identity.')
        if identifier in indexed[backend]:
            raise ValueError('Duplicate case/backend row.')
        if row['kind'] not in ('song', 'speech', 'negative'):
            raise ValueError('Unknown case kind.')
        identity = (row['kind'], row['sha256'], row['group'])
        if identifier in identities and identities[identifier] != identity:
            raise ValueError('Matched case identities differ between backends.')
        identities[identifier] = identity
        indexed[backend][identifier] = row
    result = {'backends': list(backends), 'positive': {}, 'negative': {},
              'limitations': [
                  'Common-case scores omit failures and truncated diagnostics; coverage is reported separately.',
                  'Truncated nonempty negative text proves observed output, but its character total is a lower bound.',
                  'Truncated empty negative diagnostics cannot establish that accepted output was empty.',
                  'Paired recordings and reused controls do not imply independent population accuracy.']}
    for kind in ('song', 'speech'):
        identifiers = sorted(k for k, identity in identities.items() if identity[0] == kind)
        group = {'case_ids': identifiers, 'scopes': {}}
        for scope in ('current', 'raw_candidates'):
            common = [identifier for identifier in identifiers
                      if all(_usable(indexed[b].get(identifier), scope) for b in backends)]
            group['scopes'][scope] = {
                'common_scored_case_ids': common,
                'excluded_case_ids': [i for i in identifiers if i not in common],
                'by_backend': {b: _aggregate([indexed[b][i] for i in common], scope) for b in backends}}
        result['positive'][kind] = group
    negative_ids = sorted(k for k, identity in identities.items() if identity[0] == 'negative')
    for backend in backends:
        observed_nonempty = definite_empty = unknown = characters = 0
        details = []
        exact = True
        for identifier in negative_ids:
            row = indexed[backend].get(identifier)
            if row is None or row.get('status') != 'complete':
                state = 'unknown_missing_or_failed'
                unknown += 1
                exact = False
            else:
                current = row['current']
                nonempty = current['nonempty']
                truncated = current['diagnostic_truncated']
                if not isinstance(nonempty, bool) or not isinstance(truncated, bool):
                    raise ValueError('Expected explicit diagnostic flags.')
                characters += _count(current['characters'])
                exact = exact and not truncated
                if nonempty:
                    state = 'observed_nonempty'
                    observed_nonempty += 1
                elif truncated:
                    state = 'unknown_truncated'
                    unknown += 1
                else:
                    state = 'definite_empty'
                    definite_empty += 1
            details.append({'id': identifier, 'state': state})
        result['negative'][backend] = {
            'total_cases': len(negative_ids), 'observed_nonempty': observed_nonempty,
            'definite_empty': definite_empty, 'unknown': unknown,
            'known_outcome_denominator': observed_nonempty + definite_empty,
            'observed_characters': characters,
            'character_total_status': 'exact' if exact else 'lower_bound', 'cases': details}
    return result
