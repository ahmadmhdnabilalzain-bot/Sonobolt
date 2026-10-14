"""One blind, bounded CPU inference; no truth/evaluator imports."""
import hashlib,json,os,sys
from pathlib import Path
from supervise import sha,save
def parse_response(raw):
    def unique(pairs):
        result={}
        for key,value in pairs:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    def invalid(value):raise ValueError('Nonfinite JSON constant')
    try:return json.loads(raw,object_pairs_hook=unique,parse_constant=invalid)
    except (ValueError,TypeError):return None
def main(request_path):
    import numpy as np
    import soundfile as sf
    from scipy.signal import resample_poly
    import torch
    from transformers import AutoProcessor,Qwen2AudioForConditionalGeneration
    request=json.loads(Path(request_path).read_bytes());audio=Path(request['audio_path']);assert sha(audio)==request['audio_sha256']
    assert os.environ.get('CUDA_VISIBLE_DEVICES')=='-1'
    torch.set_num_threads(16);torch.set_num_interop_threads(1);torch.manual_seed(20261014)
    pcm,sr=sf.read(audio,dtype='float32',always_2d=True)
    assert pcm.shape==(request['frames'],2) and sr==48000 and np.isfinite(pcm).all()
    mono=resample_poly(pcm.mean(axis=1,dtype=np.float32),1,3).astype(np.float32)
    assert len(mono)==request['frames']//3 and hashlib.sha256(mono.tobytes()).hexdigest()==request['model_pcm_sha256']
    model_path=request['model_path']
    processor=AutoProcessor.from_pretrained(model_path,local_files_only=True,trust_remote_code=False)
    assert processor.feature_extractor.sampling_rate==16000
    model=Qwen2AudioForConditionalGeneration.from_pretrained(model_path,local_files_only=True,trust_remote_code=False,use_safetensors=True,weights_only=True,torch_dtype=torch.float32,low_cpu_mem_usage=True,attn_implementation='eager').eval()
    assert all(p.device.type=='cpu' for p in model.parameters())
    assert all(p.dtype==torch.float32 for p in model.parameters() if p.is_floating_point())
    assert not getattr(model.config,'quantization_config',None)
    conversation=[{'role':'user','content':[{'type':'audio','audio_url':'memory://clip'},{'type':'text','text':request['prompt']}]}]
    text=processor.apply_chat_template(conversation,add_generation_prompt=True,tokenize=False)
    inputs=processor(text=text,audios=[mono],sampling_rate=16000,return_tensors='pt',padding=True)
    assert inputs['input_ids'].shape[0]==1
    assert len(mono)<=processor.feature_extractor.n_samples and 'feature_attention_mask' in inputs
    audio_mask=inputs['feature_attention_mask'];expected_mask_frames=(len(mono)+processor.feature_extractor.hop_length-1)//processor.feature_extractor.hop_length
    assert int(audio_mask.sum())==expected_mask_frames
    with torch.inference_mode():generated=model.generate(**inputs,max_new_tokens=64,do_sample=False,num_beams=1)
    tokens=generated[:,inputs['input_ids'].size(1):];assert tokens.shape[1]<=64
    eos=model.generation_config.eos_token_id;eos_ids=[eos] if isinstance(eos,int) else list(eos or [])
    ended=bool(tokens.shape[1] and int(tokens[0,-1]) in eos_ids)
    response=processor.batch_decode(tokens,skip_special_tokens=True,clean_up_tokenization_spaces=False)[0]
    parsed=parse_response(response)
    result={'status':'complete','audio_sha256':request['audio_sha256'],'request_sha256':sha(request_path),'model_pcm_sha256':request['model_pcm_sha256'],'prompt_sha256':hashlib.sha256(request['prompt'].encode()).hexdigest(),'response':response,'parsed':parsed,'generated_token_ids':tokens[0].tolist(),'eos_token_ids':eos_ids,'ended_with_eos':ended,'budget_exhausted':tokens.shape[1]==64 and not ended,'input_shapes':{k:list(v.shape) for k,v in inputs.items()},'feature_attention_mask_frames':int(audio_mask.sum()),'model_audio_rate':16000,'actual_model_audio_frames':len(mono),'full_native_audio_covered_without_truncation':True,'floating_parameters_all_fp32':True,'parameters_all_cpu':True,'manual_labels_read':False,'professional_qualified':False}
    assert sha(audio)==request['audio_sha256'];save(Path(request['result_path']),result)
    print(json.dumps({'status':'complete','result_sha256':sha(request['result_path'])}))
if __name__=='__main__':main(sys.argv[1])
