"""Time-preserving overlap/add of bounded semantic inference windows.

Windowing changes model context and may change semantic accuracy. Blending
probabilities smooths window boundaries; it does not calibrate confidence.
"""
import numpy as np


def infer_overlapping(spec: np.ndarray, predict, window_frames=15000,
                      hop_frames=9000) -> dict:
    """Infer 4-by-time-by-81 features and blend outputs on the original timeline.

    Temporary input/weight buffers are bounded by window_frames. Returned output
    arrays necessarily scale with total duration. No padding or sample shifting.
    """
    spec = np.asarray(spec)
    if spec.ndim != 3 or spec.shape[0] != 4 or spec.shape[2] != 81 or spec.shape[1] == 0:
        raise ValueError('Features must have shape (4, positive frames, 81)')
    if not np.issubdtype(spec.dtype,np.number) or np.iscomplexobj(spec):
        raise ValueError('Features must be real numeric values')
    if any(isinstance(v,bool) or not isinstance(v,(int,np.integer)) or v <= 0
           for v in (window_frames,hop_frames)) or hop_frames > window_frames:
        raise ValueError('Window and hop must be positive integers with hop <= window')
    total = spec.shape[1]
    functions = None
    boundaries = np.zeros(total,dtype=np.float64)
    normalization = np.zeros(total,dtype=np.float64)
    windows = []
    for start in range(0,total,hop_frames):
        end = min(total,start+window_frames)
        chunk = spec[:,start:end,:]
        if not np.isfinite(chunk).all():
            raise ValueError('Features contain nonfinite values')
        prediction = predict(chunk)
        if not isinstance(prediction,dict) or not {'functions','boundaries'} <= prediction.keys():
            raise ValueError('Prediction must include functions and boundaries')
        f = np.asarray(prediction['functions'])
        b = np.asarray(prediction['boundaries'])
        length = end-start
        if f.ndim != 2 or f.shape[0] < 1 or f.shape[1] != length or b.shape != (length,):
            raise ValueError('Prediction shapes must be (classes, window frames) and (window frames,)')
        for array in (f,b):
            if not np.issubdtype(array.dtype,np.number) or np.iscomplexobj(array):
                raise ValueError('Prediction probabilities must be real numeric values')
            if not np.isfinite(array).all() or np.any((array < 0) | (array > 1)):
                raise ValueError('Prediction probabilities must be finite and within [0,1]')
        if functions is None:
            functions = np.zeros((f.shape[0],total),dtype=np.float64)
        elif f.shape[0] != functions.shape[0]:
            raise ValueError('Prediction class count changed between windows')
        weight = np.maximum(np.hanning(length),.001)
        functions[:,start:end] += f*weight[None,:]
        boundaries[start:end] += b*weight
        normalization[start:end] += weight
        windows.append({'start_frame':int(start),'end_frame':int(end)})
        if end == total:
            break
    functions /= normalization[None,:]
    boundaries /= normalization
    # Suppress numerical roundoff beyond the unit interval without recalibration.
    np.clip(functions,0,1,out=functions)
    np.clip(boundaries,0,1,out=boundaries)
    return {'functions':functions,'boundaries':boundaries,'windows':windows}
