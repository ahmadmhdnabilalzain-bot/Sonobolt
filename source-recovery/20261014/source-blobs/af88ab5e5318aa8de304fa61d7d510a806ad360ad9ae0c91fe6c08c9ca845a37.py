"""Direct installed official postprocessors; no model, weights, fitting or reference input."""
def decode_official(beat, downbeat, guard):
    import numpy as np
    import torch
    from beat_this.model.postprocessor import Postprocessor
    torch.set_num_threads(2)
    a=torch.from_numpy(beat.copy());b=torch.from_numpy(downbeat.copy())
    result={}
    for method in ('minimal','dbn'):
        guard()
        decoder=Postprocessor(type=method,fps=50)
        guard()
        with torch.inference_mode():
            beats,downbeats=decoder(a,b)
        guard()
        for values in (beats,downbeats):
            if values.ndim!=1 or not np.isfinite(values).all() or np.any(np.diff(values)<=0) or np.any(values<0) or np.any(values>=len(beat)/50):
                raise ValueError('Official prediction must be ordered finite native-frame times.')
        if method=='dbn' and (decoder.dbn.beats_per_bar.tolist()!=[3,4] or decoder.dbn.fps!=50 or decoder.dbn.threshold!=0.05 or decoder.dbn.correct is not True):
            raise ValueError('Pinned official DBN configuration differs.')
        result[method]={'beats_seconds':beats.tolist(),'downbeats_seconds':downbeats.tolist()}
    return {'methods':result,'new_model_calls':0,'new_audio_calls':0,'selected_customer_winner':None}
