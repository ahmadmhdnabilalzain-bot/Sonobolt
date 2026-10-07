"""One licensed full-recording diagnostic through the production supervisor.

Run only under scripts/run_guarded_check.py in the reviewed Linux Codespace.
No downloads, truncation, reference-stem claims, or new resource allowance.
"""
import importlib.util
import json
from pathlib import Path
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'benchmarks/pjs-pilot/original/PJS_corpus_ver1.1/pjs100/pjs100_song.wav'
SOURCE_IDENTITY = {'bytes':1599172,
    'sha256':'55c285f8d8f0e6113ab20e66a1e1e5981785df2bf282cea132834672bcf3cffa'}
EXPECTED = {'frames':531692,'sample_rate_hz':48000,'channels':1,
            'bits_per_sample':24,'format_tag':1}
LIMITS = {'deadline_seconds':600,'process_tree_rss_mib':3072}


def load(name, filename):
    spec = importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux':
        raise ValueError('Explicit --run in the reviewed guarded Linux environment is required.')
    started = time.monotonic()
    contract = load('_pjs_separation_contract','runtime_candidate.py')
    worker = load('_pjs_separation_geometry','isolated_worker.py')
    from djai.jobs import run_isolated_worker
    from djai.cache import atomic_json
    folder = ROOT/'benchmarks/spleeter-pjs-evaluation'/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True,exist_ok=False)
    report_path = folder/'results.json'
    report = {'status':'running','limits':LIMITS,'source':str(SOURCE),
              'license':'CC BY-SA 4.0',
              'attribution':'PJS corpus ver1.1; Junya Koguchi and Shinnosuke Takamichi',
              'publisher':'https://sites.google.com/site/shinnosuketakamichi/research-topics/pjs_corpus',
              'separation_accuracy_verified':False,'outside_model_band':'unknown'}
    folder_details = folder.stat()
    folder_owner = (folder_details.st_dev,folder_details.st_ino)
    summary_owner = None
    def save_report(value):
        nonlocal summary_owner
        intended = contract._json(value)
        atomic_json(report_path,json.loads(intended))
        details = contract._path(report_path).stat()
        summary_owner = (details.st_dev,details.st_ino)
        saved,identity = contract._read(report_path)
        if contract._json(saved) != intended:
            raise ValueError('Diagnostic summary differs from original intended publication.')
        return identity
    try:
        save_report(report)
        source_identity = contract._file(SOURCE,SOURCE_IDENTITY)
        geometry = worker.inspect_original_wav(SOURCE)
        geometry.pop('samples')
        if any(geometry.get(key) != value for key,value in EXPECTED.items()):
            raise ValueError('Original complete licensed recording geometry differs.')
        code = [contract._file(path) for path in [Path(__file__),Path(contract.__file__),
            Path(worker.__file__),ROOT/'src/djai/jobs.py',ROOT/'src/djai/cache.py']]
        selection = contract.installed_selection(ROOT/'.runtime/spleeter-4stems-verified',
            ROOT/'.runtime/spleeter-runtime-v2')
        if selection is None:
            raise ValueError('Actual complete installed runtime/model selection is unavailable.')
        selection_buffer = contract._json(selection)
        remaining = LIMITS['deadline_seconds']-(time.monotonic()-started)
        if remaining < 1:
            raise TimeoutError('Whole diagnostic allowance exhausted during preflight.')
        result = run_isolated_worker(SOURCE,folder/'jobs',selection=selection,
            timeout_seconds=remaining,memory_mib=LIMITS['process_tree_rss_mib'])
        if (result.get('status') != 'complete' or result.get('canonical_frames') != 488493
                or result.get('source_geometry') != geometry
                or result.get('source_sha256') != source_identity['sha256']
                or result.get('outside_model_band') != 'unknown'
                or result.get('isolated_execution',{}).get('separation_accuracy_verified') is not False):
            raise ValueError('Actual publication does not retain full-source diagnostic authority.')
        saved, result_identity = contract._read(result['result_path'])
        if contract._json(saved) != contract._json(result):
            raise ValueError('Saved decorated result differs from production return.')
        # Keep original result/closure oracles separate from every object the
        # summary writer receives. No callback can rebase expected identities.
        original_result = contract._json(result)
        result = json.loads(original_result)
        supervision = result['supervision']
        if supervision.get('cleanup_complete') is not True:
            raise ValueError('Production supervisor did not complete owned cleanup.')
        destination = contract._path(Path(result['result_path']).parent,directory=True)
        if destination.parent != folder/'jobs' or not destination.name.startswith('job-'):
            raise ValueError('Production result is outside this diagnostic owned job directory.')
        request,request_identity = contract._read(destination/'job.json')
        terminal,terminal_identity = contract._read(destination/'job-status.json')
        implementations = supervision['implementation_hashes']
        if (not isinstance(implementations,dict) or not implementations
                or request_identity['sha256'] != supervision['request_sha256']
                or request.get('source') != str(SOURCE)
                or request.get('source_sha256') != source_identity['sha256']
                or request.get('destination') != str(destination)
                or terminal.get('status') != 'complete' or terminal.get('cleanup_complete') is not True
                or terminal.get('request_sha256') != request_identity['sha256']
                or terminal.get('result_sha256') != result_identity['sha256']
                or terminal.get('implementation_hashes') != implementations):
            raise ValueError('Original supervisor request/status/publication identities disagree.')
        supervision_code = []
        for location,digest in implementations.items():
            row = contract._file(location)
            if row['sha256'] != contract._sha(digest):
                raise ValueError('Original supervised implementation changed after execution.')
            supervision_code.append(row)
        dependencies = json.loads(contract._json([*result['isolated_execution']['dependencies'],
            result_identity,request_identity,terminal_identity,*supervision_code,*code]))
        for row in dependencies:
            contract._file(row['path'],row)
        contract.assert_frozen(selection)
        if contract._json(selection) != selection_buffer:
            raise ValueError('Original installed selection changed after execution.')
        contract._file(SOURCE,source_identity)
        report.update(status='complete_technical_execution_only',source_identity=source_identity,
            source_geometry=geometry,canonical_frames=result['canonical_frames'],
            result_identity=result_identity,reconstruction_relative_rms=result['reconstruction_relative_rms'],
            resources=result['resources'],stems=result['stems'],code_identities=code,
            supervision_code_identities=supervision_code,request_identity=request_identity,
            terminal_status_identity=terminal_identity,
            raw_worker_result_sha256=contract._sha(supervision['worker_result_sha256_before_supervisor_fields']),
            limitations=['One reused Japanese solo singing recording; training overlap unknown.',
                'No reference stems, instrument accuracy or Arabic/music generalization measured.',
                'Upper-band content is unknown; reconstruction is only a diagnostic.',
                'Observed-process supervision does not prove unseen-descendant containment.'])
        report_identity = save_report(report)
        for row in [*dependencies,report_identity]:
            contract._file(row['path'],row)
        contract.assert_frozen(selection)
        if contract._json(selection) != selection_buffer or time.monotonic()-started > 600:
            raise ValueError('Final diagnostic authority or whole allowance changed.')
    except BaseException as error:
        # Retract a failed complete summary before attempting a failure journal.
        # Ownership failure is secondary and never replaces the primary audit.
        may_journal = True
        if summary_owner is not None:
            try:
                current_folder = contract._path(folder,directory=True).stat()
                details = contract._path(report_path).stat()
                if ((current_folder.st_dev,current_folder.st_ino) != folder_owner
                        or (details.st_dev,details.st_ino) != summary_owner):
                    raise ValueError('Diagnostic summary ownership changed; retraction refused.')
                report_path.unlink()
                summary_owner = None
            except BaseException as secondary:
                may_journal = False
                if hasattr(error,'add_note'): error.add_note('Owned summary retraction failed: '+str(secondary))
        report.update(status='failed',error_type=type(error).__name__,error=str(error)[:2000],
                      elapsed_seconds=time.monotonic()-started)
        if may_journal:
            try: save_report(report)
            except BaseException as secondary:
                if hasattr(error,'add_note'): error.add_note('Failure journal unavailable: '+str(secondary))
        try: print(str(report_path),flush=True)
        except BaseException as secondary:
            if hasattr(error,'add_note'): error.add_note('Failure path output unavailable: '+str(secondary))
        raise
    print(str(report_path),flush=True)


if __name__ == '__main__':
    main()
