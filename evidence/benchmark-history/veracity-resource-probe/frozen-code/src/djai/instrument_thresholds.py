"""Bounded development threshold fitting; no deployment defaults or probabilities."""
import hashlib
import math
import numpy as np

MAX_CELLS=5_000_000

def _arrays(labels,scores,known_mask,class_names):
    if isinstance(class_names,(str,bytes)):raise ValueError('class_names must be a sequence')
    names=list(class_names)
    if not 1<=len(names)<=256 or any(not isinstance(n,str) or not n.strip() for n in names) or len(set(names))!=len(names):raise ValueError('Invalid class names')
    raw=np.asarray(scores);mask=np.asarray(known_mask);truth=np.asarray(labels,dtype=object)
    if raw.ndim!=2 or raw.shape!=mask.shape or raw.shape!=truth.shape or raw.shape[1]!=len(names) or raw.size>MAX_CELLS:raise ValueError('Expected bounded matching N x C arrays')
    if raw.dtype.kind not in 'iuf' or mask.dtype.kind!='b':raise ValueError('Real scores and boolean known mask required')
    values=raw.astype(np.float64)
    if not np.isfinite(values).all() or np.any((values<0)|(values>1)):raise ValueError('Every score must be finite in [0,1]')
    clean=np.zeros(raw.shape,dtype=np.uint8)
    for v in truth[mask]:
        if not isinstance(v,(bool,int,float,np.bool_,np.integer,np.floating)) or v not in (0,1):raise ValueError('Known labels must be binary')
    clean[mask]=truth[mask].astype(np.uint8)
    digest=hashlib.sha256(repr((names,values.shape)).encode()+values.tobytes()+mask.tobytes()+clean.tobytes()).hexdigest()
    return names,clean,values,mask,digest

def _counts(y,predicted):
    positive=int(y.sum());negative=len(y)-positive
    tp=int(np.sum(predicted & (y==1)));fp=int(np.sum(predicted & (y==0)))
    tn=negative-fp;fn=positive-tp
    return {'positive_count':positive,'negative_count':negative,'known_count':len(y),'tp':tp,'fp':fp,'tn':tn,'fn':fn,
        'predicted_positive_count':tp+fp,'balanced_accuracy':.5*(tp/positive+tn/negative) if positive and negative else None,
        'sensitivity':tp/positive if positive else None,'specificity':tn/negative if negative else None}

def fit_thresholds(labels,scores,known_mask,*,class_names,min_positive=5,min_negative=5):
    """Maximize calibration balanced accuracy, tie -> higher threshold.

    Scan complete equal-score groups with >= decisions. Exact integer objective
    comparisons avoid floating-point tie errors. Unknown cells never fit labels.
    """
    for v in (min_positive,min_negative):
        if isinstance(v,bool) or not isinstance(v,(int,np.integer)) or not 1<=v<=MAX_CELLS:raise ValueError('Support guards must be positive bounded integers')
    names,y,s,mask,digest=_arrays(labels,scores,known_mask,class_names)
    result={}
    for c,name in enumerate(names):
        truth=y[mask[:,c],c];values=s[mask[:,c],c];p=int(truth.sum());n=len(truth)-p
        support={'known_count':len(truth),'unknown_count':int((~mask[:,c]).sum()),'positive_count':p,'negative_count':n}
        if p<min_positive or n<min_negative:
            result[name]={**support,'status':'unavailable','threshold':None,'reason':'insufficient calibration support','calibration':None};continue
        order=np.argsort(-values,kind='stable');ordered=values[order];target=truth[order]
        best=float(np.nextafter(ordered[0],np.inf));best_objective=p*n;tp=fp=0
        ends=np.r_[np.flatnonzero(ordered[1:]!=ordered[:-1])+1,len(ordered)]
        previous=0
        for end in ends:
            group_positive=int(target[previous:end].sum());tp+=group_positive;fp+=int(end-previous)-group_positive
            objective=tp*n+(n-fp)*p
            if objective>best_objective:best=float(ordered[end-1]);best_objective=objective
            previous=end
        result[name]={**support,'status':'available','threshold':best,'calibration':_counts(truth,values>=best)}
    return {'status':'complete','class_names':names,'sample_count':len(y),'per_class':result,
        'calibration_data_sha256':digest,'min_positive':int(min_positive),'min_negative':int(min_negative),
        'objective':'maximize balanced accuracy = (sensitivity + specificity)/2',
        'policy':'Complete tied-score groups; >=; exact objective ties choose higher threshold; finite nextafter(max score,+inf) predicts none.',
        'score_kind':'uncalibrated model scores, not calibrated probabilities','scope':'Calibration experiment only; no deployment/default change.'}

def evaluate_thresholds(labels,scores,known_mask,thresholds,*,class_names):
    """Apply frozen map only. Reject exact calibration-array reuse.

    Caller must independently audit source/group disjointness: distinct arrays
    alone cannot establish held-out independence. Unavailable classes keep support
    denominators but have null decisions/metrics, never a fallback threshold.
    """
    names,y,s,mask,digest=_arrays(labels,scores,known_mask,class_names)
    if thresholds.get('status')!='complete' or thresholds.get('class_names')!=names or set(thresholds.get('per_class',{}))!=set(names):raise ValueError('Frozen threshold schema/class order mismatch')
    if digest==thresholds.get('calibration_data_sha256'):raise ValueError('Held-out arrays duplicate calibration data')
    result={}
    for c,name in enumerate(names):
        rule=thresholds['per_class'][name];truth=y[mask[:,c],c];values=s[mask[:,c],c]
        row={'known_count':len(truth),'unknown_count':int((~mask[:,c]).sum()),'positive_count':int(truth.sum()),'negative_count':len(truth)-int(truth.sum())}
        if rule.get('status')=='unavailable':
            if rule.get('threshold') is not None:raise ValueError('Unavailable class has a threshold')
            row.update(status='unavailable',threshold=None,reason=rule.get('reason'),balanced_accuracy=None,sensitivity=None,specificity=None,tp=None,fp=None,tn=None,fn=None,predicted_positive_count=None)
        elif rule.get('status')=='available':
            t=rule.get('threshold')
            if isinstance(t,bool) or not isinstance(t,(int,float)) or not math.isfinite(t) or not 0<=t<=np.nextafter(1.,np.inf):raise ValueError('Invalid frozen threshold')
            row.update(_counts(truth,values>=t));row.update(status='evaluated',threshold=t)
        else:raise ValueError('Unknown threshold availability')
        result[name]=row
    defined=[r['balanced_accuracy'] for r in result.values() if r['balanced_accuracy'] is not None]
    return {'status':'complete','sample_count':len(y),'class_count':len(names),'per_class':result,
        'macro_balanced_accuracy':sum(defined)/len(defined) if defined else None,'macro_defined_class_count':len(defined),
        'available_threshold_class_count':sum(r['status']=='evaluated' for r in result.values()),
        'heldout_data_sha256':digest,'calibration_data_sha256':thresholds.get('calibration_data_sha256'),
        'threshold_operator':'>=','unknown_policy':'Unknown reference cells excluded; unavailable classes not evaluated.',
        'independence_limit':'Exact-array reuse rejected; caller must audit source and recording-group disjointness.'}
