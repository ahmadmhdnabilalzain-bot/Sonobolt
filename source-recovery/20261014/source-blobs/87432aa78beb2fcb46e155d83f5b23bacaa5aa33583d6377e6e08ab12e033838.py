"""One fresh learned producer69 guard; root alone invokes; no model calibration claim."""
import argparse, base64, hashlib, io, json, os, stat, subprocess, sys, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path('/workspaces/djai-engine')
HERE=Path('/tmp/djai-learned-producer-union-fdf3034248a341579291006e1867b33f')
SELF=Path('/tmp/dispatch_learned_producer_union_once_fdf3034248a341579291006e1867b33f.py')
ARCHIVE=Path('/tmp/learned-producer-union-source-fdf3034248a341579291006e1867b33f.zip')
ATTEMPT='fdf3034248a341579291006e1867b33f'
LOCAL_PACKET_PREFIX='.runtime/automatic-learned-producer-union-preparation/packet/'
EXPECTED_BOOT='c5befbc5-e5d2-4eb7-9c17-5b8dcab3da4d'
FREEZE_BYTES=99535
FREEZE_SHA='a9b972b24e6aca0a2e1f18c289e0a42ce57889ba86737c8d597a4bcdba43050b'
MANIFEST_BYTES=16466
MANIFEST_SHA='eb5c8777d65b510284776c56b424d4569a3a47dac05231bd790f9701bf9233d1'
ARCHIVE_BYTES=481964
ARCHIVE_SHA='1698dae2a710b581b7bd575e7918ae0e0f360562f3261abe3de02999c8eed10b'
GUARD_BYTES=5784
GUARD_SHA='3146e682020242b902e00ae056c8ca3ebfbe9c9d1d1d46bfbb404b5731d0e3fd'
RUBBERBAND_SHA='b3e2bc683416a46bee11133816ee656c1e8aa18397bfc3611bc64776c4f973bf'
ZIP_NAMES=['COMMAND-MANIFEST.json', 'SOURCE-FREEZE.json', 'pytest.ini', 'src/djai/__init__.py', 'src/djai/__main__.py', 'src/djai/activation_max.py', 'src/djai/audio.py', 'src/djai/audio_text_similarity.py', 'src/djai/automatic_analysis.py', 'src/djai/basic_pitch_model.py', 'src/djai/basic_pitch_notes.py', 'src/djai/basic_pitch_worker.py', 'src/djai/batch.py', 'src/djai/beat_frontend_worker.py', 'src/djai/cache.py', 'src/djai/candidate_comparison.py', 'src/djai/candidate_proposals.py', 'src/djai/candidates.py', 'src/djai/chunks.py', 'src/djai/clap_model.py', 'src/djai/clap_worker.py', 'src/djai/cli.py', 'src/djai/contracts.py', 'src/djai/ct2_lyric_output.py', 'src/djai/cue_observations.py', 'src/djai/cut_boundaries.py', 'src/djai/deck.py', 'src/djai/deck_filter.py', 'src/djai/dedicated_voice_activity.py', 'src/djai/demo.py', 'src/djai/downbeat_constraints.py', 'src/djai/duration.py', 'src/djai/effects.py', 'src/djai/engine.py', 'src/djai/evaluation.py', 'src/djai/evaluation_uncertainty.py', 'src/djai/fast_lyric_model.py', 'src/djai/features.py', 'src/djai/filter_sweep.py', 'src/djai/fusion.py', 'src/djai/harmony.py', 'src/djai/htdemucs_model.py', 'src/djai/htdemucs_worker.py', 'src/djai/instrument_evaluation.py', 'src/djai/instrument_profile.py', 'src/djai/instrument_thresholds.py', 'src/djai/jobs.py', 'src/djai/loop_regions.py', 'src/djai/lyric_comparison_summary.py', 'src/djai/lyric_model.py', 'src/djai/lyric_recurrence.py', 'src/djai/lyrics.py', 'src/djai/lyrics_policy_diagnostic_worker.py', 'src/djai/lyrics_worker.py', 'src/djai/mix_controller.py', 'src/djai/mix_execution.py', 'src/djai/mix_gui.py', 'src/djai/mix_instructions.py', 'src/djai/mix_job.py', 'src/djai/mix_job_worker.py', 'src/djai/mix_request.py', 'src/djai/models.py', 'src/djai/music_reference.py', 'src/djai/note_evaluation.py', 'src/djai/optional_branches.py', 'src/djai/passage_activity.py', 'src/djai/passages.py', 'src/djai/performance_contract.py', 'src/djai/pitch.py', 'src/djai/pitch_distribution.py', 'src/djai/pitch_evaluation.py', 'src/djai/pitch_expression.py', 'src/djai/pitch_tracking.py', 'src/djai/pitch_worker.py', 'src/djai/prepared_set/__init__.py', 'src/djai/prepared_set/authority.py', 'src/djai/prepared_set/clock_plan.py', 'src/djai/prepared_set/component_deck.py', 'src/djai/prepared_set/decision_authority.py', 'src/djai/prepared_set/generated_intro.py', 'src/djai/prepared_set/intro_contract.py', 'src/djai/prepared_set/natural_admission.py', 'src/djai/prepared_set/natural_clock.py', 'src/djai/prepared_set/natural_contract.py', 'src/djai/prepared_set/natural_execution.py', 'src/djai/prepared_set/natural_learned_observation.py', 'src/djai/prepared_set/natural_methods.json', 'src/djai/prepared_set/natural_producer.py', 'src/djai/prepared_set/natural_program.py', 'src/djai/prepared_set/natural_render_contract.py', 'src/djai/prepared_set/natural_roles.py', 'src/djai/prepared_set/prepared_entry.py', 'src/djai/prepared_set/render_set.py', 'src/djai/prepared_set/set_clock.py', 'src/djai/prepared_set/tempo_clock.py', 'src/djai/prepared_set/word_clock.py', 'src/djai/pulse_cycles.py', 'src/djai/pulse_lattice.py', 'src/djai/pyin_exact.py', 'src/djai/pyin_frontend.py', 'src/djai/quality.py', 'src/djai/render.py', 'src/djai/render_audit.py', 'src/djai/repetition.py', 'src/djai/report.py', 'src/djai/resources.py', 'src/djai/rhythm_worker.py', 'src/djai/scheduled_render.py', 'src/djai/semantic.py', 'src/djai/semantic_chunks.py', 'src/djai/separation.py', 'src/djai/set_planner.py', 'src/djai/set_render.py', 'src/djai/sound_tags.py', 'src/djai/source_activity.py', 'src/djai/source_pitch.py', 'src/djai/stem_model.py', 'src/djai/stems_worker.py', 'src/djai/structure.py', 'src/djai/structure_evaluation.py', 'src/djai/structure_features.py', 'src/djai/structure_model.py', 'src/djai/structure_worker.py', 'src/djai/tag_model.py', 'src/djai/tag_model_cnn14.py', 'src/djai/technique_controls.py', 'src/djai/technique_selection.py', 'src/djai/text_evaluation.py', 'src/djai/timing.py', 'src/djai/transition.py', 'src/djai/turbo_int8_model.py', 'src/djai/turbo_lyric_model.py', 'src/djai/turbo_probe_worker.py', 'src/djai/veracity_activity_worker.py', 'src/djai/veracity_model.py', 'src/djai/veracity_network.py', 'src/djai/veracity_probe_worker.py', 'src/djai/veracity_streaming.py', 'src/djai/vocal_worker.py', 'src/djai/voice_activity_query.py', 'src/djai/word_execution.py', 'src/djai/word_overlap.py', 'src/djai/worker_publication.py', 'tests/controlled_sources.py', 'tests/test_analysis_obligation_queue.py', 'tests/test_automatic_analysis.py', 'tests/test_learned_rhythm_bridge.py', 'tests/test_natural_default_refusal.py', 'tests/test_natural_execution.py', 'tests/test_natural_learned_observation.py', 'tests/test_natural_learned_producer.py', 'tests/test_pulse_lattice.py']
EXPECTED_CASES=[{'classname': 'tests.test_automatic_analysis', 'name': 'test_all_installed_branches_serially_reuse_dependencies_and_remain_partial'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_missing_sound_model_skips_lyrics_without_download_or_losing_baseline'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_failed_stems_prevent_hidden_duplicate_separation_for_sections'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_bad_source_bound_artifact_is_not_attached[source]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_bad_source_bound_artifact_is_not_attached[timeline]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_bad_source_bound_artifact_is_not_attached[model]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_bad_source_bound_artifact_is_not_attached[outside]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_bad_source_bound_artifact_is_not_attached[persisted]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_changed_model_is_not_attached'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_original_mutation_aborts_with_durable_failed_record'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_low_optional_headroom_is_explicit_and_never_becomes_instrumental'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_job_resource_violation_prevents_baseline[255.0-64.0]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_job_resource_violation_prevents_baseline[4096.0-3073.0]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_shared_fairness_reserves_later_tracks_and_rendering'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_baseline_cannot_consume_render_reserve_then_claim_deliverable_map'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_invalid_remaining_tracks_fails_before_expensive_work'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_outer_supervisor_stop_is_not_converted_to_optional_success'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_local_adapter_registry_calls_only_installed_functions'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_existing_base_lyric_default_is_not_promoted_by_larger_name'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_one_shot_supervisor_stop_is_fatal_even_if_condition_later_clears'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_unavailable_resource_observation_after_registry_is_fatal'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_changed_then_restored_source_cannot_turn_observed_mutation_into_success'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_admission_headroom_is_rechecked_after_checkpoint_verification'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_later_attachment_cannot_mutate_earlier_completed_artifact'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_orchestrator_identity_is_rechecked_before_map_publication'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_final_manifest_write_cannot_publish_mutated_identity[map]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_final_manifest_write_cannot_publish_mutated_identity[source]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_final_manifest_write_cannot_publish_mutated_identity[orchestrator]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_final_manifest_write_cannot_publish_mutated_identity[manifest]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_last_registry_callback_cannot_mutate_orchestrator_then_publish_map'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_local_selection_records_fixed_verified_asset_files'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_last_registry_callback_cannot_mutate_earlier_selected_model_asset'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_shared_worker_fatal_type_is_not_swallowed_by_adapter'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_adapter_refuses_launch_without_shared_worker_failure_schema'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_final_map_identity_reads_cannot_consume_reserved_render_time'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_linked_supervised_original_mutation_invalidates_unchanged_derived_artifact[worker]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_linked_supervised_original_mutation_invalidates_unchanged_derived_artifact[journal]'}, {'classname': 'tests.test_automatic_analysis', 'name': 'test_secondary_failed_journal_write_does_not_mask_primary_source_fatal'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q1_deferred_first_stems_is_revisited_without_worker_replay'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q2_pool_reserves_other_startups_and_charges_only_actual_time'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q3_discovery_and_final_resource_callbacks_consume_original_grant'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q4_dependency_terminal_failures_and_deferred_prerequisites_are_distinct'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q5_insufficient_pool_is_finite_explicit_and_launches_no_partial_obligation'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q6_fatal_worker_failure_is_never_retried_or_converted_to_partial_success'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q7_late_second_map_observer_cannot_change_first_original_source'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q8_both_obligation_sets_settle_before_any_final_map_is_published'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q9_genuine_create_mix_retains_both_closures_before_planning'}, {'classname': 'tests.test_analysis_obligation_queue', 'name': 'test_q10_duplicate_uploads_remain_distinct_and_last_write_cannot_reset_deadline'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_learned_rhythm_adds_one_obligation_without_reordering_original_seven'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_adapter_uses_full_source_worker_and_original_grant'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_unadmitted_rhythm_never_launches_and_preserves_baseline[missing]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_unadmitted_rhythm_never_launches_and_preserves_baseline[memory]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_unadmitted_rhythm_never_launches_and_preserves_baseline[time]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_beat_registry_integrity_failure_is_fatal_before_any_worker'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_attached_model_observation_leaves_baseline_and_its_cycles_unchanged'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_rhythm_attachment_refuses_wrong_identity_or_promoted_score[source]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_rhythm_attachment_refuses_wrong_identity_or_promoted_score[checkpoint]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_rhythm_attachment_refuses_wrong_identity_or_promoted_score[timeline]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_rhythm_attachment_refuses_wrong_identity_or_promoted_score[probability]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_source_mutation_still_aborts_the_eight_branch_job'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_full_source_worker_uses_engine_two_threads_and_refuses_late_same_byte_replacement[False]'}, {'classname': 'tests.test_learned_rhythm_bridge', 'name': 'test_full_source_worker_uses_engine_two_threads_and_refuses_late_same_byte_replacement[True]'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_exact_learned_artifact_runtime_retained_without_quality_promotion'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_missing_learned_observation_does_not_adopt_primary_baseline'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_changed_report_or_source_cannot_reuse_original_learned_artifact[report_prediction]'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_changed_report_or_source_cannot_reuse_original_learned_artifact[source_identity]'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_original_runtime_row_cannot_be_omitted'}, {'classname': 'tests.test_natural_learned_observation', 'name': 'test_same_byte_foreign_artifact_owner_is_refused_and_preserved'}, {'classname': 'tests.test_natural_learned_producer', 'name': 'test_genuine_producer_uses_bound_learned_window_and_one_residual_call_per_source'}]

def parents(path):
    result = []
    for node in [path, *path.parents]:
        item = node.lstat()
        assert stat.S_ISDIR(item.st_mode) and node.resolve(strict=True) == node
        result.append((str(node), item.st_dev, item.st_ino, item.st_mode))
    return result

def read(path, size, digest, *, decode=True):
    ancestry = parents(path.parent)
    first = path.lstat()
    assert stat.S_ISREG(first.st_mode) and first.st_nlink == 1
    assert path.resolve(strict=True) == path
    fields = lambda item: (item.st_dev, item.st_ino, item.st_mode, item.st_nlink,
                           item.st_size, item.st_mtime_ns, item.st_ctime_ns)
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == fields(first)
        body = stream.read(size + 1)
        assert fields(os.fstat(stream.fileno())) == fields(first)
    assert fields(path.lstat()) == fields(first) and parents(path.parent) == ancestry
    assert (len(body), hashlib.sha256(body).hexdigest()) == (size, digest)
    return json.loads(body) if decode else body

def physical(path):
    item = path.lstat()
    return (item.st_dev,item.st_ino,item.st_mode,item.st_nlink,
            item.st_size,item.st_mtime_ns,item.st_ctime_ns,parents(path.parent))

def fields(s):
    return (s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)

def hold(path, size, digest):
    original = physical(path)
    raw = read(path, size, digest, decode=False)
    assert physical(path) == original
    return (original, raw, size, digest)

def capture(path, limit):
    """Hold a newly produced metadata leaf before its first body read."""
    original = physical(path)
    assert stat.S_ISREG(original[2]) and original[3] == 1 and original[4] <= limit
    with path.open('rb') as stream:
        assert fields(os.fstat(stream.fileno())) == original[:-1]
        raw = stream.read(limit + 1)
        assert fields(os.fstat(stream.fileno())) == original[:-1]
    assert physical(path) == original and len(raw) == original[4]
    return (original, raw, len(raw), hashlib.sha256(raw).hexdigest())

def prove(held):
    for path, (original, raw, size, digest) in held.items():
        assert physical(path) == original
        assert read(path, size, digest, decode=False) == raw
        assert physical(path) == original

def publish(path, raw, *, completion=False):
    """Preserve copy failures; retract only an owned failed completion publication."""
    ancestry = parents(path.parent)
    first = None
    try:
        with path.open('xb') as stream:
            first = fields(os.fstat(stream.fileno()))
            assert stat.S_ISREG(first[2]) and first[3] == 1
            assert fields(path.lstat()) == first and parents(path.parent) == ancestry
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            last = fields(os.fstat(stream.fileno()))
            assert last[:4] == first[:4] and last[4] == len(raw)
            assert fields(path.lstat()) == last and parents(path.parent) == ancestry
        assert fields(path.lstat()) == last
        retained = hold(path, len(raw), hashlib.sha256(raw).hexdigest())
        assert retained[0][:-1] == last and retained[0][-1] == ancestry
        return retained
    except BaseException as primary:
        if completion and first is not None:
            try:
                if parents(path.parent) == ancestry and fields(path.lstat())[:4] == first[:4]:
                    path.unlink()
            except BaseException as secondary:
                primary.add_note('Completion original-owner cleanup also failed: '+repr(secondary))
        raise

def encode(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n').encode()

def members(base, prefix):
    return sorted(p.relative_to(base).as_posix() for p in (base/prefix).rglob('*.py'))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==SELF
    python=ROOT/'.venv/bin/python'; executable=python.resolve(strict=True)
    assert Path(sys.executable).resolve()==executable
    assert args.archive==ARCHIVE
    held={SELF:hold(SELF,args.operator_bytes,args.operator_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    def safe(base,name):
        p=PurePosixPath(name)
        assert not p.is_absolute() and p.as_posix()==name and '..' not in p.parts and '\\' not in name
        return base/name
    payload={}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        assert z.namelist()==ZIP_NAMES and len(ZIP_NAMES)==152 and len(set(ZIP_NAMES))==152
        assert z.testzip() is None
        raw=z.read('SOURCE-FREEZE.json');assert (len(raw),hashlib.sha256(raw).hexdigest())==(FREEZE_BYTES,FREEZE_SHA)
        freeze=json.loads(raw)
        assert freeze['schema']=='finite-natural-source-freeze-v1'
        assert len(freeze['owned_files'])==150 and len(freeze['canonical_external_files'])==295
        candidate=[]
        for row in freeze['owned_files']:
            assert row['path'].startswith(LOCAL_PACKET_PREFIX)
            name=row['path'][len(LOCAL_PACKET_PREFIX):];safe(HERE,name)
            candidate.append({**row,'path':name})
        rows=candidate+[{'path':'SOURCE-FREEZE.json','bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
                        {'path':'COMMAND-MANIFEST.json','bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA}]
        assert len({r['path'] for r in rows})==152 and set(z.namelist())=={r['path'] for r in rows}
        assert sum(r['bytes'] for r in rows)<=16*1024**2
        for row in rows:
            name=row['path'];info=z.getinfo(name)
            assert not info.flag_bits&1 and not info.is_dir() and not stat.S_ISLNK(info.external_attr>>16)
            assert Path(name).suffix in ('.py','.json') or name=='pytest.ini'
            assert 0<=row['bytes']<=4*1024**2 and info.file_size==row['bytes']
            body=z.read(info);assert (len(body),hashlib.sha256(body).hexdigest())==(row['bytes'],row['sha256'])
            payload[name]=body
    plan=json.loads(payload['COMMAND-MANIFEST.json'])
    assert plan['schema']=='learned-producer-sixty-nine-command-v1' and plan['candidate_root']==str(HERE)
    assert plan['expected_cases']==EXPECTED_CASES and len(EXPECTED_CASES)==69
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert plan['maximum_final_renders']==0 and plan['maximum_create_mix_calls']==1 and plan['maximum_optional_model_calls']==0
    assert plan['canonical_activation'] is False and plan['natural_calibration_or_acceptance'] is False
    for row in freeze['canonical_external_files']:
        assert row['path'] in freeze['production_members']+freeze['permanent_test_members']+freeze['script_members']
        path=safe(ROOT,row['path']);held[path]=hold(path,row['bytes'],row['sha256'])
    guard=ROOT/'.runtime/run_guarded_check_tmp.py';held[guard]=hold(guard,GUARD_BYTES,GUARD_SHA)
    # Current admission has no old TMP artifact/model-output prerequisite.
    # These versions are observations; full third-party package bytes are not claimed.
    import importlib.metadata, shutil
    bootpath=Path('/proc/sys/kernel/random/boot_id')
    boot=bootpath.read_text(encoding='ascii').strip();assert boot==EXPECTED_BOOT
    runtime={'schema':'learned-producer-sixty-nine-runtime-admission-v1','boot_id':boot,
             'python_requested':str(python),'python_resolved':str(executable),'python_version':sys.version,
             'packages':[],'tools':[],'third_party_full_code_inventory_claimed':False,'model_calls':0}
    proof=capture(executable,32*1024**2);held[executable]=proof
    runtime['python_reference']={'path':str(executable),'bytes':proof[2],'sha256':proof[3],'physical':proof[0]}
    for name in ('pytest','psutil','numpy','scipy','soundfile','librosa','numba','llvmlite','audioread'):
        distribution=importlib.metadata.distribution(name)
        metadata_paths=[Path(distribution.locate_file(item)) for item in distribution.files or []
                        if str(item).endswith('.dist-info/METADATA')]
        assert len(metadata_paths)==1
        path=metadata_paths[0].resolve(strict=True);proof=capture(path,4*1024**2);held[path]=proof
        runtime['packages'].append({'name':name,'version':distribution.version,
            'metadata_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3],'physical':proof[0]}})
    # Match candidate audio.executable's Linux PATH fallback and the fixed
    # native timemap backend. No executable/version/model is called here.
    selected_tools={}
    for name in ('ffmpeg','ffprobe','rubberband'):
        selected=shutil.which(name);assert selected is not None
        path=Path(selected).resolve(strict=True);assert path==Path('/usr/bin')/name
        proof=capture(path,8*1024**2);held[path]=proof;selected_tools[name]=(selected,path)
        if name=='rubberband':assert proof[3]==RUBBERBAND_SHA
        runtime['tools'].append({'name':name,'selected':selected,'path':str(path),'bytes':proof[2],'sha256':proof[3],'physical':proof[0]})
    def originals():
        assert members(ROOT,'src/djai')==freeze['production_members'] and len(freeze['production_members'])==116
        assert members(ROOT,'tests')==freeze['permanent_test_members'] and len(freeze['permanent_test_members'])==126
        assert members(ROOT,'scripts')==freeze['script_members'] and len(freeze['script_members'])==53
        assert python.resolve(strict=True)==executable and bootpath.read_text(encoding='ascii').strip()==boot
        assert all(shutil.which(name)==selected and Path(selected).resolve(strict=True)==path
                   for name,(selected,path) in selected_tools.items())
        prove(held)
    originals()
    assert HERE.parent==Path('/tmp') and not os.path.lexists(HERE)
    before=parents(HERE.parent);HERE.mkdir(exist_ok=False);owner=parents(HERE)
    generated={}
    for name,raw in payload.items():
        target=safe(HERE,name);target.parent.mkdir(parents=True,exist_ok=True)
        generated[target]=publish(target,raw)
    runroot=HERE/'execution';runroot.mkdir(exist_ok=False);runowner=parents(runroot)
    temporary=HERE/'temporary';temporary.mkdir(exist_ok=False);tempowner=parents(temporary)
    generated[runroot/'RESERVATION.json']=publish(runroot/'RESERVATION.json',encode({'attempt':ATTEMPT,'root_only':True,'no_jobs_asserted':args.no_jobs_asserted}))
    generated[runroot/'RUNTIME.json']=publish(runroot/'RUNTIME.json',encode(runtime))
    candidate_sources=sorted(r['path'] for r in candidate if r['path'].startswith('src/djai/') and r['path'].endswith('.py'))
    candidate_tests=sorted(r['path'] for r in candidate if r['path'].startswith('tests/') and r['path'].endswith('.py'))
    assert len(candidate_sources)==139 and len(candidate_tests)==9
    def final():
        assert parents(HERE)==owner and parents(HERE.parent)==before and parents(runroot)==runowner and parents(temporary)==tempowner
        assert members(HERE,'src/djai')==candidate_sources and members(HERE,'tests')==candidate_tests
        originals();prove(generated)
    child=[str(python),'-B','-m','pytest','-q','-vv','-c',str(HERE/'pytest.ini'),'--rootdir='+str(HERE),
           str(HERE/'tests/test_automatic_analysis.py'),str(HERE/'tests/test_analysis_obligation_queue.py'),str(HERE/'tests/test_learned_rhythm_bridge.py'),str(HERE/'tests/test_natural_learned_observation.py'),str(HERE/'tests/test_natural_learned_producer.py'),
           '--import-mode=prepend','-p','no:cacheprovider','--basetemp='+str(HERE/'pytest-temp'),'--junitxml='+str(HERE/'tests.xml')]
    command=[str(python),'-I','-B',str(guard),'--minimum-launch-mib','1536','--wait-headroom-seconds','0','--',*child]
    assert plan['child_argv']==child and plan['guard_argv']==command
    assert not os.path.lexists(HERE/'pytest-temp') and not os.path.lexists(HERE/'tests.xml')
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert plan['environment']=={'OMP_NUM_THREADS':'2','MKL_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2',
        'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1','PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1',
        'PYTHONPATH':str(HERE/'src'),'TMPDIR':str(temporary)}
    generated[runroot/'DISPATCH.json']=publish(runroot/'DISPATCH.json',encode({'schema':'learned-producer-sixty-nine-dispatch-v1',
        'status':'prepared_before_guard','command':command,'limits':plan['limits'],'environment':plan['environment'],
        'root_no_jobs_asserted':args.no_jobs_asserted,'boot_id':boot,
        'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
        'command_manifest_reference':{'path':str(HERE/'COMMAND-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
        'source_archive_reference':{'path':str(ARCHIVE),'bytes':ARCHIVE_BYTES,'sha256':ARCHIVE_SHA},'qualification_claimed':False}))
    final()
    with (runroot/'guard-parent-stdout.txt').open('xb') as output,(runroot/'guard-parent-stderr.txt').open('xb') as error:
        oo=fields(os.fstat(output.fileno()));eo=fields(os.fstat(error.fileno()))
        assert oo==fields((runroot/'guard-parent-stdout.txt').lstat()) and eo==fields((runroot/'guard-parent-stderr.txt').lstat())
        final()
        completed=subprocess.run(command,cwd=ROOT,env=environment,stdin=subprocess.DEVNULL,stdout=output,stderr=error)
        output.flush();error.flush();os.fsync(output.fileno());os.fsync(error.fileno())
        of=fields(os.fstat(output.fileno()));ef=fields(os.fstat(error.fileno()));assert of[:4]==oo[:4] and ef[:4]==eo[:4]
        for path,stamp in ((runroot/'guard-parent-stdout.txt',of),(runroot/'guard-parent-stderr.txt',ef)):
            proof=capture(path,4*1024**2);assert proof[0][:-1]==stamp;generated[path]=proof
        assert fields(os.fstat(output.fileno()))==of and fields(os.fstat(error.fileno()))==ef
    final()
    source_post={'canonical_external_rows':295,'candidate_rows':150,'canonical_source_count':116,
                 'canonical_test_count':126,'canonical_script_count':53,'candidate_source_count':139,'errors':[]}
    terminalpath=runroot/'TERMINAL.json'
    generated[terminalpath]=publish(terminalpath,encode({'schema':'learned-producer-sixty-nine-terminal-v1','status':'closed_guard_returned',
        'returncode':completed.returncode,'source_postflight':source_post,'qualification_claimed':False,'case_counts_not_inferred':True}),completion=True)
    try:
        final()
        parent_lines=generated[runroot/'guard-parent-stdout.txt'][1].decode('utf-8',errors='strict').splitlines()
        assert len(parent_lines)==1
        result_path=Path(parent_lines[0]);assert result_path.name=='result.json' and result_path.is_absolute()
        assert result_path.parent.parent==Path('/tmp/djai-guarded-verification')
        assert result_path.parent.name.startswith('guarded-') and len(result_path.parent.name)==40
        metadata={};observations=[];omissions=[]
        def retain_metadata(path,name):
            assert name not in metadata and len(metadata)<63
            proof=capture(path,4*1024**2)
            if path in generated:assert proof==generated[path], 'Previously retained original metadata owner changed.'
            else:generated[path]=proof
            metadata[name]=proof[1]
            observations.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},'original_physical':proof[0]})
        def optional(path,name):
            if os.path.lexists(path):retain_metadata(path,name)
            else:omissions.append({'path':str(path),'reason':'original_process_did_not_publish_leaf'})
        retain_metadata(result_path,'guard/result.json');result=json.loads(metadata['guard/result.json'])
        assert result['output_directory']==str(result_path.parent) and result['command']==child and result['limits']==plan['limits']
        assert result.get('returncode',completed.returncode)==completed.returncode
        for leaf in ('stdout.txt','stderr.txt'):optional(result_path.parent/leaf,'guard/'+leaf)
        if result.get('status')=='complete':
            assert completed.returncode==0 and result['source_inventory_unchanged'] is True
            for leaf in ('stdout.txt','stderr.txt'):
                assert hashlib.sha256(metadata['guard/'+leaf]).hexdigest()==result[leaf.split('.')[0]+'_sha256']
        optional(HERE/'tests.xml','tests.xml')
        # Direct unique core manifests only. Do not follow pytest's current
        # aliases or collect PCM, model bodies, caches, or dependency graphs.
        basetemp=HERE/'pytest-temp';core_paths=[];walked=0
        if os.path.lexists(basetemp):
            parents(basetemp)
            for directory,dirs,files in os.walk(basetemp,followlinks=False):
                walked+=1;assert walked<=512
                parent=Path(directory);assert len(parent.relative_to(basetemp).parts)<=16
                dirs[:]=sorted(name for name in dirs if not (parent/name).is_symlink())
                parents(parent)
                if 'result.json' in files and parent.name.startswith('mix-job-'):
                    assert len(parent.name)==40 and all(c in '0123456789abcdef' for c in parent.name[8:])
                    core_paths.append(parent/'result.json')
            assert len(core_paths)<=1 and len(set(core_paths))==len(core_paths)
        else:omissions.append({'path':str(basetemp),'reason':'test_process_did_not_create_basetemp'})
        for i,path in enumerate(sorted(core_paths)):
            prefix='jobs/'+str(i)+'/';retain_metadata(path,prefix+'result.json')
            core=json.loads(metadata[prefix+'result.json']);folder=path.parent
            assert core['manifest_path']==str(path) and core['output_directory']==str(folder)
            if 'request_path' in core:
                assert Path(core['request_path'])==folder/'request.json';optional(folder/'request.json',prefix+'request.json')
            maps=core.get('map_paths',[]);assert len(maps)<=3 and len(set(maps))==len(maps)
            for index,item in enumerate(maps):
                map_path=Path(item);assert map_path.is_relative_to(folder) and map_path.suffix=='.json'
                optional(map_path,prefix+'map-'+str(index)+'.json')
            # These are the finite source-declared natural outputs. A failure
            # may omit every one; absence is never filled by this collector.
            for leaf in ('natural-result.json','unsupported.json','planning.json'):
                optional(folder/'prepared-entry'/leaf,prefix+'prepared/'+leaf)
            for leaf in ('planning.json',):optional(folder/leaf,prefix+leaf)
        # The genuine producer control emits these ten fixed software metadata
        # leaves. Retain no waveform; failed cases may omit them. Direct test
        # directory ownership avoids pytest's current symlink aliases.
        producer_cases=[]
        if os.path.lexists(basetemp):
            for path in basetemp.iterdir():
                if path.name.startswith('test_genuine_producer_uses_b') and not path.is_symlink():
                    assert path.is_dir();parents(path);producer_cases.append(path)
        assert len(producer_cases)<=1
        for case in producer_cases:
            for leaf in ('NOT-A-MODEL.json','NOT-A-RUNTIME.json','learned-0.json','learned-1.json',
                         'producer/native-identity-0.json','producer/native-identity-1.json',
                         'producer/residual-worker-0/voice-activity.json','producer/residual-worker-0/job-status.json',
                         'producer/residual-worker-1/voice-activity.json','producer/residual-worker-1/job-status.json'):
                optional(case/leaf,'producer/'+leaf)
        for leaf in ('RESERVATION.json','RUNTIME.json','DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):
            retain_metadata(runroot/leaf,'operator/'+leaf)
        retain_metadata(HERE/'COMMAND-MANIFEST.json','COMMAND-MANIFEST.json')
        collection={'schema':'learned-producer-sixty-nine-original-metadata-stream-v1','original_records':observations,'original_omissions':omissions,
            'guard_status_as_recorded':result['status'],'guard_returncode_as_recorded':result.get('returncode'),
            'operator_returncode':completed.returncode,'source_postflight':source_post,'counts_not_inferred':True,
            'source_freeze_reference':{'path':str(HERE/'SOURCE-FREEZE.json'),'bytes':FREEZE_BYTES,'sha256':FREEZE_SHA},
            'media_or_model_bodies_collected':False,'qualification_claimed':False,
            'scope':'Sixty-nine controlled queue, learned observation binding and genuine producer orchestration cases; synthetic model/runtime/calibration/query fixtures, no real inference or final renders. First17 natural renderer/refusal controls remain separately held. No natural quality or public-positive acceptance.'}
        metadata['COLLECTION.json']=encode(collection)
        assert len(metadata)<=64 and sum(map(len,metadata.values()))<=32*1024**2
        final();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for name,body in metadata.items():archive.writestr(name,body)
        packed=buffer.getvalue();assert len(packed)<=32*1024**2
        with zipfile.ZipFile(io.BytesIO(packed)) as archive:
            assert archive.namelist()==list(metadata) and archive.testzip() is None
            assert all(archive.read(name)==body for name,body in metadata.items())
        digest=hashlib.sha256(packed).hexdigest();final()
        print('LEARNED_PRODUCER_SIXTY_NINE_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
        encoded=base64.b64encode(packed).decode('ascii')
        for offset in range(0,len(encoded),65536):print(encoded[offset:offset+65536],flush=True)
        final()
        print('LEARNED_PRODUCER_SIXTY_NINE_METADATA_END '+str(len(packed))+' '+digest,flush=True)
        return completed.returncode
    except BaseException as primary:
        try:
            if physical(terminalpath)==generated[terminalpath][0]:terminalpath.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise

if __name__=='__main__':raise SystemExit(main())
