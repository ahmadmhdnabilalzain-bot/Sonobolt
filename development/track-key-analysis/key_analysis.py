"""Full-original key estimate; run under an external600s/3072MiB guard."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import time

COMMIT='b33b5a88e04a5182dd19c38c57762925631118fd'
LABELS=('A major','A minor','Bb major','Bb minor','B major','B minor','C major','C minor',
    'Db major','Db minor','D major','D minor','Eb major','Eb minor','E major','E minor',
    'F major','F minor','Gb major','Gb minor','G major','G minor','Ab major','Ab minor','SILENCE')
def need(value):
    if not value:raise ValueError('key_analysis_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def audio():
    from djai import audio as module
    return module
def key_result(row,frames):
    need(type(row) is dict and set(row)=={'algorithm','version','commit','enum','label','sample_rate_hz','channels','frames'})
    need(row['algorithm']=='libKeyFinder' and row['version']=='2.2.8' and row['commit']==COMMIT)
    code=row['enum'];need(type(code) is int and 0<=code<=24 and row['label']==LABELS[code])
    need(all(type(row[k]) is int and row[k]==v for k,v in (('frames',frames),('sample_rate_hz',44100),('channels',2))))
    return {'status':'unknown' if code==24 else 'estimated','key':None if code==24 else LABELS[code],
        'enum':code,'confidence':None,'unknown_reason':'SILENCE_returned_by_algorithm' if code==24 else None,
        'scope':'single_global_12_equal_tempered_major_minor_estimate','verified_key':False}
def analyze(original_path,compiled_binary_path,output_root):
    started=time.monotonic();source=Path(original_path).absolute();binary=Path(compiled_binary_path).absolute();root=Path(output_root).absolute()
    need(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    need(source.is_file() and not source.is_symlink() and binary.is_file() and not binary.is_symlink())
    need(not root.exists() and not root.is_symlink() and not source.resolve().is_relative_to(root.resolve()) and not binary.resolve().is_relative_to(root.resolve()))
    module=audio();ffmpeg=Path(module.executable('ffmpeg'));before={p:identity(p) for p in (source,binary,ffmpeg,Path(__file__),Path(module.__file__))}
    def remaining():
        value=600-(time.monotonic()-started);need(value>0);return value
    remaining();native=module.native_decoded_timeline(source,expected_sha256=before[source]['sha256']);t=native['source_timeline']
    need(native['source_sha256']==before[source]['sha256'] and t['method']=='native_decoded_frame_count')
    need(all(type(t.get(k)) is int and t[k]>0 for k in ('frames','sample_rate_hz','channels')))
    need(8000<=t['sample_rate_hz']<=192000 and 1<=t['channels']<=8 and t['frames']/t['sample_rate_hz']<=600)
    root.mkdir(parents=True);pcm=root/'key-input.f32le';pcm_pin=None;result=None
    try:
        command=[str(ffmpeg),'-nostdin','-v','error','-xerror','-n','-protocol_whitelist','file,pipe','-i',str(source),
            '-map','0:a:0','-vn','-map_metadata','-1','-ac','2','-ar','44100','-f','f32le','-c:a','pcm_f32le',str(pcm)]
        decoded=subprocess.run(command,capture_output=True,timeout=remaining());need(decoded.returncode==0 and pcm.is_file() and not pcm.is_symlink())
        pcm_pin=identity(pcm);need(pcm_pin['bytes']>0 and pcm_pin['bytes']%8==0);frames=pcm_pin['bytes']//8
        need(frames<=600*44100 and abs(frames/44100-t['frames']/t['sample_rate_hz'])<=1/44100+1e-12)
        estimated=subprocess.run([str(binary),str(pcm),'44100','2',str(frames)],capture_output=True,timeout=remaining())
        need(estimated.returncode==0 and len(estimated.stdout)<=16384);row=json.loads(estimated.stdout);key=key_result(row,frames)
        need(identity(pcm)==pcm_pin and all(identity(p)==pin for p,pin in before.items()));remaining()
        result={'schema':'original_bound_key_analysis_v1','status':'key_analysis_complete','source_sha256':before[source]['sha256'],
            'original_identity':before[source],'original_native_timeline':t,'key_estimate':key,
            'decoded_PCM':dict(pcm_pin,frames=frames,sample_rate_hz=44100,channels=2,format='raw_float32le',time_origin_seconds=0),
            'algorithm':{'name':'libKeyFinder','version':'2.2.8','commit':COMMIT,'binary_identity':before[binary],
                'library_linkage_independently_verified_here':False,'build_receipt_required':True},
            'provenance':{'wrapper_identity':before[Path(__file__)],'canonical_audio_module_identity':before[Path(module.__file__)],
                'FFmpeg_identity':before[ffmpeg],'decode':'whole_file_first_audio_stream_to_44100_stereo_FLOAT_no_t_crop_pad_gain_or_compression'},
            'all_observed_inputs_unchanged':True,'renderer_activation':False,'musical_acceptance':False,'professional_qualified':False,
            'limitations':['Global key is an algorithm estimate, not verified local harmony, modulation, tuning or maqam.',
                'No calibrated confidence is supplied; SILENCE is not a general ambiguity detector.',
                'Fresh pinned cloud build/link provenance, original resource guard and real-song validation remain required.']}
    finally:
        if pcm.exists() or pcm.is_symlink():
            need(not pcm.is_symlink() and pcm.is_file() and pcm.parent==root and pcm.resolve().parent==root.resolve());pcm.unlink()
    result['owned_PCM_removed']=True
    with (root/'KEY-ANALYSIS.json').open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    return result
def main():
    p=argparse.ArgumentParser()
    for name in ('original','binary','work-root'):p.add_argument('--'+name,required=True,type=Path)
    a=p.parse_args()
    try:
        r=analyze(a.original,a.binary,a.work_root);print(json.dumps({'status':r['status'],'key_estimate':r['key_estimate'],'renderer_activation':False}));return 0
    except Exception as error:
        print(json.dumps({'status':'key_analysis_refused','exception_type':type(error).__name__,'private_exception_content_copied':False,'renderer_activation':False}));return 1
if __name__=='__main__':raise SystemExit(main())
