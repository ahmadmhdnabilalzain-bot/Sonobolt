import numpy as np
import pytest
from djai.semantic_chunks import infer_overlapping


@pytest.mark.parametrize('length',[1,2,7,10,11,17,20,21,31])
def test_global_time_identity_and_bounded_calls(length):
    spec=np.zeros((4,length,81))
    spec[0,:,0]=np.arange(length)/max(length-1,1)
    spec[1,:,0]=1-spec[0,:,0]
    original=spec.copy()
    calls=[]
    def predict(chunk):
        calls.append(chunk.shape[1])
        return {'functions':chunk[:2,:,0].copy(),'boundaries':chunk[0,:,0].copy()}
    result=infer_overlapping(spec,predict,10,6)
    np.testing.assert_allclose(result['functions'],spec[:2,:,0],atol=1e-15)
    np.testing.assert_allclose(result['boundaries'],spec[0,:,0],atol=1e-15)
    np.testing.assert_array_equal(spec,original)
    assert max(calls) <= 10
    assert calls == [w['end_frame']-w['start_frame'] for w in result['windows']]
    assert result['windows'][0]['start_frame'] == 0
    assert result['windows'][-1]['end_frame'] == length


def test_overlap_normalization_does_not_double_count_constant_predictions():
    result=infer_overlapping(np.zeros((4,29,81)),
        lambda chunk:{'functions':np.full((3,chunk.shape[1]),.25),
                      'boundaries':np.ones(chunk.shape[1])},10,4)
    np.testing.assert_allclose(result['functions'],.25)
    np.testing.assert_allclose(result['boundaries'],1)


@pytest.mark.parametrize('window,hop',[(0,1),(10,0),(2,3),(True,1),(2.5,1)])
def test_invalid_window_controls(window,hop):
    with pytest.raises(ValueError):
        infer_overlapping(np.zeros((4,10,81)),lambda x:None,window,hop)


@pytest.mark.parametrize('spec',[np.zeros((4,0,81)),np.zeros((3,4,81)),np.zeros((4,4,80)),
                                  np.full((4,2,81),np.nan)])
def test_invalid_features(spec):
    with pytest.raises(ValueError):
        infer_overlapping(spec,lambda x:None)


@pytest.mark.parametrize('prediction',[
    {},{'functions':np.zeros((2,2)),'boundaries':np.zeros(3)},
    {'functions':np.zeros((2,3)),'boundaries':np.zeros((1,3))},
    {'functions':np.full((2,3),np.nan),'boundaries':np.zeros(3)},
    {'functions':np.zeros((2,3)),'boundaries':np.full(3,1.1)}])
def test_invalid_predictions(prediction):
    with pytest.raises(ValueError):
        infer_overlapping(np.zeros((4,3,81)),lambda x:prediction)


def test_class_count_must_remain_stable():
    calls=[]
    def predict(chunk):
        calls.append(1)
        return {'functions':np.zeros((len(calls),chunk.shape[1])),
                'boundaries':np.zeros(chunk.shape[1])}
    with pytest.raises(ValueError,match='class count'):
        infer_overlapping(np.zeros((4,12,81)),predict,8,4)
