"""Bounded embedding comparisons; relative similarity is not sound presence."""
import numpy as np


def validate_prompts(prompts):
    if not isinstance(prompts,list) or not 1<=len(prompts)<=32 or any(not isinstance(p,str) or not p.strip() or len(p)>256 for p in prompts):
        raise ValueError('Expected one to 32 nonempty prompts of at most 256 characters.')
    if len(set(prompts))!=len(prompts):raise ValueError('Prompts must be unique.')
    return list(prompts)


def unit_embedding(values):
    a=np.asarray(values)
    if a.shape!=(512,) or a.dtype.kind not in 'iuf' or not np.isfinite(a).all() or np.any(np.abs(a)>1e6):
        raise ValueError('Expected a finite 512-dimensional embedding.')
    a=a.astype(np.float64);norm=float(np.linalg.norm(a))
    if norm<1e-12:raise ValueError('Zero or degenerate embedding has no cosine direction.')
    return a/norm


def compare_embeddings(audio,texts,prompts):
    prompts=validate_prompts(prompts)
    if not isinstance(texts,(list,np.ndarray)) or len(texts)!=len(prompts):
        raise ValueError('Exactly one embedding per prompt is required.')
    a=unit_embedding(audio);t=np.stack([unit_embedding(v) for v in texts])
    scores=np.clip(t@a,-1.,1.)
    return {'audio_embedding':a.tolist(),'text_embeddings':t.tolist(),
            'similarities':[{'prompt':p,'cosine':float(v),'rank':int(1+np.sum(scores>v))} for p,v in zip(prompts,scores)]}
