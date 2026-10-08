"""Unimplemented source-line timing diagnostic; no aesthetic or voice-absence score.

The eventual scorer uses only the standard library. Its inputs are immutable
prediction bytes frozen after genuine control validation and reference intervals
opened afterward. It must not read audio, call models or consult selector queries.
"""

PREDICTION_SCHEMA = 'jam-alt-transition-prediction-v1'
REFERENCE_SCHEMA = 'jam-alt-line-envelope-reference-v1'
SCORE_SCHEMA = 'jam-alt-transition-observations-v1'


def score_prediction(prediction_path, *, expected_sha256, reference):
    """Return independent interval observations as specified in CONTRACT.md."""
    raise NotImplementedError('Await the actual frozen interval/authority RED gate.')
