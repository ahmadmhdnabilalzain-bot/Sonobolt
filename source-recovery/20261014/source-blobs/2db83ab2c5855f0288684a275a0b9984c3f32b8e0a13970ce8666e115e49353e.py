"""Recover output ownership from the original retained proof, never current state."""
from pathlib import Path


def admit_output(file_reference, reference, retained, deadline):
    matches = [p for p in retained if p['path'] == reference['path']]
    if len(matches) != 1:
        raise ValueError('One original retained output owner is required.')
    original = matches[0]
    if any(original[k] != reference[k] for k in ('path', 'bytes', 'sha256')) or 'physical' not in original:
        raise ValueError('Output row differs from its original retained proof.')
    expected = {**reference, 'physical': original['physical']}
    return file_reference(Path(reference['path']), deadline, expected=expected)
