from djai.sound_tags import content_candidate


def test_candidate_policy_retains_ambiguity():
    assert content_candidate(.9, .9, -160) == 'silence'
    assert content_candidate(.8, .8, -20) == 'vocals_with_accompaniment'
    assert content_candidate(.8, .05, -20) == 'vocal_only'
    assert content_candidate(.05, .8, -20) == 'instrumental_only'
    assert content_candidate(.4, .4, -20) == 'uncertain'
    assert content_candidate(.01, .01, -20) == 'uncertain'



def test_choir_cannot_count_as_its_own_instrumental_accompaniment():
    from djai.sound_tags import sound_groups
    class Model:
        labels=[{'mid':m} for m in ['choir','acapella','guitar','speech']]
        def descendants(self,root):
            return {'/m/09l8g':{'speech','choir'},'/m/01w250':set(),
                    '/m/0y4f8':{'acapella'},'/m/04szw':{'guitar','choir'}}[root]
    voice,instruments,excluded=sound_groups(Model())
    assert set(voice)=={0,1,3}
    assert instruments==[2]
    assert excluded==['choir']
    scores=[.95,.1,.01,.01]
    assert content_candidate(max(scores[i] for i in voice),max(scores[i] for i in instruments),-20)=='vocal_only'
