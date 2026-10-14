"""Run the actual upstream pipeline on synthetic audio without API requests."""
import json
import os
from pathlib import Path
import tempfile

from local_launcher import ROOT, configure_runtime


def main():
    config = configure_runtime()
    work = Path(tempfile.mkdtemp(prefix='synthetic-check-', dir=config['runtimeRoot']))
    os.chdir(work)
    (work / 'songs').mkdir()
    os.environ.pop('OPENAI_API_KEY', None)
    import numpy as np
    from pydub import AudioSegment
    import soundfile as sf

    rate = 44100
    length = 16
    for index, bpm in enumerate((118, 120, 122), 1):
        times = np.arange(rate * length) / rate
        beat = np.mod(times, 60 / bpm)
        kick = 0.3 * np.sin(2 * np.pi * 65 * times) * np.exp(-beat * 45)
        tone = 0.04 * np.sin(2 * np.pi * (220 + 55 * index) * times)
        stereo = np.column_stack((kick + tone, kick + 0.8 * tone))
        wav = work / f'synthetic-{index}.wav'
        sf.write(wav, stereo, rate)
        segment = AudioSegment.from_wav(str(wav))
        segment.export(work / 'songs' / f'Test Artist - Synthetic {index}.mp3', format='mp3', bitrate='192k')

    import run_pipeline
    import track_analysis_openai_approach
    import bpm_lookup
    import structure_detector
    # Explicitly disable all API clients, including any loaded from a user's environment.
    for module in (track_analysis_openai_approach, bpm_lookup, structure_detector):
        module.client = None
    run_pipeline.run_pipeline('Mix all songs')
    output = work / 'output' / 'mix.mp3'
    decoded = AudioSegment.from_file(str(output))
    assert len(decoded) > 16000, 'Mix must contain more than one synthetic track'
    assert decoded.rms > 0, 'Rendered mix must not be silent'
    plan = json.loads((work / 'output' / 'mixing_plan.json').read_text())
    assert len(plan['mixing_plan']) == 3, 'All three synthetic tracks must be planned'
    stretched = run_pipeline.generate_mix.__globals__['time_stretch_audio'](decoded[:2000], 1.03)
    assert 2020 < len(stretched) < 2110, 'Time-stretch dependency path did not behave as expected'
    report = {
        'passed': True,
        'scope': 'Three synthetic tracks through upstream pipeline with API clients disabled; audio decode/export and time stretch',
        'api_requests': 0,
        'audio_quality_validated': False,
        'live_api_validated': False,
        'synthetic_output': str(output),
        'duration_seconds': len(decoded) / 1000,
        'channels': decoded.channels,
        'planned_tracks': len(plan['mixing_plan']),
    }
    (ROOT / 'installation-check.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
