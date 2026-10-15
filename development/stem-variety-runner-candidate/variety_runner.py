"""Supervised recorded-reference five-group trials; no perceptual acceptance."""
import argparse
import hashlib
import importlib
import json
import math
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
GROUPS = ('vocals', 'melodic', 'bass', 'kick', 'nonkick_percussion')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def helpers():
    locations = {'fixture': 'stem-variety-candidate',
                 'reusable_inference': 'bsr-reusable-candidate',
                 'cascade_runner': 'bsr-cascade-candidate'}
    modules = {}
    for name, folder in locations.items():
        location = ROOT/'development'/folder
        sys.path.insert(0, str(location))
        value = importlib.import_module(name)
        if Path(value.__file__).resolve() != location/(name+'.py'):
            raise ValueError('Variety helper import origin differs: '+name)
        modules[name] = value
    _, teacher = modules['cascade_runner'].helpers()
    return modules['fixture'], modules['reusable_inference'], modules['cascade_runner'], teacher


def snr_pass(row, minimum):
    if row['snr_status'] == 'exact_zero_error':
        return row['reference_energy'] > 0 and row['error_energy'] == 0
    return row['snr_status'] == 'finite' and math.isfinite(row['snr_db']) and row['snr_db'] >= minimum


def screen(metrics, proxy, mix_energy, criteria):
    """Only fixed reported scalar arithmetic; no threshold fitting."""
    if set(metrics) != set(GROUPS) or not math.isfinite(mix_energy) or mix_energy <= 0:
        raise ValueError('Five named metrics and positive actual mixture energy required')
    checks = {}
    absent = []
    for name, row in metrics.items():
        if row['latency_or_gain_fitted'] is not False:
            raise ValueError('Fitted metrics cannot qualify')
        for field in ('reference_energy', 'error_energy', 'target_absent_energy'):
            if not math.isfinite(row[field]) or row[field] < 0:
                raise ValueError('Finite nonnegative measured energies required')
        if row['reference_energy'] == 0:
            absent.append(name)
            if row['snr_status'] != 'zero_reference_energy' or row['snr_db'] is not None:
                raise ValueError('An empty reference cannot have an SNR')
        else:
            checks[name+'_snr'] = snr_pass(row, criteria['positive_group_raw_snr_db_min'])
            checks[name+'_outside_support'] = row['target_absent_energy'] <= criteria['positive_group_absent_energy_fraction_of_reference_max']*row['reference_energy']
    empty_energy = sum(metrics[name]['target_absent_energy'] for name in absent)
    checks['combined_empty_groups'] = empty_energy <= criteria['combined_zero_target_energy_fraction_of_actual_mixture_max']*mix_energy
    kick = metrics['kick']
    if kick['reference_energy'] > 0:
        checks['kick_crossings'] = bool(kick['events']) and all(
            row['reference_attack_crossing_frame'] is not None
            and row['estimate_attack_crossing_frame'] is not None
            and row['attack_delay_frames'] == row['estimate_attack_crossing_frame']-row['reference_attack_crossing_frame']
            and abs(row['attack_delay_frames']) <= criteria['kick_attack_crossing_absolute_error_seconds_max']*kick['sample_rate_hz']
            for row in kick['events'])
        if metrics['nonkick_percussion']['reference_energy'] > 0:
            if proxy.get('estimate_is_isolated_kick') is not False:
                raise ValueError('Broad drums must remain a labelled proxy')
            # An exact proxy cannot be improved by a finite3dB margin.
            improvement = proxy['snr_status'] == 'finite' and (
                kick['snr_status'] == 'exact_zero_error' or
                kick['snr_status'] == 'finite' and
                kick['snr_db'] >= proxy['snr_db']+criteria['kick_improvement_vs_current_broad_drums_db_min'])
            checks['kick_improvement'] = bool(improvement)
    return {'criteria': criteria, 'checks': checks, 'engineering_screen_pass': all(checks.values()),
            'zero_target_groups': absent, 'combined_zero_target_energy_fraction': empty_energy/mix_energy,
            'professional_or_general_music_quality_accepted': False}


def measure(work, case, acquisition_path, asset_work):
    started = time.monotonic()
    fixture, engine, cascade, teacher = helpers()
    criteria_path = HERE/'CRITERIA.json'
    criteria = json.loads(criteria_path.read_bytes())
    criteria_hash = sha(criteria_path)
    work = Path(work)
    work.mkdir(parents=True, exist_ok=False)
    data = fixture.build_fixture(work, case, acquisition_path=acquisition_path)
    admission = engine.load_admission(asset_work)
    fixture.record(work/'TRIAL-INPUT.json', {
        'schema': 'fixed-five-group-input-before-inference-v1', 'case': case,
        'criteria': criteria, 'criteria_sha256': criteria_hash,
        'fixture_freeze_sha256': sha(data['freeze_path']),
        'canonical_input': data['input_record'], 'profile': cascade.PROFILE,
        'fixture_is_not_model_input_metadata': True, 'quality_accepted': False})
    input_proof = cascade.hold({'path': str(work/'TRIAL-INPUT.json'), 'sha256': sha(work/'TRIAL-INPUT.json')})
    frozen_proof = cascade.hold({'path': str(data['freeze_path']), 'sha256': sha(data['freeze_path'])})
    inferred = engine.run_inference(data['original'], input_record=data['input_record'],
        input_proof=data['input_proof'], admitted=admission,
        work_root=work, started=started)
    groups = inferred['kit']['groups']
    if set(groups) != set(GROUPS):
        raise ValueError('Exactly five actual output groups required')
    metrics = {name: teacher.measure_named(data['group_references'][name], groups[name],
               data['group_support'][name], rate=44100) for name in GROUPS}
    proxy = teacher.measure_named(data['group_references']['kick'], inferred['broad']['drums'],
                                 data['group_support']['kick'], rate=44100)
    proxy['estimate_is_isolated_kick'] = False
    actual_mix_energy = fixture.energy(data['original'])
    assessment = screen(metrics, proxy, actual_mix_energy, criteria)
    for proof in [*data['frozen_file_proofs'], *inferred['original_proofs'], input_proof, frozen_proof]:
        cascade.reprove(proof)
    if sha(criteria_path) != criteria_hash:
        raise ValueError('Frozen pre-inference criteria changed')
    cascade.require_budget(started)
    result_path = work/'VARIETY-RESULT.json'
    fixture.record(result_path, {
        'schema': 'actual-recorded-five-group-variety-v1', 'status': 'measured', 'case': case,
        'profile': cascade.PROFILE, 'elapsed_seconds': time.monotonic()-started,
        'model_inference_calls': {'bs_roformer': 1, 'drumsep': 1, 'hdemucs': 0},
        'metrics': metrics, 'drums_as_kick_proxy': proxy, 'input_mix_energy': actual_mix_energy,
        'assessment': assessment, 'input': data['input_record'], 'fixture': data['freeze'],
        'criteria_sha256': criteria_hash, 'inference': inferred['provenance'],
        'inference_provenance_sha256': sha(inferred['provenance_path']),
        'output_records': inferred['output_records'],
        'quality_acceptance_claimed': False,
        'limitations': ['Recorded-reference diagnostic, not professional or universal acceptance.',
            'Original recorded singing includes device and room noise, not studio-clean voice truth.',
            'Source placements are not first-phonation or lexical cues.',
            'Fixed attack crossings are energy diagnostics, not human onset annotations.',
            'Residuals remain separate and can contain any source.',
            'No listening/mastered exports or original600second full-chain qualification.']})
    result_proof = cascade.hold({'path': str(result_path), 'sha256': sha(result_path)})
    try:
        for proof in [*data['frozen_file_proofs'], *inferred['original_proofs'], input_proof, frozen_proof, result_proof]:
            cascade.reprove(proof)
        cascade.require_budget(started)
    except BaseException:
        if cascade.physical(result_path) == result_proof[1]:
            result_path.unlink()
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=('assets', 'sources', 'measure'), required=True)
    parser.add_argument('--work-root', type=Path, required=True)
    parser.add_argument('--case', choices=tuple('V%02d' % number for number in range(1, 9)))
    parser.add_argument('--acquisition-path', type=Path)
    parser.add_argument('--asset-work', type=Path)
    args = parser.parse_args()
    F, R, C, T = helpers()
    if args.mode == 'assets':
        C.assets(args.work_root)
    elif args.mode == 'sources':
        F.acquire(args.work_root/'source-acquisition')
    else:
        if args.case is None or args.acquisition_path is None or args.asset_work is None:
            parser.error('Measurement requires an exact case, acquisition path and model assets')
        measure(args.work_root, args.case, args.acquisition_path, args.asset_work)
