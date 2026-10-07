import numpy as np
import pytest
from djai.audio_text_similarity import compare_embeddings,validate_prompts,unit_embedding


def test_cosine_geometry_scaling_and_competition_ties():
    x=np.zeros(512);x[0]=3
    y=np.zeros(512);y[1]=2
    r=compare_embeddings(x,[x*10,y,-x,x],['same','orthogonal','opposite','same again'])
    assert [v['cosine'] for v in r['similarities']]==[1,0,-1,1]
    assert [v['rank'] for v in r['similarities']]==[1,3,4,1]
    assert np.linalg.norm(r['audio_embedding'])==pytest.approx(1)


@pytest.mark.parametrize('values',[np.zeros(512),np.ones(511),np.full(512,np.nan),np.full(512,np.inf),np.ones((1,512)),np.full(512,1e7)])
def test_invalid_embeddings_rejected(values):
    with pytest.raises(ValueError):unit_embedding(values)


@pytest.mark.parametrize('prompts',[[],['x','x'],[' '],['x'*257],['x']*33,'text',[None]])
def test_prompt_budget_and_identity(prompts):
    with pytest.raises(ValueError):validate_prompts(prompts)


def test_text_count_and_inputs_preserved():
    x=np.ones(512);before=x.copy();prompts=['a']
    with pytest.raises(ValueError):compare_embeddings(x,[],prompts)
    compare_embeddings(x,[x],prompts)
    assert np.array_equal(x,before) and prompts==['a']
