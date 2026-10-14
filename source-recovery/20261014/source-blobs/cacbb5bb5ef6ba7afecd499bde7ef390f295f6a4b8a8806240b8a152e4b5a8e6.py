"""One inactive full142/1718 guarded verification; original owners retained, root alone invokes."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path('/workspaces/djai-engine')
MIRROR=Path('/tmp/djai-full142-regression-046b8b9cb15c4b5097e3a80f3dfcb229')
OPERATOR=Path('/tmp/dispatch_full142_regression_046b8b9cb15c4b5097e3a80f3dfcb229.py')
ARCHIVE=Path('/tmp/full142-regression-source-046b8b9cb15c4b5097e3a80f3dfcb229.zip')
ARCHIVE_BYTES=1142075
ARCHIVE_SHA='fb8403209c5d51fb885295663728de9c45f5828ca71fd66d91ee0ab00130699e'
MANIFEST_BYTES=1177084
MANIFEST_SHA='7e3d279655820eba727778f956e8f1fe04cbcd6a26de4c9e597db4e22622d1e3'
ZIP_NAMES=['INTAKE-MANIFEST.json', 'development/automatic-technique-selection-candidate/test_selection.py', 'development/spleeter-evaluation-candidate/provenance/LICENSE.MIT', 'development/spleeter-evaluation-candidate/provenance/NOTICE.md', 'development/spleeter-evaluation-candidate/provenance/publisher-checksum.json', 'development/spleeter-evaluation-candidate/provenance/publisher-paper.md', 'development/spleeter-evaluation-candidate/provenance/publisher-record.json', 'development/spleeter-evaluation-candidate/provenance/publisher-release.json', 'development/spleeter-runtime-candidate/external_contract.py', 'development/spleeter-runtime-candidate/isolated_backend.py', 'development/spleeter-runtime-candidate/isolated_entry.py', 'development/spleeter-runtime-candidate/isolated_worker.py', 'development/spleeter-runtime-candidate/publisher-4stems.json', 'development/spleeter-runtime-candidate/runtime_candidate.py', 'development/spleeter-runtime-candidate/test_isolated_worker.py', 'development/spleeter-runtime-candidate/test_runtime_contract.py', 'development/technique-integration-candidate/harness.py', 'models/basic-pitch/LICENSE', 'models/basic-pitch/NOTICE', 'models/basic-pitch/manifest.json', 'models/veracity-svd-audit/LICENSE', 'models/veracity-svd-audit/README.md', 'models/veracity-svd-audit/svd/core/model.py', 'profiles/openmic20-experimental.json', 'pyproject.toml', 'pytest.ini', 'scripts/check_literal_whitespace.py', 'scripts/diagnose_deck_eof.py', 'scripts/evaluate_accompanied_vocal_gates.py', 'scripts/evaluate_beat_frontends.py', 'scripts/evaluate_downbeat_constraints.py', 'scripts/evaluate_gtzan_features.py', 'scripts/evaluate_guitarset_notes.py', 'scripts/evaluate_guitarset_pitch.py', 'scripts/evaluate_guitarset_timing.py', 'scripts/evaluate_jam_alt_production.py', 'scripts/evaluate_lyrics_policy.py', 'scripts/evaluate_openmic_calibration.py', 'scripts/evaluate_openmic_pilot.py', 'scripts/evaluate_pjs_lyrics.py', 'scripts/evaluate_pjs_rejections.py', 'scripts/evaluate_pjs_turbo.py', 'scripts/evaluate_rendered_pulses.py', 'scripts/evaluate_sound_context.py', 'scripts/evaluate_sound_models.py', 'scripts/evaluate_speech_pilot.py', 'scripts/evaluate_stem_vocal_evidence.py', 'scripts/evaluate_structure_pilot.py', 'scripts/evaluate_turbo_production_gates.py', 'scripts/evaluate_veracity_vocals.py', 'scripts/evaluate_vocalset_pilot.py', 'scripts/evaluate_world_instrument_similarity.py', 'scripts/export_instrument_profile.py', 'scripts/fetch_fleurs_pilot.py', 'scripts/fetch_gtzan_features.py', 'scripts/fetch_guitarset_pilot.py', 'scripts/fetch_jam_alt_pilot.py', 'scripts/fetch_openmic_pilot.py', 'scripts/fetch_pjs_pilot.py', 'scripts/fetch_pjs_validation.py', 'scripts/fetch_salami_pilot.py', 'scripts/fetch_vocalset_pilot.py', 'scripts/fetch_world_instrument_pilot.py', 'scripts/make_structure_long_fixture.py', 'scripts/prepare_djcue_annotations.py', 'scripts/prepare_openmic_calibration.py', 'scripts/prepare_veracity_test_source.py', 'scripts/probe_turbo_int8_resources.py', 'scripts/probe_turbo_resources.py', 'scripts/probe_veracity_resources.py', 'scripts/probe_veracity_streaming.py', 'scripts/replay_voice_activity_queries.py', 'scripts/replay_voice_report.py', 'scripts/run_guarded_check.py', 'scripts/summarize_instrument_uncertainty.py', 'scripts/verify_autonomous_mix.py', 'scripts/verify_native_mix.py', 'scripts/verify_repository_transfer.py', 'scripts/verify_voice_fusion.py', 'src/djai/__init__.py', 'src/djai/__main__.py', 'src/djai/activation_max.py', 'src/djai/audio.py', 'src/djai/audio_text_similarity.py', 'src/djai/automatic_analysis.py', 'src/djai/basic_pitch_model.py', 'src/djai/basic_pitch_notes.py', 'src/djai/basic_pitch_worker.py', 'src/djai/batch.py', 'src/djai/beat_frontend_worker.py', 'src/djai/cache.py', 'src/djai/candidate_comparison.py', 'src/djai/candidate_proposals.py', 'src/djai/candidates.py', 'src/djai/chunks.py', 'src/djai/clap_model.py', 'src/djai/clap_worker.py', 'src/djai/cli.py', 'src/djai/contracts.py', 'src/djai/ct2_lyric_output.py', 'src/djai/cue_observations.py', 'src/djai/cut_boundaries.py', 'src/djai/deck.py', 'src/djai/deck_filter.py', 'src/djai/dedicated_voice_activity.py', 'src/djai/demo.py', 'src/djai/downbeat_constraints.py', 'src/djai/duration.py', 'src/djai/effects.py', 'src/djai/engine.py', 'src/djai/evaluation.py', 'src/djai/evaluation_uncertainty.py', 'src/djai/fast_lyric_model.py', 'src/djai/features.py', 'src/djai/filter_sweep.py', 'src/djai/fusion.py', 'src/djai/harmony.py', 'src/djai/htdemucs_model.py', 'src/djai/htdemucs_worker.py', 'src/djai/instrument_evaluation.py', 'src/djai/instrument_profile.py', 'src/djai/instrument_thresholds.py', 'src/djai/jobs.py', 'src/djai/loop_regions.py', 'src/djai/lyric_comparison_summary.py', 'src/djai/lyric_model.py', 'src/djai/lyric_recurrence.py', 'src/djai/lyrics.py', 'src/djai/lyrics_policy_diagnostic_worker.py', 'src/djai/lyrics_worker.py', 'src/djai/mix_controller.py', 'src/djai/mix_execution.py', 'src/djai/mix_gui.py', 'src/djai/mix_instructions.py', 'src/djai/mix_job.py', 'src/djai/mix_job_worker.py', 'src/djai/mix_request.py', 'src/djai/models.py', 'src/djai/music_reference.py', 'src/djai/note_evaluation.py', 'src/djai/optional_branches.py', 'src/djai/passage_activity.py', 'src/djai/passages.py', 'src/djai/pcm_normalize_worker.py', 'src/djai/performance_contract.py', 'src/djai/pitch.py', 'src/djai/pitch_distribution.py', 'src/djai/pitch_evaluation.py', 'src/djai/pitch_expression.py', 'src/djai/pitch_tracking.py', 'src/djai/pitch_worker.py', 'src/djai/prepared_set/__init__.py', 'src/djai/prepared_set/authority.py', 'src/djai/prepared_set/clock_plan.py', 'src/djai/prepared_set/component_deck.py', 'src/djai/prepared_set/decision_authority.py', 'src/djai/prepared_set/decoded_source.py', 'src/djai/prepared_set/generated_intro.py', 'src/djai/prepared_set/intro_contract.py', 'src/djai/prepared_set/natural_admission.py', 'src/djai/prepared_set/natural_clock.py', 'src/djai/prepared_set/natural_contract.py', 'src/djai/prepared_set/natural_execution.py', 'src/djai/prepared_set/natural_learned_observation.py', 'src/djai/prepared_set/natural_methods.json', 'src/djai/prepared_set/natural_order.py', 'src/djai/prepared_set/natural_producer.py', 'src/djai/prepared_set/natural_program.py', 'src/djai/prepared_set/natural_render_contract.py', 'src/djai/prepared_set/natural_roles.py', 'src/djai/prepared_set/prepared_entry.py', 'src/djai/prepared_set/render_set.py', 'src/djai/prepared_set/set_clock.py', 'src/djai/prepared_set/tempo_clock.py', 'src/djai/prepared_set/word_clock.py', 'src/djai/pulse_cycles.py', 'src/djai/pulse_lattice.py', 'src/djai/pyin_exact.py', 'src/djai/pyin_frontend.py', 'src/djai/quality.py', 'src/djai/render.py', 'src/djai/render_audit.py', 'src/djai/repetition.py', 'src/djai/report.py', 'src/djai/resources.py', 'src/djai/rhythm_worker.py', 'src/djai/scheduled_render.py', 'src/djai/semantic.py', 'src/djai/semantic_chunks.py', 'src/djai/separation.py', 'src/djai/set_planner.py', 'src/djai/set_render.py', 'src/djai/sound_tags.py', 'src/djai/source_activity.py', 'src/djai/source_pitch.py', 'src/djai/stem_model.py', 'src/djai/stems_worker.py', 'src/djai/structure.py', 'src/djai/structure_evaluation.py', 'src/djai/structure_features.py', 'src/djai/structure_model.py', 'src/djai/structure_worker.py', 'src/djai/tag_model.py', 'src/djai/tag_model_cnn14.py', 'src/djai/technique_controls.py', 'src/djai/technique_selection.py', 'src/djai/text_evaluation.py', 'src/djai/timing.py', 'src/djai/transition.py', 'src/djai/turbo_int8_model.py', 'src/djai/turbo_lyric_model.py', 'src/djai/turbo_probe_worker.py', 'src/djai/veracity_activity_worker.py', 'src/djai/veracity_model.py', 'src/djai/veracity_network.py', 'src/djai/veracity_probe_worker.py', 'src/djai/veracity_streaming.py', 'src/djai/vocal_worker.py', 'src/djai/voice_activity_query.py', 'src/djai/word_execution.py', 'src/djai/word_overlap.py', 'src/djai/worker_publication.py', 'tests/controlled_sources.py', 'tests/fixtures/observed-word/FIXTURE-REFERENCE.json', 'tests/fixtures/observed-word/original-set_planner.py.txt', 'tests/fixtures/paired-word/set_planner.py.txt', 'tests/fixtures/paired-word/word_execution.py.txt', 'tests/test_accepted_word_projection.py', 'tests/test_activity_contract.py', 'tests/test_analysis_obligation_queue.py', 'tests/test_audio.py', 'tests/test_audio_text_similarity.py', 'tests/test_automatic_analysis.py', 'tests/test_bandlimited_trajectory.py', 'tests/test_basic_pitch.py', 'tests/test_batch.py', 'tests/test_cache.py', 'tests/test_candidate_comparison.py', 'tests/test_candidate_proposals.py', 'tests/test_candidates.py', 'tests/test_canonical_prepared_refusal.py', 'tests/test_chunks.py', 'tests/test_clap_model.py', 'tests/test_compact_analysis.py', 'tests/test_contracts.py', 'tests/test_create_mix_cli.py', 'tests/test_ct2_lyric_output.py', 'tests/test_cue_observations.py', 'tests/test_cut_boundaries.py', 'tests/test_deck.py', 'tests/test_deck_filter.py', 'tests/test_deck_timing.py', 'tests/test_decode_48k.py', 'tests/test_decoded_source.py', 'tests/test_dedicated_voice_activity.py', 'tests/test_demo.py', 'tests/test_downbeat_constraints.py', 'tests/test_duration.py', 'tests/test_effects.py', 'tests/test_engine.py', 'tests/test_engine_voice_activity.py', 'tests/test_evaluation.py', 'tests/test_evaluation_uncertainty.py', 'tests/test_features.py', 'tests/test_filter_sweep.py', 'tests/test_fusion.py', 'tests/test_harmony.py', 'tests/test_hdemucs_admission.py', 'tests/test_htdemucs_model.py', 'tests/test_htdemucs_worker.py', 'tests/test_instrument_evaluation.py', 'tests/test_instrument_profile.py', 'tests/test_instrument_thresholds.py', 'tests/test_isolated_worker_supervisor.py', 'tests/test_learned_rhythm_bridge.py', 'tests/test_local_pulse_planner.py', 'tests/test_loop_integration.py', 'tests/test_loop_regions.py', 'tests/test_lyric_comparison_summary.py', 'tests/test_lyric_word_boundaries.py', 'tests/test_lyrics.py', 'tests/test_lyrics_entrypoint.py', 'tests/test_lyrics_policy_diagnostic.py', 'tests/test_lyrics_rejections.py', 'tests/test_lyrics_worker_backends.py', 'tests/test_mix_automatic_job.py', 'tests/test_mix_controller.py', 'tests/test_mix_execution.py', 'tests/test_mix_gui.py', 'tests/test_mix_instructions.py', 'tests/test_mix_job.py', 'tests/test_mix_job_integrity.py', 'tests/test_mix_performance_contract.py', 'tests/test_mix_request.py', 'tests/test_models.py', 'tests/test_native_clock_endpoints.py', 'tests/test_native_clock_workers.py', 'tests/test_native_decoded_timeline.py', 'tests/test_natural_compiled_transport.py', 'tests/test_natural_default_refusal.py', 'tests/test_natural_execution.py', 'tests/test_natural_learned_observation.py', 'tests/test_natural_learned_producer.py', 'tests/test_natural_order.py', 'tests/test_natural_order_connected.py', 'tests/test_natural_original_proofs.py', 'tests/test_note_evaluation.py', 'tests/test_observed_word_planner.py', 'tests/test_observed_word_unknown_coverage.py', 'tests/test_optional_branches.py', 'tests/test_optional_budget_allocation.py', 'tests/test_paired_word_overlap.py', 'tests/test_passage_activity.py', 'tests/test_passages.py', 'tests/test_pcm_normalize.py', 'tests/test_pitch.py', 'tests/test_pitch_distribution.py', 'tests/test_pitch_evaluation.py', 'tests/test_pitch_expression.py', 'tests/test_pitch_tracking.py', 'tests/test_pulse_cycles.py', 'tests/test_pulse_lattice.py', 'tests/test_quality.py', 'tests/test_render.py', 'tests/test_render_audit.py', 'tests/test_repetition.py', 'tests/test_report.py', 'tests/test_report_source_identity.py', 'tests/test_scheduled_render.py', 'tests/test_selector_word_authority.py', 'tests/test_semantic.py', 'tests/test_semantic_chunks.py', 'tests/test_separation.py', 'tests/test_set_planner.py', 'tests/test_set_render.py', 'tests/test_sound_tags.py', 'tests/test_source_activity.py', 'tests/test_source_pitch.py', 'tests/test_structure_evaluation.py', 'tests/test_structure_features.py', 'tests/test_structure_orchestration.py', 'tests/test_tag_model_cnn14.py', 'tests/test_technique_automation.py', 'tests/test_technique_cut_suppression_protection.py', 'tests/test_technique_selection.py', 'tests/test_text_detailed.py', 'tests/test_text_evaluation.py', 'tests/test_timing.py', 'tests/test_transition_identity.py', 'tests/test_true_peak_publication.py', 'tests/test_turbo_int8_model.py', 'tests/test_turbo_lyric_model.py', 'tests/test_turbo_probe_worker.py', 'tests/test_twenty_admission.py', 'tests/test_veracity_activity_worker.py', 'tests/test_veracity_network.py', 'tests/test_veracity_probe.py', 'tests/test_veracity_streaming.py', 'tests/test_vocal_worker_identity.py', 'tests/test_voice_activity_cli.py', 'tests/test_voice_activity_query.py', 'tests/test_voice_activity_report.py', 'tests/test_windows_atomic_replace.py', 'tests/test_word_overlap.py', 'tests/test_worker_adapter_publication.py', 'tests/test_worker_lifecycle.py']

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
    parser.add_argument('--archive',type=Path,required=True)
    parser.add_argument('--no-jobs-asserted',action='store_true',required=True)
    parser.add_argument('--operator-bytes',type=int,required=True)
    parser.add_argument('--operator-sha256',required=True)
    args=parser.parse_args()
    assert sys.platform=='linux' and sys.version_info[:2]==(3,11)
    assert Path.cwd()==ROOT and Path(__file__).resolve()==OPERATOR and args.archive==ARCHIVE
    python=ROOT/'.venv/bin/python'
    assert Path(sys.executable).resolve()==python.resolve(strict=True)
    held={OPERATOR:hold(OPERATOR,args.operator_bytes,args.operator_sha256),ARCHIVE:hold(ARCHIVE,ARCHIVE_BYTES,ARCHIVE_SHA)}
    with zipfile.ZipFile(io.BytesIO(held[ARCHIVE][1])) as z:
        assert z.namelist()==ZIP_NAMES and len(ZIP_NAMES)==366 and len(set(ZIP_NAMES))==366 and z.testzip() is None
        bodies={n:z.read(n) for n in ZIP_NAMES}
    raw=bodies['INTAKE-MANIFEST.json'];assert (len(raw),hashlib.sha256(raw).hexdigest())==(MANIFEST_BYTES,MANIFEST_SHA)
    plan=json.loads(raw)
    assert plan['schema']=='prospective-canonical142-full-regression-intake-v1'
    assert plan['original_root']==str(ROOT) and plan['mirror_root']==str(MIRROR)
    assert plan['limits']=={'deadline_seconds':600,'process_tree_mib':3072,'available_floor_mib':256,'minimum_launch_mib':1536}
    assert len(plan['original_rows'])==324 and len(plan['mirror_rows'])==366 and len(plan['packet_rows'])==365
    assert [r['path'] for r in plan['packet_rows']]==sorted(n for n in ZIP_NAMES if n!='INTAKE-MANIFEST.json')
    for row in plan['packet_rows']:
        b=bodies[row['path']];assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
    for prefix,count in (('src/djai',116),('tests',126),('scripts',53)):
        assert len(plan['original_membership'][prefix])==count and members(ROOT,prefix)==plan['original_membership'][prefix]
    for row in plan['original_rows']:
        rel=Path(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==row['path']
        assert 0<=row['bytes']<=2*1024**2
        held[ROOT/rel]=hold(ROOT/rel,row['bytes'],row['sha256'])
    assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==plan['boot_id_required']
    environment=dict(os.environ)
    for key in list(environment):
        if key.startswith(('PYTHON','PYTEST','DJAI_')):environment.pop(key)
    environment.update(plan['environment'])
    assert os.environ.get('PATH')==plan['tool_probe_inherited_PATH']
    selected_tools={}
    for name in ('ffmpeg','ffprobe'):
        local=ROOT/'.runtime/ffmpeg'/name
        selected=str(local) if local.exists() else shutil.which(name)
        assert selected is not None;selected_tools[name]=Path(selected)
    environment['PATH']=os.pathsep.join(list(dict.fromkeys(str(p.parent) for p in selected_tools.values()))+[environment.get('PATH','')])
    aliases={}
    for name in ('ffmpeg','ffprobe','node','rubberband'):
        selected=Path(shutil.which(name,path=environment['PATH']))
        resolved=selected.resolve(strict=True);row=plan['tools'][name]
        assert str(selected)==row['selected'] and str(resolved)==row['resolved']
        assert 0<row['bytes']<=16*1024**2
        aliases[selected]=(fields(selected.lstat()),str(resolved))
        held[resolved]=hold(resolved,row['bytes'],row['sha256'])
    assert not os.path.lexists(MIRROR),'One-use prospective source mirror exists; no overwrite/replay'
    parents(MIRROR.parent);MIRROR.mkdir();mirror_owner=parents(MIRROR)
    copied={}
    for row in plan['mirror_rows']:
        rel=Path(row['path']);assert not rel.is_absolute() and '..' not in rel.parts and rel.as_posix()==row['path']
        b=bodies[row['path']] if row['source_kind']=='sealed_packet' else held[ROOT/rel][1]
        assert (len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256'])
        target=MIRROR/rel;target.parent.mkdir(parents=True,exist_ok=True)
        copied[target]=publish(target,b)
    copied[MIRROR/'INTAKE-MANIFEST.json']=publish(MIRROR/'INTAKE-MANIFEST.json',raw)
    runtime=MIRROR/'.runtime';runtime.mkdir(exist_ok=False);(runtime/'temp').mkdir()
    junit=runtime/'tests.xml'
    child=[str(python),'-B','-m','pytest','-q','-vv','-p','no:cacheprovider','--basetemp='+str(runtime/'pytest-work'),'--junitxml='+str(junit),*plan['selected_tests']]
    command=[str(python),'-B',str(MIRROR/'scripts/run_guarded_check.py'),'--minimum-launch-mib','1536','--',*child]
    assert child==plan['child_command'] and command==plan['guard_command']
    assert environment['PYTHONPATH']==str(MIRROR/'src') and environment['OMP_NUM_THREADS']==environment['MKL_NUM_THREADS']==environment['OPENBLAS_NUM_THREADS']=='2'
    def reprove():
        assert parents(MIRROR)==mirror_owner
        for prefix in ('src/djai','tests','scripts'):
            assert members(ROOT,prefix)==plan['original_membership'][prefix]
            assert members(MIRROR,prefix)==plan['mirror_membership'][prefix]
        assert not os.path.lexists(MIRROR/'regression')
        assert len(members(MIRROR,'src/djai'))==142 and len(members(MIRROR,'tests'))==140
        assert Path('/proc/sys/kernel/random/boot_id').read_text().strip()==plan['boot_id_required']
        for selected,original in aliases.items():assert (fields(selected.lstat()),str(selected.resolve(strict=True)))==original
        for name in ('ffmpeg','ffprobe','node','rubberband'):assert shutil.which(name,path=environment['PATH'])==plan['tools'][name]['selected']
        prove(held);prove(copied)
    copied[runtime/'DISPATCH.json']=publish(runtime/'DISPATCH.json',encode({'schema':'prospective-canonical142-full-regression-dispatch-v1',
        'command':command,'limits':plan['limits'],'manifest_sha256':MANIFEST_SHA,'source_zip_sha256':ARCHIVE_SHA,
        'canonical_source_members':116,'prospective_source_members':142,'original_test_members':126,'prospective_test_members':140,
        'root_no_jobs_asserted':args.no_jobs_asserted,'scope':plan['scope'],'qualification_claimed':False}))
    reprove()
    completed=subprocess.run(command,cwd=MIRROR,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    copied[runtime/'guard-parent-stdout.txt']=publish(runtime/'guard-parent-stdout.txt',completed.stdout)
    copied[runtime/'guard-parent-stderr.txt']=publish(runtime/'guard-parent-stderr.txt',completed.stderr)
    lines=completed.stdout.decode('utf-8').strip().splitlines();assert len(lines)==1
    result_path=Path(lines[0]);assert result_path.parent.parent==runtime/'verification' and result_path.name=='result.json'
    assert re.fullmatch('guarded-[0-9a-f]{32}',result_path.parent.name)
    metadata={};records=[];omissions=[]
    def retain(path,name,limit=4*1024**2):
        assert name not in metadata and len(metadata)<31
        proof=capture(path,limit)
        if path in copied:assert proof==copied[path]
        else:copied[path]=proof
        metadata[name]=proof[1];records.append({'archive_member':name,'original_reference':{'path':str(path),'bytes':proof[2],'sha256':proof[3]},'original_physical':proof[0]})
    def optional(path,name,limit=4*1024**2):
        if os.path.lexists(path):retain(path,name,limit)
        else:omissions.append({'path':str(path),'reason':'original_producer_did_not_publish_leaf'})
    retain(result_path,'guard/result.json')
    result=json.loads(metadata['guard/result.json']);assert result['command']==child and result['limits']==plan['limits']
    assert (result['status']=='complete' and result.get('returncode')==completed.returncode==0) or (result['status']=='failed' and completed.returncode==1)
    flat={str(MIRROR/r['path']):r['sha256'] for r in plan['mirror_rows'] if r['path'].startswith('src/djai/') and len(Path(r['path']).parts)==3 and r['path'].endswith('.py')}
    assert len(flat)==119
    if 'source_hashes_at_launch' in result:assert result['source_hashes_at_launch']==flat
    else:assert result['status']=='failed'
    for leaf in ('stdout.txt','stderr.txt'):optional(result_path.parent/leaf,'guard/'+leaf)
    optional(junit,'tests.xml',16*1024**2)
    counts=None;comparison=None
    if 'tests.xml' in metadata:
        cases=list(ET.fromstring(metadata['tests.xml']).iter('testcase'))
        ids=[{'classname':c.get('classname'),'name':c.get('name')} for c in cases]
        assert len({(x['classname'],x['name']) for x in ids})==len(ids)
        counts={'tests':len(cases),'failed':sum(c.find('failure') is not None for c in cases),'errors':sum(c.find('error') is not None for c in cases),'skipped':sum(c.find('skipped') is not None for c in cases)}
        counts['passed']=counts['tests']-counts['failed']-counts['errors']-counts['skipped']
        observed_set={(x['classname'],x['name']) for x in ids}
        expected_set={(x['classname'],x['name']) for x in plan['expected_case_set']}
        assert observed_set==expected_set, 'Full or explicit shard case set differs; no omitted case may qualify.'
        original_set={(x['classname'],x['name']) for x in plan['original_case_members']}
        old_ids=[(x['classname'],x['name']) for x in ids if (x['classname'],x['name']) in original_set]
        old_hash=hashlib.sha256(json.dumps(old_ids,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()).hexdigest()
        comparison={'original_case_count':len(old_ids),'original_case_sequence_matches':old_hash==plan['historical_original_case_sequence_sha256'],'new_case_count':ids.count(plan['new_case']),
            'observed_skips':[{'classname':c.get('classname'),'name':c.get('name'),'message':c.find('skipped').get('message')} for c in cases if c.find('skipped') is not None],
            'failure_ids':[ids[i] for i,c in enumerate(cases) if c.find('failure') is not None or c.find('error') is not None]}
    if result['status']=='complete':
        assert completed.returncode==0 and result['source_inventory_unchanged'] is True
        for name in ('stdout','stderr'):assert hashlib.sha256(metadata['guard/'+name+'.txt']).hexdigest()==result[name+'_sha256']
    control=runtime/'public-refusal-regression'
    optional(control/'OBSERVATION.json','refusal/OBSERVATION.json')
    optional(control/'REACHED.json','refusal/REACHED.json')
    if 'refusal/OBSERVATION.json' in metadata:
        observed=json.loads(metadata['refusal/OBSERVATION.json']);state=observed['controller_state'];job=Path(state['output_directory'])
        assert job.parent==control/'jobs' and re.fullmatch('ui-job-[0-9a-f]{32}',job.name)
        for leaf in ('controller-result.json','worker-launch.json','cli-result.json','cli-error.log'):optional(job/leaf,'controller/'+leaf)
        if metadata.get('controller/cli-result.json'):
            try:core=json.loads(metadata['controller/cli-result.json'])
            except (ValueError,UnicodeError):core=None
            if isinstance(core,dict) and isinstance(core.get('manifest_path'),str):
                manifest=Path(core['manifest_path']);assert manifest.parent.parent==job/'worker' and re.fullmatch('mix-job-[0-9a-f]{32}',manifest.parent.name) and manifest.name=='result.json'
                retain(manifest,'core/result.json');assert json.loads(metadata['core/result.json'])==core
                for leaf in ('request.json','planning.json'):optional(manifest.parent/leaf,'core/'+leaf)
                optional(manifest.parent/'prepared-entry/unsupported.json','core/unsupported.json')
                for i,path in enumerate(core.get('map_paths',[])):
                    assert i<2;path=Path(path);assert path.is_relative_to(manifest.parent)
                    retain(path,'core/map-'+str(i)+'.json')
                for i,item in enumerate(core.get('automatic_analysis',[])):
                    assert i<2;path=Path(item['closure']['manifest_path']);assert path.is_relative_to(manifest.parent)
                    retain(path,'core/automatic-'+str(i)+'.json')
    reprove()
    terminal=runtime/'TERMINAL.json'
    copied[terminal]=publish(terminal,encode({'schema':'prospective-canonical142-full-regression-terminal-v1','guard_returncode':completed.returncode,
        'guard_status':result['status'],'observed_counts':counts,'original_suite_comparison':comparison,
        'canonical_original_rows_reproved':324,'prospective_rows_reproved':366,'canonical_source_members':116,'prospective_source_members':142,
        'original_test_members':126,'new_test_members':14,'recursive_membership_reproved':True,'qualification_claimed':False}),completion=True)
    try:
        for leaf in ('DISPATCH.json','TERMINAL.json','guard-parent-stdout.txt','guard-parent-stderr.txt'):retain(runtime/leaf,'operator/'+leaf)
        collection={'schema':'prospective-canonical142-full-regression-original-stream-v1','original_records':records,'original_omissions':omissions,
            'guard_status_as_recorded':result['status'],'operator_returncode':completed.returncode,'source_manifest_reference':{'path':str(MIRROR/'INTAKE-MANIFEST.json'),'bytes':MANIFEST_BYTES,'sha256':MANIFEST_SHA},
            'source_postflight':{'canonical_rows':324,'prospective_rows':366,'canonical_source_members':116,'prospective_source_members':142,'original_test_members':126,'new_test_members':14,'errors':[]},
            'media_or_model_bodies_collected':False,'qualification_claimed':False}
        metadata['COLLECTION.json']=encode(collection)
        assert len(metadata)<=32 and sum(map(len,metadata.values()))<=32*1024**2
        reprove();buffer=io.BytesIO()
        with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for name,b in metadata.items():z.writestr(name,b)
        packed=buffer.getvalue()
        with zipfile.ZipFile(io.BytesIO(packed)) as z:assert z.namelist()==list(metadata) and z.testzip() is None and all(z.read(n)==b for n,b in metadata.items())
        assert len(packed)<=32*1024**2
        digest=hashlib.sha256(packed).hexdigest();reprove()
        print('CANONICAL142_FULL_METADATA_BEGIN '+str(len(packed))+' '+digest,flush=True)
        text=base64.b64encode(packed).decode('ascii')
        for offset in range(0,len(text),65536):print(text[offset:offset+65536],flush=True)
        reprove();print('CANONICAL142_FULL_METADATA_END '+str(len(packed))+' '+digest,flush=True);reprove()
    except BaseException as primary:
        try:
            if physical(terminal)==copied[terminal][0]:terminal.unlink()
        except BaseException as secondary:primary.add_note('Terminal original-owner cleanup also failed: '+repr(secondary))
        raise
    return completed.returncode


if __name__=='__main__':raise SystemExit(main())
