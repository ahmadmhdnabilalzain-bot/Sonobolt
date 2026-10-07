from copy import deepcopy
import numpy as np
import pytest
from djai.instrument_thresholds import fit_thresholds,evaluate_thresholds

def fit(y,s,**kw):return fit_thresholds(np.array(y)[:,None],np.array(s)[:,None],np.ones((len(y),1),bool),class_names=['x'],min_positive=1,min_negative=1,**kw)

def test_known_optimum_and_greater_equal_boundary():
    r=fit([0,0,1,1],[.1,.3,.5,.8]);assert r['per_class']['x']['threshold']==.5
    assert r['per_class']['x']['calibration']['balanced_accuracy']==1
    held=evaluate_thresholds([[1],[0]],[[.5],[.49]],[[True],[True]],r,class_names=['x'])
    assert held['per_class']['x']['tp']==1 and held['per_class']['x']['tn']==1

def test_complete_ties_conservative_predict_none():
    r=fit([0,1,0,1],[1.,1.,1.,1.]);t=r['per_class']['x']['threshold']
    assert t==np.nextafter(1.,np.inf) and r['per_class']['x']['calibration']['predicted_positive_count']==0
    r=fit([0,1,0,1],[.1,.2,.3,.4]);assert r['per_class']['x']['threshold']==.4

def test_support_unknowns_and_unavailable_denominators():
    r=fit_thresholds([[1,None],[0,None]],[[.8,.9],[.2,.1]],[[True,False],[True,False]],class_names=['x','missing'])
    assert all(v['status']=='unavailable' for v in r['per_class'].values())
    out=evaluate_thresholds([[1,0]],[[.9,.9]],[[True,True]],r,class_names=['x','missing'])
    assert out['per_class']['missing']['negative_count']==1
    assert out['per_class']['missing']['tp'] is None and out['macro_defined_class_count']==0

def test_optimizer_never_sees_heldout_or_mutates_map():
    r=fit([0,1],[.2,.8]);before=deepcopy(r)
    out=evaluate_thresholds([[1],[0]],[[.1],[.9]],[[True],[True]],r,class_names=['x'])
    assert out['per_class']['x']['balanced_accuracy']==0 and r==before
    with pytest.raises(ValueError,match='duplicate'):evaluate_thresholds([[0],[1]],[[.2],[.8]],[[True],[True]],r,class_names=['x'])

@pytest.mark.parametrize('score',[float('nan'),float('inf'),-.1,1.1,True])
def test_invalid_scores(score):
    with pytest.raises(ValueError):fit([0,1],[score,score])

def test_invalid_labels_masks_names_and_support():
    for labels,scores,mask,names in [([[2]],[[.2]],[[True]],['x']),([[1]],[[.2]],[[1]],['x']),([[1]],[[.2]],[[True]],'x')]:
        with pytest.raises(ValueError):fit_thresholds(labels,scores,mask,class_names=names)
    with pytest.raises(ValueError):fit_thresholds([[1]],[[.2]],[[True]],class_names=['x'],min_positive=0)

def test_bruteforce_independent_objective():
    rng=np.random.default_rng(4)
    for _ in range(30):
        y=rng.integers(0,2,30);s=rng.integers(0,8,30)/7
        r=fit(y,s);choices=[float(np.nextafter(s.max(),np.inf))]+list(np.unique(s))
        def objective(t):return .5*((s[y==1]>=t).mean()+(s[y==0]<t).mean())
        maximum=max(objective(t) for t in choices)
        # Floating tie tolerance only in independent test oracle.
        expected=max(t for t in choices if abs(objective(t)-maximum)<1e-12)
        assert r['per_class']['x']['threshold']==expected
