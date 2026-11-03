"""Read-only saved-event attack comparison; candidates never become cue anchors."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import time
import numpy as np
import scipy
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, sosfiltfilt
import soundfile as sf

RATE=44100
BANDS={'low':(40,160),'mid':(160,1800),'high':(1800,10000)}
CONTROLS=(-.250,-.125,.125,.250)
SEARCH_SECONDS=.040


def require(value):
    if not value:raise ValueError('grid_attack_probe_invalid')
def integer(x):return type(x) is int and x>=0
def identity(path):
    p=Path(path);require(p.is_file() and not p.is_symlink())
    with p.open('rb') as f:return {'bytes':p.stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def read(path):
    p=Path(path);require(p.stat().st_size<=16*1024**2);return json.loads(p.read_bytes())
def save(path,value):Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n',encoding='utf8')


def read_window(path,start,end,frames):
    with sf.SoundFile(path) as stream:
        require(stream.samplerate==RATE and stream.channels==2 and len(stream)==frames and stream.format in ('WAV','WAVEX'))
        stream.seek(start);signal=stream.read(end-start,dtype='float64',always_2d=True)
    require(signal.shape==(end-start,2) and np.all(np.isfinite(signal)));return signal


def envelopes(signal):
    result={}
    for name,limits in BANDS.items():
        filtered=sosfiltfilt(butter(3,limits,btype='bandpass',fs=RATE,output='sos'),signal,axis=0)
        rms=np.sqrt(np.maximum(0,uniform_filter1d(np.mean(filtered**2,axis=1),size=round(.005*RATE),mode='nearest')))
        lag=round(.020*RATE);previous=np.concatenate((np.zeros(lag),rms[:-lag]))
        result[name]=np.maximum(0,rms-previous)
        require(np.all(np.isfinite(result[name])))
    return result


def measure_event(envelope,event_frame,window_start):
    center=event_frame-window_start;radius=round(SEARCH_SECONDS*RATE)
    offsets=[round(x*RATE) for x in CONTROLS]
    if center+min(offsets)-radius<0 or center+max(offsets)+radius>=len(envelope):
        return {'status':'insufficient_window_context'}
    def measured(position):
        lower=position-radius;upper=position+radius+1;part=envelope[lower:upper]
        arg=lower+int(np.argmax(part))
        return {'peak_attack':float(part.max()),'mean_attack':float(part.mean()),
                'measured_peak_frame':window_start+arg,'peak_offset_from_center_frames':arg-position}
    own=measured(center);controls=[dict(offset_frames=off,**measured(center+off)) for off in offsets]
    peak=max(row['peak_attack'] for row in controls)
    own.update(status='measured',neighbor_offset_controls=controls,
               contrast_to_neighbor_max=own['peak_attack']/peak if peak>1e-15 else None)
    return own


def fold_bar_profiles(envelope,quarter_frames,window_start,offset=0):
    # Fractional subdivisions are feature bins only, never proposed beat anchors.
    means=[];peaks=[]
    for bar in range(4):
        row=[];maximum=[]
        for left,right in zip(quarter_frames[bar*4:bar*4+4],quarter_frames[bar*4+1:bar*4+5]):
            a=left-window_start+offset;b=right-window_start+offset
            require(0<=a<b<=len(envelope))
            for part in np.array_split(envelope[a:b],4):
                require(len(part)>0);row.append(float(part.mean()));maximum.append(float(part.max()))
        means.append(row);peaks.append(maximum)
    def cosine(a,b):
        aa=np.asarray(a);bb=np.asarray(b);den=float(np.linalg.norm(aa)*np.linalg.norm(bb))
        return float(np.clip(np.dot(aa,bb)/den,-1,1)) if den>1e-30 else None
    return {'mean_attack_16bins':means,'maximum_attack_16bins':peaks,
            'first_bar_vs_later_cosine':[cosine(means[0],row) for row in means[1:]],
            'all_bar_pair_cosine':[[cosine(a,b) for b in means] for a in means]}


def probe(source,drums,metric,normalization,hypotheses,output):
    started=time.monotonic()
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    paths={k:Path(v).absolute() for k,v in [('source',source),('drums',drums),('metric',metric),('normalization',normalization),('hypotheses',hypotheses)]}
    paths['probe_code']=Path(__file__).absolute();before={k:identity(v) for k,v in paths.items()}
    m,n,q=(read(paths[k]) for k in ('metric','normalization','hypotheses'))
    require(q['schema']=='saved_metric_attack_hypotheses_v1' and q['metric_identity']==before['metric'] and q['normalization_identity']==before['normalization'])
    require(n['schema']=='playlist24-common-rate-admission-v1' and n['status']=='seven_common_rate_files_equal_length')
    frames=n['common_frames'];require(type(frames) is int and 0<frames<=600*RATE and type(n['sample_rate_hz']) is int and n['sample_rate_hz']==RATE and type(n['channels']) is int and n['channels']==2)
    require(q['source_frames']==frames and type(q['source_frames']) is int and type(q['sample_rate_hz']) is int and q['sample_rate_hz']==RATE)
    for role in ('source','drums'):
        require(before[role]==n['files'][role]['output_identity']==q[role+'_identity'])
        geometry=n['files'][role]['common_geometry']
        require(all(type(geometry[k]) is int and geometry[k]==v for k,v in (('frames',frames),('sample_rate_hz',RATE),('channels',2))))
    original=n['files']['source']['input_identity'];native=n['files']['source']['native_geometry']
    require(q['original_source_identity']==original==m['original_source_identity'] and m['original_native_geometry']==native)
    require(all(type(native[k]) is int and native[k]>0 for k in ('frames','sample_rate_hz','channels')) and native['channels']==2)
    require(abs(native['frames']/native['sample_rate_hz']-frames/RATE)<=1/RATE)
    require(m['schema']=='official_beatthis_metric_comparison_v1' and m['status']=='comparison_complete' and m['normalization_identity']==before['normalization'])
    require(m['source_identity']==before['source'] and m['source_sha256']==before['source']['sha256'] and type(m['source_frames']) is int and m['source_frames']==frames and type(m['sample_rate_hz']) is int and m['sample_rate_hz']==RATE and type(m['channels']) is int and m['channels']==2 and type(m['time_origin_seconds']) in (int,float) and m['time_origin_seconds']==0)
    require(m['all_observed_inputs_unchanged'] is True and all(m[k] is False for k in ('source_hash_relabelled','renderer_activation','musical_acceptance')))
    window=q['window_frames'];require(type(window) is list and len(window)==2 and all(integer(v) for v in window) and 0<=window[0]<window[1]<=frames and RATE<=window[1]-window[0]<=30*RATE)
    require(set(m['decoders'])=={'minimal','dbn'});events=set()
    for decoder,row in m['decoders'].items():
        for stem in ('beat','downbeat'):
            values=row[stem+'_frames'];seconds=row[stem+'s_seconds']
            require(type(values) is list and len(values)>=2 and all(integer(v) and v<frames for v in values) and all(b>a for a,b in zip(values,values[1:])))
            require(type(seconds) is list and len(seconds)==len(values) and all(type(t) in (int,float) and math.isfinite(t) for t in seconds) and [round(t*RATE) for t in seconds]==values)
            events.update(v for v in values if window[0]<=v<window[1])
        indices=row['downbeat_beat_indices']
        require(type(indices) is list and len(indices)==len(row['downbeat_frames']) and all(integer(i) and i<len(row['beat_frames']) for i in indices) and all(b>a for a,b in zip(indices,indices[1:])))
        require([row['beat_frames'][i] for i in indices]==row['downbeat_frames'])
    hypotheses=q['hypotheses'];require(type(hypotheses) is list and 2<=len(hypotheses)<=4 and len({h['id'] for h in hypotheses})==len(hypotheses))
    selected=[]
    for h in hypotheses:
        require(type(h['id']) is str and 0<len(h['id'])<=80 and h['decoder'] in m['decoders'])
        row=m['decoders'][h['decoder']];chosen={}
        for stem,count in (('beat',17),('downbeat',5)):
            indices=h[stem+'_indices'];raw=row[stem+'_frames']
            require(type(indices) is list and len(indices)==count and all(integer(i) and i<len(raw) for i in indices) and all(b>a for a,b in zip(indices,indices[1:])))
            chosen[stem]=[raw[i] for i in indices]
        require(chosen['downbeat']==chosen['beat'][::4] and window[0]+round(.3*RATE)<chosen['beat'][0] and chosen['beat'][-1]+round(.3*RATE)<window[1])
        widths=[b-a for a,b in zip(chosen['downbeat'],chosen['downbeat'][1:])];median=statistics.median(widths)
        raw_indices=row['downbeat_beat_indices'];bars=h['downbeat_indices']
        selected.append({'id':h['id'],'decoder':h['decoder'],'beat_indices':h['beat_indices'],'downbeat_indices':h['downbeat_indices'],'beat_frames':chosen['beat'],'downbeat_frames':chosen['downbeat'],
            'bar_beat_counts':[4]*4,'raw_decoder_bar_beat_counts':[raw_indices[b]-raw_indices[a] for a,b in zip(bars,bars[1:])],
            'bar_widths_frames':widths,'maximum_relative_bar_width_deviation':max(abs(v/median-1) for v in widths),
            'quarter_widths_frames':[b-a for a,b in zip(chosen['beat'],chosen['beat'][1:])],
            'unselected_raw_beat_frames':[v for v in row['beat_frames'] if chosen['beat'][0]<=v<=chosen['beat'][-1] and v not in chosen['beat']],
            'new_or_projected_event_count':0,'metrical_truth_verified':False})
    require(0<len(events)<=512 and time.monotonic()-started<120)
    root=Path(output).absolute();require(not root.exists() and not root.is_symlink() and all(not p.resolve().is_relative_to(root.resolve()) for p in paths.values()));root.mkdir(parents=True)
    measured={str(v):{} for v in sorted(events)}
    for role in ('source','drums'):
        wave=read_window(paths[role],*window,frames);bands=envelopes(wave)
        for event in sorted(events):
            measured[str(event)][role]={name:measure_event(envelope,event,window[0]) for name,envelope in bands.items()}
        for h in selected:
            h.setdefault('bar_attack_profiles',{})[role]={name:{
                'observed_clock':fold_bar_profiles(envelope,h['beat_frames'],window[0]),
                'neighbor_offset_controls':[dict(offset_frames=round(offset*RATE),
                    profile=fold_bar_profiles(envelope,h['beat_frames'],window[0],round(offset*RATE))) for offset in CONTROLS]
                } for name,envelope in bands.items()}
        require(time.monotonic()-started<120)
    for h in selected:
        require(all(measured[str(v)][role][band]['status']=='measured' for v in h['beat_frames'] for role in ('source','drums') for band in BANDS))
    require(all(identity(paths[k])==pin for k,pin in before.items()))
    result={'schema':'grid_attack_probe_v1','status':'measured_saved_event_hypotheses','input_identities':before,
        'source_identity':before['source'],'drums_identity':before['drums'],'original_source_identity':original,
        'sample_rate_hz':RATE,'source_frames':frames,'window_frames':window,'decoder_arrays':m['decoders'],
        'hypotheses':selected,'event_measurements':measured,
        'measurement':{'signal':'stereo mean square; zero-phase third-order bandpass;5ms RMS rise over20ms','bands_hz':BANDS,'event_search_radius_seconds':SEARCH_SECONDS,
                       'neighbor_controls_seconds':CONTROLS,'peak_locations_are_measurements_not_new_anchors':True,'source_and_drums_same_clock':True,
                       'bar_profiles':'16 feature bins:4 subdivisions of each observed quarter interval; no generated cue anchors',
                       'attack_on_every_quarter_required':False,'syncopation_and_missing_quarter_attacks_retained':True},
        'versions':{'numpy':np.__version__,'scipy':scipy.__version__,'soundfile':sf.__version__},
        'all_inputs_unchanged':True,'winner_selected':False,'renderer_activation':False,'metrical_truth_verified':False,'musical_acceptance':False,
        'limits':['Attack support can distinguish physical pulses but does not independently prove downbeat phase or musical meter.',
                  'Quarter subsets are explicit hypotheses; all full raw decoder arrays and unselected events remain visible.',
                  'Only the requested waveform window was checked for finite samples; full file identities were hashed.']}
    save(root/'GRID-ATTACK-PROBE.json',result);return result


def main():
    p=argparse.ArgumentParser()
    for name in ('source','drums','metric','normalization','hypotheses','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();q=probe(a.source,a.drums,a.metric,a.normalization,a.hypotheses,a.output)
    print(json.dumps({'status':q['status'],'winner_selected':False}));return 0
if __name__=='__main__':raise SystemExit(main())
