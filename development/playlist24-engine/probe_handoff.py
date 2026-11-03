"""Read-only saved-audio handoff diagnostic; no model, edit or acceptance."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
import re
from pathlib import Path
import tempfile
import time

ORDERS=(15,20)
RATE=44100


SCRATCH_NAMES=frozenset({
    'mp3-decoded.wav','phase-matched-two-bed-cycles.wav','original-source-recorded-global-gain.wav',
    'saved_WAV_outro_preceding_bar.wav','saved_WAV_outro_first_bed_bar.wav',
    'saved_MP3_outro_preceding_bar.wav','saved_MP3_outro_first_bed_bar.wav',
    'same_phase_dry_bed_preceding_bar.wav','same_phase_dry_bed_first_bar.wav',
    'original_source_preceding_bar.wav','original_source_first_entry_span.wav',
    'saved_WAV_intro_last_bar.wav','saved_WAV_body_first_bar.wav',
    'saved_vocal_preceding_bar.wav','saved_effect_preceding_bar.wav',
    'saved_vocal_first_entry_span.wav','original_dry_music_preceding_bar.wav',
})


def cleanup_probe_scratch(root):
    """Post-guard cleanup of fixed diagnostic WAVs only, including killed cases."""
    root=Path(root)
    if root.is_symlink():raise ValueError('handoff_cleanup_root_must_not_be_symlink')
    root=root.resolve(strict=True);targets=[];folders=[]
    for folder in root.glob('handoff-measurements-*'):
        if (folder.is_symlink() or not folder.is_dir() or folder.parent.resolve()!=root
                or not re.fullmatch(r'handoff-measurements-[A-Za-z0-9_]+',folder.name)):
            raise ValueError('handoff_cleanup_scratch_boundary_invalid')
        for path in folder.iterdir():
            if (path.name not in SCRATCH_NAMES or path.is_symlink() or not path.is_file()
                    or path.resolve(strict=True).parent!=folder.resolve(strict=True)):
                raise ValueError('handoff_cleanup_unexpected_scratch_file')
            targets.append(path)
        folders.append(folder)
    removed=[]
    for path in targets:
        if path.is_symlink() or path.resolve(strict=True).parent.parent!=root:
            raise ValueError('handoff_cleanup_scratch_changed')
        removed.append({'relative_path':str(path.relative_to(root)),'bytes':path.stat().st_size})
        path.unlink()
    for folder in folders:folder.rmdir()
    return removed


def identity(path):
    with Path(path).open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'bytes':Path(path).stat().st_size,'sha256':digest}


def save(path,value):
    with Path(path).open('x',encoding='utf8',newline='\n') as stream:
        json.dump(value,stream,indent=2,sort_keys=True,allow_nan=False);stream.write('\n')


def local(name):
    spec=importlib.util.spec_from_file_location('handoff_probe_'+name,Path(__file__).with_name(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module


def read(path):
    if Path(path).is_symlink() or not 2<=Path(path).stat().st_size<=4*1024**2:
        raise ValueError('handoff_report_size_or_type_invalid')
    value=json.loads(Path(path).read_bytes().decode('utf8'))
    if type(value) is not dict:raise ValueError('handoff_report_not_object')
    return value


def owned(root,relative):
    root=Path(root).resolve(strict=True);path=root/relative
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
        raise ValueError('handoff_input_not_owned_regular_file')
    return path


def finite(value):
    return value if type(value) in (int,float) and math.isfinite(value) else None


def meter_context(meter,cue_frame,rate=RATE):
    """Same continuous-meter observation times as the retained legacy advisory."""
    cue=cue_frame/rate
    result={'cue_frame':cue_frame,'cue_seconds':cue,'meter_method':meter.get('method'),
        'continuous_meter_source_sha256':meter.get('source_sha256'),
        'frames_near_cue':[row for row in meter['frames'] if cue-.5<=row['time_seconds']<=cue+3.2],
        'momentary_delta_lu':None,'short_term_delta_lu':None,
        'maximum_observation_distance_seconds':.12,'acceptance_decision':False}
    for key,delay,name in (('momentary_lufs',.4,'momentary'),('short_term_lufs',3.,'short_term')):
        before=[row for row in meter['frames'] if cue-.12<=row['time_seconds']<=cue and row[key] is not None]
        after=[row for row in meter['frames'] if cue+delay<=row['time_seconds']<=cue+delay+.12 and row[key] is not None]
        if before and after:
            result[name+'_observations']={'before':before[-1],'after':after[0]}
            result[name+'_delta_lu']=finite(after[0][key]-before[-1][key])
    return result


def reconstruct(arrays,recorded,grid,repo):
    """Run unchanged recorded producer helpers, refusing any changed identity."""
    import numpy as np
    from djai.intro_audio import apply_uniform_output_gain,source_drum_sweep
    from djai.intro_preparation import match_intro_levels
    G=local('runner');G.verify_reused_source(repo)
    I=G.load_adapter(repo,'mvsep-intro-loop');O=G.load_adapter(repo,'mvsep-outro-loop')
    source,drums,other,vocals=(arrays[name] for name in ('source','drums','other','vocals'))
    if G.select_vocal_cue(vocals,grid)!=recorded['cue'] or G.select_donor(drums,other,grid)!=recorded['donor']:
        raise ValueError('handoff_recorded_cue_or_donor_not_reproducible')
    donor=recorded['donor'];start,end=donor['source_start_frame'],donor['source_end_frame']
    base,construction=I.pair_intro(drums[start:end],other[start:end],RATE,donor['bar_offsets_frames'])
    if construction!=recorded['construction']:raise ValueError('handoff_construction_changed')
    final=construction['final_bar_start_frame'];cue=recorded['cue']['cue_source_frame']
    effect,effect_info=source_drum_sweep(drums[start:end],RATE,len(base),final)
    if effect_info!=recorded['effect']:raise ValueError('handoff_source_effect_changed')
    base,effect,levels=match_intro_levels(base,effect,source[cue:cue+len(base)],RATE,defer_output_headroom=True)
    if levels!=recorded['levels'] or O.pcm_hash(base)!=recorded['outro_join']['bed_PCM_sha256']:
        raise ValueError('handoff_exact_recorded_matched_bed_not_reproduced')
    if cue<len(base)-final:raise ValueError('handoff_short_pickup_not_in_bounded_probe')
    prefix,junction=I.join_pair(base,effect,source,other,cue,final,max(round(.1*RATE),recorded['cue']['pickup_frames']))
    if junction!=recorded['junction']:raise ValueError('handoff_original_intro_not_reproduced')
    selected=recorded['outro_selection'];entry,previous=(selected[key] for key in ('entry_frame','previous_bar_frame'))
    width=entry-previous
    tail_effect,tail_effect_info=source_drum_sweep(drums[start:end],RATE,width,0)
    if tail_effect_info!=recorded['outro_effect']:raise ValueError('handoff_tail_effect_changed')
    offsets=donor['bar_offsets_frames']
    if donor['repeat']==2:offsets=offsets+[offsets[-1]+x for x in offsets[1:]]
    raw_source,join=O.assemble_outro(source,vocals,base,tail_effect,RATE,entry_frame=entry,
        previous_bar_frame=previous,observed_downbeats_frames=grid['downbeat_frames'][-13:],
        bed_bar_offsets_frames=offsets,end_fade_frames=selected['end_fade_frames'])
    if join!=recorded['outro_join']:raise ValueError('handoff_original_outro_not_reproduced')
    raw=np.concatenate((prefix[:len(base)],raw_source[cue:]))
    if len(raw)!=recorded['output_frames']:raise ValueError('handoff_original_output_clock_changed')
    gain=recorded['mastering']['applied_gain_linear']
    mastered=apply_uniform_output_gain(raw,gain,allow_boost=True)
    output_entry=len(base)+entry-cue
    return {'base':base,'tail_effect':tail_effect,'raw_source':raw_source,'mastered':mastered,
        'offsets':offsets,'entry':entry,'previous':previous,'output_entry':output_entry,
        'global_gain':gain,'bed_PCM_sha256':O.pcm_hash(base),'arrays':arrays}


def span_summary(value,folder,name):
    """Whole-span energy plus EBU integrated loudness, never a gain policy."""
    import numpy as np
    import soundfile as sf
    from djai.quality import loudness
    if not len(value) or not np.isfinite(value).all():raise ValueError('handoff_measurement_span_invalid')
    result={'frames':len(value),'duration_seconds':len(value)/RATE,
        'stereo_RMS':float(np.sqrt(np.mean(np.square(value,dtype=np.float64)))),
        'sample_peak':float(np.max(np.abs(value)))}
    path=folder/(name+'.wav');sf.write(path,value,RATE,subtype='FLOAT')
    try:
        meter=loudness(path,len(value)/RATE)
        result['EBU']={key:meter.get(key) if key=='status' else finite(meter.get(key))
            for key in ('status','integrated_lufs','true_peak_dbfs','loudness_range_lu')}
    except Exception as error:
        result['EBU']={'status':'unavailable','exception_type':type(error).__name__}
    return result


def probe_case(artifact_root,expected_sources,media_root,baseline_root,work_root,*,order):
    started=time.monotonic();root=Path(work_root).absolute();phase='admission';removed=[]
    if type(order) is not int or order not in ORDERS:raise ValueError('handoff_probe_order_invalid')
    if any(os.environ.get(key) for key in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')):
        raise ValueError('handoff_probe_credentials_forbidden')
    if root.is_symlink() or any(root.resolve().is_relative_to(Path(value).resolve(strict=True))
            for value in (artifact_root,media_root,baseline_root)):
        raise ValueError('handoff_probe_output_inside_inputs')
    pins=read(expected_sources);rows=pins.get('files',[])
    if (pins.get('schema')!='playlist24-original-source-pins-v1' or len(rows)!=30
            or [row.get('order') for row in rows]!=list(range(1,31))):raise ValueError('handoff_original_pins_invalid')
    case=Path('_temp/playlist24-rendered')/f'{order:02}'/'render'
    report_path=owned(baseline_root,case/'export/RESULT.json');recorded=read(report_path)
    grid_path=owned(baseline_root,case/'GRID.json');grid=read(grid_path)
    donor_path=owned(baseline_root,case/'DONOR.json');cue_path=owned(baseline_root,case/'CUE.json')
    if read(donor_path)!=recorded['donor'] or read(cue_path)!=recorded['cue']:
        raise ValueError('handoff_compact_metadata_disagrees')
    media={name:owned(media_root,Path(f'{order:02}')/name) for name in ('full.wav','full.mp3','RESULT.json')}
    if identity(media['RESULT.json'])!=identity(report_path):raise ValueError('handoff_media_report_identity_invalid')
    for name in ('full.wav','full.mp3'):
        if identity(media[name])!={key:recorded['exports'][name][key] for key in ('bytes','sha256')}:
            raise ValueError('handoff_saved_export_identity_invalid')
    if (recorded.get('status')!='rendered_engineering_candidate' or recorded.get('sample_rate_hz')!=RATE
            or recorded.get('single_uniform_gain_no_compression') is not True
            or recorded.get('mastering',{}).get('limiting_or_compression') is not False
            or recorded['mastering'].get('lufs_normalization') is not False):
        raise ValueError('handoff_original_candidate_policy_invalid')
    metadata_paths={'recorded_result':report_path,'grid':grid_path,'donor':donor_path,'cue':cue_path,
        'original_source_pins':Path(expected_sources)}
    metadata_identities={name:identity(path) for name,path in metadata_paths.items()}
    media_identities={name:identity(path) for name,path in media.items()}
    root.mkdir(parents=True,exist_ok=False,mode=0o700)
    B=local('batch_render');result=None
    def remaining():
        if time.monotonic()-started>=600:raise ValueError('handoff_shared_allowance_exhausted')
    try:
        import numpy as np
        import soundfile as sf
        import shutil
        from djai.intro_audio import apply_uniform_output_gain
        from djai.quality import temporal_loudness
        if shutil.disk_usage(root).free<3*1024**3:raise ValueError('handoff_scratch_headroom_insufficient')
        L,N,G=(local(name) for name in ('launch','normalize','runner'));repo=Path(__file__).resolve().parents[2]
        code_paths={'probe_handoff.py':Path(__file__),'runner.py':Path(G.__file__),
            'normalize.py':Path(N.__file__),'launch.py':Path(L.__file__),
            'batch_render.py':Path(B.__file__),'SOURCE.json':Path(__file__).with_name('SOURCE.json')}
        code_identities={name:identity(path) for name,path in code_paths.items()}
        original=rows[order-1]
        manifest,recovery=L.restore_saved_stems(artifact_root,root/'analysis',order=order,
            expected_source_sha256=original['sha256'],expected_source_bytes=original['bytes'])
        normalized=N.normalize(manifest,root/'analysis/common');remaining();phase='source_identity'
        job=read(root/'analysis/common/PRIVATE-RENDER-JOB.json')
        paths={role:Path(row['path']) for role,row in job['inputs'].items()}
        before={role:identity(path) for role,path in paths.items()}
        if before!=recorded['inputs'] or before['source']['sha256']!=grid['source_sha256']:
            raise ValueError('handoff_original_normalized_roles_not_exact')
        arrays={role:G.validate_pcm(sf.read(path,dtype='float32',always_2d=True)[0]) for role,path in paths.items()}
        if any(sf.info(path).samplerate!=RATE or len(value)!=recorded['source_frames']
                for role,path in paths.items() for value in (arrays[role],)):
            raise ValueError('handoff_native_source_clock_invalid')
        if normalized['common_frames']!=recorded['source_frames']:raise ValueError('handoff_normalized_frames_changed')
        remaining();phase='exact_reconstruction';components=reconstruct(arrays,recorded,grid,repo);remaining()
        with tempfile.TemporaryDirectory(prefix='handoff-measurements-',dir=root) as temporary:
            scratch=Path(temporary)
            saved,rate=sf.read(media['full.wav'],dtype='float32',always_2d=True)
            if rate!=RATE or not np.array_equal(saved,components['mastered']):
                raise ValueError('handoff_saved_WAV_not_exact_reconstruction_under_recorded_uniform_gain')
            mp3=G.decode(media['full.mp3'],scratch/'mp3-decoded.wav')
            if mp3.shape!=saved.shape:raise ValueError('handoff_saved_MP3_native_clock_differs')
            gain=components['global_gain'];base=components['base'];offsets=components['offsets']
            entry,previous,outentry=(components[name] for name in ('entry','previous','output_entry'))
            width=entry-previous;cue=recorded['cue']['cue_source_frame'];bedframes=len(base)
            cue_index=grid['downbeat_frames'].index(cue)
            body_bar_width=grid['downbeat_frames'][cue_index+1]-cue
            gain_pcm=lambda value:apply_uniform_output_gain(value,gain,allow_boost=True)
            # Only clock context is added before two unchanged cycles. Their
            # actual wrap is aligned to the saved output meter's 100-ms phase.
            padding=(outentry-bedframes)%(RATE//10)
            dry=np.concatenate((np.zeros((padding,2),np.float32),gain_pcm(base),gain_pcm(base)))
            dry_path=scratch/'phase-matched-two-bed-cycles.wav';sf.write(dry_path,dry,RATE,subtype='FLOAT')
            dry_entry=padding+bedframes
            source_path=scratch/'original-source-recorded-global-gain.wav'
            sf.write(source_path,gain_pcm(arrays['source']),RATE,subtype='FLOAT')
            save(root/'RECONSTRUCTION.json',{'order':order,'recorded_bed_PCM_sha256':components['bed_PCM_sha256'],
                'saved_WAV_entire_PCM_exact_under_recorded_uniform_gain':True,
                'saved_MP3_native_frame_clock_exact':True,'source_frames':recorded['source_frames'],
                'output_frames':len(saved),'source_entry_frame':entry,'source_previous_bar_frame':previous,
                'output_entry_frame':outentry,'recorded_global_gain_linear':gain,
                'dry_cycle_frames':bedframes,'dry_reference_clock_padding_frames':padding,
                'musical_acceptance':False})
            phase='continuous_meters';contexts={}
            for name,path,frames,boundary in (
                    ('saved_WAV',media['full.wav'],len(saved),outentry),
                    ('saved_MP3',media['full.mp3'],len(mp3),outentry),
                    ('same_phase_dry_bed_wrap',dry_path,len(dry),dry_entry),
                    ('original_source_at_same_entry',source_path,len(arrays['source']),entry)):
                meter=temporal_loudness(path,frames/RATE);remaining()
                contexts[name]={'outro':meter_context(meter,boundary)}
                if name in ('saved_WAV','saved_MP3'):contexts[name]['intro']=meter_context(meter,bedframes)
            save(root/'CONTINUOUS-CONTEXTS.json',contexts)
            phase='whole_bar_context';spans={}
            for name,value in (
                    ('saved_WAV_outro_preceding_bar',saved[outentry-width:outentry]),
                    ('saved_WAV_outro_first_bed_bar',saved[outentry:outentry+offsets[1]]),
                    ('saved_MP3_outro_preceding_bar',mp3[outentry-width:outentry]),
                    ('saved_MP3_outro_first_bed_bar',mp3[outentry:outentry+offsets[1]]),
                    ('same_phase_dry_bed_preceding_bar',dry[dry_entry-width:dry_entry]),
                    ('same_phase_dry_bed_first_bar',dry[dry_entry:dry_entry+offsets[1]]),
                    ('original_source_preceding_bar',gain_pcm(arrays['source'][previous:entry])),
                    ('original_source_first_entry_span',gain_pcm(arrays['source'][entry:min(len(arrays['source']),entry+offsets[1])])),
                    ('saved_WAV_intro_last_bar',saved[recorded['construction']['final_bar_start_frame']:bedframes]),
                    ('saved_WAV_body_first_bar',saved[bedframes:bedframes+body_bar_width]),
                    ('saved_vocal_preceding_bar',gain_pcm(arrays['vocals'][previous:entry])),
                    ('saved_effect_preceding_bar',gain_pcm(components['tail_effect'])),
                    ('saved_vocal_first_entry_span',gain_pcm(arrays['vocals'][entry:min(len(arrays['source']),entry+offsets[1])])),
                    ('original_dry_music_preceding_bar',gain_pcm((arrays['source'][previous:entry].astype(np.float64)
                        -arrays['vocals'][previous:entry].astype(np.float64)).astype(np.float32)))):
                spans[name]=span_summary(value,scratch,name);remaining()
            save(root/'WHOLE-BAR-CONTEXTS.json',spans)
            phase='final_identities'
            if any(identity(path)!=before[role] for role,path in paths.items()):raise ValueError('handoff_source_changed_during_probe')
            if (any(identity(path)!=media_identities[name] for name,path in media.items())
                    or any(identity(path)!=metadata_identities[name] for name,path in metadata_paths.items())
                    or any(identity(path)!=code_identities[name] for name,path in code_paths.items())):
                raise ValueError('handoff_saved_media_or_metadata_or_code_changed_during_probe')
            G.verify_reused_source(repo);remaining()
            result={'schema':'playlist24-phase-matched-handoff-diagnostic-v1','status':'handoff_measurements_complete',
                'order':order,'recorded_result_identity':identity(report_path),'saved_media_identities':{name:identity(path) for name,path in media.items()},
                'normalized_input_identities':before,'metadata_identities':metadata_identities,
                'source_code_identities':code_identities,'source_frames':recorded['source_frames'],'output_frames':len(saved),'rate':RATE,
                'matched_bed_PCM_sha256':components['bed_PCM_sha256'],'recorded_bed_identity_exact':True,
                'saved_WAV_entire_PCM_exact_under_recorded_uniform_gain':True,'saved_MP3_native_frame_clock_exact':True,
                'original_body_and_vocal_source_components_unchanged':True,'recorded_global_gain_linear':gain,
                'measurement_native_frame_widths':{'source_transition_bar':width,'first_generated_bed_bar':offsets[1],
                    'last_generated_intro_bar':bedframes-recorded['construction']['final_bar_start_frame'],
                    'first_body_observed_source_bar':body_bar_width},
                'source_entry_frame':entry,'source_transition_start_frame':previous,'output_entry_frame':outentry,
                'dry_reference':{'unchanged_cycles':2,'cycle_frames':bedframes,'leading_clock_alignment_zero_frames':padding,
                    'wrap_frame':dry_entry,'meter_100ms_phase_matches_saved_entry':dry_entry%(RATE//10)==outentry%(RATE//10),
                    'source_bed_PCM_sha256':components['bed_PCM_sha256'],'reference_uses_recorded_global_gain':True},
                'continuous_meter_contexts':contexts,'whole_bar_contexts':spans,
                'retained_original_advisory':{name:{key:row.get(key) for key in ('status','momentary_delta_lu','short_term_delta_lu','maximum_boundary_delta_lu')}
                    for name,row in recorded['handoffs'].items()},
                'model_calls':0,'provider_requests':0,'audio_exports':0,'edited_audio':False,
                'musical_acceptance':False,'professional_qualified':False,
                'limits':['Measurements diagnose level and transient context; they do not decide professional smoothness.',
                    'The unchanged dry-bed wrap is a source-derived comparator, not a clean ground-truth mix.',
                    'Continuous EBU windows are 400ms/3s with approximately100ms rounded logs; whole-bar scans reset their meter.',
                    'MP3 is lossy; only native frame-clock identity is asserted, not equality with WAV PCM.',
                    'The original failed advisory statuses are retained and not converted into passes.']}
    except Exception as error:
        result={'schema':'playlist24-phase-matched-handoff-diagnostic-v1','status':'handoff_measurements_failed',
            'order':order,'failed_phase':phase,'exception_type':type(error).__name__,
            'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    finally:
        try:removed=B.cleanup_owned_intermediates(root)
        except Exception:
            result={'schema':'playlist24-phase-matched-handoff-diagnostic-v1','status':'handoff_measurements_failed',
                'order':order,'failed_phase':'cleanup','exception_type':'CleanupFailure',
                'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    if time.monotonic()-started>=600:
        result={'schema':'playlist24-phase-matched-handoff-diagnostic-v1','status':'handoff_measurements_failed',
            'order':order,'failed_phase':'shared_deadline','exception_type':'DeadlineExceeded',
            'private_exception_content_copied':False,'musical_acceptance':False,'professional_qualified':False}
    result.update(elapsed_seconds=time.monotonic()-started,removed_replayable_intermediates=removed)
    save(root/'HANDOFF-PROBE-RESULT.json',result);return result


def main():
    parser=argparse.ArgumentParser()
    for name in ('artifact-root','expected-sources','media-root','baseline-root','work-root'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--order',type=int,choices=ORDERS,required=True);args=parser.parse_args()
    try:
        result=probe_case(args.artifact_root,args.expected_sources,args.media_root,args.baseline_root,args.work_root,order=args.order)
        print(json.dumps({'status':result['status'],'order':args.order}));return 0 if result['status']=='handoff_measurements_complete' else 2
    except Exception as error:
        print(json.dumps({'status':'handoff_measurements_failed','exception_type':type(error).__name__}));return 2


if __name__=='__main__':raise SystemExit(main())
