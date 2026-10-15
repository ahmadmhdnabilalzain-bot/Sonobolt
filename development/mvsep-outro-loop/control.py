"""Cloud-only observed loudness controls. No production policy/audio change."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import shutil

import numpy as np
import soundfile as sf

loader=importlib.util.spec_from_file_location('outro_control_reused_runner',Path(__file__).with_name('runner.py'))
D=importlib.util.module_from_spec(loader)
loader.loader.exec_module(D)
RATE=44100


def finite(value):
    return value if type(value) in (int,float) and math.isfinite(value) else None


def compact(report,cue_frame,rate=RATE):
    """Retain owned numeric observations, never the full meter or paths."""
    if type(cue_frame) is not int or cue_frame<1 or type(rate) is not int or rate<8000:
        raise ValueError('invalid_control_observation_clock')
    cue=cue_frame/rate
    rows={}
    for key,delta in (('momentary_lufs','momentary_delta_lu'),('short_term_lufs','short_term_delta_lu')):
        observed=report.get(key+'_observations',{})
        row={'delta_lu':finite(report.get(delta))}
        for side in ('before','after'):
            value=observed.get(side,{})
            timestamp=finite(value.get('time_seconds'))
            row[side]={'time_seconds':timestamp,'value_lufs':finite(value.get(key)),
                'offset_from_cue_seconds':timestamp-cue if timestamp is not None else None}
        rows[key]=row
    status=report.get('status')
    numeric=[row['delta_lu'] for row in rows.values()]
    numeric += [row[side][key] for row in rows.values() for side in ('before','after')
                for key in ('time_seconds','value_lufs')]
    return {'cue_frame':cue_frame,'cue_seconds':cue,'sample_rate_hz':rate,
        'observed_existing_policy_status':status if status in ('failed','passed_engineering_policy') else None,
        'existing_limit_lu':3.,'observations':rows,
        'complete_numeric_observations':all(x is not None for x in numeric),
        'method':'unchanged_audit_intro_handoff_M_before_vs_400ms_after_S_before_vs_3s_after',
        'diagnostic_only_no_new_acceptance':True}


def periodic_block(bed,start,stop,cue):
    """The same bed cycle at a declared absolute clock; no silence or gain."""
    D.pcm(bed)
    if any(type(x) is not int for x in (start,stop,cue)) or not 0<=start<stop or cue<0:
        raise ValueError('invalid_periodic_control_clock')
    return bed[(np.arange(start,stop,dtype=np.int64)-cue)%len(bed)]


def run(root):
    spec,old=D.dependencies()
    arrays,records=D.acquire(root,old,spec)
    source,drums,other,vocals=(arrays[key] for key in ('source','drums','other','vocals'))
    tail=D.analyze_tail(source,drums,other,vocals,RATE,
        observed_downbeats_frames=spec['tail_downbeat_frames'])
    selection=D.select_tail_entry(tail,spec['intro_outro_bed_frames'])
    entry,previous=selection['entry_frame'],selection['previous_bar_frame']
    sweep_path=root/'inputs/sweep.wav'
    records['sweep']=old.download(spec['sweep']['url'],sweep_path,cap=1024**2,expected_bytes=299762)
    whoosh,sweep_rate=sf.read(sweep_path,dtype='float32',always_2d=True)
    if sweep_rate!=48000 or sf.info(sweep_path).subtype!='PCM_24':
        raise ValueError('control_sweep_native_geometry_changed')
    start,end=spec['donor_source_frames']
    bed,construction=old.pair_intro(drums[start:end],other[start:end],RATE,spec['donor_bar_offsets_frames'])
    intro_fx,_=old.fit_whoosh(whoosh,sweep_rate,len(bed),construction['final_bar_start_frame'])
    cue=spec['cue_source_frame']
    bed,intro_fx,_=old.match_intro_levels(bed,intro_fx,source[cue:cue+end-start],RATE,
                                        defer_output_headroom=True)
    repeat=spec['donor_bar_offsets_frames'][-1]
    if (construction.get('method')!='four_bar_phrase_repeated_twice'
            or repeat*2!=len(bed) or not np.array_equal(bed[:repeat],bed[repeat:])):
        raise ValueError('control_requires_existing_identical_four_plus_four_bed')
    original_clocked,_=old.join_pair(bed,intro_fx,source,other,cue,
        construction['final_bar_start_frame'],26901)
    effect,effect_info=D.rising_whoosh_fill(whoosh,sweep_rate,RATE,entry-previous,peak=.4)
    ending,_=D.assemble_outro(source,vocals,bed.copy(),effect,RATE,entry_frame=entry,
        previous_bar_frame=previous,observed_downbeats_frames=spec['tail_downbeat_frames'],
        bed_bar_offsets_frames=spec['eight_bar_bed_offsets_frames'],end_fade_frames=4410)
    actual=np.concatenate((original_clocked[:len(bed)],ending[cue:]))
    delta=len(bed)-cue
    entry_output=entry+delta
    if not np.array_equal(actual[:previous+delta],original_clocked[:previous+delta]):
        raise ValueError('control_reconstruction_changed_original_prefix')
    required=(len(original_clocked)+2*len(actual))*8+256*1024**2
    if shutil.disk_usage(root).free<required:
        raise ValueError('control_scratch_disk_headroom_insufficient')
    paths={'original_on_output_clock':root/'control-original-output-clock.wav',
           'actual_join_fixed_max_fill':root/'control-actual-max-fill.wav',
           'periodic_bed_same_absolute_cue':root/'control-periodic-bed.wav',
           'original_native_clock':root/'source-decoded.wav'}
    sf.write(paths['original_on_output_clock'],original_clocked,RATE,subtype='FLOAT')
    sf.write(paths['actual_join_fixed_max_fill'],actual,RATE,subtype='FLOAT')
    with sf.SoundFile(paths['periodic_bed_same_absolute_cue'],'x',samplerate=RATE,
                      channels=2,subtype='FLOAT',format='WAV') as stream:
        for first in range(0,len(actual),4*RATE):
            stream.write(periodic_block(bed,first,min(first+4*RATE,len(actual)),entry_output))
    audio={}
    for name,path in paths.items():
        info=sf.info(path)
        if info.samplerate!=RATE or info.channels!=2:
            raise ValueError('control_saved_native_geometry_changed')
        audio[name]={**D.identity(path),'frames':info.frames,'sample_rate_hz':info.samplerate,'channels':info.channels}
    cases=[]
    def observe(label,audio_key,frame,source_frame=None):
        measured=compact(D.audit_intro_handoff(paths[audio_key],frame),frame)
        row={'control':label,'audio_identity_key':audio_key,'audio_identity':audio[audio_key],
             'original_source_downbeat_frame':source_frame,**measured}
        old.write_json(root/('CONTROL-OBSERVATION-%02d.json'%(len(cases)+1)),row)
        cases.append(row)
    observe('actual_fixed_max_fill_join','actual_join_fixed_max_fill',entry_output,entry)
    observe('accepted_bed_periodic_wrap_at_same_absolute_cue','periodic_bed_same_absolute_cue',entry_output)
    observe('accepted_intro_four_to_five_repeat','original_on_output_clock',repeat)
    anchors=spec['tail_downbeat_frames']
    index=anchors.index(entry)
    for ordinal,anchor in enumerate(anchors[max(0,index-3):index+1],1):
        observe('original_source_comparable_%02d_on_output_clock'%ordinal,
                'original_on_output_clock',anchor+delta,anchor)
    observe('original_source_same_event_on_native_clock','original_native_clock',entry,entry)
    for role in ('source','drums','other','vocals'):
        if D.identity(root/'inputs'/(role+'.mp3'))!=records[role]:
            raise ValueError('control_input_identity_changed')
    D.dependencies()
    result={'schema':'outro-loudness-boundary-controls-v1','status':'diagnostic_controls_measured',
        'inputs':records,'input_PCM_sha256':{key:D.pcm_hash(value) for key,value in arrays.items()},
        'bed':{'PCM_sha256':D.pcm_hash(bed),'frames':len(bed),'source_donor_frames':[start,end],
            'donor_bar_offsets_frames':spec['donor_bar_offsets_frames'],
            'eight_bar_offsets_frames':spec['eight_bar_bed_offsets_frames'],
            'production_intro_level_matching_reused':True,'identical_four_bar_halves':True,
            'pre_master_bed_reconstruction':True},
        'clock':{'source_entry_frame':entry,'source_previous_bar_frame':previous,
            'output_entry_frame':entry_output,'source_to_output_delta_frames':delta,
            'sample_rate_hz':RATE,'fixed_max_effect_peak':.4},
        'effect':effect_info,'selection':selection,'audio_identities':audio,'controls':cases,
        'mastering_calls':0,'production_policy_or_audio_changed':False,'musical_acceptance':False,
        'limitations':['All controls are observations, not an alternative acceptance rule.',
            'Existing3LU gate and2.5LU calibration margin remain unchanged.',
            'The canonical continuous meter samples roughly100ms ticks; offsets expose phase rather than searching for a favorable tick.',
            'M and S compare fixed windows with different delays, not sample discontinuities or professional listening.',
            'Periodic bed is a diagnostic repetition only; it is not a delivered edit or a claim of voice absence.',
            'No compression,limiting,music gain change,tempo change,source separation,API job or model acquisition.']}
    old.write_json(root/'CONTROL-MEASUREMENTS.json',result)
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    root=args.work_root.absolute()
    root.mkdir(parents=True,exist_ok=False)
    try:
        result=run(root)
        print(json.dumps({'status':result['status'],'controls':len(result['controls']),'mastering_calls':0}))
        return 0
    except Exception as error:
        with (root/'CONTROL-FAILED.json').open('x',encoding='utf-8') as stream:
            json.dump({'status':'control_failed','exception_type':type(error).__name__,
                'retained_control_count':len(list(root.glob('CONTROL-OBSERVATION-*.json')))},stream)
        print(json.dumps({'status':'control_failed','exception_type':type(error).__name__}))
        return 2


if __name__=='__main__':
    raise SystemExit(main())
