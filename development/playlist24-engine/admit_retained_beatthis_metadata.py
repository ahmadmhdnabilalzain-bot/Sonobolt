"""Admit exact historical BeatThis metadata; no audio, models or provider calls."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile



def identity(path):
    path = Path(path)
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'bytes': path.stat().st_size, 'sha256': digest}


def evidence_authority():
    path = Path(__file__).with_name('RETAINED-BEATTHIS-AUTHORITY.json')
    row = json.loads(path.read_bytes())
    assert row['schema'] == 'retained_beatthis_render_authority_v1'
    assert row['status'] == 'independently_reviewed_retained_analysis'
    assert row['musical_acceptance'] is False and row['professional_audio_review_passed'] is False
    cases = row['cases']
    assert type(cases) is dict and 1 <= len(cases) <= 30
    origins = {}
    for order, case in cases.items():
        assert order == str(int(order)) and 1 <= int(order) <= 30
        assert type(case) is dict and set(case) == {'original', 'stages'}
        assert type(case['stages']) is dict and set(case['stages']) in ({'intro'}, {'intro', 'outro'})
        for stage in case['stages'].values():
            actual = stage['origin']
            assert type(actual) is dict
            prefix = actual['evidence_prefix']
            assert type(prefix) is str and re.fullmatch('[a-z][a-z0-9_-]{0,63}', prefix)
            assert type(actual['run_id']) is int and actual['run_id'] > 0
            assert type(actual['head_sha']) is str and re.fullmatch('[0-9a-f]{40}', actual['head_sha'])
            assert type(actual['run_attempt']) is int and actual['run_attempt'] == 1
            assert actual['run_status'] == 'completed' and actual['run_conclusion'] in ('success', 'failure')
            assert type(actual['artifact_id']) is int and actual['artifact_id'] > 0
            assert type(actual['artifact_name']) is str and re.fullmatch('[A-Za-z0-9_-]{1,128}', actual['artifact_name'])
            assert type(actual['artifact_bytes']) is int and 0 < actual['artifact_bytes'] <= 64*1024**2
            assert type(actual['artifact_sha256']) is str and re.fullmatch('[0-9a-f]{64}', actual['artifact_sha256'])
            if prefix in origins: assert origins[prefix] == actual
            origins[prefix] = actual
    assert 1 <= len(origins) <= 4
    return path, identity(path), origins


def admit_origin(work_root, authority_path, authority_identity, actual):
    RUN, HEAD, ATTEMPT = actual['run_id'], actual['head_sha'], actual['run_attempt']
    spec = importlib.util.spec_from_file_location(
        'retained_beatthis_fixed_transport', Path(__file__).with_name('admit_artifact.py'))
    transport = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(transport)
    # Reuse one unchanged protocol in a fresh module instance. The committed
    # authority is pinned by the workflow source manifest before this call.
    transport.RUN, transport.HEAD = RUN, HEAD
    transport.ARTIFACT = actual['artifact_id']
    transport.NAME = actual['artifact_name']
    transport.SIZE = actual['artifact_bytes']
    transport.DIGEST = actual['artifact_sha256']
    root = Path(work_root).absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    state = transport.TransferState()
    try:
        run = transport.bounded_call(lambda: transport.api('actions/runs/' + str(RUN), state), state)
        assert (run['id'] == RUN and run['head_sha'] == HEAD and run['run_attempt'] == ATTEMPT
                and run['status'] == 'completed' and run['conclusion'] == actual['run_conclusion'])
        artifact = transport.bounded_call(
            lambda: transport.api('actions/artifacts/' + str(actual['artifact_id']), state), state)
        assert (artifact['id'] == actual['artifact_id'] and artifact['name'] == actual['artifact_name']
                and artifact['expired'] is False and artifact['size_in_bytes'] == actual['artifact_bytes']
                and artifact['digest'] == 'sha256:' + actual['artifact_sha256']
                and artifact['workflow_run']['id'] == RUN
                and artifact['workflow_run']['head_sha'] == HEAD)
        archive = transport.transfer_archive(
            root, transport.bounded_call(lambda: transport.resolve_storage(state), state), state)
        output = root / 'extracted'
        output.mkdir(mode=0o700)
        with zipfile.ZipFile(archive) as bundle:
            members = bundle.infolist()
            assert 1 <= len(members) <= 1000
            assert sum(info.file_size for info in members) <= 64 * 1024**2
            seen = set()
            for info in members:
                name = info.filename
                parts = PurePosixPath(name).parts
                mode = info.external_attr >> 16
                assert (name and info.orig_filename == name and not name.startswith('/')
                        and '\\' not in name and ':' not in name and '\x00' not in name
                        and not any(p in ('', '.', '..') for p in name.rstrip('/').split('/'))
                        and parts and name not in seen and not stat.S_ISLNK(mode)
                        and (stat.S_IFMT(mode) == 0 or stat.S_ISREG(mode) or stat.S_ISDIR(mode)))
                seen.add(name)
                assert (output / name).resolve().is_relative_to(output.resolve())
                assert info.file_size <= 16 * 1024**2
                assert info.is_dir() or name.endswith(('.json', '.xml', '.txt'))
            assert bundle.testzip() is None
            bundle.extractall(output)
        assert identity(authority_path) == authority_identity
        result = {
            'schema': 'playlist24-retained-beatthis-metadata-admission-v1',
            'run': RUN, 'head': HEAD, 'attempt': ATTEMPT,
            'artifact_id': actual['artifact_id'], 'artifact_name': actual['artifact_name'],
            'archive_bytes': actual['artifact_bytes'], 'archive_sha256': actual['artifact_sha256'],
            'all_members_CRC_verified': True, 'all_paths_verified': True,
            'metadata_only': True,
            'members': len(members), 'authority_identity': authority_identity,
            'source_GitHub_artifact_preserved': True,
            'audio_processing_performed': False, 'provider_requests': 0,
            'transport': state.snapshot('complete'),
        }
        with (root / 'ADMISSION.json').open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write('\n')
        archive.unlink()
        print(json.dumps(result, sort_keys=True))
        return result
    except Exception:
        # Do not serialize arbitrary exception arguments or the signed URL.
        failure = state.snapshot('retained_beatthis_metadata_admission_failed')
        failure['reason_code'] = 'retained_beatthis_metadata_admission_refused'
        with (root / 'ADMISSION-FAILED.json').open('x', encoding='utf-8', newline='\n') as stream:
            json.dump(failure, stream, indent=2, sort_keys=True)
            stream.write('\n')
        print(json.dumps(failure, sort_keys=True))
        raise ValueError('retained_beatthis_metadata_admission_refused') from None
    finally:
        state.stop.set()


def admit(work_root):
    authority_path, authority_identity, origins = evidence_authority()
    root = Path(work_root).absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    results = []
    for prefix, actual in sorted(origins.items()):
        results.append(admit_origin(root / prefix, authority_path, authority_identity, actual))
    assert identity(authority_path) == authority_identity
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--work-root', type=Path, required=True)
    args = parser.parse_args()
    try:
        admit(args.work_root)
        return 0
    except Exception:
        print(json.dumps({'status': 'retained_beatthis_metadata_admission_refused'}))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
