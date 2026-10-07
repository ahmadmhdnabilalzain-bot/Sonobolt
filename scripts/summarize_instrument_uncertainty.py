"""Add a separate conditional sampling diagnostic to completed instrument results."""
import argparse
import json
from pathlib import Path
import uuid
import scipy
from djai.cache import file_hash, atomic_json
from djai.evaluation_uncertainty import confusion_intervals


def summarize(path):
    path=Path(path).resolve()
    if path.stat().st_size>64*1024*1024:
        raise ValueError('Evaluation result exceeds 64 MiB.')
    digest=file_hash(path)
    record=json.loads(path.read_text(encoding='utf-8'))
    if record.get('status') not in {'complete','partial_test'}:
        raise ValueError('Only completed fixed-rule evaluations can be summarized.')
    selections={key:record[key] for key in ('metrics','baseline','frozen_threshold_evaluation') if key in record}
    if not selections:
        raise ValueError('No supported evaluation metrics; calibration fit counts are not eligible.')
    output={}
    for key,metrics in selections.items():
        classes=metrics['per_class']
        if not isinstance(classes,dict) or not 1<=len(classes)<=256:
            raise ValueError('Invalid evaluation class mapping.')
        output[key]={}
        for name,counts in classes.items():
            if counts.get('status')=='unavailable':
                output[key][name]={'status':'unavailable','reason':'No frozen decision threshold.'}
            else:
                output[key][name]=confusion_intervals(counts)
    if file_hash(path)!=digest:
        raise ValueError('Evaluation changed during reading.')
    return {'status':'complete','source_path':str(path),'source_sha256':digest,
            'scipy_version':scipy.__version__,'confidence_level':.95,'evaluations':output,
            'method_reference':'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats._result_classes.BinomTestResult.proportion_ci.html',
            'scope':'Separate post-evaluation diagnostic; frozen point metrics and decisions are unchanged.',
            'limits':['Independent Bernoulli sampling is an assumption, not established by this calculation.',
                      'Enriched dataset selection, missing labels, prediction failures and training overlap can bias generalization.',
                      'Intervals are marginal per class; no simultaneous or macro coverage guarantee.',
                      'Fitted calibration counts are excluded; these intervals are not probability calibration.',
                      'No hypothesis test comparing thresholds or population precision is provided.']}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('results',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    output=args.output or args.results.parent/('sampling-uncertainty-'+uuid.uuid4().hex+'.json')
    if output.exists():raise ValueError('Preserve existing results; choose a new output path.')
    result=summarize(args.results);atomic_json(output,result);print(output.resolve())


if __name__=='__main__':main()
