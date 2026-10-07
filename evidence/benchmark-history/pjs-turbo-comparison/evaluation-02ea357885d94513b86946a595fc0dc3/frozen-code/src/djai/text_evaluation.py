"""Explicit, language-neutral text-error accounting for early speech evaluation."""
import re
import unicodedata


def normalize(text):
    text = unicodedata.normalize('NFC',text).casefold()
    text = ''.join(' ' if unicodedata.category(c).startswith('P') else c for c in text)
    return re.sub(r'\s+',' ',text).strip()


def distance(reference, estimate):
    previous = list(range(len(estimate)+1))
    for i, a in enumerate(reference,1):
        current = [i]
        for j,b in enumerate(estimate,1):
            current.append(min(previous[j]+1,current[-1]+1,previous[j-1]+(a!=b)))
        previous = current
    return previous[-1]


def score_text(reference,estimate):
    ref,hyp = normalize(reference),normalize(estimate)
    words = ref.split()
    chars = ref.replace(' ','')
    we = distance(words,hyp.split())
    ce = distance(chars,hyp.replace(' ',''))
    return {'word_errors':we,'reference_words':len(words),'wer':we/len(words) if words else None,
            'character_errors':ce,'reference_characters':len(chars),'cer':ce/len(chars) if chars else None,
            'negative_case_pass':not hyp if not ref else None}


def score_text_detailed(reference, estimate, *, word_policy='none'):
    """Raw and explicitly normalized codepoint errors; no guessed word segmentation.

    The default omits WER because whitespace is not a universal word boundary.
    Callers may select whitespace only when appropriate to frozen references.
    """
    if not isinstance(reference,str) or not isinstance(estimate,str):
        raise ValueError('Reference and estimate must be Unicode strings.')
    if word_policy not in {'none','whitespace'}:
        raise ValueError('Unsupported word segmentation policy.')
    ref,hyp=normalize(reference),normalize(estimate)
    pairs=[(reference,estimate),(ref.replace(' ',''),hyp.replace(' ',''))]
    if any(max(len(a),len(b))>25000 or len(a)*len(b)>4_000_000 for a,b in pairs):
        raise ValueError('Text scoring exceeds the bounded codepoint comparison budget.')
    def characters(a,b):
        errors=distance(a,b)
        return {'errors':errors,'reference_codepoints':len(a),
                'cer':errors/len(a) if a else None,
                'negative_case_pass':not b if not a else None}
    words=None
    if word_policy=='whitespace':
        a,b=ref.split(),hyp.split();errors=distance(a,b)
        words={'errors':errors,'reference_tokens':len(a),'wer':errors/len(a) if a else None,
               'negative_case_pass':not b if not a else None}
    return {'raw_characters':characters(*pairs[0]),
            'normalized_characters':characters(*pairs[1]),
            'normalized_words':words,
            'policy':{'version':'text-evaluation-detailed-1','character_unit':'Unicode codepoints, not grapheme clusters',
                      'raw':'Exact strings including case, whitespace, punctuation and combining marks.',
                      'normalized':'NFC, Unicode casefold, punctuation to spaces, collapse whitespace; remove spaces for CER.',
                      'word_segmentation':word_policy,'repetitions':'Retained; no collapse of repeated sung text.',
                      'diacritics':'Retained; no script-specific transliteration or pronunciation equivalence.'},
            'limits':['Character scoring does not assess timing, language identity or translation.',
                      'Reference spelling and transcription conventions affect errors.',
                      'Codepoint errors can exceed reference length through insertions.',
                      'Whitespace WER, when explicitly selected, is not valid segmentation for every language.']}
