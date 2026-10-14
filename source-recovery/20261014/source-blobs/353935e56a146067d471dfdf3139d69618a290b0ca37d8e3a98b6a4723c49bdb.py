import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

root = Path.cwd()
workflow = root / '.github/workflows/verify.yml'
raw = workflow.read_bytes()
lines = raw.decode().splitlines()
start = next(i for i, line in enumerate(lines) if line.strip() == '- name: Verify repair candidates')
finish = next(i for i in range(start + 1, len(lines)) if lines[i].startswith('      - name:'))
selectors = [line.strip() for line in lines[start:finish] if line.strip().startswith('development/')]
replacement = {
    'development/technique-integration-candidate': [
        'development/technique-integration-candidate/test_parent_publication.py',
        'development/ci-selector-final-current-contract-candidate/test_public_selection.py',
        'development/technique-integration-candidate/test_real_selection_render.py'],
    'development/arabic-comparison-driver-candidate': [
        'development/arabic-comparison-driver-candidate/test_reference_batch.py',
        'development/ci-arabic-stems-final-current-fixtures-candidate/test_comparison_driver.py'],
    'development/arabic-pair-readiness-candidate/test_pair.py': [
        'development/ci-arabic-stems-final-current-fixtures-candidate/test_pair.py'],
    'development/spleeter-automatic-bridge-candidate': [
        'development/spleeter-automatic-bridge-candidate/test_bridge_closure_hardening.py',
        'development/ci-arabic-stems-final-current-fixtures-candidate/test_bridge.py']}
for original, successor in replacement.items():
    assert original in selectors
    for name in successor:
        assert (root / name).is_file(), name
proposed = [new for name in selectors for new in replacement.get(name, [name])]
assert len(proposed) == len(set(proposed))
xml = ET.parse(root / '.runtime/cloud-reports/pr244e6a-ci/manual-repair/verification/candidate-tests.xml')
modules = ('development.technique-integration-candidate.test_public_selection',
           'development.arabic-comparison-driver-candidate.test_comparison_driver',
           'development.arabic-pair-readiness-candidate.test_pair',
           'development.spleeter-automatic-bridge-candidate.test_bridge',
           'development.arabic-comparison-driver-candidate.test_reference_batch',
           'development.spleeter-automatic-bridge-candidate.test_bridge_closure_hardening')
counts = {name: sum(case.get('classname') == name for case in xml.iter('testcase')) for name in modules}
assert sum(counts[name] for name in modules[1:4]) == 78
assert counts[modules[0]] == 18
data = {'schema': 'ordinary-repair-selector-preservation-review-v1',
        'status': 'source_only_recipe_final_admissions_pending',
        'workflow': {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()},
        'original_selectors': selectors, 'proposed_selectors': proposed,
        'explicit_replacements': replacement, 'actual_prior_module_case_counts': counts,
        'ordinary_case_count_if_only_these_replacements': 1464,
        'new_permanent_four': 'Base full-suite selection; if explicitly added here, count changes to1468.',
        'retained': ['all other selectors', 'original causal4 expected-RED wrapper',
                     'guarded direct16 -s step', 'all existing metadata-only artifact paths'],
        'required_before_selection': ['Actual63 complete', 'exact core/newpermanent4 integration',
                                      'both final current SOURCE-ORIGIN admissions',
                                      'fresh source/full/effects/public20 and exact-commit selected CI'],
        'scope': 'Stdlib path/XML/read-only command review; no pytest collection, YAML execution or workflow edit.'}
out = root / 'development/ci-current-selector-integration-preparation/ORDINARY-SELECTOR-REVIEW.json'
with out.open('xb') as stream:
    stream.write((json.dumps(data, indent=2, allow_nan=False) + '\n').encode())
print(json.dumps({'path': out.relative_to(root).as_posix(), 'bytes': out.stat().st_size,
                  'sha256': hashlib.sha256(out.read_bytes()).hexdigest(), 'prior_modules': counts}))
