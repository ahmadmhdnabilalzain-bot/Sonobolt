"""Real parent/core/closure with an explicitly synthetic analyzer boundary.

No decoder, detector, process launcher or effect engine executes. The preserved
core harness supplies real WAV/header/hash/publication behavior and synthetic
detector observations. Actual recurrence fusion runs with no supplied pairs,
so its observation remains unavailable, role-unknown and instruction-ineligible.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

from djai import automatic_analysis, fusion, lyric_recurrence, mix_controller, voice_activity_query
from djai.cache import atomic_json, file_hash
from djai.contracts import validate_report


ROOT = Path(__file__).resolve().parents[2]
IMPLEMENTATION_PATHS = tuple(Path(module.__file__).resolve()
                             for module in (lyric_recurrence, fusion, voice_activity_query))


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def parent_case(tmp_path, monkeypatch, *, count=2):
    """Reuse the preserved real parent fixture, retaining true source authority."""
    path = ROOT/'development/technique-integration-candidate/test_parent_publication.py'
    spec = importlib.util.spec_from_file_location('recurrence_parent_preserved_case', path)
    preserved = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preserved)
    original_make_case = preserved.make_case
    original_controller = mix_controller.MixController
    published = []

    # Parent provenance hashes runtimes; use explicit inert file identities for
    # these unused executable boundaries, without reading installed binaries.
    runtimes = {}
    for name in ('ffmpeg', 'ffprobe'):
        runtime = (tmp_path/(name+'-unused-runtime')).resolve()
        runtime.write_bytes(('Synthetic unused '+name+' identity').encode('ascii'))
        runtimes[name] = str(runtime)
    monkeypatch.setattr(mix_controller, 'executable', lambda name: runtimes[name])

    def make_case(*args, **kwargs):
        job, paths, duration, context, calls = original_make_case(*args, **kwargs)
        original_analyzer = job.analyze_automatic

        def analyzer(*args, **kwargs):
            report = original_analyzer(*args, **kwargs)
            # Do not manufacture text recurrence or musical function from the
            # preserved rich selector fixture. Exercise the actual API/closure.
            report['analysis']['structure']['repetition'] = {'status': 'unavailable', 'pairs': []}
            report = fusion.attach_recurrence(report)
            assert report['analysis']['lyric_recurrence']['status'] == 'unavailable'
            assert report['analysis']['lyric_recurrence']['instruction_eligible'] is False
            validate_report(report)
            manifest = Path(report['processing']['automatic_manifest_path'])
            record = read(manifest)
            implementations = [
                {'path': str(path), 'sha256': file_hash(path), 'bytes': path.stat().st_size}
                for path in IMPLEMENTATION_PATHS]
            record['recurrence_implementations'] = implementations
            original_map = Path(record['map_path'])
            atomic_json(original_map, report)
            record['map_sha256'] = file_hash(original_map)
            record['map_semantic_sha256'] = automatic_analysis.digest(report)
            atomic_json(manifest, record)
            published.append({'map': original_map, 'manifest': manifest,
                              'implementations': deepcopy(implementations)})
            return report

        monkeypatch.setattr(job, 'analyze_automatic', analyzer)
        return job, paths, duration, context, calls

    def controller_factory(*args, **kwargs):
        controller = original_controller(*args, **kwargs)
        # The outer cloud resource guard owns limits. This fixture isolates the
        # parent publication contract; no resource/process callbacks execute.
        monkeypatch.setattr(controller, '_guard', lambda: None)
        controller._capture_provenance()
        return controller

    monkeypatch.setattr(preserved, 'make_case', make_case)
    monkeypatch.setattr(mix_controller, 'MixController', controller_factory)
    controller, result, calls = preserved.parent_case(tmp_path, monkeypatch, count=count,
                                                    profile='scratch' if count == 2 else 'cut')
    # The preserved fixture disables archive checks. Restore their genuine
    # implementation for this source-authority regression, without process work.
    monkeypatch.setattr(controller, '_verify_provenance',
                        original_controller._verify_provenance.__get__(controller))
    monkeypatch.setattr(controller, '_verify_provenance_files',
                        original_controller._verify_provenance_files.__get__(controller))
    assert result['status'] == 'complete', result.get('error')
    assert len(published) == count
    for row in result['automatic_analysis']:
        automatic_analysis.verify_dependency_closure(row['closure'])
        dependencies = [item for item in row['closure']['dependencies']
                        if item['role'] == 'recurrence_implementation']
        assert {Path(item['path']) for item in dependencies} == set(IMPLEMENTATION_PATHS)
        assert len(dependencies) == 3
    atomic_json(Path(controller.snapshot()['stdout_path']), result)
    return controller, result, calls


def republish(controller, result):
    """Keep real core/stdout byte authorities consistent after hostile edits."""
    atomic_json(Path(result['manifest_path']), result)
    atomic_json(Path(controller.snapshot()['stdout_path']), result)


def implementation_dependency(result):
    return next(row for row in result['automatic_analysis'][0]['closure']['dependencies']
                if row['role'] == 'recurrence_implementation')
