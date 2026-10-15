"""One fixed recorded V08 positive-vocal probe; execute only on Ubicloud."""
import argparse
import copy
import hashlib
import importlib.util
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import time
import wave
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CASE = 'V08'
RESULT = 'SW-SIX-POSITIVE-V08-RESULT.json'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def pin():
    return json.loads((HERE/'SOURCE.json').read_bytes())


def helpers():
    for name, row in pin()['helper_files'].items():
        path = ROOT/name
        if path.stat().st_size != row['bytes'] or sha(path) != row['sha256']:
            raise ValueError('Frozen V08 helper identity differs')
    path = ROOT/'development/sw-six-bass/runner.py'
    spec = importlib.util.spec_from_file_location('_positive_v08_existing_sw6', path)
    S = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(S)
    if Path(S.__file__).resolve() != path.resolve(strict=True):
        raise ValueError('Actual SW6 helper origin differs')
    return (S, *S.helpers())


def code_proofs(R):
    return [R.hold({'path': str(p), 'sha256': sha(p)}) for p in
            [Path(__file__), HERE/'SOURCE.json', *(ROOT/n for n in pin()['helper_files'])]]


def member_header(raw, expected):
    with wave.open(io.BytesIO(raw), 'rb') as w:
        actual = {'rate': w.getframerate(), 'channels': w.getnchannels(),
                  'frames': w.getnframes(), 'sample_bytes': w.getsampwidth(),
                  'compression': w.getcomptype()}
        if actual != expected or len(w.readframes(w.getnframes())) != actual['frames']*actual['channels']*actual['sample_bytes']:
            raise ValueError('Recovered singing member native PCM header/extent differs')
    return actual


def validate_artifact_metadata(meta, expected):
    run = meta.get('workflow_run', {})
    if (meta.get('id') != expected['id'] or meta.get('name') != expected['name']
            or meta.get('size_in_bytes') != expected['bytes'] or meta.get('expired') is not False
            or meta.get('digest') != 'sha256:'+expected['sha256']
            or run.get('id') != expected['run_id'] or run.get('head_sha') != expected['head']
            or run.get('head_branch') != expected['branch']):
        raise ValueError('Official recovered-member artifact/run/head/attempt-name identity differs')


def read_member(archive, metadata):
    """Admit the exact existing public artifact, not the publisher's full ZIP."""
    cfg = pin()['recovered_artifact']
    if Path(metadata).stat().st_size > 65536:
        raise ValueError('Official artifact metadata exceeds its bound')
    validate_artifact_metadata(json.loads(Path(metadata).read_bytes()), cfg)
    archive = Path(archive)
    if archive.stat().st_size != cfg['bytes'] or sha(archive) != cfg['sha256']:
        raise ValueError('Returned official ZIP byte count or digest differs')
    bodies = {}
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        if len(infos) != len(cfg['members']) or {i.filename for i in infos} != set(cfg['members']):
            raise ValueError('Recovered artifact exact seven-member closure differs')
        for info in infos:
            name = PurePosixPath(info.filename)
            if (name.is_absolute() or '..' in name.parts or '\\' in info.filename
                    or ':' in info.filename or info.flag_bits & 1
                    or stat.S_ISLNK(info.external_attr >> 16) or info.is_dir()
                    or info.file_size > 8*1024**2):
                raise ValueError('Unsafe returned artifact member')
            body = z.read(info)
            if {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest()} != cfg['members'][info.filename]:
                raise ValueError('Returned artifact member identity differs')
            bodies[info.filename] = body
        if z.testzip() is not None:
            raise ValueError('Returned artifact CRC differs')
    member = pin()['member']
    raw = bodies[member['returned_path']]
    if len(raw) != member['bytes'] or hashlib.sha256(raw).hexdigest() != member['sha256'] or hashlib.md5(raw).hexdigest() != member['md5']:
        raise ValueError('Exact original singing member differs')
    member_header(raw, member['header'])
    acquired = json.loads(bodies['_temp/vocadito-member/ACQUISITION.json'])
    publisher = json.loads(bodies['_temp/vocadito-member/publisher-record.json'])
    rights = publisher['metadata']
    files = [f for f in publisher['files'] if f['key'] == 'vocadito.zip']
    if (acquired['status'] != 'exact_member_admitted' or acquired['member'] != member['publisher_member']
            or acquired['sha256'] != member['sha256'] or acquired['md5'] != member['md5']
            or acquired['full_archive_acquired'] is not False
            or acquired['rights']['full_archive_checksum_recomputed'] is not False
            or acquired['rights']['license'] != 'CC-BY-4.0'
            or rights['license']['id'] != 'cc-by-4.0' or rights['access_right'] != 'open'
            or len(files) != 1 or files[0]['size'] != 58492257
            or files[0]['checksum'] != 'md5:dea40fd18f14d899643c4ba221b33a46'):
        raise ValueError('Publisher/member rights or partial-acquisition declaration differs')
    guard_prefix = cfg['guard_prefix']
    guard = json.loads(bodies[guard_prefix+'/result.json'])
    if (guard['status'] != 'complete' or guard['returncode'] != 0
            or guard['source_inventory_unchanged'] is not True
            or guard['limits'] != pin()['original600_limits']
            or guard['stdout_sha256'] != hashlib.sha256(bodies[guard_prefix+'/stdout.txt']).hexdigest()
            or guard['stderr_sha256'] != hashlib.sha256(bodies[guard_prefix+'/stderr.txt']).hexdigest()):
        raise ValueError('Original recovered-member complete guard/streams differ')
    return raw, bodies


def publish_acquisition(path, value, proofs, R, C, started):
    if Path(path).exists(): raise FileExistsError('Refuse replacing an acquisition')
    def check():
        for proof in proofs: R.reprove(proof)
        if time.monotonic()-started >= 600: raise TimeoutError('Original600 acquisition allowance exhausted')
    check(); C.record(path, value)
    owner = R.hold({'path': str(path), 'sha256': sha(path)})
    try:
        print(json.dumps({'status': 'acquired', 'path': str(path)}), flush=True)
        check(); R.reprove(owner)
    except BaseException:
        if Path(path).exists() and R.physical(path) == owner[1]: Path(path).unlink()
        raise


def acquire(work, archive, metadata):
    started = time.monotonic()
    S, R, I, C, T, F, P = helpers()
    work = Path(work).resolve(); work.mkdir(parents=True, exist_ok=False)
    proofs = code_proofs(R)
    archive, metadata = Path(archive).resolve(strict=True), Path(metadata).resolve(strict=True)
    proofs.extend(R.hold({'path': str(p), 'sha256': sha(p)}) for p in (archive, metadata))
    member, bodies = read_member(archive, metadata)
    source_raw = F.SOURCE_FILE.read_bytes(); sources = json.loads(source_raw)
    expected = pin()['required_sources']; required = F.required_source_ids(sources, CASE)
    if required != sorted(expected) or F.case_recipe(sources, CASE) != pin()['original_recipe']:
        raise ValueError('Original fixed seven-source V08 recipe differs')
    raw = work/'raw'; raw.mkdir()
    rights_root = work/'recovered-member'; rights_root.mkdir()
    witnesses = []
    for name in ('ACQUISITION.json', 'publisher-record.json', 'ATTRIBUTION.txt'):
        body = bodies['_temp/vocadito-member/'+name]
        path = rights_root/name; path.write_bytes(body)
        witnesses.append({'path': str(path), 'sha256': sha(path), 'kind': 'retained_public_member_'+name})
    deadline = min(started+600, time.monotonic()+sources['limits']['acquisition_total_seconds'])
    assets = []
    cc0 = [row for ident, row in expected.items() if ident != 'V2']
    for number, url in enumerate(sorted({row['license_url'] for row in cc0})):
        path = work/('cc0-license-%02d.txt' % number)
        body = F.fetch(url, path, 65536, total_deadline=deadline, request_seconds=sources['limits']['request_seconds'])
        if F.digest(body) != F.CC0_LICENSE_SHA256: raise ValueError('Original CC0 license differs')
        witnesses.append({'path': str(path), 'sha256': F.digest(body), 'url': url})
    for ident in required:
        row = copy.deepcopy(expected[ident]); path = raw/(ident+'.wav')
        if ident == 'V2':
            path.write_bytes(member)
        else:
            body = F.fetch(row['url'], path, sources['limits']['sample_bytes'], total_deadline=deadline,
                           request_seconds=sources['limits']['request_seconds'])
            F.require_identity(body, row)
        F.require_identity(path.read_bytes(), row)
        native = F.native_header(path)
        if any(native.get(k) != v for k, v in pin()['expected_native'][ident].items()):
            raise ValueError('Original recorded source native geometry differs')
        assets.append({**row, 'path': str(path), 'bytes': path.stat().st_size, 'sha256': sha(path), 'native': native})
    proofs.extend(R.hold(row) for row in [*assets, *witnesses])
    frozen = {'schema': 'native-recorded-source-freeze-before-derivatives-v2',
              'acquisition_method': 'fixed-public-recovered-member-artifact-plus-original-six-CC0-v1',
              'sources_json_sha256': F.digest(source_raw), 'selected_case_id': CASE,
              'required_source_ids': required, 'assets': assets, 'rights_witnesses': witnesses,
              'archive_sha256': None, 'archive_md5': None, 'full_archive_checksum_recomputed': False,
              'publisher_declared_archive_md5_not_recomputed': 'dea40fd18f14d899643c4ba221b33a46',
              'vocadito_author_record_sha256': F.digest(bodies['_temp/vocadito-member/publisher-record.json']),
              'attribution': sources['vocal_archive']['attribution'], 'model_inference_performed': False,
              'recovered_member_artifact': pin()['recovered_artifact'],
              'recovered_artifact_inputs': [{'path': str(p), 'sha256': sha(p)} for p in (archive, metadata)]}
    if time.monotonic()-started >= 600: raise TimeoutError('Original600 acquisition allowance exhausted')
    for proof in proofs: R.reprove(proof)
    publish_acquisition(work/'ACQUISITION.json', frozen, proofs, R, C, started)
    return frozen


def fixture_identity(data):
    f = data['freeze']
    fields = ('decoded_pcm_sha256', 'frames', 'channels', 'sample_rate_hz', 'energy')
    return {'input': {k: data['input_record'][k] for k in fields},
            'groups': {n: {k: r[k] for k in fields} for n, r in f['group_references'].items()},
            'group_support': f['group_support'], 'native_frame_mapping': f['native_frame_mapping'],
            'source_inventory_before': f['source_inventory_before'], 'source_inventory_after': f['source_inventory_after'],
            'group_source_membership': f['group_source_membership'], 'input_mix_energy': f['input_mix_energy']}


def admit_acquisition(path, R, F):
    path = Path(path).resolve(strict=True)
    proof = R.hold({'path': str(path), 'sha256': sha(path)})
    value = json.loads(path.read_bytes())
    if (value.get('acquisition_method') != 'fixed-public-recovered-member-artifact-plus-original-six-CC0-v1'
            or value.get('selected_case_id') != CASE or value.get('required_source_ids') != sorted(pin()['required_sources'])
            or value.get('archive_sha256') is not None or value.get('archive_md5') is not None
            or value.get('full_archive_checksum_recomputed') is not False
            or value.get('recovered_member_artifact') != pin()['recovered_artifact']):
        raise ValueError('Explicit V08 artifact-member acquisition contract differs')
    sources = json.loads(F.SOURCE_FILE.read_bytes())
    F.admitted_assets(sources, value, path, CASE)
    if value.get('sources_json_sha256') != sha(F.SOURCE_FILE):
        raise ValueError('Original source catalog association differs')
    for row in value['assets']:
        expected = pin()['required_sources'][row['id']]
        if (row.get('license') != expected['license']
                or row.get('sha256') != pin()['prior_native_PCM_contract']['source_inventory_before'][row['id']]
                or any(row['native'].get(k) != v for k, v in pin()['expected_native'][row['id']].items())):
            raise ValueError('Original recorded source/rights/native identity differs')
    rights = value['rights_witnesses']
    retained = {'retained_public_member_'+name: pin()['recovered_artifact']['members']['_temp/vocadito-member/'+name]['sha256']
                for name in ('ACQUISITION.json', 'publisher-record.json', 'ATTRIBUTION.txt')}
    cc0_urls = {r['license_url'] for n, r in pin()['required_sources'].items() if n != 'V2'}
    if (len(rights) != len(retained)+len(cc0_urls)
            or {r.get('kind') for r in rights if 'kind' in r} != set(retained)
            or {r.get('url') for r in rights if 'url' in r} != cc0_urls
            or any(r['sha256'] != (retained[r['kind']] if 'kind' in r else F.CC0_LICENSE_SHA256) for r in rights)):
        raise ValueError('Complete original recorded-source rights witnesses required')
    rows = [*value['assets'], *value['rights_witnesses'], *value['recovered_artifact_inputs']]
    proofs = [proof, *(R.hold(row) for row in rows)]
    meta = next(row['path'] for row in value['recovered_artifact_inputs'] if row['path'].endswith('.json'))
    zips = [row['path'] for row in value['recovered_artifact_inputs'] if row['path'] != meta]
    if len(zips) != 1: raise ValueError('Unique original recovered ZIP and metadata required')
    read_member(zips[0], meta)
    for owner in proofs: R.reprove(owner)
    return value, proofs


def assess(metric, mix_energy, criteria):
    if (metric['latency_or_gain_fitted'] is not False
            or any(type(metric[k]) not in (int, float) or not math.isfinite(metric[k]) or metric[k] < 0
                   for k in ('reference_energy', 'error_energy', 'target_absent_energy'))
            or metric['reference_energy'] <= 0
            or metric['target_absent_frames'] <= 0 or not math.isfinite(mix_energy) or mix_energy <= 0):
        raise ValueError('Positive full-vocal reference and nonvacuous tail required')
    snr = metric['snr_status'] == 'exact_zero_error' or (metric['snr_status'] == 'finite'
            and type(metric['snr_db']) in (int, float) and math.isfinite(metric['snr_db'])
            and metric['snr_db'] >= criteria['positive_group_raw_snr_db_min'])
    absent = metric['target_absent_energy']/metric['reference_energy']
    if not math.isfinite(absent) or absent < 0: raise ValueError('Invalid absent-tail energy')
    tail = absent <= criteria['positive_group_absent_energy_fraction_of_reference_max']
    return {'positive_vocal_engineering_screen_pass': bool(snr and tail), 'SNR_pass': bool(snr),
            'nonvacuous_absent_tail_pass': bool(tail), 'absent_energy_fraction_of_reference': absent,
            'zero_target_screen': {'applicable': False, 'passed': None,
                                   'reason': 'V08 contains a positive reference in every broad group; no empty-target pass claimed'},
            'full_five_group_screen_pass': False, 'quality_acceptance_claimed': False}


def prove_vocal_target(data, F):
    """Bind the actual scored array/support, independently of bass-only proof."""
    import numpy as np
    expected = pin()['prior_native_PCM_contract']
    row = data['freeze']['group_references']['vocals']
    fields = ('decoded_pcm_sha256', 'frames', 'channels', 'sample_rate_hz', 'energy')
    value = data['group_references']['vocals']
    support = data['group_support']['vocals']
    if ({k: row[k] for k in fields} != expected['groups']['vocals']
            or row['frames'] != expected['input']['frames'] or row['channels'] != 2
            or row['sample_rate_hz'] != 44100 or not isinstance(value, np.ndarray)
            or value.dtype != np.dtype('float32') or value.shape != (row['frames'], 2)
            or not np.isfinite(value).all() or F.pcm_hash(value) != row['decoded_pcm_sha256']
            or F.energy(value) != row['energy']
            or support != expected['group_support']['vocals']
            or support != data['freeze']['group_support']['vocals']
            or not isinstance(support, list) or not support
            or any(not isinstance(i, list) or len(i) != 2 or any(type(n) is not int for n in i)
                   or not 0 <= i[0] < i[1] <= row['frames'] for i in support)):
        raise ValueError('Actual original vocal PCM/energy/native/support association changed')


def native_return_records(data, inferred):
    """Descriptors only; root workflow may return these eight public raw files."""
    expected_frames = pin()['prior_native_PCM_contract']['input']['frames']
    if set(inferred['records']) != {'bass','drums','other','vocals','guitar','piano'}:
        raise ValueError('Complete six-head public return descriptor required')
    rows = {'canonical_input': data['input_record'], 'GT_vocals': data['freeze']['group_references']['vocals'],
            **{'SW_'+name: row for name,row in inferred['records'].items()}}
    if len({row['path'] for row in rows.values()}) != 8:
        raise ValueError('Eight distinct public-native return owners required')
    for row in rows.values():
        if (row['frames'] != expected_frames or row['channels'] != 2 or row['sample_rate_hz'] != 44100
                or len(row['sha256']) != 64 or len(row['decoded_pcm_sha256']) != 64):
            raise ValueError('Public native return clock/identity differs')
    return rows


def measure(work, acquisition_path, asset_work, case=CASE):
    if case != CASE: raise ValueError('Exactly one fixed V08 case is permitted')
    started = time.monotonic(); S, R, I, C, T, F, P = helpers()
    work = Path(work).resolve(); work.mkdir(parents=True, exist_ok=False)
    acquisition, proofs = admit_acquisition(acquisition_path, R, F)
    proofs.extend(code_proofs(R))
    data = F.build_fixture(work, CASE, acquisition_path=Path(acquisition_path).resolve(strict=True))
    expected = pin()['prior_native_PCM_contract']
    if fixture_identity(data) != expected: raise ValueError('Original40s V08 input/reference/native recipe replay differs')
    P.prove_fixture_arrays(data, R, F)
    prove_vocal_target(data, F)
    proofs.extend(data['frozen_file_proofs'])
    proofs.append(R.hold({'path': str(data['freeze_path']), 'sha256': sha(data['freeze_path'])}))
    criteria_path = ROOT/'development/stem-variety-runner-candidate/CRITERIA.json'
    criteria = json.loads(criteria_path.read_bytes())
    if criteria != pin()['original_criteria']: raise ValueError('Original vocal10dB/1% criteria differ')
    proofs.append(R.hold({'path': str(criteria_path), 'sha256': sha(criteria_path)}))
    for proof in proofs: R.reprove(proof)
    inferred = S.run_inference(data['original'], input_record=data['input_record'], input_proof=data['input_proof'],
                               admitted=asset_work, work_root=work, started=started)
    def check():
        inferred['memory_check'](); P.prove_fixture_arrays(data, R, F)
        prove_vocal_target(data, F)
        if (fixture_identity(data) != expected or json.loads(inferred['raw_seal'].read_bytes())
                != json.loads(json.dumps(inferred['provenance']))):
            raise ValueError('Native fixture or all-six raw seal association changed')
        for proof in [*proofs, *inferred['original_proofs']]: R.reprove(proof)
        S.budget(started)
    check()
    metric = T.measure_named(data['group_references']['vocals'], inferred['outputs']['vocals'],
                             data['group_support']['vocals'], rate=44100)
    check(); assessment = assess(metric, F.energy(data['original']), criteria)
    returns = native_return_records(data, inferred)
    result = {'schema': 'fixed-one-positive-vocal-V08-existing-SW6-result-v1', 'status': 'measured',
              'case': CASE, 'fixed_denominator': 1, 'known_previously_exposed_recipe': True,
              'profile': pin()['profile'], 'model_inference_calls': inferred['provenance']['model_inference_calls'],
              'inference': inferred['provenance'], 'all_six_output_records': inferred['records'],
              'raw_prediction_seal_sha256': sha(inferred['raw_seal']), 'original_fixture_identity': fixture_identity(data),
              'fixture_freeze_sha256': sha(data['freeze_path']), 'acquisition_method': acquisition['acquisition_method'],
              'metric': metric, 'assessment': assessment, 'criteria': criteria,
              'public_native_return_records': returns, 'public_native_return_policy': pin()['public_native_return'],
              'prior_original_BSR_old6_baseline': pin()['prior_original_fixture_authority'],
              'prior_baseline_is_not_this_SW6_forward': True, 'elapsed_seconds': time.monotonic()-started,
              'full_five_group_or_vocal_cue_claimed': False, 'quality_acceptance_claimed': False,
              'commercial_weight_rights_established': False}
    S.publish(work/RESULT, result, R, C, inferred['source'], [*proofs, *inferred['original_proofs']], started, check)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode', choices=('assets', 'acquire', 'measure'), required=True)
    p.add_argument('--work-root', type=Path, required=True)
    p.add_argument('--member-zip', type=Path); p.add_argument('--member-metadata', type=Path)
    p.add_argument('--asset-work', type=Path); p.add_argument('--acquisition-path', type=Path)
    p.add_argument('--case', choices=(CASE,))
    a = p.parse_args()
    if a.mode == 'assets':
        if any(v is not None for v in (a.member_zip,a.member_metadata,a.asset_work,a.acquisition_path,a.case)):
            p.error('Assets takes only its exclusive work root')
        helpers()[0].assets(a.work_root)
    elif a.mode == 'acquire':
        if a.member_zip is None or a.member_metadata is None or any(v is not None for v in (a.asset_work,a.acquisition_path,a.case)):
            p.error('Acquire requires only original member ZIP/official metadata and exclusive work root')
        acquire(a.work_root, a.member_zip, a.member_metadata)
    else:
        if a.asset_work is None or a.acquisition_path is None or a.case != CASE or a.member_zip is not None or a.member_metadata is not None:
            p.error('Measure requires fixed V08/assets/acquisition only')
        measure(a.work_root, a.acquisition_path, a.asset_work, a.case)


if __name__ == '__main__': main()
