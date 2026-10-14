"""One offline weights-only load; official BeatThis/Spect2Frames execution."""
import inspect
import os


def load_existing_model(path, original_fields, pure, guard):
    import torch
    from beat_this.inference import Spect2Frames
    from beat_this.model.beat_tracker import BeatThis
    from beat_this.utils import replace_state_dict_key
    torch.set_num_threads(2)
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    guard()
    # Original opened file only. Unlike load_checkpoint(path), this route has
    # no FileNotFoundError -> URL/shortname download fallback.
    with path.open('rb') as source:
        if fields(os.fstat(source.fileno())) != original_fields:
            raise ValueError('Original checkpoint FD changed before weights load.')
        checkpoint = torch.load(source, map_location='cpu', weights_only=True)
        if fields(os.fstat(source.fileno())) != original_fields:
            raise ValueError('Original checkpoint FD changed during weights load.')
    pure(); guard()
    # Literal official load_model construction/state-dict semantics, with the
    # single already loaded checkpoint replacing only its network-capable loader.
    hparams = {k: v for k, v in checkpoint['hyper_parameters'].items()
               if k in set(inspect.signature(BeatThis).parameters)}
    model = BeatThis(**hparams)
    state_dict = replace_state_dict_key(checkpoint['state_dict'], 'model.', '')
    model.load_state_dict(state_dict)
    model = model.to(torch.device('cpu')).eval()
    frontend = Spect2Frames.__new__(Spect2Frames)
    frontend.device = torch.device('cpu'); frontend.float16 = False; frontend.model = model
    del checkpoint, state_dict
    guard()
    return frontend, {'model_loads': 1, 'weights_only': True, 'map_location': 'cpu',
        'model_hyperparameters': hparams, 'download_api_calls': 0,
        'prediction_api': 'Unmodified installed Spect2Frames.__call__/spect2frames/split_predict_aggregate'}
