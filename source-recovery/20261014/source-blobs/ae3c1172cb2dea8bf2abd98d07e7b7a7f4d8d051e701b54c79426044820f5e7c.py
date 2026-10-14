"""Coordinate local estimators and record what has and has not been measured."""
from __future__ import annotations

from datetime import datetime, timezone
import importlib.metadata
import json
from pathlib import Path
import time
import uuid

from . import __version__
from .audio import ANALYSIS_RATE, load_audio, probe
from .cache import AnalysisCache, file_hash, fingerprint
from .contracts import AdapterEvidence, validate_report
from .resources import ResourceMonitor


def analyze(path: Path, *, rhythm_method: str = 'auto', use_cache: bool = True,
            cache_root: Path | None = None, sound_tags: bool = False, pitch: bool = False, voice_activity: bool = False,
            rhythm_threads: int = 4) -> dict:
    if type(rhythm_threads) is not int or rhythm_threads not in (2, 4):
        raise ValueError('Rhythm threads must be two or the original four-thread default.')
    if not isinstance(voice_activity,bool):raise ValueError('voice_activity must be boolean.')
    if voice_activity:
        optional_started=time.perf_counter()
        # Cache the reusable base separately; optional failures never poison it.
        base=analyze(path,rhythm_method=rhythm_method,use_cache=use_cache,cache_root=cache_root,sound_tags=sound_tags,pitch=pitch,
                     **({'rhythm_threads':rhythm_threads} if rhythm_threads != 4 else {}))
        from .optional_branches import OptionalBranches
        from .jobs import run_worker
        from .audio import ROOT
        branches=OptionalBranches(base)
        branches.run('Dedicated voice activity','dedicated_voice_activity',lambda:run_worker(path.resolve(),ROOT/'outputs',module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},timeout_seconds=600,memory_mib=3072))
        result=branches.finish()
        result['processing']['base_analysis_elapsed_seconds']=base['processing'].get('elapsed_seconds')
        result['processing']['elapsed_seconds']=round(time.perf_counter()-optional_started,3)
        return result
    started = time.perf_counter()
    path = path.resolve()
    if rhythm_method not in {'auto', 'baseline', 'beat-this'}:
        raise ValueError('Unknown rhythm method.')
    from .models import installed_model
    # A downloaded model is not automatically promoted without music evaluation.
    model = installed_model() if rhythm_method == 'beat-this' else None
    if rhythm_method == 'beat-this' and model is None:
        raise ValueError('Beat model not installed. Run djai install-model; analysis never downloads models.')
    resolved = 'beat-this' if model is not None else 'baseline'
    probe(path)  # Apply source/resource limits even for cache hits.
    before = path.stat()
    source_hash = file_hash(path)
    configuration = {'rhythm_method': resolved, 'checkpoint': model[1]['sha256'] if model else None}
    if model is not None and rhythm_threads != 4:
        configuration['rhythm_threads'] = rhythm_threads
    configuration['pitch'] = pitch
    if sound_tags:
        from .tag_model import installed_tag_model
        tag_manifest = installed_tag_model()
        if tag_manifest is None:
            raise ValueError('Sound model missing. Run install-sound-model first.')
        configuration['sound_model_assets'] = tag_manifest['assets']
    code_hash = fingerprint(configuration)
    cache = AnalysisCache(cache_root)
    cached = cache.get(source_hash, code_hash) if use_cache else None
    if cached is not None:
        after = path.stat()
        if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
            raise ValueError('Source changed during cache lookup.')
        cached['source'].update(name=path.name, path=str(path))
        cached['processing']['cache_hit'] = True
        cached['processing']['original_elapsed_seconds'] = cached['processing']['elapsed_seconds']
        cached['processing']['elapsed_seconds'] = round(time.perf_counter() - started, 3)
        return cached
    with ResourceMonitor() as resource:
        report = _analyze(path, model=model, sound_tags=sound_tags, pitch=pitch,
                          **({'rhythm_threads':rhythm_threads} if rhythm_threads != 4 else {}))
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Source changed during analysis; retry with a stable file.')
    if report['source']['sha256'] != source_hash:
        raise ValueError('Source changed before analysis; retry with a stable file.')
    report['processing'].update(resource.result())
    report['processing'].update(cache_hit=False, configuration=configuration, implementation_fingerprint=code_hash)
    report['processing']['elapsed_seconds'] = round(time.perf_counter() - started, 3)
    validate_report(report)
    if use_cache:
        cache.put(report, code_hash)
    return report


def _analyze(path: Path, model=None, sound_tags=False, pitch=False, rhythm_threads=4) -> dict:
    started = time.perf_counter()
    source, technical, y, warnings = load_audio(path.resolve())
    from .quality import loudness
    technical['loudness'] = loudness(path, source['duration_seconds'])
    from .features import analyze_features
    analysis = analyze_features(y, ANALYSIS_RATE)
    if pitch:
        from .pitch import pitch_candidates
        analysis['pitch'] = pitch_candidates(y, ANALYSIS_RATE)
    if sound_tags:
        from .sound_tags import analyze_sounds
        analysis['sound_evidence'] = analyze_sounds(path, source['duration_seconds'])
    if model is not None:
        from .models import beat_this_rhythm
        analysis['rhythm_baseline'] = analysis['rhythm']
        analysis['rhythm'] = beat_this_rhythm(y, ANALYSIS_RATE, *model,
                                              **({'cpu_threads':rhythm_threads} if rhythm_threads != 4 else {}))
        from .timing import observe_timing
        analysis['timing']=observe_timing([r['time_seconds'] for r in analysis['attacks']['events']],analysis['rhythm']['beats_seconds'])
        analysis['timing']['beat_reference']='Selected BeatThis estimated beat sequence'
    from .pulse_cycles import observe_pulse_cycles
    analysis['pulse_cycles']=observe_pulse_cycles(analysis['rhythm'],source['duration_seconds'])
    capabilities = [
        {'name':'Attack timing and subdivisions','status':'partial','detail':'Acoustic attack candidates and phases relative to the selected estimated beats. Subdivision residuals and two-attack observations do not establish groove intent.'},
        {'name': 'Source audio measurements', 'status': 'measured', 'detail': 'Native-rate sample peak, RMS, near-full-scale fraction, approximate silence and waveform; EBU R128 integrated loudness, loudness range and oversampled true peak. No noise classifier yet.'},
        {'name': 'Tempo and beat positions', 'status': analysis['rhythm']['status'], 'detail': 'Global pulse estimate with half/double alternatives. Heuristic evidence is not a probability; no calibrated music benchmark yet.'},
        {'name': 'Energy and spectral timeline', 'status': 'measured', 'detail': 'Short-window RMS, spectral centroid, low-band power and onset activity. These do not establish mood or musical tension.'},
        {'name': 'Musical sections', 'status': 'partial', 'detail': 'Acoustic change and repeated-passage candidates; verse, chorus and drop roles are not established.'},
        {'name': 'Downbeats and local tempo', 'status': analysis['rhythm']['status'] if model else 'not_implemented', 'detail': 'Local trained beat/downbeat hypotheses and inter-beat tempo; no meter/groove labels or local corpus validation.' if model else 'No downbeat or local tempo model selected.'},
        {'name': 'Vocals, language and instruments', 'status': 'unavailable', 'detail': 'Optional sound, transcription and separation branches were not selected for this report.'},
        {'name': 'Harmony, key and tuning', 'status': 'partial', 'detail': 'Restricted major/minor triad candidates and alternatives from equal-tempered chroma. No established key or maqam; optional monophonic pitch candidates preserve frequency deviations.'},
        {'name': 'Genre and musical style', 'status': 'not_implemented', 'detail': 'No genre, groove family or cultural-style classifier is installed.'},
        {'name': 'Mixing and effects', 'status': 'not_implemented', 'detail': 'This report contains analysis. Separate experimental commands render explicit transitions and set manifests; autonomous DJ performance remains unfinished.'},
    ]
    evidence = []
    cycles=analysis['pulse_cycles']
    evidence.append(AdapterEvidence('pulse_cycles',cycles['method'],__version__,
        'estimated' if cycles['intervals'] else 'unavailable',source['sha256'],source['duration_seconds'],
        ANALYSIS_RATE,'uncalibrated_heuristic',cycles['configuration'],model[1]['sha256'] if model else None).to_dict())
    capabilities.append({'name':'Pulse cycles and interval variation','status':'estimated' if cycles['intervals'] else 'unavailable',
        'detail':'Counts and timing relative to estimated beats/downbeats. Pulse counts do not establish a time signature or intentional meter change.'})
    if sound_tags:
        capabilities = [r for r in capabilities if r['name'] != 'Vocals, language and instruments']
        capabilities.append({'name': 'Vocal and instrument evidence', 'status': 'estimated',
                             'detail': 'Independent PANNs sound candidates in 2-second windows. Content types and instrument scores are uncalibrated; broad vocabulary is not verified accuracy.'})
        capabilities.append({'name': 'Language and lyrics', 'status': 'unavailable', 'detail': 'Optional transcription was not selected for this report.'})
        sounds = analysis['sound_evidence']
        evidence.append(AdapterEvidence('sound_evidence', sounds['method'], __version__, 'estimated',
                        source['sha256'], source['duration_seconds'], 32000, 'uncalibrated_model',
                        sounds['decision_policy'], sounds['model']['assets']['checkpoint.pth']['sha256']).to_dict())
    for capability in (('rhythm', 'timbre', 'structure', 'harmony', 'pitch') if pitch else ('rhythm', 'timbre', 'structure', 'harmony')):
        result = analysis[capability]
        state = result.get('status', 'measured')
        if state == 'candidates':
            state = 'estimated'
        evidence.append(AdapterEvidence(capability, result['method'], __version__, state,
                        source['sha256'], source['duration_seconds'], ANALYSIS_RATE,
                        result.get('score_kind', 'not_applicable' if capability == 'timbre' else 'uncalibrated_heuristic'),
                        {'mono': True}, model[1]['sha256'] if model and capability == 'rhythm' else None).to_dict())
    report = {'schema_version': '0.2.0', 'engine': {'name': 'DJAI Music Map', 'version': __version__},
              'created_at': datetime.now(timezone.utc).isoformat(), 'source': source,
              'technical': technical, 'analysis': analysis, 'capabilities': capabilities,
              'warnings': warnings, 'evidence': evidence,
              'processing': {'elapsed_seconds': round(time.perf_counter() - started, 3),
                             'analysis_sample_rate_hz': ANALYSIS_RATE, 'network_used': False,
                             'libraries': {name: importlib.metadata.version(name) for name in ('librosa', 'numpy', 'scipy', 'soundfile')},
                             'validation_scope': 'Technical tests and narrow development pilots; per-capability evaluation records define tested coverage.'}}
    # Fail explicitly rather than writing JavaScript-only NaN/Infinity into a report.
    json.dumps(report, allow_nan=False)
    return report


def save_report(report: dict, output_root: Path, audio_path: Path | None = None) -> Path:
    from .report import write_html
    if audio_path is not None:
        try:
            matches=file_hash(Path(audio_path))==report['source']['sha256']
        except OSError:
            matches=False
        if not matches:
            audio_path=None
            report['warnings'].append('Original playback omitted: source changed or became unavailable after analysis.')
            report['processing']['status']='partial'
            report['processing']['playback_source_status']='changed_or_unavailable'
        else:
            report['processing']['playback_source_status']='hash_verified_at_report_creation'
    validate_report(report)
    identity = report['source']['sha256'][:10]
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    folder = output_root.resolve() / f'{stamp}-{identity}-{uuid.uuid4().hex[:12]}'
    folder.mkdir(parents=True, exist_ok=False)
    (folder / 'analysis.json').write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    write_html(report, folder / 'report.html', audio_path=audio_path)
    return folder
