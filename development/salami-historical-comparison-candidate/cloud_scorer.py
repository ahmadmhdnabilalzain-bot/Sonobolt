"""Off-host historical metadata scoring only; no media or producer acceptance."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
API_PINS = {
    'src/djai/structure_evaluation.py': '9cf1014a1ebb3df5d762664192a6f4622ef1e974834240b831c42922e4c6c093',
    'src/djai/evaluation.py': '8fd0e54a782b669c62d4cddc64aa14532585b5175f1a8ca7240d2ad039f1aa5f',
}

# Sibling helpers are stdlib only; no local-host media path is ever opened here.
_HELPER = Path(__file__).with_name('local_witness.py')
_spec = importlib.util.spec_from_file_location('_historical_metadata_file_helpers', _HELPER)
_helpers = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _helpers
_spec.loader.exec_module(_helpers)


def _code(witness):
    rows = witness.get('code')
    if not isinstance(rows, list):
        raise ValueError('Missing original diagnostic code authority.')
    actual = {'scorer_code': _helpers._identity(Path(__file__)),
              'witness_code': _helpers._identity(_HELPER)}
    expected = {}
    for row in rows:
        _helpers._valid_meta(row)
        role = row.get('role')
        if role not in actual or role in expected:
            raise ValueError('Unexpected or duplicate diagnostic code identity.')
        expected[role] = row
    if expected.keys() != actual.keys() or any(
            any(expected[role][key] != actual[role][key] for key in ('bytes', 'sha256')) for role in actual):
        raise ValueError('Diagnostic code differs from original-host witness.')
    return actual


def _api(pin_buffer):
    pins = _helpers._decode(pin_buffer)
    identities = {}
    for relative, digest in pins.items():
        row = _helpers._identity(ROOT / relative)
        if row['sha256'] != digest:
            raise ValueError('Installed evaluator differs from original source pin.')
        identities[relative] = row
    from djai import structure_evaluation, evaluation
    modules = {'src/djai/structure_evaluation.py': structure_evaluation, 'src/djai/evaluation.py': evaluation}
    for relative, module in modules.items():
        if str(Path(module.__file__).absolute()) != identities[relative]['path']:
            raise ValueError('Loaded evaluator module is outside the bound installed source.')
    funcs = tuple(getattr(structure_evaluation, name) for name in
                  ('parse_function_reference', 'evaluate_functions', 'evaluate_chorus_occurrences'))
    if not all(callable(fn) and fn.__module__ == 'djai.structure_evaluation' for fn in funcs):
        raise ValueError('Loaded evaluator API is unavailable or unbound.')
    return identities, structure_evaluation, funcs


def score_packet(packet_path, witness_path, output_path, *, expected_packet_sha256,
                 expected_witness_sha256, publish=None):
    """Bind original buffers and score actual APIs per annotator, guarded/raw."""
    if Path(output_path).exists():
        raise ValueError('Choose a fresh comparison output; previous results are preserved.')
    packet, packet_id = _helpers._read(packet_path, expected_packet_sha256)
    witness, witness_id = _helpers._read(witness_path, expected_witness_sha256)
    if witness.get('packet_sha256') != packet_id['sha256']:
        raise ValueError('Original witness belongs to another packet.')
    expected = _helpers._associated(packet, witness)
    original_buffer = _helpers._json({'packet': packet, 'witness': witness, 'pins': API_PINS})
    codes = _code(witness); pin_buffer = _helpers._json(API_PINS)
    api_ids, module, funcs = _api(pin_buffer)
    parse, frame_score, occurrence_score = funcs
    comparisons = []
    for sample, manifest, pred, data, policy in expected:
        rows = data.get('segments')
        if not isinstance(rows, list) or not rows:
            raise ValueError('Historical prediction lacks actual interval rows.')
        # No raw-label substitution is permitted in the guarded policy.
        if policy == 'raw':
            try:
                rows = [dict(r, candidate_label=r['raw_label'] if r['raw_label'] not in {'start', 'end'} else None)
                        for r in rows]
            except (KeyError, TypeError) as exc:
                raise ValueError('Historical raw intervals are malformed.') from exc
        results = []
        for annotation in sample['annotations']:
            try:
                text = _helpers._embedded(annotation).decode('utf-8')
            except UnicodeError as exc:
                raise ValueError('Original annotation is not UTF-8.') from exc
            reference = parse(text)
            # Occurrence scorer validates ordered finite geometry before frame scoring.
            occurrence = occurrence_score(reference, rows, data['duration_seconds'])
            scores = frame_score(reference, rows, data['duration_seconds'])
            results.append({'annotator': annotation['annotator'], 'reference_sha256': annotation['sha256'],
                            'scores': scores, 'occurrence_evaluation': occurrence})
        comparisons.append({'reference_id': sample['reference_id'], 'prediction_id': pred['prediction_id'],
            'source_sha256': sample['source']['sha256'], 'prediction_sha256': pred['sha256'],
            'duration_seconds': data['duration_seconds'], 'label_policy': policy, 'results': results,
            'edition_note': manifest.get('edition_note'), 'training_overlap': manifest.get('training_overlap'),
            'legacy_producer': pred['legacy_producer']})
    record = {'schema_version': 'djai.historical-structure-comparison.v1',
        'status': 'historical_metadata_comparison', 'packet_sha256': packet_id['sha256'],
        'witness_sha256': witness_id['sha256'], 'source_read_in_cloud': False,
        'current_producer_verified': False, 'local_postflight_verified': False,
        'api_pins': _helpers._decode(pin_buffer), 'comparisons': comparisons,
        'scoring_invocation': {'working_directory': str(Path.cwd()),
            'path_flavor': 'windows' if os.name == 'nt' else 'posix',
            'scorer_path': codes['scorer_code']['path'], 'packet_path': packet_id['path'],
            'witness_path': witness_id['path'], 'output_path': str(Path(os.path.abspath(output_path))),
            'packet_sha256': packet_id['sha256'], 'witness_sha256': witness_id['sha256']},
        'promotion_decision': 'No promotion: historical development metadata; edition, training overlap and current producer acceptance unresolved.',
        'limits': ['Cloud scored exact original metadata buffers; source media remained on the original host.',
                   'Original-host postflight must succeed before calling this comparison witnessed.',
                   'Guarded/raw outputs and alternate annotations remain separate; no timing pass threshold.',
                   'Legacy producer grants/cleanup and unverified stem bytes are not current 600-second acceptance.']}
    _helpers._result(record, packet, witness, witness_id['sha256'], packet_id['sha256'])
    intended = _helpers._json(record); path, ownership = _helpers._reserve(output_path)
    try:
        (publish or _helpers._write)(path, _helpers._decode(intended))
        saved = _helpers._saved(path, ownership, intended)
        # All publication callbacks precede the immutable final authority pass.
        if _helpers._json({'packet': packet, 'witness': witness, 'pins': API_PINS}) != original_buffer:
            raise ValueError('Original diagnostic authorities changed in memory.')
        if tuple(getattr(module, name) for name in ('parse_function_reference', 'evaluate_functions', 'evaluate_chorus_occurrences')) != funcs:
            raise ValueError('Loaded evaluator APIs changed after scoring.')
        for role, row in codes.items():
            _helpers._identity(Path(__file__) if role == 'scorer_code' else _HELPER, row)
        for relative, row in api_ids.items(): _helpers._identity(ROOT / relative, row)
        _helpers._identity(packet_path, packet_id); _helpers._identity(witness_path, witness_id)
        _helpers._identity(path, saved)
        return _helpers._decode(intended)
    except BaseException:
        _helpers._remove(path, ownership); raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('packet', 'witness', 'output'): parser.add_argument(name, type=Path)
    parser.add_argument('--packet-sha256', required=True)
    parser.add_argument('--witness-sha256', required=True)
    args = parser.parse_args(argv)
    # Saved artifact is the protocol. No stdout callback follows the final proof.
    return score_packet(args.packet, args.witness, args.output,
        expected_packet_sha256=args.packet_sha256, expected_witness_sha256=args.witness_sha256)


if __name__ == '__main__':
    main()
