"""Runtime-checked adapter contracts. Unknown is never replaced by a default."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math
import re

CONTRACT_VERSION = '1.0.0'
STATUSES = {'measured', 'estimated', 'unavailable', 'unsupported', 'failed'}
UNCERTAINTIES = {'not_applicable', 'uncalibrated_heuristic', 'uncalibrated_model', 'unavailable'}


def timestamps(values, duration: float, name: str) -> list[float]:
    if not isinstance(values, list):
        raise ValueError(f'{name} must be a list.')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v)
           or v < 0 or v > duration + .001 for v in values):
        raise ValueError(f'{name} contains invalid/out-of-range timestamps.')
    if any(a >= b for a, b in zip(values, values[1:])):
        raise ValueError(f'{name} must contain strictly increasing timestamps.')
    return values


@dataclass(frozen=True)
class AdapterEvidence:
    capability: str
    method: str
    implementation_version: str
    status: str
    source_sha256: str
    duration_seconds: float
    analysis_sample_rate_hz: int
    uncertainty_kind: str
    configuration: dict
    checkpoint_sha256: str | None = None
    time_origin_seconds: float = 0.0
    contract_version: str = CONTRACT_VERSION

    def to_dict(self) -> dict:
        if self.status not in STATUSES or self.uncertainty_kind not in UNCERTAINTIES:
            raise ValueError('Invalid adapter status or uncertainty semantics.')
        if not re.fullmatch('[0-9a-f]{64}', self.source_sha256):
            raise ValueError('Adapter source must have a SHA-256 identity.')
        if self.checkpoint_sha256 is not None and not re.fullmatch('[0-9a-f]{64}', self.checkpoint_sha256):
            raise ValueError('Invalid checkpoint identity.')
        if not math.isfinite(self.duration_seconds) or self.duration_seconds <= 0:
            raise ValueError('Invalid adapter duration.')
        if not self.method or not self.implementation_version or self.analysis_sample_rate_hz <= 0:
            raise ValueError('Missing adapter method, version or sample rate.')
        result = asdict(self)
        json.dumps(result, allow_nan=False)
        return result


def validate_report(report: dict) -> None:
    """Validate shared invariants before caching, evaluating or exporting."""
    if report.get('schema_version') not in {'0.1.0', '0.2.0'}:
        raise ValueError('Unsupported report schema version.')
    source = report['source']
    duration = source['duration_seconds']
    if not math.isfinite(duration) or duration <= 0 or not re.fullmatch('[0-9a-f]{64}', source['sha256']):
        raise ValueError('Invalid report source identity/duration.')
    activity=report['analysis'].get('dedicated_voice_activity')
    if activity is not None:
        from .dedicated_voice_activity import validate_activity
        summary=validate_activity(activity,source)
        if activity.get('whole_source_query')!=summary:raise ValueError('Dedicated activity summary mismatch.')
    rhythm = report['analysis']['rhythm']
    timestamps(rhythm['beats_seconds'], duration, 'beats')
    timestamps(rhythm.get('downbeats_seconds', []), duration, 'downbeats')
    if 'pulse_cycles' in report['analysis']:
        from .pulse_cycles import validate_pulse_cycles
        validate_pulse_cycles(report['analysis']['pulse_cycles'],rhythm,duration)
    if rhythm['status'] != 'estimated' and rhythm['bpm'] is not None:
        raise ValueError('An unavailable rhythm cannot assert a BPM.')
    if rhythm['bpm'] is not None and (not math.isfinite(rhythm['bpm']) or rhythm['bpm'] <= 0):
        raise ValueError('Invalid BPM.')
    timestamps([r['time_seconds'] for r in report['analysis']['structure']['boundary_candidates']], duration, 'boundaries')
    timestamps([r['time_seconds'] for r in report['analysis']['timbre']['frames']], duration, 'feature frames')
    for row in report['analysis'].get('sound_evidence',{}).get('intervals',[]):
        timestamps([row['start_seconds'],row['end_seconds']],duration,'sound interval')
        if not 0 <= row['vocal_score'] <= 1 or not 0 <= row['instrument_score'] <= 1:
            raise ValueError('Invalid sound evidence scores.')
    lyrics = report['analysis'].get('lyrics')
    semantic = report['analysis'].get('semantic_structure')
    if semantic:
        if semantic['source_sha256'] != source['sha256']:
            raise ValueError('Semantic evidence belongs to another source.')
        previous_end = 0
        for row in semantic['segments']:
            timestamps([row['start_seconds'],row['end_seconds']],duration+.001,'semantic interval')
            if row['start_seconds'] < previous_end:
                raise ValueError('Semantic intervals overlap.')
            previous_end = row['end_seconds']
            if row['candidate_label'] is not None and row['candidate_label'] not in semantic['vocabulary']:
                raise ValueError('Unknown semantic vocabulary label.')
            if any(not 0 <= a['score'] <= 1 for a in row['alternatives']):
                raise ValueError('Invalid semantic score.')
    for row in report['analysis'].get('harmony', {}).get('intervals', []):
        timestamps([row['start_seconds'], row['end_seconds']], duration, 'harmony interval')
        if any(not 0 <= alternative['similarity'] <= 1.000001 for alternative in row['alternatives']):
            raise ValueError('Invalid harmonic similarity.')
    attacks=report['analysis'].get('attacks',{}).get('events',[])
    timestamps([r['time_seconds'] for r in attacks],duration,'attack events')
    for row in report['analysis'].get('timing',{}).get('events',[]):
        timestamps([row['time_seconds']],duration,'relative attack event')
        if not 0<=row['phase']<1 or not math.isfinite(row['beat_duration_seconds']) or row['beat_duration_seconds']<=0:
            raise ValueError('Invalid beat-relative attack phase.')
    activity=report['analysis'].get('source_activity')
    loops=report['analysis'].get('loop_regions')
    if loops is not None:
        from .loop_regions import validate_loop_regions, analysis_inputs_digest
        validate_loop_regions(loops,source['sha256'],duration)
        if loops['configuration']['analysis_inputs_sha256']!=analysis_inputs_digest(report):
            raise ValueError('Loop observations belong to different analysis inputs; recompute them.')
    if activity is not None:
        if activity['source_sha256'] != source['sha256']:
            raise ValueError('Source activity belongs to another recording.')
        end=0.0
        for window in activity['windows']:
            timestamps([window['start_seconds'],window['end_seconds']],duration+.001,'source activity')
            if abs(window['start_seconds']-end)>1e-6 or window['end_seconds']<=window['start_seconds']:
                raise ValueError('Source activity windows must cover a contiguous timeline.')
            end=window['end_seconds']
            if set(window['stems']) != {'drums','bass','other','vocals'}:
                raise ValueError('Source activity must retain all four broad stems.')
            shares=[]
            for item in window['stems'].values():
                if any(not math.isfinite(item[key]) or item[key]<0 for key in ('rms','sample_peak')):
                    raise ValueError('Invalid source activity level.')
                if item['rms']>item['sample_peak']+1e-7:
                    raise ValueError('Source RMS cannot exceed its sample peak.')
                if item['rms_dbfs'] is not None and not math.isfinite(item['rms_dbfs']):
                    raise ValueError('Invalid source activity decibel level.')
                share=item['sum_stem_energy_fraction']
                if share is not None and (not math.isfinite(share) or not 0<=share<=1):
                    raise ValueError('Invalid source energy fraction.')
                shares.append(share)
            if any(v is None for v in shares):
                if not all(v is None for v in shares) or any(v['rms']!=0 for v in window['stems'].values()):
                    raise ValueError('Null fractions require all stems to have zero energy.')
            elif abs(sum(shares)-1)>1e-6:
                raise ValueError('Source energy fractions must sum to one.')
        if abs(end-activity['duration_seconds'])>1e-6 or abs(end-duration)>.001:
            raise ValueError('Source activity does not cover the recording.')
    bass_pitch=report['analysis'].get('bass_pitch')
    if bass_pitch is not None:
        if bass_pitch['source_sha256']!=source['sha256'] or abs(bass_pitch['duration_seconds']-duration)>.001:
            raise ValueError('Bass pitch source timeline mismatch.')
        timestamps([r['time_seconds'] for r in bass_pitch['frames']],duration,'bass pitch')
        for row in bass_pitch['frames']:
            value=row['frequency_hz']
            if value is not None and (not math.isfinite(value) or not 30<=value<=600):
                raise ValueError('Invalid low-bass pitch estimate.')
    tracked=report['analysis'].get('pitch_tracking',{}).get('frames',[])
    timestamps([r['time_seconds'] for r in tracked],duration,'detailed pitch')
    if any(r['frequency_hz'] is not None and (not math.isfinite(r['frequency_hz']) or r['frequency_hz']<=0) for r in tracked):
        raise ValueError('Invalid detailed pitch frequency.')
    for note in report['analysis'].get('polyphonic_notes',{}).get('note_events',[]):
        timestamps([note['start_seconds'],note['end_seconds']],duration,'polyphonic note')
        if note['end_seconds']<=note['start_seconds'] or not math.isfinite(note['frequency_hz']) or note['frequency_hz']<=0:
            raise ValueError('Invalid polyphonic note.')
        if any(not math.isfinite(value) for value in note.get('pitch_bend_cents',[])):
            raise ValueError('Invalid note bend.')
    for branch in ('pitch_tracking','bass_pitch'):
        payload=report['analysis'].get(branch,{})
        distribution=payload.get('pitch_distribution')
        if distribution is not None:
            from .pitch_distribution import validate_pitch_distribution
            detail=payload.get('derived_pitch',payload)
            config=detail['configuration']
            hop=config.get('hop_seconds',config.get('emitted_hop_seconds'))
            validate_pitch_distribution(distribution,payload['frames'],detail['duration_seconds'],hop)
        modulation=report['analysis'].get(branch,{}).get('modulation')
        if modulation is None:
            continue
        for row in modulation['events']:
            timestamps([row['start_seconds'],row['end_seconds']],duration,'pitch modulation')
            if not math.isfinite(row['rate_hz']) or not 3<=row['rate_hz']<=12 or not math.isfinite(row['sinusoidal_peak_to_peak_cents']) or row['sinusoidal_peak_to_peak_cents']<0:
                raise ValueError('Invalid pitch modulation measurement.')
            concentration=row.get('band_spectral_energy_fraction',row.get('band_variance_fraction'))
            if concentration is None or not math.isfinite(concentration) or not 0<=concentration<=1.000001:
                raise ValueError('Invalid pitch modulation concentration.')
    pitch = report['analysis'].get('pitch', {}).get('frames', [])
    timestamps([row['time_seconds'] for row in pitch], duration, 'pitch frames')
    if any(not math.isfinite(row['frequency_hz']) or row['frequency_hz'] <= 0 for row in pitch):
        raise ValueError('Invalid pitch frequency.')
    for pair in report['analysis']['structure'].get('repetition', {}).get('pairs', []):
        for start in ('first_start_seconds', 'second_start_seconds'):
            timestamps([pair[start], pair[start] + pair['duration_seconds']], duration, 'repeated passage')
        if not 0 <= pair['similarity'] <= 1.000001:
            raise ValueError('Invalid repetition similarity.')
    if lyrics:
        if lyrics['source_sha256'] != source['sha256']:
            raise ValueError('Lyric evidence belongs to another recording.')
        for window in lyrics['windows']:
            timestamps([window['start_seconds'],window['end_seconds']],duration+.1,'lyric window')
            for segment in window['segments']:
                timestamps([segment['start_seconds'],segment['end_seconds']],duration+.1,'lyric segment')
                for word in segment['words']:
                    timestamps([word['start_seconds'],word['end_seconds']],duration+.1,'lyric word')
    for evidence in report.get('evidence', []):
        validated = AdapterEvidence(**evidence).to_dict()
        if validated['source_sha256'] != source['sha256'] or abs(validated['duration_seconds'] - duration) > .001:
            raise ValueError('Adapter provenance does not match the report source.')
    json.dumps(report, allow_nan=False)
