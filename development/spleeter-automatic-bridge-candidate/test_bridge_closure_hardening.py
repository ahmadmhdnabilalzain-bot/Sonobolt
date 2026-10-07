"""Narrow connected RED for omitted attached stems and extra dependency paths.

Keep original22 bodies unchanged. Real automatic/fusion/closure APIs are used;
the existing explicit synthetic installed/supervisor boundaries are reused.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path

import pytest

from djai import automatic_analysis as automatic
from djai import jobs
from djai.contracts import validate_report


spec = importlib.util.spec_from_file_location('_spleeter_bridge_frozen_22_harness',
    Path(__file__).with_name('test_bridge.py'))
cases = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cases)


@pytest.fixture
def harness(tmp_path, monkeypatch): return cases.Harness(tmp_path, monkeypatch)


@pytest.mark.parametrize('omission',['remove','null'])
def test_completed_isolated_receipt_cannot_downgrade_to_map_without_sources(harness, omission):
    report = harness.run()
    assert cases.states(report)['stems'] == cases.states(report)['sections'] == 'complete'
    complete = cases.bridge.capture_evaluation_closure(report,
        source_path=harness.source,owned_root=harness.output)
    automatic.verify_dependency_closure(complete)

    # Rebind the generic publication exactly, making this specifically an
    # attached-evidence omission, not an unrelated stale map/hash rejection.
    changed = deepcopy(report)
    if omission == 'remove': changed['analysis'].pop('sources')
    else: changed['analysis']['sources'] = None
    validate_report(changed)
    manifest_path = Path(changed['processing']['automatic_manifest_path'])
    receipt = json.loads(manifest_path.read_text())
    assert next(row for row in receipt['branches'] if row['name']=='stems')['status']=='complete'
    map_path = Path(receipt['map_path'])
    cases.write(map_path, changed)
    receipt['map_sha256'] = automatic.file_digest(map_path)
    receipt['map_semantic_sha256'] = automatic.digest(changed)
    cases.write(manifest_path, receipt)

    # Positive actual-source control: existing generic closure still accepts
    # this internally consistent saved map, so only the new seam must reject.
    generic = automatic.capture_dependency_closure(changed,
        source_path=harness.source,owned_root=harness.output)
    automatic.verify_dependency_closure(generic)
    with pytest.raises(jobs.WorkerIntegrityError):
        cases.bridge.capture_evaluation_closure(changed,
            source_path=harness.source,owned_root=harness.output)


@pytest.mark.parametrize('location',['outside_owned_job','inside_owned_job'])
def test_supervisor_dependency_list_cannot_adopt_unselected_extra_file(harness, monkeypatch, location):
    baseline = harness.run()
    assert cases.states(baseline)['stems'] == cases.states(baseline)['sections'] == 'complete'
    valid = cases.bridge.capture_evaluation_closure(baseline,
        source_path=harness.source,owned_root=harness.output)
    automatic.verify_dependency_closure(valid)
    original_boundary = harness.isolated

    def contaminated(*args, **kwargs):
        result = original_boundary(*args, **kwargs)
        job = Path(result['result_path']).parent
        path = (harness.root/'unselected-external.bin' if location == 'outside_owned_job'
                else job/'unreviewed-extra.bin')
        path.write_bytes(b'Unselected file with no model, original-source or derivative role.')
        observed = cases.identity(path)
        original_paths = {item['path'] for item in result['isolated_execution']['dependencies']}
        assert observed['path'] not in original_paths
        assert observed['path'] not in {item['path'] for item in kwargs['selection']['local_assets']}
        result['isolated_execution']['dependencies'].append(observed)
        # The substituted supervisor boundary signs this exact saved result;
        # request, source, selected files and all genuine derivative rows stay
        # intact. Reject the semantic extra path, not an accidental stale hash.
        final = cases.write(Path(result['result_path']), result)
        status_path = job/'job-status.json'
        terminal = json.loads(status_path.read_text())
        terminal['result_sha256'] = final['sha256']
        cases.write(status_path, terminal)
        harness.last = deepcopy(result)
        return result

    monkeypatch.setattr(cases.bridge,'run_isolated_worker',contaminated)
    with pytest.raises(automatic.FatalAnalysisError): harness.run()
