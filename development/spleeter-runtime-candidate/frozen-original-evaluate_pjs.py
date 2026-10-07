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
    atomic_json(report_path,report)
    try:
        source_identity = contract._file(SOURCE,SOURCE_IDENTITY)
        geometry = worker.inspect_original_wav(SOURCE)
        geometry.pop('samples')
        if any(geometry.get(key) != value for key,value in EXPECTED.items()):
            raise ValueError('Original complete licensed recording geometry differs.')
        code = [contract._file(path) for path in [Path(__file__),Path(contract.__file__),
            Path(worker.__file__),ROOT/'src/djai/jobs.py',ROOT/'src/djai/cache.py']]
        selection = contract.installed_selection(ROOT/'.runtime/spleeter-4stems-verified',
            ROOT/'.runtime/spleeter-runtime-v1')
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
        dependencies = [*result['isolated_execution']['dependencies'],result_identity,*code]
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
            limitations=['One reused Japanese solo singing recording; training overlap unknown.',
                'No reference stems, instrument accuracy or Arabic/music generalization measured.',
                'Upper-band content is unknown; reconstruction is only a diagnostic.',
                'Observed-process supervision does not prove unseen-descendant containment.'])
        atomic_json(report_path,report)
        intended = contract._json(report)
        saved, report_identity = contract._read(report_path)
        if contract._json(saved) != intended:
            raise ValueError('Diagnostic summary differs from intended publication.')
        for row in [*dependencies,report_identity]:
            contract._file(row['path'],row)
        contract.assert_frozen(selection)
        if contract._json(selection) != selection_buffer or time.monotonic()-started > 600:
            raise ValueError('Final diagnostic authority or whole allowance changed.')
    except BaseException as error:
        report.update(status='failed',error_type=type(error).__name__,error=str(error)[:2000],
                      elapsed_seconds=time.monotonic()-started)
        atomic_json(report_path,report)
        print(str(report_path),flush=True)
        raise
    print(str(report_path),flush=True)


if __name__ == '__main__':
    main()
