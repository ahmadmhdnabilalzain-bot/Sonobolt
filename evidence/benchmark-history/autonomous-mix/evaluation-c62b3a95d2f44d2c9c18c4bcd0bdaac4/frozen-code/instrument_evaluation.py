"""Partial-label instrument metrics and recording-group leakage audit.

AP sums precision times recall increase at complete tied-score groups.
Unknown annotations never participate in ranking or confusion counts.
"""
import math
import numpy as np


def evaluate_instruments(labels, scores, known_mask, *, class_names, threshold=0.5):
    """Evaluate N x C matrices. Known labels are binary; mask must be boolean.

    Scores are finite real ranking values (not necessarily probabilities).
    Threshold decisions use >=. AP/recall need positive references; precision
    needs predicted positives; F1 needs 2TP+FP+FN > 0. Otherwise return None.
    """
    if isinstance(class_names,(str,bytes)):
        raise ValueError('Class names must be a sequence of names, not one string.')
    names=list(class_names)
    if not names or any(not isinstance(n,str) or not n.strip() for n in names) or len(set(names))!=len(names):
        raise ValueError('Class names must be nonempty unique strings.')
    if isinstance(threshold,(bool,np.bool_)) or not isinstance(threshold,(int,float,np.integer,np.floating)) or not math.isfinite(threshold):
        raise ValueError('Threshold must be finite.')
    truth=np.asarray(labels,dtype=object)
    raw=np.asarray(scores)
    mask=np.asarray(known_mask)
    if raw.dtype.kind not in 'iuf' or mask.dtype.kind!='b':
        raise ValueError('Scores must be real numbers and known mask must be boolean.')
    if truth.ndim!=2 or truth.shape!=raw.shape or truth.shape!=mask.shape or truth.shape[1]!=len(names):
        raise ValueError('Expected matching N x C label, score and mask matrices.')
    values=raw.astype(float)
    if not np.isfinite(values).all():
        raise ValueError('All scores, including unknown-label cells, must be finite.')
    for value in truth[mask]:
        if not isinstance(value,(bool,int,float,np.bool_,np.integer,np.floating)) or value not in (0,1):
            raise ValueError('Known labels must be binary 0/1.')
    result={}
    for column,name in enumerate(names):
        selected=mask[:,column]
        y=np.asarray(truth[selected,column],dtype=int)
        score=values[selected,column]
        positive=int(y.sum());negative=len(y)-positive
        predicted=score>=threshold
        tp=int(np.sum(predicted & (y==1)));fp=int(np.sum(predicted & (y==0)))
        fn=positive-tp;tn=negative-fp
        ap=None
        if positive:
            order=np.argsort(-score,kind='stable')
            ranked=y[order];ordered=score[order]
            ends=np.r_[np.flatnonzero(ordered[1:]!=ordered[:-1])+1,len(y)]
            cumulative=np.cumsum(ranked)[ends-1]
            gained=np.diff(np.r_[0,cumulative])
            ap=float(np.sum((cumulative/ends)*(gained/positive)))
        result[name]={'known_count':len(y),'unknown_count':int((~selected).sum()),
            'positive_count':positive,'negative_count':negative,'predicted_positive_count':tp+fp,
            'tp':tp,'fp':fp,'fn':fn,'tn':tn,'average_precision':ap,
            'precision':tp/(tp+fp) if tp+fp else None,
            'recall':tp/positive if positive else None,
            'f1':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    macro={};defined={}
    for metric in ('average_precision','precision','recall','f1'):
        supported=[row[metric] for row in result.values() if row[metric] is not None]
        macro[metric]=sum(supported)/len(supported) if supported else None
        defined[metric]=len(supported)
    return {'status':'complete','sample_count':truth.shape[0],'class_count':len(names),
        'threshold':float(threshold),'threshold_operator':'>=',
        'average_precision_policy':'Non-interpolated precision weighted by recall increase; complete tied-score groups.',
        'unknown_policy':'Exclude unknown annotations from all metrics; validate every score.',
        'per_class':result,'macro':macro,'macro_defined_class_counts':defined}


def audit_recording_splits(splits):
    """Report cross-partition sample/group overlap; does not claim training independence.

    Each split contains dicts with nonempty sample_id and recording_group strings.
    Duplicate sample IDs inside one split are malformed. Repeated groups inside
    one split are permitted. Missing group identities are never inferred.
    """
    expected={'train','validation','test'}
    if not isinstance(splits,dict) or set(splits)!=expected:
        raise ValueError('Supply explicit train, validation and test partitions.')
    samples={};groups={};counts={}
    for split in ('train','validation','test'):
        rows=splits[split]
        if not isinstance(rows,(list,tuple)):
            raise ValueError('Partition entries must be a sequence of records.')
        seen=set();local_groups=set()
        for row in rows:
            if not isinstance(row,dict):raise ValueError('Invalid partition record.')
            sample=row.get('sample_id');group=row.get('recording_group')
            if any(not isinstance(v,str) or not v.strip() for v in (sample,group)):
                raise ValueError('Explicit sample and recording-group identities required.')
            if sample in seen:raise ValueError('Duplicate sample identity inside partition.')
            seen.add(sample);local_groups.add(group)
            samples.setdefault(sample,set()).add(split)
            groups.setdefault(group,set()).add(split)
        counts[split]={'samples':len(seen),'recording_groups':len(local_groups)}
    overlaps=lambda mapping:[{'identity':key,'splits':sorted(value)} for key,value in sorted(mapping.items()) if len(value)>1]
    sample_overlap=overlaps(samples);group_overlap=overlaps(groups)
    return {'disjoint':not(sample_overlap or group_overlap),'counts':counts,
        'sample_overlaps':sample_overlap,'recording_group_overlaps':group_overlap,
        'scope':'Declared identities only; does not audit encoder training data or detect unknown recording aliases.'}
