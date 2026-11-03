"""Read-only native PCM endpoint measurements; no selection or audio export."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

import numpy as np
import soundfile as sf

RATE=44100
ROLES=('source','drums','other','vocals')
INPUT_ROLES=set(ROLES)|{'bass'}


def identity(path):
    with Path(path).open('rb') as stream:
        return {'bytes':Path(path).stat().st_size,
            'sha256':hashlib.file_digest(stream,'sha256').hexdigest()}


def read(path,cap=2*1024**2):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or not 1<=path.stat().st_size<=cap:
        raise ValueError('endpoint_regular_bounded_JSON_required')
    before=identity(path);value=json.loads(path.read_bytes())
    if identity(path)!=before:raise ValueError('endpoint_JSON_changed')
    return value,before


def save(path,value):
    with Path(path).open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def _ordered(values,frames):
    return (type(values) is list and len(values)>=2
        and all(type(v) is int and 0<=v<=frames for v in values)
        and all(b>a for a,b in zip(values,values[1:])))


def references(grid,tail,donor,*,source_sha256,frames):
    if (type(grid) is not dict or grid.get('status')!='estimated'
            or type(grid.get('sample_rate_hz')) is not int or grid['sample_rate_hz']!=RATE
            or grid.get('source_sha256')!=source_sha256
            or not _ordered(grid.get('beat_frames'),frames)
            or not _ordered(grid.get('downbeat_frames'),frames)):
        raise ValueError('endpoint_source_bound_grid_required')
    beats,anchors=grid['beat_frames'],grid['downbeat_frames'];indices=grid.get('downbeat_indices')
    meter=grid.get('beats_per_bar')
    if (type(meter) is not int or meter not in (3,4,6) or type(indices) is not list
            or len(indices)!=len(anchors) or any(type(i) is not int or not 0<=i<len(beats) for i in indices)
            or any(b<=a for a,b in zip(indices,indices[1:]))
            or [beats[i] for i in indices]!=anchors):
        raise ValueError('endpoint_observed_meter_reference_invalid')
    partial=tail.get('terminal_partial') if type(tail) is dict else None
    if (type(tail) is not dict or tail.get('schema')!='observed-tail-bar-energy-v1'
            or tail.get('status')!='tail_analysis_complete'
            or type(tail.get('rate')) is not int or tail['rate']!=RATE
            or type(tail.get('source_frames')) is not int or tail['source_frames']!=frames
            or tail.get('observed_downbeats_frames')!=anchors[-13:]
            or type(tail.get('original_vocal_stem_PCM_sha256')) is not str
            or re.fullmatch('[0-9a-f]{64}',tail['original_vocal_stem_PCM_sha256']) is None
            or type(partial) is not dict
            or any(type(partial.get(k)) is not int for k in ('start_frame','end_frame','frames'))
            or partial['start_frame']!=anchors[-1]
            or partial['end_frame']!=frames or partial['frames']!=frames-anchors[-1]
            or type(partial.get('duration_seconds')) not in (int,float)
            or not math.isfinite(partial['duration_seconds'])
            or partial.get('duration_seconds')!=(frames-anchors[-1])/RATE
            or partial.get('is_complete_observed_bar') is not False
            or partial.get('status')!=('measured' if frames>anchors[-1] else 'empty_at_observed_EOF')):
        raise ValueError('endpoint_tail_clock_or_vocal_binding_invalid')
    if (type(donor) is not dict or type(donor.get('repeat')) is not int or donor['repeat'] not in (1,2)
            or not _ordered(donor.get('bar_offsets_frames'),frames)
            or donor['bar_offsets_frames'][0]!=0
            or len(donor['bar_offsets_frames'])!=(9 if donor['repeat']==1 else 5)):
        raise ValueError('endpoint_donor_reference_invalid')
    offsets=donor['bar_offsets_frames'];widths=sorted(b-a for a,b in zip(offsets,offsets[1:]))
    middle=len(widths)//2;median=(widths[middle-1]+widths[middle])/2
    counts=[b-a for a,b in zip(indices,indices[1:])]
    last=next((i for i in range(len(counts)-1,-1,-1) if counts[i]==meter),None)
    regular=None
    if last is not None:
        previous,entry=anchors[last:last+2]
        regular={'start_frame':previous,'end_frame':entry,'observed_beats':meter,
            'frames':entry-previous,'width_vs_donor_median_percent':100*((entry-previous)/median-1)}
    return {'last_complete_observed_interval':regular,'last_observed_downbeat_frame':anchors[-1],
        'last_observed_beat_frame':beats[-1],'last_five_interval_observed_beat_counts':counts[-5:],
        'nominal_meter':meter,'donor_median_bar_frames':median,
        'effective_eight_bar_bed_frames':offsets[-1]*donor['repeat'],
        'retained_terminal_partial_frames':frames-anchors[-1],
        'reference_is_not_a_selection_or_invented_anchor':True}


def measure(path,frames,window_start):
    """Hash every FLOAT32 PCM frame; retain only final60s bounded measurements."""
    hop=RATE//10;digest=hashlib.sha256();rows=[];position=0
    with sf.SoundFile(path) as stream:
        if (stream.samplerate,stream.channels,stream.frames)!=(RATE,2,frames):
            raise ValueError('endpoint_native_header_changed')
        while position<frames:
            count=min(hop,frames-position)
            if position<window_start:count=min(count,window_start-position)
            value=stream.read(count,dtype='float32',always_2d=True)
            if (value.shape!=(count,2) or not np.isfinite(value).all()
                    or np.max(np.abs(value),initial=0)>1e6):
                raise ValueError('endpoint_invalid_native_PCM_or_short_read')
            digest.update(np.asarray(value,dtype='<f4').tobytes(order='C'))
            if position>=window_start:
                squared=np.square(value,dtype=np.float64)
                rows.append({'start_frame':position,'end_frame':position+count,'frames':count,
                    'rms':float(np.sqrt(np.mean(squared))),
                    'sample_peak':float(np.max(np.abs(value))),
                    'per_channel_rms':np.sqrt(np.mean(squared,axis=0)).tolist(),
                    'per_channel_sample_peak':np.max(np.abs(value),axis=0).tolist(),
                    'per_channel_exact_zero_samples':np.count_nonzero(value==0,axis=0).tolist()})
            position+=count
        if stream.read(1,dtype='float32',always_2d=True).shape!=(0,2):
            raise ValueError('endpoint_unexpected_frames_after_EOF')
    if position!=frames or len(rows)>600:raise ValueError('endpoint_measurement_geometry_invalid')
    return {'full_original_PCM_sha256':digest.hexdigest(),'decoded_frames':position,
        'window_start_frame':window_start,'window_end_frame':frames,'bins':rows}


def probe(job_path,grid_path,tail_path,donor_path,work_root):
    job_path=Path(job_path);job,jid=read(job_path);grid,gid=read(grid_path)
    tail,tid=read(tail_path);donor,did=read(donor_path)
    if type(job) is not dict or type(job.get('inputs')) is not dict or set(job['inputs'])!=INPUT_ROLES:
        raise ValueError('endpoint_five_normalized_roles_required')
    paths={};identities={};frames=None
    for role in ROLES:
        row=job['inputs'][role]
        if (type(row) is not dict or set(row)!={'path','sha256'} or type(row['path']) is not str
                or type(row['sha256']) is not str or re.fullmatch('[0-9a-f]{64}',row['sha256']) is None):
            raise ValueError('endpoint_normalized_input_invalid')
        path=Path(row['path']);expected=job_path.parent.resolve(strict=True)/(role+'.wav')
        if path.is_symlink() or not path.is_file() or path.resolve(strict=True)!=expected:
            raise ValueError('endpoint_owned_normalized_file_required')
        current=identity(path)
        if current['sha256']!=row['sha256']:raise ValueError('endpoint_input_identity_mismatch')
        info=sf.info(path)
        if info.samplerate!=RATE or info.channels!=2 or not 2<=info.frames<=RATE*600:
            raise ValueError('endpoint_native_geometry_invalid')
        if frames is None:frames=info.frames
        if info.frames!=frames:raise ValueError('endpoint_equal_full_native_EOF_required')
        paths[role]=path;identities[role]=current
    reference=references(grid,tail,donor,source_sha256=identities['source']['sha256'],frames=frames)
    root=Path(work_root);root.mkdir(parents=True,mode=0o700,exist_ok=False)
    start=max(0,frames-60*RATE)
    measured={role:measure(path,frames,start) for role,path in paths.items()}
    if measured['vocals']['full_original_PCM_sha256']!=tail['original_vocal_stem_PCM_sha256']:
        raise ValueError('endpoint_full_vocal_PCM_identity_mismatch')
    for role,path in paths.items():
        if identity(path)!=identities[role]:raise ValueError('endpoint_input_changed_during_measurement')
    for path,expected in ((job_path,jid),(grid_path,gid),(tail_path,tid),(donor_path,did)):
        if identity(path)!=expected:raise ValueError('endpoint_reference_changed_during_measurement')
    report={'schema':'playlist24-native-tail-endpoint-measurements-v1','status':'endpoint_measurements_complete',
        'rate':RATE,'channels':2,'full_original_frames':frames,'window_start_frame':start,
        'window_end_frame':frames,'nominal_hop_frames':RATE//10,'maximum_bins_per_role':600,
        'input_identities':identities,'reference_identities':{'job':jid,'grid':gid,'tail':tid,'donor':did},
        'reference':reference,'roles':measured,'full_vocal_PCM_binding_verified':True,
        'whole_source_EOF_preserved_and_measured':True,'audio_exports':0,'model_calls':0,
        'provider_requests':0,'selection_or_trim_applied':False,'musical_acceptance':False,
        'limitations':['100ms energy and exact zero counts do not identify words or prove voice absence.',
            'A quiet whole partial can hide a louder beginning; bins retain that timing.',
            'Observed final beats may have incorrect phase; complete intervals remain model hypotheses.',
            'No inferred beat, chosen cue, cropped tail, gain change or render is published.']}
    save(root/'ENDPOINT-MEASUREMENTS.json',report)
    return report


def main():
    parser=argparse.ArgumentParser()
    for name in ('job','grid','tail','donor','work-root'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    try:
        probe(args.job,args.grid,args.tail,args.donor,args.work_root)
        print(json.dumps({'status':'endpoint_measurements_complete'}));return 0
    except Exception as error:
        print(json.dumps({'status':'endpoint_measurement_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
