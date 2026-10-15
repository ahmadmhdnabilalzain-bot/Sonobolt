"""Public checkpoint metadata and synthetic forward only; no audio or activation."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys

def identity(path):
    with Path(path).open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':Path(path).stat().st_size,'sha256':digest}

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args();root=args.work_root.absolute();root.mkdir(parents=True,exist_ok=False)
    path=Path(__file__).with_name('diagnose_demixed.py')
    spec=importlib.util.spec_from_file_location('checkpoint_compatibility_source',path)
    D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
    report={'schema':'public_demixed_checkpoint_compatibility_v1','audio_inputs':0,
        'private_media_transfers':0,'renderer_activation':False,'musical_acceptance':False,
        'diagnostic_source':identity(path),'probe_source':identity(__file__),'stages':[]}
    checkpoint=root/'fold0.pt';ok=False;phase='acquire_checkpoint'
    try:
        report['checkpoint']=D.install_checkpoint(checkpoint)
        report['stages'].append({'phase':phase,'status':'complete'})
        with D.offline():
            import numpy as np
            import torch
            torch.set_num_threads(2)
            phase='restricted_container_inspection'
            value=torch.load(str(checkpoint),map_location='cpu',weights_only=True)
            report['outer_type']=type(value).__name__
            if isinstance(value,dict):
                report['top_keys']=[str(k) if type(k) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',k) else 'OTHER_KEY' for k in value]
                state=value.get('state_dict')
                report['state_type']=type(state).__name__
                report['state_rows']=[]
                if isinstance(state,dict):
                    for key,item in state.items():
                        row={'key':key if type(key) is str and re.fullmatch(r'[A-Za-z0-9_.-]{1,160}',key) else 'OTHER_KEY',
                             'type':type(item).__name__,'tensor':isinstance(item,torch.Tensor)}
                        if isinstance(item,torch.Tensor):
                            row.update(dtype=str(item.dtype),shape=list(item.shape),numel=item.numel(),
                                all_finite=bool(torch.isfinite(item).all()))
                        report['state_rows'].append(row)
            del value
            report['stages'].append({'phase':phase,'status':'complete'})
            phase='unchanged_official_model_loader'
            model=D.load_model(checkpoint)
            report['stages'].append({'phase':phase,'status':'complete'})
            phase='actual_model_synthetic_forward'
            count=3072
            data=np.empty((1,5,count,128),dtype=np.float32)
            contour=np.arange(count,dtype=np.float32)[None,:,None]
            data[0]=-40.+2.*np.sin(contour*.1)
            with torch.inference_mode():
                result=model(torch.from_numpy(data))
            report['forward_return_type']=type(result).__name__
            report['forward_items']=[]
            for item in result:
                report['forward_items'].append({'type':type(item).__name__,
                    'shape':list(item.shape) if isinstance(item,torch.Tensor) else None,
                    'all_finite':bool(torch.isfinite(item).all()) if isinstance(item,torch.Tensor) else None})
            report['synthetic_feature_frames']=count
            report['full_song_or_musical_accuracy_established']=False
            report['synthetic_beat_output_contract_passed']=(
                isinstance(result,(tuple,list)) and len(result)==2
                and isinstance(result[0],torch.Tensor)
                and tuple(result[0].shape)==(1,count,2)
                and bool(torch.isfinite(result[0]).all()))
            if not report['synthetic_beat_output_contract_passed']:
                raise ValueError('checkpoint_probe_synthetic_forward_contract_failed')
            report['stages'].append({'phase':phase,'status':'complete'})
            ok=True
    except Exception as error:
        report['failure']={'phase':phase,'exception_type':type(error).__name__}
        # Only fixed source-owned reason literals are projected. No exception
        # arguments, paths, tensor values, locals or arbitrary traceback text.
        known={'demixed_checkpoint_state_dictionary_invalid','demixed_vendor_alias_already_owned',
            'demixed_vendor_source_invalid','demixed_checkpoint_size_or_type_invalid',
            'demixed_checkpoint_Git_blob_invalid','demixed_model_output_invalid',
            'checkpoint_probe_synthetic_forward_contract_failed'}
        if type(error) is ValueError and len(error.args)==1 and type(error.args[0]) is str and error.args[0] in known:
            report['failure']['reason_code']=error.args[0]
        trace=error.__traceback__;location=None
        trusted={str(path.resolve()):'diagnose_demixed.py',str(Path(__file__).resolve()):'probe_demixed_checkpoint.py'}
        while trace is not None:
            name=trusted.get(str(Path(trace.tb_frame.f_code.co_filename).resolve()))
            if name:location={'file':name,'function':trace.tb_frame.f_code.co_name,'line':trace.tb_lineno}
            trace=trace.tb_next
        report['failure']['source_location']=location
    report['diagnostic_succeeded']=ok
    if checkpoint.exists():report['checkpoint_after']=D.checkpoint_evidence(checkpoint)
    D.save(root/'CHECKPOINT-COMPATIBILITY.json',report)
    print(json.dumps({'diagnostic_succeeded':ok,'failed_phase':None if ok else phase,
        'report_identity':identity(root/'CHECKPOINT-COMPATIBILITY.json')}))
    return 0 if ok else 2

if __name__=='__main__':raise SystemExit(main())
