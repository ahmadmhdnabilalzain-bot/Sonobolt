"""Fresh baseline map plus exact saved voice scores; resource/integration evidence."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import uuid

import psutil

from djai.audio import ROOT, _hidden, executable
from djai.cache import atomic_json, file_hash

SOURCE = ROOT/'benchmarks/jam-alt-pilot/excerpts-155b07f3779f43b88a548e2df4acfc79/en-full-canonical.wav'
SOURCE_SHA = '00d6db93c57a9553b72698858dea55ee69cc3e4d23142095ad7ec8fe2aa8f2d3'
VOICE = ROOT/'benchmarks/veracity-streaming-probe/evaluation-8cb87ed5aec44c56a6c21e1e5d9c0a3b/job-2e403156ff164e35aa61cb532f2d0f5d/voice-activity.json'
VOICE_SHA = '74d950fe7ab5f52c92300c110189b00395fd102c06a8f5eb2b763c61394584d3'
REPLAY = Path(__file__).resolve().with_name('replay_voice_report.py')
NODE = Path('C:/Program Files/nodejs/node.exe')
OUTPUT = ROOT/'benchmarks/voice-report-integration'
LIMITS = {'timeout_seconds': 600, 'process_tree_rss_mib': 3072, 'available_floor_mib': 256,
          'sampling_interval_seconds': .2, 'required_start_available_memory_mib': 1536}


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def code_inventory():
    return {str(path.resolve()): file_hash(path) for path in
            [Path(__file__).resolve(), REPLAY, *sorted((ROOT/'src/djai').glob('*.py'))]}


def runtime_identity():
    binaries = {'python': Path(sys.executable).resolve(), 'node': NODE.resolve(),
                **{name: Path(executable(name)).resolve() for name in ('ffmpeg', 'ffprobe')}}
    return {'python_version': sys.version,
            'binaries': {name: {'path': str(path), 'sha256': file_hash(path)} for name,path in binaries.items()},
            'packages': {dist.metadata['Name']: dist.version for dist in importlib.metadata.distributions()
                         if dist.metadata['Name']}}


def check(folder, protocol):
    if read(folder/'protocol.json') != protocol or code_inventory() != protocol['code_hashes']:
        raise ValueError('Protocol or complete source-module/driver inventory changed.')
    if runtime_identity() != protocol['runtime']:
        raise ValueError('Frozen runtime identity changed.')
    for path,digest in protocol['input_hashes'].items():
        if file_hash(Path(path)) != digest:
            raise ValueError('Bound source or saved voice evidence changed: '+path)
    for relative,digest in protocol['archive_hashes'].items():
        if file_hash(folder/relative) != digest:
            raise ValueError('Frozen code/input snapshot changed: '+relative)


def worker(folder):
    from djai.contracts import validate_report
    from djai.engine import analyze, save_report
    from djai.voice_activity_query import query_voice_activity
    protocol = read(folder/'protocol.json')
    record = {'status': 'running', 'stage': 'preflight'}
    state = folder/'worker-state.json'
    atomic_json(state, record)
    try:
        check(folder, protocol)
        artifact = read(VOICE)
        # Revalidate current saved contents rather than inheriting an earlier
        # experiment's integrity verdict. The old inference is not rerun.
        query = query_voice_activity(artifact, source_sha256=SOURCE_SHA,
                                    start_seconds=0., end_seconds=artifact['source_duration_seconds'])
        record.update(stage='base_analysis', source_sha256=SOURCE_SHA,
                      saved_voice_sha256=VOICE_SHA, saved_voice_semantic_sha256=query['artifact_semantic_sha256'])
        atomic_json(state, record)
        started = time.monotonic()
        report = analyze(SOURCE, rhythm_method='baseline', use_cache=False,
                         sound_tags=False, pitch=False, voice_activity=False)
        validate_report(report)
        if report['source']['sha256'] != SOURCE_SHA or report['processing']['cache_hit'] is not False:
            raise ValueError('Fresh baseline report source/cache identity mismatch.')
        if 'dedicated_voice_activity' in report['analysis']:
            raise ValueError('Base analysis unexpectedly includes new voice inference.')
        base_folder = save_report(report, folder/'base-analysis', audio_path=SOURCE)
        base_path = base_folder/'analysis.json'
        base_result = {'status': 'complete', 'analysis_path': str(base_path),
                       'analysis_sha256': file_hash(base_path), 'html_path': str(base_folder/'report.html'),
                       'html_sha256': file_hash(base_folder/'report.html'),
                       'call_elapsed_seconds': time.monotonic()-started,
                       'analysis_processing': report['processing'],
                       'resource_scope': 'Engine process RSS excludes decoder descendants; supervisor separately samples the complete worker tree.'}
        atomic_json(folder/'base-analysis-result.json', base_result)
        record.update(stage='saved_voice_replay', base_analysis=base_result)
        atomic_json(state, record)
        check(folder, protocol)
        command = [sys.executable, str(REPLAY), '--base-report', str(base_path),
                   '--voice-artifact', str(VOICE), '--source-audio', str(SOURCE),
                   '--output-parent', str(folder/'fusion-replay'), '--node', str(NODE)]
        with (folder/'replay.log').open('w', encoding='utf-8') as log:
            process = subprocess.run(command, cwd=ROOT, stdout=log, stderr=log, **_hidden())
        if process.returncode:
            raise ValueError('Saved voice replay failed; retain replay.log and any replay manifest.')
        replay_paths = list((folder/'fusion-replay').glob('voice-report-replay-*/results.json'))
        if len(replay_paths) != 1:
            raise ValueError('Expected exactly one saved voice replay manifest.')
        replay_path = replay_paths[0];replay = read(replay_path)
        if (replay.get('status') != 'complete' or replay.get('current_replay_inputs_unchanged') is not True
                or replay.get('attachment_validated') is not True or replay.get('html_payload_roundtrip_exact') is not True
                or replay.get('generated_javascript_syntax_checked') is not True):
            raise ValueError('Replay did not establish its declared integration checks.')
        for name,digest in replay['output_hashes'].items():
            if Path(name).name != name or file_hash(replay_path.parent/name) != digest:
                raise ValueError('Replay output identity changed.')
        fused_path = replay_path.parent/'analysis.json';fused = read(fused_path)
        validate_report(fused)
        branch = fused['analysis']['dedicated_voice_activity']
        if {key:value for key,value in branch.items() if key != 'whole_source_query'} != artifact:
            raise ValueError('Fused score artifact differs from exact saved evidence.')
        if file_hash(base_path) != base_result['analysis_sha256']:
            raise ValueError('Base analysis changed during replay.')
        check(folder, protocol)
        record.update(status='complete', stage='complete', replay_path=str(replay_path),
                      replay_sha256=file_hash(replay_path), replay=replay, exact_saved_voice_contents_preserved=True,
                      fused_analysis_path=str(fused_path), fused_analysis_sha256=file_hash(fused_path))
        atomic_json(folder/'worker-results.json', record)
    except BaseException as error:
        record.update(status='failed', stage='failed', error={'type':type(error).__name__,'message':str(error)[:2000]})
        atomic_json(folder/'worker-results.json', record)
        raise
    finally:
        atomic_json(state, record)


def run():
    folder = OUTPUT/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True, exist_ok=False)
    result = {'status':'running', 'stage':'freezing', 'output_directory':str(folder),
              'final_freeze_verified':False, 'limits':LIMITS,
              'limitations': ['One known accompanied English recording; no general music or language accuracy established.',
                             'Existing voice scores are reused exactly; no voice model inference or new vocal accuracy evidence.',
                             'Fresh baseline analysis plus source-bound fusion and display checks establish software integration.',
                             'Generated JavaScript syntax and payload/extrema checks do not establish browser visual rendering.',
                             'No GUI/browser access, lyric gate change, audio upload or API call is involved.']}
    atomic_json(folder/'results.json', result)
    process = None;monitored = None;peak = 0;stage_peaks = {};started = time.monotonic()
    minimum_available_mib = None
    try:
        if file_hash(SOURCE) != SOURCE_SHA or file_hash(VOICE) != VOICE_SHA:
            raise ValueError('Fixed full source or exact saved voice artifact changed.')
        code = code_inventory();runtime = runtime_identity()
        input_hashes = {str(SOURCE.resolve()):SOURCE_SHA,str(VOICE.resolve()):VOICE_SHA}
        archives = {}
        for name,digest in code.items():
            original = Path(name);target = folder/'frozen-code'/original.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True);shutil.copy2(original,target)
            if file_hash(target) != digest:raise ValueError('Code changed while archiving.')
            archives[str(target.relative_to(folder))] = digest
        for original,digest in ((SOURCE,SOURCE_SHA),(VOICE,VOICE_SHA)):
            target = folder/'frozen-inputs'/original.relative_to(ROOT)
            target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(original,target)
            if file_hash(target) != digest:raise ValueError('Input changed while archiving.')
            archives[str(target.relative_to(folder))] = digest
        protocol = {'status':'frozen_before_execution', 'code_hashes':code, 'runtime':runtime,
                    'input_hashes':input_hashes, 'archive_hashes':archives, 'limits':LIMITS,
                    'source':str(SOURCE.resolve()), 'saved_voice':str(VOICE.resolve()),
                    'scope':'Fresh baseline map and exact saved whole-source voice evidence fusion.'}
        atomic_json(folder/'protocol.json',protocol)
        check(folder,protocol)
        result.update(stage='worker', protocol_sha256=file_hash(folder/'protocol.json'))
        atomic_json(folder/'results.json',result)
        env = dict(os.environ, OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', PYTHONUTF8='1',
                   TEMP=str(ROOT/'.runtime/temp'), TMP=str(ROOT/'.runtime/temp'))
        available_mib = psutil.virtual_memory().available/1024**2
        minimum_available_mib = available_mib
        if available_mib < LIMITS['available_floor_mib']:
            result['guard_failure'] = {'kind':'available_memory_floor_before_launch',
                                       'observed_available_memory_mib':available_mib,
                                       'required_available_memory_floor_mib':LIMITS['available_floor_mib']}
            raise ValueError('Voice fusion worker not launched: available memory is below its 256 MiB floor.')
        if available_mib < LIMITS['required_start_available_memory_mib']:
            result['guard_failure'] = {'kind':'insufficient_launch_headroom',
                                       'observed_available_memory_mib':available_mib,
                                       'required_start_available_memory_mib':LIMITS['required_start_available_memory_mib']}
            raise ValueError('Voice fusion worker not launched: at least 1.5 GiB available memory is required.')
        with (folder/'worker.log').open('w',encoding='utf-8') as log:
            process = subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--worker',str(folder)],
                                       cwd=ROOT,env=env,stdout=log,stderr=log,**_hidden())
            monitored = psutil.Process(process.pid);worker_started = time.monotonic()
            while process.poll() is None:
                try:
                    rss = sum(p.memory_info().rss for p in [monitored,*monitored.children(recursive=True)] if p.is_running())
                    peak = max(peak,rss)
                    stage = read(folder/'worker-state.json')['stage'] if (folder/'worker-state.json').exists() else 'starting'
                    stage_peaks[stage] = max(stage_peaks.get(stage,0),rss)
                except psutil.NoSuchProcess:pass
                available_mib = psutil.virtual_memory().available/1024**2
                minimum_available_mib = min(minimum_available_mib,available_mib)
                if peak > LIMITS['process_tree_rss_mib']*1024**2:
                    result['guard_failure'] = {'kind':'process_tree_rss', 'observed_peak_process_tree_rss_mib':peak/1024**2,
                                               'required_process_tree_rss_limit_mib':LIMITS['process_tree_rss_mib']}
                    raise ValueError('Voice fusion worker exceeded 3 GiB process-tree RSS guard.')
                if available_mib < LIMITS['available_floor_mib']:
                    result['guard_failure'] = {'kind':'available_memory_floor', 'observed_available_memory_mib':available_mib,
                                               'required_available_memory_floor_mib':LIMITS['available_floor_mib']}
                    raise ValueError('Voice fusion worker reached 256 MiB available-memory floor.')
                elapsed = time.monotonic()-worker_started
                if elapsed > LIMITS['timeout_seconds']:
                    result['guard_failure'] = {'kind':'worker_deadline', 'observed_elapsed_seconds':elapsed,
                                               'required_timeout_seconds':LIMITS['timeout_seconds']}
                    raise TimeoutError('Voice fusion worker reached 600-second deadline.')
                time.sleep(.2)
        result['worker_elapsed_seconds'] = time.monotonic()-worker_started
        if process.returncode:raise ValueError('Voice fusion worker failed; retained worker.log and partial artifacts.')
        record = read(folder/'worker-results.json')
        if record.get('status') != 'complete' or record.get('exact_saved_voice_contents_preserved') is not True:
            raise ValueError('Worker integration result incomplete.')
        check(folder,protocol)
        result.update(status='complete',stage='complete',final_freeze_verified=True,
                      worker_results_sha256=file_hash(folder/'worker-results.json'),worker_result=record)
    except BaseException as error:
        result.update(status='failed',stage='failed',error={'type':type(error).__name__,'message':str(error)[:2000]})
        raise
    finally:
        if process is not None and process.poll() is None:
            try:descendants = monitored.children(recursive=True) if monitored else []
            except psutil.NoSuchProcess:descendants = []
            for child in descendants:
                try:child.kill()
                except psutil.NoSuchProcess:pass
            process.kill();process.wait()
        result.update(total_elapsed_seconds=time.monotonic()-started,peak_process_tree_rss_mib=peak/1024**2,
                      minimum_sampled_available_memory_mib=minimum_available_mib,
                      per_stage_peak_process_tree_rss_mib={stage:value/1024**2 for stage,value in stage_peaks.items()})
        # Preserve hashes of every retained artifact after success or failure;
        # the final results file itself is excluded to avoid a circular digest.
        result['retained_artifact_hashes'] = {str(path.relative_to(folder)):file_hash(path)
                                             for path in sorted(folder.rglob('*')) if path.is_file() and path != folder/'results.json'}
        atomic_json(folder/'results.json',result)
        print(folder/'results.json',flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--worker',type=Path)
    args = parser.parse_args()
    if bool(args.run) == bool(args.worker):parser.error('Choose --run or internal --worker.')
    if args.worker:worker(args.worker.resolve())
    else:run()


if __name__ == '__main__':
    main()
