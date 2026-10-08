from djai.structure_evaluation import parse_function_reference,evaluate_functions


def test_duplicate_annotation_times_and_unknown_coverage():
    reference=parse_function_reference('0\tVerse\n1\tChorus\n2\tInstrumental\n2\tSolo\n3\tEnd')
    assert reference[-1]['labels']==['inst','solo']
    prediction=[{'start_seconds':0,'end_seconds':1,'candidate_label':'verse'},
                {'start_seconds':1,'end_seconds':2,'candidate_label':None},
                {'start_seconds':2,'end_seconds':3,'candidate_label':'solo'}]
    result=evaluate_functions(reference,prediction,3)
    assert result['functional_accuracy']==2/3
    assert result['candidate_label_coverage']==2/3
    assert result['chorus_recall']==0
    assert result['boundaries_0_5_seconds']['f1']==1
