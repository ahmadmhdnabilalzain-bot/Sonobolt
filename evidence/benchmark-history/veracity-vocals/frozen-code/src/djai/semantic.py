"""Convert model activations to explicitly provisional section occurrences."""
import numpy as np


def section_candidates(probabilities, boundaries, labels, fps, duration):
    scores = np.asarray(probabilities)
    if scores.ndim != 2 or scores.shape[0] != len(labels) or len(labels) < 2 or not scores.shape[1] or not np.isfinite(scores).all():
        raise ValueError('Invalid semantic activations.')
    if np.any((scores < 0) | (scores > 1)) or not np.isfinite(fps) or fps <= 0 or not np.isfinite(duration) or duration <= 0:
        raise ValueError('Invalid semantic scores or timeline.')
    if not np.allclose(scores.sum(axis=0),1,atol=1e-4):
        raise ValueError('Semantic class scores must sum to one.')
    if any(not np.isfinite(i) or int(i) != i for i in boundaries):
        raise ValueError('Boundary indices must be finite integers.')
    edges = sorted(set([0,scores.shape[1]]+[int(i) for i in boundaries if 0 < i < scores.shape[1]]))
    rows = []
    for first,last in zip(edges,edges[1:]):
        start,end = first/fps,min(duration,last/fps)
        if start >= end:
            continue
        means = scores[:,first:last].mean(axis=1)
        order = np.argsort(means)[::-1]
        label = labels[order[0]] if means[order[0]] >= .5 and means[order[0]]-means[order[1]] >= .15 else None
        if label in {'start','end'}:
            label = None
        rows.append({'start_seconds': start,'end_seconds': end,'candidate_label': label,
                     'raw_label': labels[order[0]],
                     'alternatives': [{'label': labels[i],'score': float(means[i])} for i in order[:3]],
                     'status': 'candidate' if label else 'uncertain'})
    # Consecutive equal labels represent one occurrence, even if a boundary fires inside.
    counts, previous, ordinal = {},None,None
    for row in rows:
        label = row['candidate_label']
        if label and label != previous:
            counts[label] = counts.get(label,0)+1
            ordinal = counts[label]
        row['candidate_occurrence_number'] = ordinal if label else None
        previous = label
    return rows
