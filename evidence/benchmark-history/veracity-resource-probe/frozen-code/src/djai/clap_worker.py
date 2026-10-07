"""Offline, bounded ten-second audio/text embedding experiment."""
import os
for _key in ('HF_HUB_OFFLINE','TRANSFORMERS_OFFLINE','HF_HUB_DISABLE_TELEMETRY','HF_HUB_DISABLE_PROGRESS_BARS'):
    os.environ[_key]='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
import json
import math
from pathlib import Path
import sys
import numpy as np
import soundfile as sf
from .audio import decode_file
from .audio_text_similarity import validate_prompts,compare_embeddings
from .cache import atomic_json,file_hash,fingerprint
from .clap_model import installed_clap_model,MODEL_ROOT


def work(job):
    prompts=validate_prompts(job.get('prompts'))
    start=job.get('start_seconds',0.)
    if isinstance(start,bool) or not isinstance(start,(int,float)) or not math.isfinite(start) or not 0<=start<=1190:
        raise ValueError('Invalid ten-second excerpt start.')
    source=Path(job['source']);destination=Path(job['destination'])
    if file_hash(source)!=job['source_sha256']:raise ValueError('CLAP source identity changed.')
    manifest=installed_clap_model()
    if manifest is None:raise ValueError('CLAP assets are not installed; inference never downloads.')
    import torch
    import transformers
    from transformers import ClapModel,ClapFeatureExtractor,AutoTokenizer
    if transformers.__version__!='5.17.0':raise ValueError('This worker requires the verified Transformers 5.17.0 interface.')
    torch.set_num_threads(2);torch.manual_seed(0);np.random.seed(0)
    canonical=destination/'canonical.wav'
    decode_file(source,canonical,sample_rate=48000,channels=1)
    start_frame=round(start*48000)
    with sf.SoundFile(canonical) as stream:
        if stream.samplerate!=48000 or stream.channels!=1 or not 480000<=stream.frames<=57600000 or start_frame+480000>stream.frames:
            raise ValueError('Source does not contain the requested complete ten-second excerpt.')
        duration=stream.frames/48000;stream.seek(start_frame);audio=stream.read(480000,dtype='float32')
    if not np.isfinite(audio).all() or np.any(np.abs(audio)>1e6):raise ValueError('Invalid canonical audio.')
    atomic_json(destination/'worker-progress.json',{'stage':'loading_model'})
    # Fixed built-in architecture and verified tensor-only checkpoint; never remote code.
    model,loading=ClapModel.from_pretrained(str(MODEL_ROOT),local_files_only=True,use_safetensors=False,weights_only=True,dtype=torch.float32,output_loading_info=True)
    loading={key:sorted(value) if isinstance(value,set) else value for key,value in loading.items()}
    atomic_json(destination/'checkpoint-loading.json',loading)
    if any(loading.get(key) for key in ('missing_keys','unexpected_keys','mismatched_keys','error_msgs')):
        raise ValueError('CLAP checkpoint did not load with exact model-key parity; inspect checkpoint-loading.json.')
    model=model.to('cpu').eval()
    extractor=ClapFeatureExtractor.from_pretrained(str(MODEL_ROOT),local_files_only=True)
    tokenizer=AutoTokenizer.from_pretrained(str(MODEL_ROOT),local_files_only=True,trust_remote_code=False)
    if extractor.sampling_rate!=48000 or extractor.nb_max_samples!=480000 or model.config.audio_config.enable_fusion:
        raise ValueError('Unexpected CLAP frontend/model configuration.')
    # Exact-length input takes the upstream no-crop/no-padding branch.
    features=extractor(audio,sampling_rate=48000,max_length=480000,truncation='rand_trunc',padding='repeatpad',return_tensors='pt')
    if tuple(features['input_features'].shape)!=(1,1,1001,64) or bool(features['is_longer'].any()):
        raise ValueError('Unexpected CLAP feature geometry.')
    text_vectors=[]
    with torch.inference_mode():
        vector=model.get_audio_features(**features,return_dict=True).pooler_output[0].cpu().numpy()
        for index,prompt in enumerate(prompts):
            tokens=tokenizer([prompt],padding=True,truncation=False,return_tensors='pt')
            if tokens['input_ids'].shape[1]>77:raise ValueError('Prompt exceeds the 77-token experiment budget.')
            text_vectors.append(model.get_text_features(**tokens,return_dict=True).pooler_output[0].cpu().numpy())
            atomic_json(destination/'worker-progress.json',{'stage':'text_embeddings','completed_prompts':index+1,'total_prompts':len(prompts)})
    compared=compare_embeddings(vector,text_vectors,prompts)
    if file_hash(source)!=job['source_sha256'] or installed_clap_model()!=manifest:
        raise ValueError('CLAP source or model changed during inference.')
    config={'prompts':prompts,'transformers_version':transformers.__version__,'torch_version':torch.__version__,
            'sample_rate_hz':48000,'frames':480000,'mono_policy':'FFmpeg default mono downmix/resampling.',
            'requested_start_seconds':start,'text_batch_size':1,'max_text_tokens':77,'threads':2,'seed':0,
            'frontend':'Pinned ClapFeatureExtractor, rand_trunc/repeatpad with exact-length input; no random cropping or padding occurs.',
            'comparison':'Float64 L2-normalized embeddings; raw cosine; competition ranks; no softmax or acceptance threshold.'}
    result={'status':'complete','source':str(source),'source_sha256':job['source_sha256'],'duration_seconds':duration,
            'excerpt':{'start_seconds':start_frame/48000,'end_seconds':(start_frame+480000)/48000,'sample_rate_hz':48000,'start_frame':start_frame,'frame_count':480000,'canonical_sha256':file_hash(canonical)},
            'model':manifest,'configuration':config,'implementation_fingerprint':fingerprint(config),**compared,
            'limits':['Relative prompt similarity is not verified instrument identity, presence probability or absence.',
                      'Ranks depend on the complete prompt list and wording; spelling variants are not pooled.',
                      'One ten-second excerpt does not establish whole-track content or activity timing.',
                      'Silence and unsupported sounds can still receive a highest-ranked prompt.',
                      'Pretraining recording overlap and fine-instrument coverage remain unresolved.']}
    atomic_json(destination/'similarity.json',result)


if __name__=='__main__':
    job=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    try:work(job)
    except Exception as error:
        atomic_json(Path(job['destination'])/'worker-error.json',{'error':f'{type(error).__name__}: {error}'})
        raise
