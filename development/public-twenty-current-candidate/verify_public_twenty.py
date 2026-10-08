"""Frozen actual customer-CLI exercise; establishes execution, not DJ artistry."""
import argparse
import hashlib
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


DRIVER_POLICY = 'actual-public-cli-supervised-automatic-analysis-v2'


def inventory():
    return {str(path): file_hash(path) for path in [Path(__file__).resolve(), *sorted((ROOT/'src/djai').glob('*.py'))]}


def read_receipt(path):
    """Bind finite JSON to the exact parsed buffer and stable on-disk bytes."""
    path = Path(path)
    if path.stat().st_size > 16*1024**2:
        raise ValueError('Experiment receipt exceeds the 16 MiB JSON budget.')
    identity = file_hash(path)
    with path.open('rb') as stream:
        payload = stream.read(16*1024**2+1)
    if len(payload) > 16*1024**2:
        raise ValueError('Experiment receipt grew beyond its JSON budget.')
    def invalid(value):
        raise ValueError('Nonfinite experiment receipt: '+value)
    value = json.loads(payload.decode('utf-8'), parse_constant=invalid)
    if hashlib.sha256(payload).hexdigest() != identity or file_hash(path) != identity:
        raise ValueError('Experiment receipt changed during its read.')
    return value, identity


def retain_artifact(identities, path, expected_sha=None):
    """Keep the first observed byte identity; later observations cannot replace it."""
    path = Path(path).resolve()
    before = path.stat().st_size
    identity = {'sha256': file_hash(path), 'bytes': before}
    if path.stat().st_size != before or (expected_sha is not None and identity['sha256'] != expected_sha):
        raise ValueError('Experiment artifact changed during validation: '+str(path))
    if str(path) in identities and identities[str(path)] != identity:
        raise ValueError('Previously verified experiment artifact changed: '+str(path))
    identities[str(path)] = identity
    return identity


def verify_artifacts(identities):
    if not isinstance(identities, dict) or not identities:
        raise ValueError('Experiment case has no retained artifact identities.')
    for name, expected in identities.items():
        path = Path(name)
        if (not path.is_absolute() or not isinstance(expected, dict)
                or set(expected) != {'sha256', 'bytes'}
                or isinstance(expected['bytes'], bool) or not isinstance(expected['bytes'], int)
                or expected['bytes'] < 0 or not isinstance(expected['sha256'], str)
                or len(expected['sha256']) != 64
                or any(char not in '0123456789abcdef' for char in expected['sha256'])):
            raise ValueError('Invalid experiment artifact identity.')
        if path.stat().st_size != expected['bytes'] or file_hash(path) != expected['sha256']:
            raise ValueError('Retained experiment artifact changed: '+name)


def observe_owned(process, remembered):
    """Sample remembered PID/birth pairs; this is not kernel containment."""
    if process.poll() is None:
        try:
            root = psutil.Process(process.pid)
            birth = root.create_time()
            if remembered.get(root.pid, birth) != birth:
                raise ValueError('Experiment worker identity changed during observation.')
            children = root.children(recursive=True)
            if psutil.Process(root.pid).create_time() != birth:
                raise ValueError('Experiment worker identity changed during child discovery.')
            for child in [root, *children]:
                try:
                    remembered.setdefault(child.pid, child.create_time())
                except psutil.NoSuchProcess:
                    pass
        except psutil.NoSuchProcess:
            if process.poll() is None:
                raise ValueError('Cannot observe the running experiment worker.') from None
    alive, rss = [], 0
    for pid, birth in remembered.items():
        try:
            current = psutil.Process(pid)
            if current.create_time() == birth and current.is_running() and current.status() != psutil.STATUS_ZOMBIE:
                rss += current.memory_info().rss
                alive.append(current)
        except psutil.NoSuchProcess:
            pass
    return rss, alive


def cleanup_owned(process, remembered):
    """Stop only observed matching identities, including reparented children."""
    deadline = time.monotonic()+5
    errors = []

    def remembered_alive():
        survivors = []
        for pid, birth in list(remembered.items()):
            try:
                child = psutil.Process(pid)
                if child.create_time() == birth and child.is_running() and child.status() != psutil.STATUS_ZOMBIE:
                    survivors.append(child)
            except psutil.NoSuchProcess:
                pass
            except (OSError, psutil.Error, ValueError) as error:
                detail = 'Remembered process observation failed: '+str(error)
                if detail not in errors:
                    errors.append(detail)
        return survivors

    try:
        observe_owned(process, remembered)
    except (OSError, psutil.Error, ValueError) as error:
        errors.append('Final child discovery failed: '+str(error))
    # Discovery failure must not skip cleanup of identities already observed.
    alive = remembered_alive()
    initial = [child.pid for child in alive]
    for child in reversed(alive):
        try:
            current = psutil.Process(child.pid)
            if current.create_time() == remembered[child.pid]:
                current.kill()
        except psutil.NoSuchProcess:
            pass
        except (OSError, psutil.Error, ValueError) as error:
            errors.append(str(error))
    if process.poll() is None:
        try:
            process.wait(timeout=max(.001, deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            errors.append('Experiment worker did not exit within the five-second cleanup bound.')
    while True:
        alive = remembered_alive()
        if not alive or time.monotonic() >= deadline:
            break
        time.sleep(.05)
    return {'observed_process_count': len(remembered), 'alive_before_cleanup': initial,
            'remaining_observed_pids': [child.pid for child in alive], 'errors': errors,
            'cleanup_complete': not alive and not errors,
            'scope': 'Observed matching PID/birth pairs only; unobserved descendants excluded.'}


def automatic_execution_evidence(manifest, case, case_root, artifact_identities):
    """Check actual launch/controller/map fields; do not invent context flags."""
    from djai.automatic_analysis import POLICY, BRANCHES

    def receipt(path):
        value, identity = read_receipt(path)
        retain_artifact(artifact_identities, path, identity)
        return value, identity

    controller_paths = list(case_root.glob('ui-job-*/controller-result.json'))
    assert len(controller_paths) == 1, 'The public CLI must create one real supervisor receipt.'
    controller_path = controller_paths[0]
    controller, controller_sha = receipt(controller_path)
    assert controller['status'] == 'complete' and controller['cleanup_complete'] is True
    assert controller['limits'] == {'timeout_seconds': 600, 'memory_mib': 3072,
                                     'available_memory_floor_mib': 256}
    assert Path(controller['worker_manifest_path']) == Path(manifest['manifest_path'])
    assert controller['output_path'] == manifest['render']['path']
    assert controller['output_sha256'] == manifest['render']['output_sha256']
    launch_path = Path(controller['worker_launch_path'])
    assert launch_path == controller_path.parent/'worker-launch.json'
    launch, launch_sha = receipt(launch_path)
    assert launch_sha == controller['worker_launch_sha256']
    assert launch['paths'] == case['sources']
    assert launch['duration_seconds'] == case['duration_seconds'] and launch['instructions'] is None
    execution = launch['execution']
    assert execution['memory_mib'] == 3072 and execution['available_floor_mib'] == 256
    assert execution['deadline_monotonic']-execution['started_monotonic'] == 600
    assert execution['worker_root'] == launch['output_root'] == str(controller_path.parent/'worker')
    assert [item['path'] for item in execution['source_identities']] == case['sources']
    for source in execution['source_identities']:
        assert Path(source['path']).stat().st_size == source['size']
        assert file_hash(Path(source['path'])) == source['sha256']

    automatic = manifest.get('automatic_analysis')
    assert isinstance(automatic, list) and len(automatic) == len(case['sources'])
    assert len(manifest['map_paths']) == len(case['sources'])
    request, _ = receipt(manifest['request_path'])
    planning, _ = receipt(manifest['planning_path'])
    assert planning == manifest['planning']
    tracks = request['tracks']
    observations = []
    for index, (track, map_name, entry) in enumerate(zip(tracks, manifest['map_paths'], automatic)):
        assert entry['track_id'] == track['track_id']
        report, map_sha = receipt(map_name)
        processing = report['processing']
        assert processing['automatic_policy'] == POLICY
        assert processing['status'] == processing['music_understanding_status'] == 'partial'
        assert processing['full_music_understanding'] is False
        assert report['source']['sha256'] == track['source_sha256']
        closure = entry['closure']
        assert closure['policy_version'] == POLICY and closure['full_music_understanding'] is False
        assert closure['source_sha256'] == track['source_sha256']
        assert closure['manifest_path'] == processing['automatic_manifest_path']
        record, record_sha = receipt(closure['manifest_path'])
        assert record['status'] == 'partial' and record['policy_version'] == POLICY
        assert record['source_path'] == track['source_path']
        assert record['source_sha256'] == track['source_sha256']
        assert record['network_used'] is False and record['full_music_understanding'] is False
        assert record['limits']['deadline_monotonic'] == execution['deadline_monotonic']
        assert record['limits']['memory_mib'] == 3072 and record['limits']['available_floor_mib'] == 256
        assert record['limits']['remaining_tracks'] == len(tracks)-index-1
        assert record['limits']['hard_preemption'] == 'enclosing_supervisor_required'
        assert record['branches'] == processing['automatic_branches']
        assert [branch['name'] for branch in record['branches']] == [branch.name for branch in BRANCHES]
        assert all(branch['status'] in {'complete', 'failed', 'unavailable', 'dependency_unavailable',
                    'deferred_budget', 'deferred_memory'} for branch in record['branches'])
        saved_map, saved_map_sha = receipt(record['map_path'])
        assert saved_map == report and saved_map_sha == record['map_sha256']
        assert record['map_path'] == closure['map_path']
        dependencies = closure['dependencies']
        assert isinstance(dependencies, list) and len(dependencies) >= 2
        names = [dependency['path'] for dependency in dependencies]
        assert len(set(names)) == len(names)
        for dependency in dependencies:
            path = Path(dependency['path'])
            assert path.is_absolute() and path.resolve() == path and not path.is_symlink()
            assert path.stat().st_size == dependency['bytes'] and file_hash(path) == dependency['sha256']
            retain_artifact(artifact_identities, path, dependency['sha256'])
        assert any(item['role'] == 'automatic_manifest' and item['path'] == closure['manifest_path']
                   and item['sha256'] == record_sha for item in dependencies)
        assert any(item['role'] == 'automatic_map' and item['path'] == closure['map_path']
                   and item['sha256'] == saved_map_sha for item in dependencies)
        observations.append({'track_id': track['track_id'], 'map_sha256': map_sha,
            'automatic_manifest_path': closure['manifest_path'], 'automatic_manifest_sha256': record_sha,
            'policy': POLICY, 'shared_deadline_monotonic': record['limits']['deadline_monotonic'],
            'dependency_count': len(dependencies),
            'branch_statuses': {branch['name']: branch['status'] for branch in record['branches']}})
    return {'controller_manifest_path': str(controller_path), 'controller_manifest_sha256': controller_sha,
        'worker_launch_path': str(launch_path), 'worker_launch_sha256': launch_sha,
        'cleanup_complete': controller['cleanup_complete'], 'controller_resources': controller['resources'],
        'automatic_analysis': observations}


def worker(folder):
    protocol = json.loads((folder/'protocol.json').read_text(encoding='utf-8'))
    results = []
    deadline = time.monotonic()+protocol['limits']['timeout_seconds']
    for case in protocol['cases']:
        started = time.monotonic()
        case_root = folder/'cli-cases'/case['case']
        case_root.mkdir(parents=True)
        command = [sys.executable, '-m', 'djai', 'create-mix', *case['sources'],
                   '--duration', str(case['duration_seconds']), '--output', str(case_root)]
        stdout_path, stderr_path = case_root/'public-stdout.json', case_root/'public-stderr.log'
        with stdout_path.open('wb') as output, stderr_path.open('wb') as error:
            completed = subprocess.run(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                stdout=output, stderr=error, timeout=max(.001, deadline-time.monotonic()), **_hidden())
        manifest, stdout_sha = read_receipt(stdout_path)
        saved, manifest_sha = read_receipt(manifest['manifest_path'])
        assert saved == manifest, 'Public CLI stdout must equal the saved authoritative core receipt.'
        artifact_identities = {}
        retain_artifact(artifact_identities, stdout_path, stdout_sha)
        retain_artifact(artifact_identities, manifest['manifest_path'], manifest_sha)
        stderr_identity = retain_artifact(artifact_identities, stderr_path)
        row = {'case': case['case'], 'requested_frames': round(case['duration_seconds']*44100),
               'manifest_path': manifest['manifest_path'], 'status': manifest['status'],
               'validation_status': 'pending',
               'manifest_sha256': manifest_sha, 'elapsed_seconds': time.monotonic()-started,
               'command': command, 'returncode': completed.returncode,
               'stdout_path': str(stdout_path), 'stdout_sha256': stdout_sha,
               'stderr_path': str(stderr_path), 'stderr_sha256': stderr_identity['sha256'],
               'artifact_identities': artifact_identities}
        results.append(row)
        atomic_json(folder/'worker-results.json', {'driver_policy': DRIVER_POLICY, 'cases': results})
        if manifest['status'] == 'complete':
            assert completed.returncode == 0
            row['public_execution'] = automatic_execution_evidence(manifest, case, case_root, artifact_identities)
            render = manifest['render']
            retain_artifact(artifact_identities, render['path'], render['output_sha256'])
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
            assert sorted(track['source_path'] for track in manifest['planning']['plan']['tracks']) == sorted(case['sources'])
            assert sorted((track['source_path'], track['source_sha256']) for track in render['tracks']) == sorted(
                (name, protocol['source_hashes'][name]) for name in case['sources'])
            assert row['output_sha256'] == render['output_sha256']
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
        row['validation_status'] = 'complete' if manifest['status'] == 'complete' else 'failed'
        verify_artifacts(artifact_identities)
        atomic_json(folder/'worker-results.json', {'driver_policy': DRIVER_POLICY, 'cases': results})
    if any(row['status'] != 'complete' or row['validation_status'] != 'complete' for row in results):
        raise ValueError('At least one synthetic public-path case did not complete; retain diagnostics.')
    for row in results:
        verify_artifacts(row['artifact_identities'])
    if time.monotonic() > deadline:
        raise ValueError('Public-path worker exceeded its deadline during final case verification.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Public-path verification requires enabled assertions; do not use -O.')
    if args.worker:
        worker(args.worker.resolve());return
    if psutil.virtual_memory().available < 1536*1024**2:
        raise ValueError('Insufficient 1536 MiB launch headroom; no fixtures or worker started.')
    folder = ROOT/'benchmarks/autonomous-mix'/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    original_protocol_path = Path(__file__).resolve().with_name('ORIGINAL-PROTOCOL.json')
    original_protocol, original_protocol_sha = read_receipt(original_protocol_path)
    if (original_protocol_path.stat().st_size != 37015 or original_protocol_sha !=
            '465f4fc194d1768858db06b9158ef477cde1fae13c223fad212c8e3f2b178721'):
        raise ValueError('Original twenty-source protocol identity differs from its published fixture authority.')
    fixture_authorities = {}
    retain_artifact(fixture_authorities, original_protocol_path, original_protocol_sha)
    source_root = ROOT/'benchmarks/autonomous-mix/evaluation-f6019b9121944f5c9b3b780a6cd495d1/sources'
    paths = [source_root/f'synthetic-{index+1:02d}.wav' for index in range(20)]
    chosen_case = {'case': '20-source', 'sources': [str(path) for path in paths],
                   'duration_seconds': 120.456}
    originals = [case for case in original_protocol['cases'] if case['case'] == '20-source']
    if (originals != [chosen_case] or len(original_protocol['source_hashes']) != 20
            or set(original_protocol['source_hashes']) != set(chosen_case['sources'])
            or round(chosen_case['duration_seconds']*44100) != 5312110):
        raise ValueError('The fixed original source order, carrier indices or single-case geometry changed.')
    expected_source_hashes = dict(original_protocol['source_hashes'])
    for path in paths:
        if path.resolve() != path or path.is_symlink() or not path.is_file():
            raise ValueError('An original source is absent or aliased; media regeneration is not permitted.')
        if file_hash(path) != expected_source_hashes[str(path)]:
            raise ValueError('An original twenty-source recording changed.')
        info = sf.info(path)
        if (info.frames, info.samplerate, info.channels, info.subtype) != (224000, 16000, 2, 'FLOAT'):
            raise ValueError('The original fourteen-second FLOAT source geometry changed.')
        if file_hash(path) != expected_source_hashes[str(path)]:
            raise ValueError('An original source changed during header inspection.')
    before = inventory()
    archive = folder/'frozen-code';archive.mkdir()
    for name in before:
        path = Path(name)
        shutil.copy2(path, archive/path.name)
    archived_hashes = {name: file_hash(archive/Path(name).name) for name in before}
    if archived_hashes != before or inventory() != before:
        raise ValueError('Frozen code archive or live source changed before execution.')
    source_hashes = {str(path): file_hash(path) for path in paths}
    if source_hashes != expected_source_hashes:
        raise ValueError('Original source bytes changed before protocol publication.')
    verify_artifacts(fixture_authorities)
    protocol = {'status': 'frozen_before_execution', 'driver_policy': DRIVER_POLICY,
                'invocation': 'python -m djai create-mix SOURCES --duration SECONDS --output OWNED_CASE_ROOT',
                'code_hashes': before,
                'archived_code_hashes': archived_hashes, 'source_hashes': source_hashes,
                'limits': {'timeout_seconds': 600, 'process_tree_rss_mib': 3072, 'available_floor_mib': 256},
                'cases': [chosen_case],
                'original_fixture_protocol': {'path': str(original_protocol_path),
                    'sha256': original_protocol_sha, 'source_count': 20,
                    'source_reuse': 'exact_existing_bytes_in_original_carrier_order_no_regeneration'},
                'limitations': ['Actual customer CLI and supervisor with installed-only automatic analysis; no model assets are acquired by this experiment.',
                                'Synthetic regular pulses and distinct carrier tones; no expert DJ or music-quality labels.',
                                'Source inclusion verified through identities and distinct synthetic carriers in dry output intervals; no perceptual contribution rating.',
                                'Automatic evidence may explicitly remain unavailable/deferred; policy execution is not model or full-understanding accuracy.',
                                'Sample-peak check does not establish true-peak or artistic-quality acceptance.']}
    atomic_json(folder/'protocol.json', protocol)
    peak = 0;minimum_available = psutil.virtual_memory().available;started = time.monotonic();process = None
    remembered = {}
    result = {'status': 'running', 'driver_policy': DRIVER_POLICY,
              'protocol_sha256': file_hash(folder/'protocol.json'), 'output_directory': str(folder)}
    protocol_identity = result['protocol_sha256']
    summary_identity = None
    case_authorities = [dict(fixture_authorities)]

    def verify_frozen():
        if (inventory() != before or {str(p): file_hash(p) for p in paths} != source_hashes
                or {name: file_hash(archive/Path(name).name) for name in before} != archived_hashes
                or file_hash(folder/'protocol.json') != protocol_identity):
            raise ValueError('Frozen code or source identity changed during execution.')
        if summary_identity is not None and file_hash(folder/'worker-results.json') != summary_identity:
            raise ValueError('Verified worker summary identity changed during publication.')
        for identities in case_authorities:
            verify_artifacts(identities)

    def verify_deadline():
        if time.monotonic()-started > 600:
            raise ValueError('Public-path experiment exceeded its 600-second deadline during publication.')

    atomic_json(folder/'results.json', result)
    try:
        env = dict(os.environ, OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', PYTHONUTF8='1')
        with (folder/'worker.log').open('w', encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), '--worker', str(folder)],
                                       cwd=ROOT, env=env, stdout=log, stderr=log, **_hidden())
            while process.poll() is None:
                rss, _ = observe_owned(process, remembered)
                peak = max(peak, rss)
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
        results, summary_identity = read_receipt(folder/'worker-results.json')
        assert results['driver_policy'] == DRIVER_POLICY
        assert [row['case'] for row in results['cases']] == [case['case'] for case in protocol['cases']]
        assert all(row['status'] == row['validation_status'] == 'complete' for row in results['cases'])
        # Keep authority snapshots separate from mutable publication arguments.
        case_authorities = [dict(fixture_authorities), *json.loads(json.dumps(
            [row['artifact_identities'] for row in results['cases']], allow_nan=False))]
        verify_frozen()
        verify_deadline()
        result.update(status='complete', cases=results['cases'], frozen_inputs_unchanged=True,
                      worker_results_sha256=summary_identity)
    except BaseException as error:
        result.update(status='failed', error=f'{type(error).__name__}: {error}')
        raise
    finally:
        unwinding = sys.exc_info()[0] is not None
        cleanup_failure = None
        if process is not None:
            try:
                cleanup = cleanup_owned(process, remembered)
                result['cleanup'] = cleanup
                if (not cleanup['cleanup_complete'] or
                        (result['status'] == 'complete' and cleanup['alive_before_cleanup'])):
                    cleanup_failure = 'Experiment cleanup was incomplete or owned descendants survived its worker.'
            except (OSError, psutil.Error, ValueError) as error:
                cleanup_failure = 'Unable to verify experiment process cleanup: '+str(error)
                result['cleanup'] = {'cleanup_complete': False, 'error': cleanup_failure}
        if cleanup_failure:
            result['cleanup_error'] = cleanup_failure
            if result['status'] == 'complete':
                result.update(status='failed', error=cleanup_failure)
        result.update(elapsed_seconds=time.monotonic()-started, peak_process_tree_rss_mib=peak/1024**2,
                      minimum_available_memory_mib=minimum_available/1024**2)
        try:
            if result['status'] == 'complete':
                verify_frozen()
                verify_deadline()
            intended = json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False)
            atomic_json(folder/'results.json', result)
            print(folder/'results.json')
            if result['status'] == 'complete':
                saved, _ = read_receipt(folder/'results.json')
                if json.dumps(saved, sort_keys=True, separators=(',', ':'), allow_nan=False) != intended:
                    raise ValueError('Published experiment receipt differs from the verified result.')
                # Cleanup and the actual terminal writer have already returned.
                # No mutation callbacks occur between this pass and acceptance.
                verify_frozen()
                verify_deadline()
        except BaseException as error:
            result.update(status='failed', error=f'{type(error).__name__}: {error}')
            atomic_json(folder/'results.json', result)
            if not unwinding:
                raise
        if cleanup_failure and not unwinding:
            raise ValueError(cleanup_failure)


if __name__ == '__main__':
    main()
