"""Five explicit generated-bed gain trials; no automatic musical winner."""
import argparse
import copy
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

import numpy as np
import soundfile as sf
import batch_render as B
import runner as R

TRIALS = (('baseline', None), ('plus-1_5', 1.5), ('plus-3', 3.), ('plus-4_5', 4.5), ('plus-6', 6.))
MAX_AUDIO_BYTES = 512 * 1024**2


def require(ok, code):
    if not ok:
        raise ValueError(code)


def read(path):
    require(Path(path).is_file() and not Path(path).is_symlink(), 'regular_metadata_required')
    return json.loads(Path(path).read_text(encoding='utf8'))


def recheck(before):
    require(all(not Path(p).is_symlink() and R.identity(Path(p)) == expected for p, expected in before.items()), 'input_changed')


def execute(job, render):
    repo = Path(__file__).resolve().parents[2]
    command = [sys.executable, '-B', str(repo/'scripts/run_guarded_check.py'), '--minimum-launch-mib', '1536', '--',
        sys.executable, '-B', str(repo/'development/playlist24-engine/runner.py'), '--job', str(job), '--work-root', str(render),
        '--review-policy', 'reference_engineering', '--tail-policy', 'terminal_endpoint', '--grid-policy', 'local_observed']
    return subprocess.run(command, cwd=repo, check=False).returncode


def verify(render, n, p, gain_db, source_path):
    q = read(render/'export/RESULT.json'); rate = 44100; frames = n['common_frames']
    require(q['status']=='rendered_engineering_candidate' and q['review_policy']=='reference_engineering'
        and q['tail_policy']=='terminal_endpoint' and q['grid_policy']=='local_observed', 'profile_refused')
    require(not any(k in q for k in ('labelled_entry','labelled_outro')) and q['single_uniform_gain_no_compression'] is True
        and q['musical_acceptance'] is q['professional_audio_review_passed'] is False, 'claim_or_mode_changed')
    require(q['source_frames']==frames and q['sample_rate_hz']==rate and q['inputs']=={
        role:n['files'][role]['output_identity'] for role in ('source','drums','bass','other','vocals')}, 'saved_source_binding')
    require(read(render/'GRID.json')==read(render/'OUTRO-GRID.json')==p['grid'], 'saved_clock_changed')
    clock=q['outro_clock']
    require(clock['intro_grid_unchanged'] is True and clock['events_composited_or_projected'] is False
        and clock['rhythm_identity']==p['identities']['outro_rhythm'] and clock['intro_rhythm_identity']==p['identities']['rhythm']
        and clock['grid_identity']==R.identity(render/'OUTRO-GRID.json'), 'separate_clock_changed')
    cue, donor, construction = q['cue'],q['donor'],q['construction']
    require(all(cue[k]==p['prior_cue'][k] for k in ('cue_source_frame','onset_frame','pickup_frames','previous_bar_frame'))
        and cue['earlier_voice_guard']['status']=='no_earlier_sustained_activity_found'
        and cue['one_bar_pickup_available'] is True and cue['word_onset_verified'] is False, 'pickup_changed')
    require(all(donor[k]==p['prior_donor'][k] for k in ('source_start_frame','source_end_frame','bar_offsets_frames','repeat')), 'donor_changed')
    offsets=donor['bar_offsets_frames']; count=8 if donor['repeat']==1 else 4
    require(donor['repeat'] in (1,2) and len(offsets)==count+1 and offsets[0]==0
        and offsets[-1]==donor['source_end_frame']-donor['source_start_frame'] and all(type(v) is int for v in offsets)
        and all(b>a for a,b in zip(offsets,offsets[1:]))
        and all(donor['source_start_frame']+v in p['grid']['downbeat_frames'] for v in offsets), 'donor_geometry')
    bars=offsets if count==8 else offsets+[offsets[-1]+v for v in offsets[1:]]
    intro, finalbar = construction['intro_frames'], construction['final_bar_start_frame']; j=q['junction']
    require(len(bars)==9 and bars[-1]==intro and finalbar==bars[-2]
        and construction['selected_source_bar_offsets_frames']==offsets
        and all(construction[k]==p['prior_construction'][k] for k in ('intro_frames','final_bar_start_frame')), 'intro_changed')
    require(j['cue_output_frame']==intro and j['source_cue_frame']==cue['cue_source_frame'] and j['inserted_gap_frames']==0
        and j['original_mix_pickup_separate_from_two_stem_base'] is j['base_before_final_bar_sample_identity'] is True
        and j['trimmed_preroll_frames']==0 and j['post_cue_PCM_identity_before_uniform_gain'] is True
        and j['source_body_PCM_sha256']==j['joined_body_PCM_sha256'], 'pickup_PCM_proof')
    onset=intro-cue['pickup_frames']; melody=j['melody_entry']
    require(0<cue['pickup_frames']==cue['cue_source_frame']-cue['onset_frame'] and finalbar<=onset<intro
        and j['source_preroll_start_frame']<=cue['onset_frame']
        and j['preroll_start_output_frame']+j['source_pickup_head_fade_frames']<=onset
        and melody['protected_tail_frames']>=cue['pickup_frames']
        and melody['fade_frames']<=j['preroll_frames']-cue['pickup_frames'] and melody['melody_gain_end']==1., 'pickup_preservation')
    selection,join,reference=q['outro_selection'],q['outro_join'],q['reference_handoff']
    entry,previous,sourcecue=selection['entry_frame'],selection['previous_bar_frame'],cue['cue_source_frame']
    require(all(selection[k]==p['prior_tail_selection'][k] for k in ('entry_frame','previous_bar_frame'))
        and 0<=sourcecue<previous<entry<frames<=entry+intro and selection['complete_original_tail_fits_bed'] is True
        and selection['explicit_diagnostic_override'] is False and selection['policy']=='ending_pulse_terminal_endpoint_v2'
        and type(selection['policy_version']) is int and selection['policy_version']==2, 'ending_changed')
    require(q['output_frames']==intro+entry+intro-sourcecue and q['original_body_verified_frames']==previous-sourcecue
        and join['original_prefix_PCM_identity'] is True and join['vocal_component_gain_before_global']==1.
        and join['vocal_component_frames_preserved']==frames-previous and join['vocal_overlap_outro_frames']==frames-entry
        and join['inserted_gap_frames']==0 and join['outro_contains_intro_pickup'] is False
        and join['bed_bar_widths_frames']==[b-a for a,b in zip(bars,bars[1:])], 'EOF_or_vocal_changed')
    require(reference['accepted'] is True and reference['status']=='passed_reference_engineering_contract'
        and reference['policy']=='source_bound_observed_grid_handoff_v1_candidate'
        and reference['preservation']['whole_reference']['matched'] is True
        and reference['preservation']['vocal_component_gain_before_global']==1.
        and reference['preservation']['vocal_component_retained_through_source_frame']==frames
        and reference['preservation']['end_fade_start_frame']>=frames
        and reference['prebar_energy']['passed'] is reference['inputs_unchanged'] is True
        and reference['clock']['bed_bar_offsets_frames']==bars and reference['clock']['source_frames']==frames
        and reference['musical_acceptance'] is reference['professional_qualified'] is False, 'independent_reference_refused')
    if gain_db is None:
        require('generated_outro_gain' not in q and 'generated_outro_gain' not in reference, 'baseline_option_present')
    else:
        g=q['generated_outro_gain']; require(g==reference['generated_outro_gain'] and g['policy']=='generated_outro_copy_gain_v1'
            and g['gain_db']==gain_db and g['gain_linear']==10**(gain_db/20)
            and g['exact_stereo_linked_transform'] is True and g['source_body_gain_before_global']==1.
            and g['saved_vocal_gain_before_global']==1. and g['intro_bed_and_FX_modified'] is False
            and g['one_final_uniform_master_required'] is True and g['automatic_selection'] is False
            and g['original_bed_identity']==reference['identities']['original_bed']
            and g['gained_bed_identity']==reference['identities']['bed'], 'gain_reference_refused')
    master=q['mastering']; gain=master['applied_gain_linear']; audit=master['pcm_audit']
    require(master['limiting_or_compression'] is master['lufs_normalization'] is False
        and type(gain) in (int,float) and math.isfinite(gain) and gain>0
        and audit['status']=='passed_uniform_gain_equivalence' and audit['uniform_gain_equivalence'] is True
        and audit['expected_gained_float32_pcm_sha256']==audit['saved_float32_pcm_sha256'] and audit['inserted_or_removed_frames']==0
        and audit['frames']==q['output_frames'] and audit['sample_rate_hz']==rate and audit['channels']==2
        and audit['gain_linear']==gain, 'master_proof_refused')
    for name in ('full.wav','full.mp3'):
        path=render/'export'/name; peak=q['exports'][name]['meter']['true_peak_dbfs']
        require(not path.is_symlink() and R.identity(path)=={k:q['exports'][name][k] for k in ('bytes','sha256')}
            and type(peak) in (int,float) and math.isfinite(peak) and peak<=-3., 'export_or_peak_refused')
    require(audit['output_file_sha256']==q['exports']['full.wav']['sha256'], 'saved_audit_binding')
    with sf.SoundFile(source_path) as source, sf.SoundFile(render/'export/full.wav') as saved:
        require(len(saved)==q['output_frames'] and saved.samplerate==rate and saved.channels==2, 'saved_geometry')
        source.seek(sourcecue);saved.seek(intro)
        for offset in range(0,previous-sourcecue,65536):
            size=min(65536,previous-sourcecue-offset)
            expected=(source.read(size,dtype='float32',always_2d=True).astype('float64')*gain).astype('float32')
            require(np.array_equal(expected,saved.read(size,dtype='float32',always_2d=True)), 'body_PCM_changed')
    return q


def collect(render, root, label, q):
    sources=[render/'export'/name for name in ('full.wav','full.mp3')]
    require(all(p.is_file() and not p.is_symlink() and p.resolve().parent==(render/'export').resolve() for p in sources), 'owned_export_required')
    for path in sources:
        require(R.identity(path)=={k:q['exports'][path.name][k] for k in ('bytes','sha256')}, 'publication_source_changed')
    pending=root/'pending'/label;pending.mkdir(parents=True)
    for path in sources:
        os.link(path,pending/path.name)
        require(R.identity(pending/path.name)==R.identity(path), 'publication_link_changed')
    destination=root/'verified-audio'/label;destination.parent.mkdir(exist_ok=True);pending.rename(destination)
    return {str(destination/name):{k:q['exports'][name][k] for k in ('bytes','sha256')} for name in ('full.wav','full.mp3')}


def pilot(job_path, normalization_path, preflight_path, work_root):
    require(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')), 'credential_free_pilot_required')
    job_path,normalization_path,preflight_path,work_root=map(Path,(job_path,normalization_path,preflight_path,work_root))
    require(not work_root.exists(), 'fresh_pilot_root_required');job,n,p=map(read,(job_path,normalization_path,preflight_path))
    require(set(job)=={'inputs','rhythm','outro_rhythm'} and p['order']==5 and n['order']==5
        and set(n['files'])=={'source','drums','bass','other','vocals','guitar','piano'}, 'prepared_profile_required')
    common=normalization_path.parent
    before={str(path):R.identity(path) for path in [job_path,normalization_path,preflight_path]}
    for role,row in n['files'].items():
        path=common/(role+'.wav');require(R.identity(path)==row['output_identity'] and not path.is_symlink(), 'common_role_changed')
        before[str(path)]=row['output_identity']
    for role,row in job['inputs'].items():
        require(Path(row['path']).resolve()==(common/(role+'.wav')).resolve() and row['sha256']==n['files'][role]['output_identity']['sha256'], 'job_binding_changed')
    for role in ('rhythm','outro_rhythm'):
        require(job[role]['sha256']==p['identities'][role]['sha256'], 'saved_clock_binding')
        before[job[role]['path']]=p['identities'][role]
    before.update({row['path']:{k:row[k] for k in ('bytes','sha256')} for row in p['source_readback']})
    recheck(before);work_root.mkdir();records=[];published={};baseline=None;fatal=None
    try:
        for label,gain_db in TRIALS:
            case=work_root/'trials'/label;case.mkdir(parents=True);trial_job=copy.deepcopy(job)
            if gain_db is not None:trial_job['generated_outro_gain']={'policy':'generated_outro_copy_gain_v1','gain_db':gain_db}
            R.save_json(case/'JOB.json',trial_job);started=time.monotonic();q=None
            row={'trial':label,'gain_db':gain_db,'baseline_omits_option':gain_db is None,'status':'refused','musical_acceptance':False,'professional_audio_review_passed':False}
            try:
                recheck(before);require(shutil.disk_usage(work_root).free>=3*1024**3, 'three_GiB_disk_admission')
                row['guard_exit_code']=execute(case/'JOB.json',case/'render')
                require(row['guard_exit_code']==0, 'original_render_guard_refused')
                q=verify(case/'render',n,p,gain_db,common/'source.wav');recheck(before)
                if baseline is not None:
                    require(all(q[k]==baseline[k] for k in ('cue','donor','construction','effect','outro_effect','levels','outro_selection','output_frames')), 'non_bed_arrangement_changed')
                    require(q['generated_outro_gain']['original_bed_identity']==baseline['reference_handoff']['identities']['bed'], 'original_bed_changed')
                size=sum(q['exports'][name]['bytes'] for name in ('full.wav','full.mp3'))
                require(sum(v['bytes'] for v in published.values())+size<=MAX_AUDIO_BYTES, 'audio_retention_bound')
                relative=0. if gain_db is None else None if baseline is None else 20*math.log10(q['mastering']['applied_gain_linear']/baseline['mastering']['applied_gain_linear'])
                row.update(status='candidate_validated',result_identity=R.identity(case/'render/export/RESULT.json'),
                    exports=q['exports'],master_gain_linear=q['mastering']['applied_gain_linear'],
                    whole_body_gain_change_vs_baseline_db=relative,wet_M_S_advisories=q['handoffs'],
                    generated_copy_reference=q.get('generated_outro_gain'),reference_accepted=True,
                    body_PCM_independently_rechecked=True,source_voice_before_master_unchanged=True)
            except Exception as error:
                row['failure_type']=type(error).__name__
                safe={'original_render_guard_refused','independent_reference_refused','export_or_peak_refused','body_PCM_changed',
                    'three_GiB_disk_admission','non_bed_arrangement_changed','original_bed_changed','audio_retention_bound'}
                row['driver_reason_code']=error.args[0] if type(error) is ValueError and len(error.args)==1 and type(error.args[0]) is str and error.args[0] in safe else None
                # Original structured refusal/reference evidence stays in the trial directory.
            finally:
                row['elapsed_seconds']=round(time.monotonic()-started,6)
                try:row['cleanup_removed']=B.cleanup_owned_intermediates(case)
                except Exception as error:row.update(status='refused_cleanup',cleanup_failure_type=type(error).__name__)
                if row['status']=='candidate_validated':
                    try:
                        recheck(before)
                        paths=collect(case/'render',work_root,label,q);published.update(paths)
                        row.update(status='saved_engineering_candidate',published_files=paths)
                        if gain_db is None:baseline=q
                    except Exception as error:row.update(status='refused_publication',failure_type=type(error).__name__)
                reference_path=case/'render/REFERENCE-HANDOFF.json'
                if reference_path.is_file() and not reference_path.is_symlink():row['reference_evidence_identity']=R.identity(reference_path)
                row['elapsed_seconds']=round(time.monotonic()-started,6)
                R.save_json(case/'TRIAL-RESULT.json',row);records.append(row)
                recheck(before);recheck(published)
        recheck(before);recheck(published)
    except Exception as error:fatal=type(error).__name__
    for label,gain_db in TRIALS:
        if not any(row['trial']==label for row in records):
            records.append({'trial':label,'gain_db':gain_db,'status':'not_attempted_after_integrity_failure',
                'musical_acceptance':False,'professional_audio_review_passed':False})
    result={'schema':'generated_outro_gain_pilot_v1','status':'completed' if len(records)==5 and all(r['status']=='saved_engineering_candidate' for r in records) and fatal is None else 'completed_with_refusals',
        'order':5,'source':p['source'],'input_identities':before,'trials':records,'fatal_failure_type':fatal,
        'verified_audio_ready':fatal is None and bool(published),'verified_audio':published,'automatic_gain_selection':False,'selected_gain':None,
        'new_models_or_providers':False,'after_third_chorus_candidate':False,'musical_acceptance':False,'professional_audio_review_passed':False,
        'limitations':['Bed-copy gain is not a musical loudness target.','Final uniform mastering may attenuate the entire body; relative gain is reported, not optimized.',
            'Retained clocks and sustained-vocal cues remain estimates.','Full EOF is separate from after-third-chorus requirements.','No additional drum/low-band perceptual measurement or listening acceptance is claimed.']}
    R.save_json(work_root/'GAIN-PILOT-RESULT.json',result)
    return result


def main(argv=None):
    parser=argparse.ArgumentParser()
    for name in ('job','normalization','preflight','work-root'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args(argv);result=pilot(args.job,args.normalization,args.preflight,args.work_root)
    return 0 if result['status']=='completed' else 2


if __name__=='__main__':
    raise SystemExit(main())
