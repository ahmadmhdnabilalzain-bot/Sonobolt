"""Two fixed recorded-reference trials; original five-group metrics and criteria."""
import argparse
import importlib
import json
from pathlib import Path
import sys
import time

import conditioned_front as FRONT

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASES = ('V01', 'V03')


def helpers():
    I, R, C, T, proofs = FRONT.dependencies()
    modules = {}
    for name, folder in [('fixture', 'stem-variety-candidate'), ('variety_runner', 'stem-variety-runner-candidate')]:
        location = ROOT/'development'/folder
        sys.path.insert(0, str(location))
        module = importlib.import_module(name)
        if Path(module.__file__).resolve() != location/(name+'.py'):
            raise ValueError('Frozen fixture/metric helper import origin differs')
        modules[name] = module
    proofs.append(R.hold({'path': str(Path(__file__)), 'sha256': R.sha(Path(__file__))}))
    return modules['fixture'], modules['variety_runner'], I, R, C, T, proofs


def score(data, inferred, *, teacher, evaluator, criteria, energy):
    """Post-inference original gold only; unchanged metric and screen functions."""
    groups = inferred['kit']['groups']
    if set(groups) != set(evaluator.GROUPS):
        raise ValueError('Exactly five original output groups required')
    metrics = {name: teacher.measure_named(data['group_references'][name], groups[name],
               data['group_support'][name], rate=44100) for name in evaluator.GROUPS}
    proxy = teacher.measure_named(data['group_references']['kick'], inferred['broad']['drums'],
                                 data['group_support']['kick'], rate=44100)
    proxy['estimate_is_isolated_kick'] = False
    assessment = evaluator.screen(metrics, proxy, energy(data['original']), criteria)
    return metrics, proxy, assessment


def measure(work, case, acquisition_path, asset_work):
    if case not in CASES:
        raise ValueError('Only original V01/V03 conditioning comparison is permitted')
    started = time.monotonic()
    F, E, I, R, C, T, proofs = helpers()
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    acquisition_path = Path(acquisition_path)
    proof = R.hold({'path': str(acquisition_path), 'sha256': R.sha(acquisition_path)})
    acquisition = json.loads(acquisition_path.read_bytes())
    R.reprove(proof)
    proofs.append(proof)
    proofs += [R.hold({'path': row['path'], 'sha256': row['sha256']}) for row in acquisition['assets']]
    data = F.build_fixture(work, case, acquisition_path=acquisition_path)
    proofs += data['frozen_file_proofs']
    freeze_proof = R.hold({'path': str(data['freeze_path']), 'sha256': R.sha(data['freeze_path'])})
    proofs.append(freeze_proof)
    criteria_path = E.HERE/'CRITERIA.json'
    criteria_proof = R.hold({'path': str(criteria_path), 'sha256': R.sha(criteria_path)})
    criteria = json.loads(criteria_path.read_bytes())
    proofs.append(criteria_proof)
    admission = I.load_admission(asset_work)
    C.record(work/'CONDITIONED-TRIAL-INPUT.json', {'schema': 'fixed-conditioned-trial-before-models-v1',
        'case': case, 'original_input': data['input_record'], 'fixture_freeze_sha256': freeze_proof[2],
        'criteria': criteria, 'criteria_sha256': criteria_proof[2], 'policy': FRONT.POLICY,
        'gold_references_sent_to_inference': False, 'quality_acceptance_claimed': False})
    input_proof = R.hold({'path': str(work/'CONDITIONED-TRIAL-INPUT.json'),
                          'sha256': R.sha(work/'CONDITIONED-TRIAL-INPUT.json')})
    proofs.append(input_proof)
    # Deliberately no data/reference/support object is passed to inference.
    inferred = FRONT.run_inference(data['original'], input_record=data['input_record'],
        input_proof=data['input_proof'], admitted=admission, work_root=work, started=started)
    metrics, proxy, assessment = score(data, inferred, teacher=T, evaluator=E, criteria=criteria, energy=F.energy)
    proofs += list(inferred['original_proofs'])
    for proof in proofs:
        R.reprove(proof)
    I.check_budget(R, started)
    path = work/'CONDITIONED-VARIETY-RESULT.json'
    C.record(path, {'schema': 'actual-conditioned-BSR-five-group-variety-v1', 'status': 'measured', 'case': case,
        'profile': R.PROFILE, 'elapsed_seconds': time.monotonic()-started,
        'model_inference_calls': {'bs_roformer': 1, 'drumsep': 1, 'hdemucs': 0},
        'conditioning': inferred['conditioning'], 'metrics': metrics, 'drums_as_kick_proxy': proxy,
        'input_mix_energy': F.energy(data['original']), 'assessment': assessment,
        'original_input': data['input_record'], 'fixture': data['freeze'],
        'criteria_sha256': criteria_proof[2], 'inference': inferred['provenance'],
        'inference_provenance_sha256': R.sha(inferred['provenance_path']), 'output_records': inferred['output_records'],
        'quality_acceptance_claimed': False, 'posthoc_gain_or_delay_fit': False,
        'limits': ['One fixed peak-conditioning sensitivity policy, not a proven repair.',
                   'Original model configurations, sources, gold and all five-group criteria unchanged.',
                   'Kick improvement uses CURRENT restored BSR drums proxy; failed3dB cannot be dropped.',
                   'Original failed experiments remain failed and separate.',
                   'No professional purity, genre generalization or production licensing claim.']})
    result_proof = R.hold({'path': str(path), 'sha256': R.sha(path)})
    try:
        for proof in [*proofs, result_proof]:
            R.reprove(proof)
        I.check_budget(R, started)
    except BaseException:
        if path.exists() and R.physical(path) == result_proof[1]:
            path.unlink()
        raise


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('measure',), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--case', choices=CASES, required=True)
    p.add_argument('--asset-work', type=Path, required=True)
    p.add_argument('--acquisition-path', type=Path, required=True)
    a = p.parse_args()
    measure(a.work_root, a.case, a.acquisition_path, a.asset_work)


if __name__ == '__main__':
    main()
