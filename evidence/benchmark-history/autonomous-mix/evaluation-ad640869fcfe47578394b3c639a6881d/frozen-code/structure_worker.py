"""Offline bounded semantic structure worker using identified local stems."""
import json
import os
from pathlib import Path
import sys
import numpy as np
from .cache import atomic_json,file_hash,fingerprint
from .structure_model import load_structure_model
from .semantic import section_candidates


def work(job):
    os.environ['HF_HUB_OFFLINE']='1'
    destination=Path(job['destination'])
    separation=json.loads(Path(job['separation_path']).read_text(encoding='utf-8'))
    if separation['source_sha256'] != job['source_sha256'] or separation['status'] != 'complete':
        raise ValueError('Stem evidence does not match this source.')
    duration=separation['duration_seconds']
    if not 2 <= duration <= 1200:
        raise ValueError('Semantic worker supports recordings of 2–1200 seconds within resource limits.')
    import torch
    from allin1_infer.spectrogram import STEM_NAMES
    from .structure_features import stem_spectrogram
    from .semantic_chunks import infer_overlapping
    from allin1_infer.postprocessing.helpers import local_maxima,peak_picking
    from allin1_infer.config import HARMONIX_LABELS
    model,manifest=load_structure_model(ensemble=job.get('model')=='ensemble')
    spectra=[]
    feature_records={}
    for name in STEM_NAMES:
        stem=next(r for r in separation['stems'] if r['name']==name)
        path=Path(stem['path'])
        if file_hash(path) != stem['sha256']:
            raise ValueError('Stem identity changed.')
        feature,feature_record=stem_spectrogram(path)
        if feature_record['sample_frames'] != separation['canonical_frames']:
            raise ValueError('Invalid or misaligned stem.')
        spectra.append(feature)
        feature_records[name]=feature_record
    spec=np.stack(spectra)
    def predict(window):
        with torch.inference_mode():
            output=model(torch.from_numpy(window).unsqueeze(0))
            return {'functions':torch.softmax(output.logits_function[0],dim=0).cpu().numpy(),
                    'boundaries':torch.sigmoid(output.logits_section[0]).cpu().numpy()}
    window_seconds=float(job.get('window_seconds',180))
    if not 30 <= window_seconds <= 180:
        raise ValueError('Invalid structure window duration.')
    maximum_frames=round(window_seconds*model.cfg.fps)
    if spec.shape[1] <= maximum_frames:
        predicted=predict(spec)
        windows=[{'start_frame':0,'end_frame':spec.shape[1]}]
    else:
        window_frames=min(maximum_frames,15000)
        predicted=infer_overlapping(spec,predict,window_frames=window_frames,hop_frames=round(window_frames*.6))
        windows=predicted['windows']
    functions=predicted['functions']
    activation=torch.from_numpy(predicted['boundaries'])
    with torch.inference_mode():
        peaks,_=local_maxima(activation,filter_size=4*model.cfg.min_hops_per_beat+1)
        boundaries=np.flatnonzero(peak_picking(peaks.numpy(),window_past=12*model.cfg.fps,window_future=12*model.cfg.fps)>0)
    if not np.isfinite(functions).all():
        raise ValueError('Structure model produced invalid activations.')
    np.savez_compressed(destination/'activations.npz',functions=functions,boundaries=activation.numpy())
    rows=section_candidates(functions,boundaries,HARMONIX_LABELS,float(model.cfg.fps),duration)
    silent = not np.any(spec)
    if silent:
        rows=[]
    result={'status':'complete','source_sha256':job['source_sha256'],'duration_seconds':duration,
            'model':manifest,'segments':rows,'vocabulary':HARMONIX_LABELS,
            'capability_status':'unavailable' if silent else 'estimated',
            'abstention_reason':'All quantized stem features are zero.' if silent else None,
            'activation_fps':float(model.cfg.fps),'activations_path':str(destination/'activations.npz'),
            'feature_preprocessing':feature_records,'inference_windows':windows,'maximum_window_seconds':window_seconds,
            'separation_path':job['separation_path'],'separation_model':separation['model'],
            'method':'All-In-One '+job.get('model','fold0')+', upstream spectrogram and boundary peak picking; segment-mean softmax alternatives.',
            'decision_policy':{'score_kind':'uncalibrated_model','minimum_top_score':.5,'minimum_margin':.15,
                               'threshold_validation':'development guards only; not calibrated accuracy'},
            'implementation_fingerprint':fingerprint({'model':manifest['sha256'],'separation':separation['implementation_fingerprint'],
                    'window_seconds':window_seconds,'windows':windows,'guards':{'top':.5,'margin':.15},
                    'hop_fraction':.6}),
            'limitations':['Functional names and occurrence numbers are candidates, not verified chorus instructions.',
                           ('Original HTDemucs is used with deterministic shifts=0 and streaming normalization.' if separation['model'].get('name')=='original-htdemucs-955717e8' else 'Separation differs from training-time HTDemucs; quality impact unverified.'),
                           'Feature-only peak rescaling and int16 quantization follow the compatibility package.',
                           'Windowed inference changes musical context; the recorded windows must be considered when comparing results.',
                           'Fixed Harmonix vocabulary; Arabic/dialect/style coverage and calibration unverified.']}
    atomic_json(destination/'structure.json',result)


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:
        work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':f'{type(error).__name__}: {error}'})
        raise
