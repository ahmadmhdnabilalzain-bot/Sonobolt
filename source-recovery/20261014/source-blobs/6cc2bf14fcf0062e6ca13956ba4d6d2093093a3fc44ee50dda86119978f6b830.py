"""Stdlib-only source drafting; no target imports or execution admission."""
import ast
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
ROOT = next(p for p in HERE.parents if (p / 'src/djai/__init__.py').is_file())


def main():
    source = BASE.parent / 'run_b03.py'
    raw = source.read_bytes()
    with (HERE / 'original-run_b03.py.txt').open('xb') as out:
        out.write(raw)
    text = raw.decode('utf-8')
    old = "import measure_b03 as measure\n\nROOT = Path('/workspaces/djai-engine')\nHERE = ROOT/'development/generated-intro-tempo-candidate/musical_qualification'"
    new = '''from types import SimpleNamespace

ROOT = Path('/workspaces/djai-engine')
HERE = Path(__file__).resolve().parent
COMPARISON = HERE.parent
ORIGINAL_B03 = COMPARISON.parent
COMPARISON_PIN = (18785, '03c06d63b995aac7a86923e18581767b9f25aaa7f8a57d994629aaaaf4a42141')
component = COMPARISON / 'compare_decoders.py'
with component.open('rb') as handle:
    component_raw = handle.read(COMPARISON_PIN[0] + 1)
if (len(component_raw), hashlib.sha256(component_raw).hexdigest()) != COMPARISON_PIN:
    raise ValueError('Exact finality-reviewed comparison component required.')
namespace = {'__name__': '_fixed_b03_comparison', '__file__': str(component)}
exec(compile(component_raw, str(component), 'exec'), namespace)
measure = SimpleNamespace(**namespace['_helper']())'''
    assert text.count(old) == 1
    text = text.replace(old, new, 1)
    replacements = {
        "len(runtime['distribution_closure']) != 40": "len(runtime['distribution_closure']) < 42",
        "'Original full40/eighteen metadata states required.'": "'Fresh full closure including original40, madmom and mido required.'",
        "'intro-rhythm-runtime-admission-v1'": "'b03-fixed-dbn-runtime-admission-v1'",
        "guard = HERE/'guard_b03.py'": "guard = ORIGINAL_B03/'guard_b03.py'",
        "str(HERE/'run_b03.py')": "str(HERE/'run_dbn.py')",
        "str(Path(measure.__file__).resolve()) not in admitted": "str(COMPARISON/'original-measure_b03.py.txt') not in admitted\n            or str(component) not in admitted",
        "    verify_membership(runtime, admitted)\n": "    verify_membership(runtime, admitted)\n    verify_build_records(runtime, admitted, retained)\n",
        "admitted[str(HERE/'B03-PROTOCOL.json')]": "admitted[str(ORIGINAL_B03/'B03-PROTOCOL.json')]",
        "ROOT/'.runtime/finite-b03-launch'": "ROOT/'.runtime/finite-b03-dbn-launch'",
        "(guard, HERE/'run_b03.py', HERE/'measure_b03.py')": "(guard, HERE/'run_dbn.py', component, COMPARISON/'original-measure_b03.py.txt')",
        "measure.run_measurement(launch_reference=launch_ref,": "namespace['run_comparison'](launch_reference=launch_ref,",
        "'terminal_finite_b03_complete':True": "'terminal_finite_b03_fixed_decoders_complete':True",
    }
    for old, new in replacements.items():
        # Function definition of verify_membership is deliberately unaffected.
        assert text.count(old) == 1, old
        text = text.replace(old, new, 1)
    text = text.replace('Root-only B03 bootstrap', 'Root-only two-case fixed-decoder bootstrap', 1)
    extra = (HERE / 'build_checks.py.txt').read_text(encoding='utf-8')
    text = text.replace('\ndef main():', '\n' + extra + '\n\ndef main():', 1)
    ast.parse(text)
    compile(text, str(HERE / 'run_dbn.py'), 'exec')
    with (HERE / 'run_dbn.py').open('xb') as out:
        out.write(text.encode('utf-8'))
    print(json.dumps({'status': 'source_only_created_not_executed', 'bytes': len(text.encode()),
                     'sha256': hashlib.sha256(text.encode()).hexdigest()}))


if __name__ == '__main__':
    main()
