"""Malformed TEST labels cannot cross the worker's real success-status gate.

The positive predecessor is the unchanged genuine connected run. These cases
use its actual receipt and original launch, and perform no analysis or render.
"""
from copy import deepcopy
import json
from pathlib import Path
import pytest

ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('mutation',['missing-launch-authority','natural-label','production-promotion','unqualified-launch'])
def test_private_test_status_rejects_unqualified_real_receipt(mutation):
    from djai.private_prepared_control import require_test_result_scope
    observation=json.loads((ROOT/'CONNECTED-OBSERVATION.json').read_bytes())
    assert observation['controller_state']['status']=='complete_TEST_set'
    original_result=observation['public_result']
    launch=json.loads(Path(observation['controller_state']['worker_launch_path']).read_bytes())
    original=launch['private_prepared_control']
    require_test_result_scope(original_result,original)
    result=deepcopy(original_result);authority=deepcopy(original)
    if mutation=='missing-launch-authority':authority=None
    elif mutation=='natural-label':result['qualification']='natural_music_accepted'
    elif mutation=='production-promotion':result['production_activation']=True
    else:authority['purpose']='customer_selected_profile'
    with pytest.raises(ValueError,match='Unqualified private TEST result'):
        require_test_result_scope(result,authority)
    assert observation['public_result']==original_result and launch['private_prepared_control']==original
