"""Prospective outro controls. Execute only in the guarded cloud workflow."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import soundfile as sf

spec = importlib.util.spec_from_file_location('saved_stem_outro_candidate', Path(__file__).with_name('runner.py'))
D = importlib.util.module_from_spec(spec)
spec.loader.exec_module(D)


def fixture():
    # Binary-exact values keep the vocal metamorphic control independent of DSP.
    n, entry, previous, width = 768, 512, 448, 64
    instrumental = np.full((n, 2), .125, dtype=np.float32)
    vocals = np.zeros_like(instrumental)
    vocals[400:, 0] = .0625
    vocals[400:, 1] = -.125
    source = (instrumental + vocals).astype(np.float32)
    bed = np.column_stack((np.arange(512) % 16, -(np.arange(512) % 8))).astype(np.float32) / np.float32(128)
    effect = np.zeros((width, 2), dtype=np.float32)
    kwargs = dict(entry_frame=entry, previous_bar_frame=previous,
                  observed_downbeats_frames=[384, previous, entry, 576, 640, 704],
                  bed_bar_offsets_frames=list(range(0, 513, width)))
    return source, vocals, bed, effect, kwargs


def assemble(source, vocals, bed, effect, kwargs, **extra):
    return D.assemble_outro(source, vocals, bed, effect, 8000, **dict(kwargs, **extra))


def test_prefix_before_edit_is_byte_exact_and_output_clock_is_native():
    source, vocals, bed, effect, kw = fixture()
    original = source.copy()
    output, report = assemble(source, vocals, bed, effect, kw)
    assert output.dtype == np.float32 and output.shape == (kw['entry_frame'] + len(bed), 2)
    assert np.array_equal(output[:kw['previous_bar_frame']], source[:kw['previous_bar_frame']])
    assert source.tobytes() == original.tobytes()
    assert report['status'] == 'assembled_outro_candidate'
    assert report['edit_start_source_frame'] == kw['previous_bar_frame']
    assert report['outro_entry_source_frame'] == kw['entry_frame']
    assert report['outro_end_source_frame'] == len(output)
    assert report['original_prefix_PCM_identity'] and report['inserted_gap_frames'] == 0


def test_vocal_component_is_unity_through_every_original_tail_frame():
    source, vocals, bed, effect, kw = fixture()
    instrumental = np.full_like(source, .125)
    zero = np.zeros_like(vocals)
    no_voice, _ = assemble(instrumental, zero, bed, effect, kw)
    with_voice, report = assemble(source, vocals, bed, effect, kw)
    expected_voice = np.zeros_like(with_voice)
    expected_voice[:len(source)] = vocals
    # Both inputs change by the same vocal signal; their instrumental residual is fixed.
    assert np.allclose(with_voice.astype(np.float64) - no_voice, expected_voice, atol=2e-7, rtol=0)
    assert np.allclose(with_voice[len(source)-1] - no_voice[len(source)-1], vocals[-1], atol=2e-7, rtol=0)
    assert report['vocal_component_gain_before_global'] == 1.0
    assert report['vocal_component_frames_preserved'] == len(source) - kw['previous_bar_frame']


def test_original_voice_overlap_is_reported_without_voiceless_claim():
    source, vocals, bed, effect, kw = fixture()
    output, report = assemble(source, vocals, bed, effect, kw)
    assert report['vocal_overlap_outro_frames'] == len(source) - kw['entry_frame']
    assert report['vocal_tail_in_outro'] is True
    expected = (bed[:len(source)-kw['entry_frame']].astype(np.float64) + vocals[kw['entry_frame']:]).astype(np.float32)
    assert np.array_equal(output[kw['entry_frame']:len(source)], expected)


def test_outro_copies_only_supplied_instrumental_bed_without_intro_pickup():
    source, vocals, bed, effect, kw = fixture()
    source[:] = .375
    vocals[:] = 0
    output, report = assemble(source, vocals, bed, effect, kw)
    assert np.array_equal(output[kw['entry_frame']:], bed)
    assert report['outro_contains_intro_pickup'] is False
    assert np.array_equal(output[len(source):], bed[len(source)-kw['entry_frame']:])


def test_whoosh_can_change_only_the_observed_preceding_bar():
    source, vocals, bed, effect, kw = fixture()
    baseline, _ = assemble(source, vocals, bed, effect, kw)
    effect[2:-2] = .03125
    changed, report = assemble(source, vocals, bed, effect, kw)
    assert np.array_equal(changed[:kw['previous_bar_frame']], baseline[:kw['previous_bar_frame']])
    assert np.array_equal(changed[kw['entry_frame']:], baseline[kw['entry_frame']:])
    actual = changed[kw['previous_bar_frame']:kw['entry_frame']].astype(np.float64) - baseline[kw['previous_bar_frame']:kw['entry_frame']]
    assert np.allclose(actual, effect, atol=2e-7, rtol=0)
    assert report['effect_source_span_frames'] == [kw['previous_bar_frame'], kw['entry_frame']]


def test_effect_must_have_exact_preceding_bar_geometry():
    source, vocals, bed, effect, kw = fixture()
    for bad in (effect[:-1], effect[:, :1], effect.astype(np.float64), np.zeros_like(bed)):
        with pytest.raises(ValueError):
            assemble(source, vocals, bed, bad, kw)


def test_entry_and_preceding_bar_must_be_consecutive_observed_downbeats():
    source, vocals, bed, effect, kw = fixture()
    for observed in ([384, 448, 576, 640], [384, 448, 480, 512, 576],
                     [384, 448, 448, 512], [512, 448, 576], [384, True, 512]):
        with pytest.raises(ValueError):
            assemble(source, vocals, bed, effect, kw, observed_downbeats_frames=observed)


def test_no_global_tempo_or_fractional_entry_substitutes_for_native_bar_evidence():
    source, vocals, bed, effect, kw = fixture()
    for change in (dict(entry_frame=512.5), dict(entry_frame=True), dict(previous_bar_frame=-1),
                   dict(previous_bar_frame=512), dict(observed_downbeats_frames=[])):
        with pytest.raises(ValueError):
            assemble(source, vocals, bed, effect, kw, **change)


def test_all_original_tail_must_fit_inside_eight_bar_outro():
    source, vocals, bed, effect, kw = fixture()
    long_source = np.zeros((kw['entry_frame'] + len(bed) + 1, 2), np.float32)
    with pytest.raises(ValueError):
        assemble(long_source, np.zeros_like(long_source), bed, effect, kw)
    boundary = np.full((kw['entry_frame'] + len(bed), 2), .0625, np.float32)
    output, _ = assemble(boundary, boundary.copy(), bed, effect, kw)
    assert np.array_equal(output[-1], (bed[-1].astype(np.float64) + boundary[-1]).astype(np.float32))


def test_eight_bar_bed_requires_nine_exact_ordered_native_offsets():
    source, vocals, bed, effect, kw = fixture()
    for offsets in ([0, 64, 128, 192, 256], [0, 64, 128, 192, 256, 320, 384, 448, 511],
                    [0, 64, 128, 192, 256, 320, 384, 384, 512],
                    [0, True, 128, 192, 256, 320, 384, 448, 512]):
        with pytest.raises(ValueError):
            assemble(source, vocals, bed, effect, kw, bed_bar_offsets_frames=offsets)


def test_native_stereo_source_vocal_and_bed_geometry_is_not_cropped_or_resampled():
    source, vocals, bed, effect, kw = fixture()
    for bad in (vocals[:-1], vocals[:, :1], vocals.astype(np.float64)):
        with pytest.raises(ValueError):
            assemble(source, bad, bed, effect, kw)
    for bad in (bed[:, :1], bed.astype(np.float64), bed[:0]):
        with pytest.raises(ValueError):
            assemble(source, vocals, bad, effect, kw)
    for rate in (0, True, 44100.5, float('nan')):
        with pytest.raises(ValueError):
            D.assemble_outro(source, vocals, bed, effect, rate, **kw)


def test_nonfinite_or_unbounded_source_components_refuse():
    source, vocals, bed, effect, kw = fixture()
    for index in range(4):
        for invalid in (np.nan, np.inf, -np.inf, 1e7):
            arrays = [x.copy() for x in (source, vocals, bed, effect)]
            arrays[index][0, 0] = invalid
            with pytest.raises(ValueError):
                assemble(*arrays, kw)


def test_end_fade_must_not_touch_any_original_vocal_frame():
    source, vocals, bed, effect, kw = fixture()
    with pytest.raises(ValueError):
        assemble(source, vocals, bed, effect, kw, end_fade_frames=len(bed))
    for invalid in (-1, True, 1.5):
        with pytest.raises(ValueError):
            assemble(source, vocals, bed, effect, kw, end_fade_frames=invalid)
    plain, _ = assemble(source, vocals, bed, effect, kw)
    faded, _ = assemble(source, vocals, bed, effect, kw, end_fade_frames=64)
    assert np.array_equal(faded[:len(source)], plain[:len(source)])
    assert np.array_equal(faded[:-64], plain[:-64])
    assert not np.any(faded[-1])


def test_raw_assembly_does_not_compress_normalize_or_double_master():
    source, vocals, bed, effect, kw = fixture()
    vocals[:] = .75
    source[:] = .875
    bed[:] = .5
    output, report = assemble(source, vocals, bed, effect, kw)
    assert np.array_equal(output[kw['entry_frame']:len(source)], np.full((len(source)-kw['entry_frame'], 2), 1.25, np.float32))
    assert float(np.max(np.abs(output))) > 1
    assert report['vocal_component_gain_before_global'] == 1.0


def test_tail_selection_uses_observed_native_anchors_and_fits_complete_tail():
    source = np.full((1024, 2), .125, np.float32)
    source[768:] = .0625
    vocals = np.full_like(source, .03125)
    drums = np.full_like(source, .0625)
    other = np.full_like(source, .015625)
    before = [x.tobytes() for x in (source, drums, other, vocals)]
    anchors = list(range(0, 1025, 128))
    report = D.analyze_tail(source, drums, other, vocals, 8000, observed_downbeats_frames=anchors)
    selection = D.select_tail_entry(report, 256)
    assert selection['entry_frame'] == 768 and selection['previous_bar_frame'] == 640
    assert selection['fade_onset_frame'] == 768
    assert len(source) - selection['entry_frame'] <= 256
    assert selection['explicit_diagnostic_override'] is False
    assert before == [x.tobytes() for x in (source, drums, other, vocals)]


def test_explicit_tail_override_cannot_fabricate_anchor_or_truncate_original_tail():
    source = np.full((1024, 2), .125, np.float32)
    report = D.analyze_tail(source, source.copy(), source.copy(), np.zeros_like(source), 8000,
                            observed_downbeats_frames=list(range(0, 1025, 128)))
    boundary = D.select_tail_entry(report, 512, entry_source_frame=512)
    assert boundary['entry_frame'] == 512 and boundary['explicit_diagnostic_override'] is True
    for unsupported in (500, 128, True, 512.5):
        with pytest.raises(ValueError):
            D.select_tail_entry(report, 512, entry_source_frame=unsupported)


def test_sustained_fade_entry_follows_preceding_bar_transition_without_quiet_fallback():
    # The first four bars are energetic; the last four remain substantially quieter.
    # Small later decreases must not move the handoff deeper into the existing fade.
    levels = np.repeat(np.asarray([1., 1., 1., 1., .5, .49, .48, .47], np.float32), 128)
    source = np.column_stack((levels, levels)).astype(np.float32)
    report = D.analyze_tail(source, source.copy(), np.zeros_like(source), np.zeros_like(source), 8000,
                            observed_downbeats_frames=list(range(0, 1025, 128)))
    selection = D.select_tail_entry(report, 512)
    assert selection['entry_frame'] == 512 and selection['previous_bar_frame'] == 384
    assert selection['fade_onset_frame'] == 512
    assert selection['selection_reason'] == 'earliest_terminal_fade_entry_after_preceding_observed_transition'
    assert selection['explicit_diagnostic_override'] is False
    assert selection['global_constant_BPM_used'] is False
    # A shorter bed cannot move entry past the first qualified terminal fade onset.
    # Later anchors would fit, but moving there would abandon the measured transition start.
    with pytest.raises(ValueError):
        D.select_tail_entry(report, 128)


def test_retained_El_Haraka_full_bars_cannot_be_accepted_without_measured_EOF_partial():
    # Immutable bar measurements from failed AUTO run38754018097 (no synthesized audio).
    # TAIL-MEASUREMENTS.original.json SHA256:
    # 2e0efd16ba97f2102dc17c42edab87b56822ff20188b279bee4c357fef61d327
    anchors = [6588540, 6697026, 6804630, 6913116, 7020720, 7128324,
               7235928, 7344414, 7452900, 7560504, 7668108, 7776594]
    rms = [0.19862015923199408, 0.19662699444612589, 0.19463363728458807,
           0.1375089750335373, 0.13490881125574186, 0.14284970461023144,
           0.13665300846984232, 0.17966909883685886, 0.17524000244526827,
           0.174973026586704, 0.05681113556353606]
    report = dict(rate=44100, source_frames=7827840, observed_downbeats_frames=anchors,
                  bars=[dict(start_frame=start, end_frame=end, source_rms=level)
                        for start, end, level in zip(anchors, anchors[1:], rms)])
    # The old run never measured the partial interval7776594..7827840.
    # Full-bar RMS includes a rebound, so it cannot certify the ending by itself.
    # Do not invent this song's missing EOF RMS just to make the selector accept it.
    assert 'terminal_partial' not in report
    with pytest.raises(ValueError, match='terminal_partial_evidence_missing_or_invalid'):
        D.select_tail_entry(report, 862596)


def test_one_final_saved_WAV_MP3_gain_preserves_complete_outro_PCM(tmp_path):
    from djai.quality import master_peak_copy
    rate = 44100
    frames = rate * 4
    t = np.arange(frames) / rate
    original = np.column_stack((.009*np.sin(2*np.pi*997*t), .006*np.sin(2*np.pi*997*t))).astype(np.float32)
    raw = tmp_path/'unmastered-complete-track.wav'
    sf.write(raw, original, rate, subtype='FLOAT')
    before = raw.read_bytes()
    result = master_peak_copy(raw, tmp_path/'once', ceiling_dbfs=-3., export_mp3=True, normalize_peak=True)
    saved, actual_rate = sf.read(result['wav_path'], dtype='float32', always_2d=True)
    gain = result['applied_gain_linear']
    assert gain > 1 and result['normalize_peak'] is True
    assert actual_rate == rate and saved.shape == original.shape
    assert np.array_equal(saved, (original.astype(np.float64)*gain).astype(np.float32))
    assert result['pcm_audit']['uniform_gain_equivalence']
    assert result['limiting_or_compression'] is False and result['lufs_normalization'] is False
    for key in ('wav_levels', 'mp3_levels'):
        assert -3.5 <= result[key]['true_peak_dbfs'] <= -3.
    assert raw.read_bytes() == before


def controlled_render_seam(tmp_path, monkeypatch):
    # Software seam only: no provider, real media, mastering or measured handoff is simulated as evidence.
    root = tmp_path/'case'
    root.mkdir()
    (root/'inputs').mkdir()
    source = np.full((64000, 2), .1875, np.float32)
    vocals = np.full_like(source, .0625)
    arrays = dict(source=source, vocals=vocals, drums=np.full_like(source, .125), other=np.zeros_like(source))
    records = {}
    for role in arrays:
        path = root/'inputs'/(role+'.mp3')
        path.write_bytes(('synthetic software seam '+role).encode())
        records[role] = D.identity(path)
    spec = dict(tail_downbeat_frames=list(range(24000, 64001, 8000)),
                source_mp3_sha256=records['source']['sha256'], sweep=dict(url='unused-software-seam'),
                donor_source_frames=[0, 32000], donor_bar_offsets_frames=[0, 8000, 16000, 24000, 32000],
                eight_bar_bed_offsets_frames=list(range(0, 64001, 8000)), cue_source_frame=10000)
    raw_intro_seen = []
    def write_json(path, value):
        # Match the reused production writer: snapshots cannot be overwritten.
        with path.open('x', encoding='utf-8') as stream:
            json.dump(value, stream)
    def sweep_download(url, path, **kwargs):
        sf.write(path, np.full((480, 2), .125, np.float32), 48000, subtype='PCM_24')
        return D.identity(path)
    def pair(drums, other, rate, offsets):
        return np.concatenate((drums, drums)), dict(final_bar_start_frame=56000)
    def join(base, effect, original, other, cue, final_bar, protected):
        raw = np.concatenate(((base.astype(np.float64)+effect).astype(np.float32), original[cue:]))
        raw_intro_seen.append(raw.copy())
        return raw, dict(software_seam=True)
    old = SimpleNamespace(write_json=write_json, download=sweep_download, pair_intro=pair,
        fit_whoosh=lambda whoosh, rate, frames, final: (np.zeros((frames, 2), np.float32), dict(software_seam=True)),
        match_intro_levels=lambda base, effect, reference, rate, **kw: (base, effect, dict(software_seam=True)),
        join_pair=join)
    monkeypatch.setattr(D, 'dependencies', lambda: (spec, old))
    monkeypatch.setattr(D, 'acquire', lambda *args: (arrays, records))
    master_calls = []
    def master(path, destination, **kwargs):
        raw, rate = sf.read(path, dtype='float32', always_2d=True)
        master_calls.append((Path(path), raw.copy(), dict(kwargs)))
        destination.mkdir()
        wav, mp3 = destination/'mastered.wav', destination/'mastered.mp3'
        sf.write(wav, (raw.astype(np.float64)*.5).astype(np.float32), rate, subtype='FLOAT')
        mp3.write_bytes(b'encoded-output-software-seam-not-a-real-MP3')
        return dict(wav_path=str(wav), mp3_path=str(mp3), applied_gain_linear=.5,
                    output_sha256={wav.name:D.identity(wav)['sha256'], mp3.name:D.identity(mp3)['sha256']})
    monkeypatch.setattr(D, 'master_peak_copy', master)
    monkeypatch.setattr(D, 'audit_intro_handoff', lambda *args: dict(status='passed_engineering_policy', software_seam=True))
    monkeypatch.setattr(D, 'loudness', lambda *args: dict(true_peak_dbfs=-6., software_seam=True))
    actual_info = sf.info
    monkeypatch.setattr(D.sf, 'info', lambda path: SimpleNamespace(duration=1., frames=1, samplerate=44100, channels=2)
                        if Path(path).suffix=='.mp3' else actual_info(path))
    return root, source, raw_intro_seen, master_calls


def test_connected_render_masters_complete_raw_track_once_not_a_mastered_intro(tmp_path, monkeypatch):
    root, source, raw_intro_seen, master_calls = controlled_render_seam(tmp_path, monkeypatch)
    result = D.run(root, 'render', entry_source_frame=48000)
    assert len(master_calls) == 1
    path, raw, options = master_calls[0]
    assert path == root/'unmastered-complete.wav'
    assert options == dict(ceiling_dbfs=-3., export_mp3=True, normalize_peak=True)
    assert result['one_final_mastering_call'] is True
    edit = result['ending_edit_start_output_frame']
    assert np.array_equal(raw[:edit], raw_intro_seen[0][:edit])
    assert np.array_equal(raw[64000:edit], source[10000:40000])
    saved, rate = sf.read(root/'export/full.wav', dtype='float32', always_2d=True)
    assert rate == 44100 and np.array_equal(saved, (raw.astype(np.float64)*.5).astype(np.float32))

def test_failed_handoff_retains_immutable_numeric_snapshots_without_success_or_derivatives(tmp_path, monkeypatch):
    # Explicit software seam: forced downstream rejection is not a real media verdict.
    root, source, raw_intro_seen, master_calls = controlled_render_seam(tmp_path, monkeypatch)
    calls = []
    def reject_outro(path, cue):
        calls.append((Path(path), cue))
        return dict(status='passed_engineering_policy' if len(calls)==1 else 'failed_engineering_policy',
                    software_seam=True, measured_delta_LU=0. if len(calls)==1 else 4.25)
    monkeypatch.setattr(D, 'audit_intro_handoff', reject_outro)
    with pytest.raises(ValueError, match='saved_handoff_exceeds_existing_3LU_policy'):
        D.run(root, 'render', entry_source_frame=48000)
    assert len(master_calls) == 1 and len(calls) == 2
    phases = ['master_saved', 'saved_prefix_checked', 'saved_body_checked', 'handoffs_measured']
    paths = [root/'analysis'/('ENGINEERING-MEASUREMENTS-'+phase+'.json') for phase in phases]
    assert sorted(path.name for path in (root/'analysis').glob('ENGINEERING-MEASUREMENTS-*.json')) == sorted(path.name for path in paths)
    snapshots = [json.loads(path.read_text(encoding='utf-8')) for path in paths]
    assert [snapshot['phase'] for snapshot in snapshots] == phases
    assert [snapshot['prefix_gain_equivalence'] for snapshot in snapshots] == [None, True, True, True]
    assert [snapshot['body_gain_equivalence'] for snapshot in snapshots] == [None, None, True, True]
    assert [snapshot['handoffs'] for snapshot in snapshots[:3]] == [None, None, None]
    actual = snapshots[-1]['handoffs']
    assert actual['intro'] == dict(status='passed_engineering_policy', software_seam=True, measured_delta_LU=0.)
    assert actual['outro'] == dict(status='failed_engineering_policy', software_seam=True, measured_delta_LU=4.25)
    # Numeric/master-output evidence is copied; local mastering paths are excluded.
    for snapshot in snapshots:
        assert set(snapshot['mastering']) == {'applied_gain_linear', 'output_sha256'}
        assert snapshot['mastering']['applied_gain_linear'] == .5
        assert set(snapshot['mastering']['output_sha256']) == {'mastered.wav', 'mastered.mp3'}
        assert str(root) not in json.dumps(snapshot)
    assert snapshots[1]['saved_sample_rate_hz'] == snapshots[1]['expected_sample_rate_hz'] == 44100
    assert snapshots[1]['prefix_frames'] == 94000 and snapshots[2]['body_frames'] == 30000
    # The early files keep their earlier phase state despite later measurement mutations.
    assert json.loads(paths[0].read_text(encoding='utf-8'))['handoffs'] is None
    with pytest.raises(FileExistsError):
        paths[0].open('x', encoding='utf-8')
    # Full mastered audio can exist for diagnosis; accepted derivatives/results cannot.
    assert (root/'export/full.wav').is_file() and (root/'export/full.mp3').is_file()
    for path in (root/'export/RESULT.json', root/'export/outro.wav', root/'export/tail-preview.wav'):
        assert not path.exists()


def terminal_tail_fixture(levels, *, partial_frames=3200, partial_level=.5):
    # Native8kHz stereo, .5-second complete intervals; EOF evidence is separate.
    complete = np.repeat(np.asarray(levels, np.float32), 4000)
    samples = np.concatenate((complete, np.full(partial_frames, partial_level, np.float32)))
    source = np.column_stack((samples, samples)).astype(np.float32)
    anchors = list(range(0, len(complete)+1, 4000))
    report = D.analyze_tail(source, source.copy(), np.zeros_like(source), np.zeros_like(source), 8000,
                            observed_downbeats_frames=anchors)
    return source, anchors, report


def test_analyze_tail_measures_partial_EOF_without_inventing_complete_bar_or_anchor():
    source, anchors, report = terminal_tail_fixture([1., 1., 1., .5])
    partial = report['terminal_partial']
    assert report['observed_downbeats_frames'] == anchors
    assert len(report['bars']) == len(anchors)-1
    assert partial['start_frame'] == anchors[-1] == 16000
    assert partial['end_frame'] == len(source) == 19200
    assert partial['frames'] == 3200 and partial['duration_seconds'] == .4
    assert partial['is_complete_observed_bar'] is False and partial['status'] == 'measured'
    assert partial['source_rms'] == partial['roles']['source']['rms'] == .5
    assert partial['roles']['source']['sample_peak'] == .5
    assert len(source) not in report['observed_downbeats_frames']
    _, empty_anchors, empty = terminal_tail_fixture([1., 1., .5, .5], partial_frames=0)
    assert empty['terminal_partial']['status'] == 'empty_at_observed_EOF'
    assert empty['terminal_partial']['frames'] == 0
    assert empty['terminal_partial']['duration_seconds'] == 0.
    assert empty['terminal_partial']['source_rms'] is None
    assert empty['observed_downbeats_frames'] == empty_anchors
    selection = D.select_tail_entry(empty, 8000)
    assert selection['fade_onset_frame'] == selection['entry_frame'] == 8000
    assert selection['previous_bar_frame'] == 4000
    assert selection['fade_confirmation'] == 'two_complete_intervals'


def test_terminal_fade_ignores_temporary_dip_rebound_and_never_searches_later_to_fit():
    # The early low pair is followed by a high rebound. Only the later fade persists.
    source, anchors, report = terminal_tail_fixture([1., 1., .5, .5, 1., .5, .5])
    selection = D.select_tail_entry(report, 16000)
    assert selection['fade_onset_frame'] == selection['entry_frame'] == 20000
    assert selection['previous_bar_frame'] == 16000
    assert selection['selection_reason'] == 'earliest_terminal_fade_entry_after_preceding_observed_transition'
    assert selection['fade_confirmation'] == 'two_complete_intervals'
    assert selection['explicit_diagnostic_override'] is False
    assert selection['global_constant_BPM_used'] is False
    assert len(source)-selection['entry_frame'] == 11200
    # A later observed entry24000 could fit, but must not replace the selected onset.
    with pytest.raises(ValueError, match='observed_fade_transition_does_not_fit_complete_original_tail'):
        D.select_tail_entry(report, 11199)


def test_one_complete_terminal_fade_requires_400ms_of_noncontradictory_EOF_evidence():
    _, _, report = terminal_tail_fixture([1., 1., 1., .5], partial_frames=3200)
    selection = D.select_tail_entry(report, 8000)
    assert selection['entry_frame'] == selection['fade_onset_frame'] == 12000
    assert selection['previous_bar_frame'] == 8000
    assert selection['fade_confirmation'] == 'one_complete_interval_plus_EOF_partial_at_least_400ms'
    for kwargs in (dict(partial_frames=3199), dict(partial_level=1.), dict(partial_frames=0)):
        _, _, unsupported = terminal_tail_fixture([1., 1., 1., .5], **kwargs)
        with pytest.raises(ValueError, match='no_supported_terminal_fade_or_energetic_tail'):
            D.select_tail_entry(unsupported, 8000)


def test_missing_or_malformed_terminal_partial_evidence_refuses_before_selection():
    _, _, report = terminal_tail_fixture([1., 1., 1., .5])
    mutations = [('start_frame', 16001), ('end_frame', 19199), ('frames', 3199),
                 ('duration_seconds', .5), ('is_complete_observed_bar', True),
                 ('status', 'invented_complete_bar'), ('source_rms', float('nan'))]
    absent = json.loads(json.dumps(report))
    absent.pop('terminal_partial')
    with pytest.raises(ValueError, match='terminal_partial_evidence_missing_or_invalid'):
        D.select_tail_entry(absent, 8000)
    for key, value in mutations:
        malformed = json.loads(json.dumps(report))
        malformed['terminal_partial'][key] = value
        with pytest.raises(ValueError, match='terminal_partial_evidence_missing_or_invalid'):
            D.select_tail_entry(malformed, 8000)


def test_measured_El_Haraka_terminal_fade_is_entry_and_transition_finishes_before_quiet_bar():
    # Real run38760176243 TAIL-MEASUREMENTS.json SHA256:
    # a41390ce30424b1570fdf6b1f553aa879a2a1e775ec84cf89a64e362c00699da
    # This fixture includes the actually measured EOF partial; no RMS is invented.
    report = {'rate': 44100,
 'source_frames': 7827840,
 'observed_downbeats_frames': [6588540,
                               6697026,
                               6804630,
                               6913116,
                               7020720,
                               7128324,
                               7235928,
                               7344414,
                               7452900,
                               7560504,
                               7668108,
                               7776594],
 'terminal_partial': {'duration_seconds': 1.1620408163265306,
                      'end_frame': 7827840,
                      'frames': 51246,
                      'is_complete_observed_bar': False,
                      'roles': {'drums': {'rise_is_not_phonation_or_phrase_truth': True,
                                          'rms': 3.505224683692591e-06,
                                          'sample_peak': 0.00012041569425491616,
                                          'strongest_50ms_RMS_rise_frame': 7789824},
                                'other': {'rise_is_not_phonation_or_phrase_truth': True,
                                          'rms': 0.022963194188182916,
                                          'sample_peak': 0.32860755920410156,
                                          'strongest_50ms_RMS_rise_frame': 7796439},
                                'source': {'rise_is_not_phonation_or_phrase_truth': True,
                                           'rms': 0.03634934881127505,
                                           'sample_peak': 0.3349602520465851,
                                           'strongest_50ms_RMS_rise_frame': 7789824},
                                'vocals': {'rise_is_not_phonation_or_phrase_truth': True,
                                           'rms': 0.0281271724772799,
                                           'sample_peak': 0.2889268100261688,
                                           'strongest_50ms_RMS_rise_frame': 7789824}},
                      'source_rms': 0.03634934881127505,
                      'start_frame': 7776594,
                      'status': 'measured'},
 'bars': [{'start_frame': 6588540, 'end_frame': 6697026, 'source_rms': 0.19862015923199408},
          {'start_frame': 6697026, 'end_frame': 6804630, 'source_rms': 0.19662699444612589},
          {'start_frame': 6804630, 'end_frame': 6913116, 'source_rms': 0.19463363728458807},
          {'start_frame': 6913116, 'end_frame': 7020720, 'source_rms': 0.1375089750335373},
          {'start_frame': 7020720, 'end_frame': 7128324, 'source_rms': 0.13490881125574186},
          {'start_frame': 7128324, 'end_frame': 7235928, 'source_rms': 0.14284970461023144},
          {'start_frame': 7235928, 'end_frame': 7344414, 'source_rms': 0.13665300846984232},
          {'start_frame': 7344414, 'end_frame': 7452900, 'source_rms': 0.17966909883685886},
          {'start_frame': 7452900, 'end_frame': 7560504, 'source_rms': 0.17524000244526827},
          {'start_frame': 7560504, 'end_frame': 7668108, 'source_rms': 0.174973026586704},
          {'start_frame': 7668108, 'end_frame': 7776594, 'source_rms': 0.05681113556353606}]}
    selection = D.select_tail_entry(report, 862596)
    assert selection['fade_onset_frame'] == selection['entry_frame'] == 7668108
    assert selection['previous_bar_frame'] == 7560504
    assert selection['entry_frame'] - selection['previous_bar_frame'] == 107604
    assert selection['fade_confirmation'] == 'one_complete_interval_plus_EOF_partial_at_least_400ms'
    assert selection['selection_reason'] == 'earliest_terminal_fade_entry_after_preceding_observed_transition'
    assert selection['explicit_diagnostic_override'] is False
    assert selection['global_constant_BPM_used'] is False
    assert selection['complete_original_tail_fits_bed'] is True
    assert report['source_frames'] - selection['entry_frame'] == 159732
    assert selection['entry_frame'] + 862596 - report['source_frames'] == 702864
    assert selection['entry_frame'] + 862596 - 4410 >= report['source_frames']
    # A later observed anchor would fit159731, but must not override the first onset.
    with pytest.raises(ValueError, match='observed_fade_transition_does_not_fit_complete_original_tail'):
        D.select_tail_entry(report, 159731)
