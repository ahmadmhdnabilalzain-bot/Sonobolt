"""Frozen synthetic public-path exercise; establishes execution, not DJ artistry."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

import numpy as np
import psutil
import soundfile as sf

from djai.audio import ROOT, _hidden
from djai.cache import atomic_json, file_hash


def inventory():
    return {str(path): file_hash(path) for path in [Path(__file__).resolve(), *sorted((ROOT/'src/djai').glob('*.py'))]}


def worker(folder):
    from djai.mix_job import create_mix
    protocol = json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
    results = []
    for case in protocol['cases']:
        started = time.monotonic()
        manifest = create_mix([Path(p) for p in case['sources']], duration_seconds=case['duration_seconds'],
                              output_root=folder/'jobs')
        row = {'case': case['case'], 'requested_frames': round(case['duration_seconds']*44100),
               'manifest_path': manifest['manifest_path'], 'status': manifest['status'],
               'elapsed_seconds': time.monotonic()-started}
        if manifest['status'] == 'complete':
            render = manifest['render']
            info = sf.info(render['path'])
            peak = 0.; minimum_rms = None
            with sf.SoundFile(render['path']) as audio:
                for block in audio.blocks(blocksize=44100, dtype='float64', always_2d=True):
                    assert np.isfinite(block).all()
                    peak = max(peak, float(np.abs(block).max()))
                    rms = float(np.sqrt(np.mean(block**2)))
                    minimum_rms = rms if minimum_rms is None else min(minimum_rms, rms)
            row.update(actual_frames=info.frames, sample_rate_hz=info.samplerate,
                       channels=info.channels, actual_sample_peak=peak,
                       minimum_one_second_or_final_partial_rms=minimum_rms,
                       planned_source_count=len(manifest['planning']['plan']['tracks']),
                       prepared_source_count=len(render['tracks']),
                       gain_application_count=render['gain_application_count'],
                       output_sha256=file_hash(Path(render['path'])))
            assert info.frames == row['requested_frames'] and info.samplerate == 44100 and info.channels == 2
            assert row['planned_source_count'] == row['prepared_source_count'] == len(case['sources'])
            assert peak <= 10**(-1/20)+1e-6 and render['gain_application_count'] == 1
            assert minimum_rms is not None and minimum_rms > .0001
            # Independently identify each carrier in a dry interval. Synthetic
            # tones make actual contribution measurable without a listener.
            carrier_checks = []
            planned = manifest['planning']['plan']
            for index, track in enumerate(planned['tracks']):
                dry_start = track['start_frame']+(planned['transitions'][index-1]['frames'] if index else 0)
                dry_end = planned['transitions'][index]['start_frame'] if index < len(planned['transitions']) else track['start_frame']+track['frames']
                start = dry_start+(dry_end-dry_start)//4
                count = min(22050, dry_end-start)
                assert count >= 4410
                with sf.SoundFile(render['path']) as audio:
                    audio.seek(start)
                    samples = audio.read(count, dtype='float64', always_2d=True).mean(axis=1)
                power = np.abs(np.fft.rfft(samples*np.hanning(count)))**2
                frequencies = np.fft.rfftfreq(count, 1/44100)
                source_index = case['sources'].index(track['source_path'])
                expected_frequency = 220+32*source_index
                mask = np.abs(frequencies-expected_frequency) <= 6
                baseline = (frequencies > 180) & (frequencies < 1000) & ~mask
                carrier_ratio = float(power[mask].max()/max(float(np.median(power[baseline])), 1e-20))
                assert carrier_ratio > 100
                carrier_checks.append({'track_id': track['track_id'], 'expected_carrier_hz': expected_frequency,
                                       'output_start_frame': start, 'measured_frames': count,
                                       'peak_power_over_background_median': carrier_ratio})
            row['actual_source_carrier_checks'] = carrier_checks
        else:
            row['failure_or_abstention'] = manifest.get('error', manifest.get('planning'))
        results.append(row)
        atomic_json(folder/'worker-results.json', {'cases': results})
    if any(row['status'] != 'complete' for row in results):
        raise ValueError('At least one synthetic public-path case did not complete; retain diagnostics.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker.resolve());return
    if psutil.virtual_memory().available < 1536*1024**2:
        raise ValueError('Insufficient 1536 MiB launch headroom; no fixtures or worker started.')
    folder = ROOT/'benchmarks/autonomous-mix'/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    paths = []
    rate = 16000
    t = np.arange(14*rate)/rate
    phase = np.mod(t, .5)
    kick = .35*np.sin(2*np.pi*70*phase)*np.exp(-phase*40)
    for i in range(20):
        audio = kick+.045*np.sin(2*np.pi*(220+32*i)*t)
        path = folder/'sources'/f'synthetic-{i+1:02d}.wav'
        path.parent.mkdir(exist_ok=True)
        sf.write(path, np.column_stack([audio, .95*audio]), rate, subtype='FLOAT')
        paths.append(path)
    before = inventory()
    archive = folder/'frozen-code';archive.mkdir()
    for name in before:
        path = Path(name)
        shutil.copy2(path, archive/path.name)
    archived_hashes = {name: file_hash(archive/Path(name).name) for name in before}
    if archived_hashes != before or inventory() != before:
        raise ValueError('Frozen code archive or live source changed before execution.')
    source_hashes = {str(path): file_hash(path) for path in paths}
    protocol = {'status': 'frozen_before_execution', 'code_hashes': before,
                'archived_code_hashes': archived_hashes, 'source_hashes': source_hashes,
                'limits': {'timeout_seconds': 600, 'process_tree_rss_mib': 3072, 'available_floor_mib': 256},
                'cases': [{'case': f'{count}-source', 'sources': [str(p) for p in paths[:count]],
                           'duration_seconds': duration} for count, duration in [(2,12.123),(3,18.321),(20,120.456)]],
                'limitations': ['Synthetic regular pulses and distinct carrier tones; no expert DJ or music-quality labels.',
                                'Source inclusion verified through identities and distinct synthetic carriers in dry output intervals; no perceptual contribution rating.',
                                'Sample-peak check does not establish true-peak or artistic-quality acceptance.']}
    atomic_json(folder/'protocol.json', protocol)
    peak = 0;minimum_available = psutil.virtual_memory().available;started = time.monotonic();process = None
    result = {'status': 'running', 'protocol_sha256': file_hash(folder/'protocol.json'), 'output_directory': str(folder)}
    atomic_json(folder/'results.json', result)
    try:
        env = dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', PYTHONUTF8='1')
        with (folder/'worker.log').open('w', encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--worker', str(folder)],
                                       cwd=ROOT, env=env, stdout=log, stderr=log, **_hidden())
            monitored = psutil.Process(process.pid)
            while process.poll() is None:
                try:
                    peak = max(peak, sum(p.memory_info().rss for p in [monitored, *monitored.children(recursive=True)] if p.is_running()))
                except psutil.NoSuchProcess:
                    pass
                minimum_available = min(minimum_available, psutil.virtual_memory().available)
                if peak > 3072*1024**2:
                    raise ValueError('Public-path experiment exceeded its 3072 MiB process-tree budget.')
                if minimum_available < 256*1024**2:
                    raise ValueError('Public-path experiment stopped at the 256 MiB available-memory floor.')
                if time.monotonic()-started > 600:
                    raise ValueError('Public-path experiment exceeded its 600-second deadline.')
                time.sleep(.2)
        if process.returncode:
            raise ValueError('Public-path worker failed; see retained worker.log and partial cases.')
        if (inventory() != before or {str(p): file_hash(p) for p in paths} != source_hashes
                or {name: file_hash(archive/Path(name).name) for name in before} != archived_hashes):
            raise ValueError('Frozen code or source identity changed during execution.')
        results = json.loads((folder/'worker-results.json').read_text(encoding='utf-8'))
        result.update(status='complete', cases=results['cases'], frozen_inputs_unchanged=True,
                      worker_results_sha256=file_hash(folder/'worker-results.json'))
    except BaseException as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        if process is not None and process.poll() is None:
            try:
                descendants = psutil.Process(process.pid).children(recursive=True)
            except psutil.NoSuchProcess:
                descendants = []
            for child in descendants:
                try:child.kill()
                except psutil.NoSuchProcess:pass
            process.kill();process.wait()
        result.update(elapsed_seconds=time.monotonic()-started, peak_process_tree_rss_mib=peak/1024**2,
                      minimum_available_memory_mib=minimum_available/1024**2)
        atomic_json(folder/'results.json', result)
        print(folder/'results.json')


if __name__ == '__main__':
    main()
