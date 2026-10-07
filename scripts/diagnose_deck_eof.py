"""Frozen Rubber Band EOF A/B diagnostics; no production code changes."""
import argparse,json,subprocess,uuid
from pathlib import Path
import numpy as np
import soundfile as sf
from djai.audio import ROOT,executable,_hidden
from djai.cache import atomic_json,file_hash

DEST=ROOT/'benchmarks/deck-eof-ab'
TEMPO=1.2171430385491104

def freeze():
    source=ROOT/'benchmarks/librosa-examples/Kevin_MacLeod_-_Vibe_Ace.ogg'
    cases=[{'id':'failed-real-cue','kind':'real','source':str(source),'source_sha256':file_hash(source),'start_seconds':18.274104,'duration_seconds':9.798821,'tempo':TEMPO},
           {'id':'successful-real-cue','kind':'real','source':str(source),'source_sha256':file_hash(source),'start_seconds':4.852971,'duration_seconds':9.82204,'tempo':1.2151159049464504}]
    # Long enough for existingguard, deterministic gated tones/transients at known indices.
    for remainder in [0,1,1023]:
        frames=211*1024+remainder
        cases.append({'id':f'synthetic-mod-{remainder}','kind':'synthetic','sample_rate':22050,'frames':frames,'remainder1024':remainder,'start_seconds':0.,'duration_seconds':frames/22050,'tempo':TEMPO})
    policy={'frozen_before_outputs':True,'cases':cases,'variants':[{'name':'original','native_zero_padding_samples':0},{'name':'one-native-zero','native_zero_padding_samples':1}],
        'ffmpeg_sha256':file_hash(Path(executable('ffmpeg'))),'rate':44100,'guard_samples':2205,
        'measurements':['Actual decoded+trimmed native sample count and rate via separate unstretched decode; do not infer from duration.','Raw output frames vs original round(duration*44100/tempo), errors in frames/seconds and unchanged50msguard result.','Input hashes before/after; variantcommand/stderr hashes; full derived audio retained.','Difference between original and+1 results, including near-exact-block counterexample. No score-based parameter search.'],
        'limits':{'max_cases':5,'variants_per_case':2,'timeout_seconds_per_decode':180,'expected_total_audio_under_seconds':180},
        'hypothesis':'Exact final processing block can prevent final RubberBand flush in FFmpeg9.0.1. AddingoneinputsamplemayfixonecasebutcreateexactblockwhenNmod1024=1023.',
        'decision':'No unconditionalpad recommendation from a single success. No output padding/trimming or guard relaxation in this experiment. Production unchanged.'}
    DEST.mkdir(parents=True,exist_ok=True);path=DEST/'protocol.json'
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8'))!=policy:raise ValueError('Frozen protocol changed')
    else:atomic_json(path,policy)
    return policy

def command(source,filters,dest):
    return [executable('ffmpeg'),'-nostdin','-v','info','-xerror','-n','-protocol_whitelist','file,pipe','-i',str(source),'-map','0:a:0','-vn','-af',filters,'-ac','2','-ar','44100','-c:a','pcm_f32le',str(dest)]

def run(policy):
    if file_hash(Path(executable('ffmpeg')))!=policy['ffmpeg_sha256']:raise ValueError('FFmpeg changed')
    folder=DEST/('evaluation-'+uuid.uuid4().hex);folder.mkdir();result={'status':'running','protocol_sha256':file_hash(DEST/'protocol.json'),'script_sha256':file_hash(Path(__file__)),'cases':[]}
    atomic_json(folder/'results.json',result)
    for case in policy['cases']:
        cfolder=folder/case['id'];cfolder.mkdir()
        if case['kind']=='synthetic':
            n=case['frames'];t=np.arange(n)/22050
            signal=.1*np.sin(2*np.pi*440*t)+.06*np.sin(2*np.pi*173*t)
            # Known amplitude transients, sameprefixforneighboringlengthcontrols.
            for position in range(2205,n,11025):signal[position:min(position+44,n)]+=.3*np.hanning(min(44,n-position))
            source=cfolder/'source.wav';sf.write(source,signal,22050,subtype='FLOAT')
        else:source=Path(case['source'])
        identity=file_hash(source)
        if case.get('source_sha256',identity)!=identity:raise ValueError('Original source changed')
        trim=f"atrim=start={case['start_seconds']}:duration={case['duration_seconds']},asetpts=PTS-STARTPTS"
        native=cfolder/'native-trim.wav'
        nativecmd=[executable('ffmpeg'),'-nostdin','-v','error','-xerror','-n','-i',str(source),'-af',trim,'-c:a','pcm_f32le',str(native)]
        subprocess.run(nativecmd,check=True,capture_output=True,timeout=180,**_hidden())
        info=sf.info(native);row={'id':case['id'],'source_sha256':identity,'actual_native_trim_frames':info.frames,'native_rate':info.samplerate,'native_mod1024':info.frames%1024,'variants':[]}
        for variant in policy['variants']:
            pad=variant['native_zero_padding_samples'];filters=trim+(f',apad=pad_len={pad}' if pad else '')+f",rubberband=tempo={case['tempo']}:pitch=1"
            destination=cfolder/(variant['name']+'.wav');cmd=command(source,filters,destination)
            process=subprocess.run(cmd,capture_output=True,timeout=180,**_hidden());log=cfolder/(variant['name']+'.log');log.write_bytes(process.stderr)
            measured={'name':variant['name'],'command':cmd,'returncode':process.returncode,'log_sha256':file_hash(log),'input_padding_native_samples':pad,'expected_frames':round(case['duration_seconds']*44100/case['tempo'])}
            if process.returncode==0:
                frames=sf.info(destination).frames;error=frames-measured['expected_frames']
                measured.update(raw_frames=frames,error_samples=error,error_seconds=error/44100,passes_unchanged_guard=abs(error)<=2205,output_sha256=file_hash(destination))
            row['variants'].append(measured)
        if file_hash(source)!=identity:raise ValueError('Source modified')
        result['cases'].append(row);atomic_json(folder/'results.json',result);print(case['id'],[(v['name'],v.get('error_samples')) for v in row['variants']],flush=True)
    result['status']='complete';atomic_json(folder/'results.json',result);print(folder/'results.json')

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',action='store_true');args=p.parse_args();policy=freeze()
    if args.run:run(policy)
    else:print('Frozen only; no decoding/rendering:',DEST/'protocol.json')
if __name__=='__main__':main()
