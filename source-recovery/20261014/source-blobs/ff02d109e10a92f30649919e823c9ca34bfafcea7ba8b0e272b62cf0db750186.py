"""Prepare reviewed wiring without mutating the workflow or active source epoch."""
from pathlib import Path
import hashlib
import json

root = Path.cwd()
raw = (root / '.github/workflows/verify.yml').read_bytes()
assert len(raw) == 26923 and hashlib.sha256(raw).hexdigest() == 'd4055f72ab0d89a7422cf415bbdb5119e08b7c67769adfc551ad98b1fbc38944'
text = raw.decode()
replacements = {
    '          development/arabic-comparison-driver-candidate\n':
        '          development/ci-arabic-stems-final-current-fixtures-candidate/test_comparison_driver.py\n'
        '          development/arabic-comparison-driver-candidate/test_reference_batch.py\n',
    '          development/arabic-pair-readiness-candidate/test_pair.py\n':
        '          development/ci-arabic-stems-final-current-fixtures-candidate/test_pair.py\n',
    '          development/spleeter-automatic-bridge-candidate\n':
        '          development/ci-arabic-stems-final-current-fixtures-candidate/test_bridge.py\n'
        '          development/spleeter-automatic-bridge-candidate/test_bridge_closure_hardening.py\n',
    "      - name: Verify connected producer, line timing and launcher\n        env:\n          DJAI_LINKED_GENUINE_METADATA: '1'\n":
        "      - name: Verify connected producer, line timing and launcher\n        env:\n"
        "          DJAI_LINKED_GENUINE_METADATA: '1'\n"
        "          PYTHONPATH: development/ci-connected-current-admission-candidate:src\n",
    '          --import-mode=importlib --junitxml=verification/connected-candidate-tests.xml\n':
        '          -p current_admission_plugin --import-mode=importlib --junitxml=verification/connected-candidate-tests.xml\n',
    '          python -m pip install --disable-pip-version-check torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu\n':
        '          python -m pip install --disable-pip-version-check torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cpu\n'
        '          python -m pip install --disable-pip-version-check demucs-infer==4.2.2\n',
    '      - name: Verify the explicitly excluded CPU software cases\n':
        '      - name: Prepare pinned source-only architecture comparison\n'
        '        run: python -B scripts/prepare_veracity_test_source.py\n'
        '      - name: Verify the explicitly excluded CPU software cases\n',
    '          tests/test_veracity_probe.py::test_restricted_loading_rejects_nonfinite_tensor\n':
        '          tests/test_veracity_probe.py::test_restricted_loading_rejects_nonfinite_tensor\n'
        '          tests/test_htdemucs_model.py::test_restricted_loader_rejects_unexpected_global\n'
        '          tests/test_htdemucs_model.py::test_installed_original_checkpoint_loads_restricted_cpu\n'
        '          tests/test_native_clock_workers.py::test_voice_probe_accepts_same_native_clock_and_retains_canonical_geometry\n'
        '          tests/test_native_clock_workers.py::test_voice_probe_keeps_original20ms_canonical_bound\n'
        '          tests/test_native_decoded_timeline.py::test_voice_worker_consumes_shared_clock_once_and_retains_original_evidence\n',
}
for before, after in replacements.items():
    assert text.count(before) == 1, before
    text = text.replace(before, after)
payload = text.encode()
target = root / '.runtime/verify-workflow-successor-proposed.yml'
with target.open('xb') as stream:
    stream.write(payload)
assert (root / '.github/workflows/verify.yml').read_bytes() == raw
print(json.dumps({'prepared_bytes': len(payload), 'sha256': hashlib.sha256(payload).hexdigest(), 'workflow_mutated': False,
                  'changed_wiring_groups': len(replacements), 'existing_guards_and_timeouts_retained': True}))
