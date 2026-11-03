"""One fixed-effect reference-gate pilot; no production policy activation."""
import argparse
import importlib.util
import json
import math
from pathlib import Path
import shutil

import numpy as np
import soundfile as sf


def load(name,path):
    loader=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(loader)
    loader.loader.exec_module(module)
    return module


HERE=Path(__file__).resolve().parent
D=load('reference_pilot_existing_outro',HERE.parent/'mvsep-outro-loop/runner.py')
R=load('reference_pilot_review',HERE/'reference_handoff.py')
RATE=44100
FIXED_EFFECT_PEAK=.025


def finite(value):
    return value if type(value) in (int,float) and math.isfinite(value) else None


def compact(report,cue_frame,rate=RATE):
    """Owned control projection: numeric observations without paths or meter text."""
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


def legacy(path,cues):
    """Keep old statuses and values as observations, never reactivate a gate."""
    result={}
    for name,frame in cues.items():
        try:
            row=compact(D.audit_intro_handoff(path,frame),frame)
            result[name]={'advisory':True,**row}
        except Exception as error:
            result[name]={'advisory':True,'observation':'unavailable',
                'exception_type':type(error).__name__,'cue_frame':frame}
    return result


def peak_ok(row):
    value=row.get('true_peak_dbfs')
    return type(value) in (int,float) and math.isfinite(value) and value<=-3.


def dependency_contract(old):
    """Check the installed source API before acquisition or any audio processing."""
    groups={'outro':(D,('dependencies','acquire','analyze_tail','select_tail_entry','assemble_outro',
                       'master_peak_copy','apply_uniform_output_gain','identity','pcm_hash','loudness',
                       'audit_intro_handoff')),
        'intro':(old,('write_json','download','pair_intro','fit_whoosh','match_intro_levels','join_pair')),
        'reference':(R,('review_outro',))}
    checked={group:{name:callable(getattr(module,name,None)) for name in names}
             for group,(module,names) in groups.items()}
    passed=all(value for group in checked.values() for value in group.values())
    return {'status':'passed_callable_contract' if passed else 'failed_callable_contract',
        'callables':checked,'before_acquisition_and_DSP':True,'musical_acceptance':False}


def run(root):
    analysis=root/'analysis';analysis.mkdir()
    spec,old=D.dependencies()
    contract=dependency_contract(old)
    with (analysis/'DEPENDENCY-CONTRACT.json').open('x',encoding='utf-8') as stream:
        json.dump(contract,stream,indent=2,sort_keys=True,allow_nan=False)
    if contract['status']!='passed_callable_contract':
        raise ValueError('pilot_dependency_callable_contract_failed')
    arrays,records=D.acquire(root,old,spec)
    source,drums,other,vocals=(arrays[key] for key in ('source','drums','other','vocals'))
    tail=D.analyze_tail(source,drums,other,vocals,RATE,
        observed_downbeats_frames=spec['tail_downbeat_frames'])
    old.write_json(analysis/'TAIL-MEASUREMENTS.json',tail)
    selection=D.select_tail_entry(tail,spec['intro_outro_bed_frames'])
    entry,previous=selection['entry_frame'],selection['previous_bar_frame']
    old.write_json(analysis/'SELECTION.json',selection)
    sweep_path=root/'inputs/sweep.wav'
    records['sweep']=old.download(spec['sweep']['url'],sweep_path,cap=1024**2,expected_bytes=299762)
    whoosh,sweep_rate=sf.read(sweep_path,dtype='float32',always_2d=True)
    if sweep_rate!=48000 or sf.info(sweep_path).subtype!='PCM_24':
        raise ValueError('pilot_sweep_native_geometry_changed')
    start,end=spec['donor_source_frames']
    bed,construction=old.pair_intro(drums[start:end],other[start:end],RATE,spec['donor_bar_offsets_frames'])
    final_bar=construction['final_bar_start_frame']
    intro_fx,intro_effect=old.fit_whoosh(whoosh,sweep_rate,len(bed),final_bar)
    cue=spec['cue_source_frame']
    bed,intro_fx,levels=old.match_intro_levels(bed,intro_fx,source[cue:cue+end-start],RATE,
                                            defer_output_headroom=True)
    repeat=spec['donor_bar_offsets_frames'][-1]
    if (construction.get('method')!='four_bar_phrase_repeated_twice'
            or repeat*2!=len(bed) or not np.array_equal(bed[:repeat],bed[repeat:])):
        raise ValueError('pilot_existing_four_plus_four_bed_changed')
    original_clocked,intro_join=old.join_pair(bed,intro_fx,source,other,cue,final_bar,26901)
    effect,effect_info=old.fit_whoosh(whoosh,sweep_rate,entry-previous,0)
    ending,ending_join=D.assemble_outro(source,vocals,bed.copy(),effect,RATE,
        entry_frame=entry,previous_bar_frame=previous,observed_downbeats_frames=spec['tail_downbeat_frames'],
        bed_bar_offsets_frames=spec['eight_bar_bed_offsets_frames'],end_fade_frames=4410)
    reviewed=R.review_outro(source,vocals,bed,ending,effect,RATE,
        entry_frame=entry,previous_bar_frame=previous,observed_downbeats_frames=spec['tail_downbeat_frames'],
        bed_bar_offsets_frames=spec['eight_bar_bed_offsets_frames'],end_fade_frames=4410)
    old.write_json(analysis/'REFERENCE-REVIEW.json',reviewed)
    if reviewed.get('accepted') is not True or reviewed.get('status')!='passed_reference_engineering_contract':
        raise ValueError('pilot_reference_contract_not_admitted')
    delta=len(bed)-cue
    edit_output,entry_output=previous+delta,entry+delta
    raw=np.concatenate((original_clocked[:len(bed)],ending[cue:]))
    if not np.array_equal(raw[:edit_output],original_clocked[:edit_output]):
        raise ValueError('pilot_intro_or_original_prefix_changed')
    if shutil.disk_usage(root).free<3*len(raw)*8+40*1024**2+256*1024**2:
        raise ValueError('pilot_mastering_disk_headroom_insufficient')
    raw_path=root/'unmastered-complete.wav'
    sf.write(raw_path,raw,RATE,subtype='FLOAT')
    raw_identity=D.identity(raw_path)
    cues={'intro':len(bed),'outro':entry_output}
    old.write_json(analysis/'LEGACY-RAW-ADVISORY.json',legacy(raw_path,cues))
    master=D.master_peak_copy(raw_path,root/'master',ceiling_dbfs=-3.,export_mp3=True,normalize_peak=True)
    safe_keys=('status','method','normalize_peak','applied_gain_linear','applied_gain_db',
        'true_peak_ceiling_dbfs','meter_guard_db','output_sha256','pcm_audit','input_levels',
        'wav_levels','mp3_levels','attempts','mp3_decoded_sample_peak','limiting_or_compression','lufs_normalization')
    safe_master={key:master[key] for key in safe_keys if key in master}
    old.write_json(analysis/'MASTER-MEASUREMENTS.json',safe_master)
    if (master.get('status')!='passed_engineering_peak_copy' or master.get('normalize_peak') is not True
            or master.get('limiting_or_compression') is not False or master.get('lufs_normalization') is not False
            or master.get('pcm_audit',{}).get('uniform_gain_equivalence') is not True
            or master['pcm_audit'].get('inserted_or_removed_frames')!=0):
        raise ValueError('pilot_mastering_contract_not_admitted')
    gain=master.get('applied_gain_linear')
    if type(gain) not in (int,float) or not math.isfinite(gain) or gain<=0:
        raise ValueError('pilot_master_gain_invalid')
    wav,mp3=Path(master['wav_path']),Path(master['mp3_path'])
    saved,rate=sf.read(wav,dtype='float32',always_2d=True)
    prefix=D.apply_uniform_output_gain(raw[:edit_output],gain,allow_boost=True)
    body=D.apply_uniform_output_gain(source[cue:previous],gain,allow_boost=True)
    audit={'sample_rate_hz':rate,'frames':len(saved),
        'prefix_gain_equivalence':bool(rate==RATE and saved.shape==raw.shape and np.array_equal(saved[:edit_output],prefix)),
        'body_gain_equivalence':bool(np.array_equal(saved[len(bed):edit_output],body)),
        'prefix_expected_PCM_sha256':D.pcm_hash(prefix),'prefix_saved_PCM_sha256':D.pcm_hash(saved[:edit_output]),
        'body_expected_PCM_sha256':D.pcm_hash(body),'body_saved_PCM_sha256':D.pcm_hash(saved[len(bed):edit_output]),
        'original_body_frames':previous-cue,'one_final_master_call':True}
    old.write_json(analysis/'SAVED-PCM-AUDIT.json',audit)
    if not audit['prefix_gain_equivalence'] or not audit['body_gain_equivalence']:
        raise ValueError('pilot_saved_prefix_or_body_gain_equivalence_failed')
    exports={}
    for name,path,key in (('full.wav',wav,'mastered.wav'),('full.mp3',mp3,'mastered.mp3')):
        header=sf.info(path)
        meter=D.loudness(path,header.duration)
        row={**D.identity(path),'frames':header.frames,'sample_rate_hz':header.samplerate,
             'channels':header.channels,'meter':meter}
        exports[name]=row
        old.write_json(analysis/('SAVED-'+name.upper().replace('.','-')+'-MEASUREMENTS.json'),row)
        if (header.samplerate!=RATE or header.channels!=2 or header.frames!=len(raw)
                or not peak_ok(meter) or row['sha256']!=master['output_sha256'][key]):
            raise ValueError('pilot_saved_file_identity_geometry_or_peak_failed')
    old.write_json(analysis/'LEGACY-SAVED-ADVISORY.json',legacy(wav,cues))
    if D.identity(raw_path)!=raw_identity:
        raise ValueError('pilot_raw_source_changed')
    for role in ('source','drums','other','vocals'):
        if D.identity(root/'inputs'/(role+'.mp3'))!=records[role]:
            raise ValueError('pilot_input_changed')
    D.dependencies()
    result={'schema':'fixed_effect_reference_handoff_pilot-v1','status':'rendered_reference_engineering_candidate',
        'inputs':records,'selection':selection,'fixed_effect_peak':FIXED_EFFECT_PEAK,
        'reference_policy':reviewed['policy'],'reference_review_identity':D.identity(analysis/'REFERENCE-REVIEW.json'),
        'source_frames':len(source),'output_frames':len(saved),'sample_rate_hz':RATE,
        'source_to_output_delta_frames':delta,'intro_output_frames':len(bed),'outro_entry_output_frame':entry_output,
        'bed_PCM_sha256':D.pcm_hash(bed),'construction':construction,'intro_join':intro_join,
        'intro_effect':intro_effect,'intro_levels':levels,'outro_join':ending_join,'effect':effect_info,
        'mastering':safe_master,'saved_PCM_audit':audit,'exports':exports,
        'one_final_master_call':True,'legacy_M_S_advisory_only':True,'old_gate_pass_claimed':False,
        'production_policy_activated':False,'musical_acceptance':False,'professional_qualified':False,
        'provenance':{'pilot_source':D.identity(Path(__file__)),'reference_source':D.identity(Path(R.__file__)),
                      'existing_outro_source':D.identity(Path(D.__file__))},
        'limitations':['This is one source-bound experimental engineering candidate, not professional listening acceptance.',
            'The fixed 0.025 rope effect is never selected or escalated to buy a pass.',
            'Old short-window M/S statuses remain unchanged advisory observations, including failures.',
            'Full-bar dry reference is a project heuristic; a quiet source can make its conservative floor weak.',
            'All saved vocal-component samples remain, without asserting pure vocals or verified lyrics.',
            'WAV has complete uniform-gain PCM evidence; MP3 is lossy and measured separately.']}
    pending=root/'verified-export-pending';pending.mkdir()
    for name,path in (('full.wav',wav),('full.mp3',mp3)):
        shutil.copyfile(path,pending/name)
        if D.identity(pending/name)!={key:exports[name][key] for key in ('bytes','sha256')}:
            raise ValueError('pilot_verified_export_copy_changed')
    old.write_json(pending/'RESULT.json',result)
    pending.rename(root/'export')
    return result


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--work-root',type=Path,required=True)
    args=parser.parse_args()
    root=args.work_root.absolute();root.mkdir(parents=True,exist_ok=False)
    try:
        result=run(root)
        print(json.dumps({'status':result['status'],'fixed_effect_peak':FIXED_EFFECT_PEAK,
                          'one_final_master_call':True,'musical_acceptance':False}));return 0
    except Exception as error:
        with (root/'PILOT-FAILED.json').open('x',encoding='utf-8') as stream:
            json.dump({'status':'pilot_failed','exception_type':type(error).__name__,
                       'musical_acceptance':False},stream)
        print(json.dumps({'status':'pilot_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':
    raise SystemExit(main())
