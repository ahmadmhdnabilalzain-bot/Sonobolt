"""Render saved native stems with the explicit source-bound labelled entry."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent))
import launch
import normalize
import runner


def read(path):
    return json.loads(Path(path).read_bytes())


def run(native, alignment, metric, normalization, root):
    root=Path(root).absolute()
    assert not root.exists()
    root.mkdir(parents=True)
    reference=read(alignment)
    original=reference['original_source']
    manifest,recovery=launch.restore_saved_stems(native,root/'inputs',order=17,
        expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
    normalized=normalize.normalize(manifest,root/'inputs/common')
    assert normalized['status']=='seven_common_rate_files_equal_length'
    job=read(root/'inputs/common/PRIVATE-RENDER-JOB.json')
    job['labelled_entry']={'policy':'labelled_verse_entry_v1','section_id':'verse_1',
        **{name:{'path':str(Path(path).resolve()),'sha256':runner.identity(path)['sha256']}
           for name,path in [('alignment',alignment),('metric',metric),('normalization',normalization)]}}
    runner.save_json(root/'PRIVATE-LABELLED-JOB.json',job)
    try:
        result=runner.render_saved(job,root/'render',review_policy='reference_engineering',
            tail_policy='terminal_endpoint',grid_policy='local_observed')
        outcome={'status':result['status'],'export_result_identity':runner.identity(root/'render/export/RESULT.json'),
            'cue':result['cue'],'donor':result['donor'],'exports':result['exports'],
            'musical_acceptance':False,'third_chorus_outro_implemented':False}
    except Exception as error:
        outcome={'status':'labelled_render_refused','exception_type':type(error).__name__,
            **runner.failure_details(error),'musical_acceptance':False,'third_chorus_outro_implemented':False}
    runner.save_json(root/'RENDER-RESULT.json',outcome)
    print(json.dumps(outcome,allow_nan=False))
    return 0 if outcome['status']=='rendered_engineering_candidate' else 1


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('native','alignment','metric','normalization','root'):
        p.add_argument('--'+name,required=True)
    a=p.parse_args()
    raise SystemExit(run(a.native,a.alignment,a.metric,a.normalization,a.root))
