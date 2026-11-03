"""Run ONLY in a fresh installed-wheel environment, outside the source checkout.

These are actual installed imports and CLI execution, not learned-model tests.
The cloud integration job must install a wheel (not editable), clear PYTHONPATH,
and invoke this file under its original supervisor. Do not include it in the
ordinary source testpaths or treat a source-checkout run as an installed pass.
"""
import os
import hashlib
import importlib.resources
from pathlib import Path
import subprocess
import sys
import sysconfig

import numpy as np
import soundfile as sf


def test_actual_installed_wheel_modules_and_supervisor_inventory():
    from djai import drum_refinement, drum_refinement_model, drum_refinement_worker, jobs
    site = Path(sysconfig.get_paths()['purelib']).resolve()
    package = Path(jobs.__file__).resolve().parent
    assert package.is_relative_to(site), 'A real wheel installation is required; editable/source imports refuse.'
    modules = (drum_refinement, drum_refinement_model, drum_refinement_worker)
    assert all(Path(m.__file__).resolve().parent == package for m in modules)
    wanted = sorted({Path(jobs.__file__).resolve(), *package.glob('*.py')})
    assert jobs._implementation_paths() == wanted
    assert all(p.parent == package for p in wanted)
    assert len(wanted) >= 124
    assert not drum_refinement_model.default_model_root().is_relative_to(site)


def test_actual_installed_cli_refuses_missing_offline_model_without_job(tmp_path):
    canonical = tmp_path/'input.wav'
    sf.write(canonical, np.zeros((31, 2), np.float32), 44100, subtype='FLOAT')
    seal = tmp_path/'SW-SIX-RAW-SEALED.json'
    seal.write_text('{}', encoding='utf8')
    raw = tmp_path/'raw'
    raw.mkdir()
    out = tmp_path/'output'
    environment = dict(os.environ)
    environment.pop('PYTHONPATH', None)
    result = subprocess.run([sys.executable, '-I', '-B', '-m', 'djai.cli', 'refine-stems',
                             str(canonical), '--raw-seal', str(seal), '--raw-directory', str(raw),
                             '--model-root', str(tmp_path/'not-installed'), '--output', str(out)],
                            cwd=tmp_path, env=environment, capture_output=True, text=True, timeout=30)
    assert result.returncode == 2 and 'Refinement model missing' in result.stderr
    assert not out.exists() and canonical.is_file() and seal.read_text(encoding='utf8') == '{}'


def test_actual_installed_recipe_resource_location_integrity_and_refusals(tmp_path):
    from djai import drum_refinement_worker as W
    resource = Path(str(importlib.resources.files('djai').joinpath('data/drum_refinement_sw_recipes.json')))
    assert resource.resolve().is_relative_to(Path(W.__file__).resolve().parent/'data')
    body = resource.read_bytes()
    assert hashlib.sha256(body).hexdigest() == W.SW_CONTRACT_SHA256
    contract, proof = W._recipe_contract()
    assert contract['schema'] == 'fixed-SW-six-model-recipe-contract-v1' and proof['path'] == str(resource)
    copy = tmp_path/'contract.json'
    copy.write_bytes(body)
    W._read_recipe_contract(copy)
    copy.write_bytes(body+b' ')
    try:
        W._read_recipe_contract(copy)
    except ValueError:
        pass
    else:
        raise AssertionError('Tampered packaged-contract copy must refuse.')
    copy.unlink()
    try:
        W._read_recipe_contract(copy)
    except OSError:
        pass
    else:
        raise AssertionError('Missing contract must refuse.')
