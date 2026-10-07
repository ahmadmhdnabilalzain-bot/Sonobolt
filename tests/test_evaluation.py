import json
import pytest
from djai.evaluation import load_manifest, make_benchmark, score_events


def test_one_to_one_matching_and_abstention():
    score = score_events([1., 2.], [1., 1.02, 2.04], .07)
    assert score['tp'] == 2 and score['fp'] == 1
    assert score['recall'] == 1 and score['f1'] == pytest.approx(.8)
    assert score_events([1.], [], .07)['f1'] == 0
    assert score_events([], [], .07)['f1'] is None
    assert score_events([], [1.], .07)['negative_case_pass'] is False


def test_manifest_rejects_family_leakage_and_predicted_labels(tmp_path):
    path = make_benchmark(tmp_path/'fixture')
    manifest = load_manifest(path)
    manifest['items'][1]['recording_family'] = manifest['items'][0]['recording_family']
    manifest['items'][1]['split'] = 'test'
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='crosses'):
        load_manifest(path)
    manifest['items'][1]['split'] = 'development'
    manifest['items'][0]['provenance']['label_origin'] = 'model_prediction'
    path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='reference labels'):
        load_manifest(path)
