"""Preserved metadata protocol successor after individual rights checks; no GT."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path('/tmp/djai-acoustic-first-voice-benchmark-20261014')
SUMMARY = Path('/tmp/djai-genre-expansion-20261014/followup-20261014/manual-cue-remaining/BLIND-SOURCE-ADMISSION-SUMMARY.json')
JONNY = Path('/tmp/djai-genre-expansion-20261014/manual-cue-three/keine-lust-jonny-m/BLIND-RIGHTS-CLOSED-SOURCE-INPUT.json')
sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
assert not (ROOT / 'PROTOCOL-ADMISSION-FREEZE.json').exists()
assert sha(ROOT / 'PROTOCOL-FREEZE.json') == '5bff1080b6a6e5bf07036f37c6727d55c780a7e8c0d3a1429aeff47237abc28d'
assert sha(SUMMARY) == '4bc260be9470dfc1dc6e9a1be42ccc3f41c4b5c9cc7c192268272ebae891feb3'
assert sha(JONNY) == '781603e99ebac284eee016f32cfaf88c1c9c185dd6b326ee1d0a1616224189b8'
protocol = json.loads((ROOT / 'PROTOCOL-FREEZE.json').read_bytes()); summary = json.loads(SUMMARY.read_bytes())
assert summary['ground_truth_included'] is False and summary['engine_runs'] == summary['model_runs'] == 0
original = {row['recording_family_id']: row for row in protocol['tracks']}
eligible = []; refusals = []
def allowed(url):
    return bool(re.fullmatch(r'https?://creativecommons.org/licenses/(?:by|by-sa)/(?:2\.5|3\.0|4\.0)/', url))

for actual in summary['tracks']:
    prior = original[actual['recording_family_id']]
    if actual['status'] != 'pinned_full_source_and_individual_rights_declarations_closed_not_audio_qualified':
        refusals.append({'recording_family_id': prior['recording_family_id'], 'split': prior['split'],
                         'status': 'rights_refused_before_inference', 'reason': actual['error']}); continue
    assert allowed(actual['license_url']) and actual['original_lfs_verified'] and actual['ground_truth_included'] is False
    parent = Path(actual['source_path']).parent
    fixed = {'source_path': actual['source_path'], 'source_sha256': actual['source_sha256'], 'source_bytes': actual['source_bytes'],
             'recording_family_id': actual['recording_family_id'], 'artist_family': prior['artist_family'], 'artist': prior['artist'],
             'language': prior['language'], 'split': prior['split'], 'license_url': actual['license_url'],
             'source_url': actual['source_url'], 'dataset_revision': actual['dataset_revision'],
             'admission_result_path': str(parent / 'SOURCE-ONLY-RESULT.json'), 'admission_result_sha256': sha(parent / 'SOURCE-ONLY-RESULT.json'),
             'native_probe_path': str(parent / 'NATIVE-FFPROBE.json'), 'native_probe_sha256': actual['native_probe_sha256'],
             'packet_delay_path': str(parent / 'INITIAL-PACKET-ENCODER-DELAY.json'), 'packet_delay_sha256': actual['initial_packet_sha256'],
             'source_clock_retimed': False, 'ground_truth_included': False, 'previously_acquired_blind_reserve': False}
    assert sha(Path(fixed['native_probe_path'])) == fixed['native_probe_sha256']
    assert sha(Path(fixed['packet_delay_path'])) == fixed['packet_delay_sha256']
    eligible.append(fixed)
assert len(eligible) == 7 and len(refusals) == 3
assert {row['recording_family_id'] for row in refusals} == {'jamendo:1551324', 'jamendo:48843', 'jamendo:1249933'}
jonny = json.loads(JONNY.read_bytes()); assert allowed(jonny['audio_license_url']) and jonny['split_proposal'] == 'holdout'
reserve = {'recording_family_id': 'jamendo:1219578', 'artist_family': 'jonny m', 'artist': jonny['artist'], 'language': jonny['language'],
           'split': 'heldout', 'source_path': jonny['source_path'], 'source_sha256': jonny['source_sha256'], 'source_bytes': jonny['source_bytes'],
           'source_url': jonny['source_url'], 'dataset_revision': jonny['dataset_revision'], 'license_url': jonny['audio_license_url'],
           'admission_result_path': str(JONNY), 'admission_result_sha256': sha(JONNY),
           'native_probe_path': jonny['native_probe_path'], 'native_probe_sha256': jonny['native_probe_sha256'],
           'packet_delay_path': jonny['initial_packet_delay_evidence_path'], 'packet_delay_sha256': jonny['initial_packet_delay_evidence_sha256'],
           'ground_truth_included': False, 'source_clock_retimed': False, 'previously_acquired_blind_reserve': True,
           'inference_requires_explicit_root_authorization_after_exact_policy_publication': True}
assert reserve['artist_family'] not in {row['artist_family'] for row in eligible}
all_rows = eligible + [reserve]
assert sum(row['split'] == 'development' for row in all_rows) == 4 and sum(row['split'] == 'heldout' for row in all_rows) == 4
catalogue = {'status': 'rights_closed_inference_still_requires_publication_authorization', 'ground_truth_included': False,
             'tracks': all_rows, 'rights_refusals': refusals, 'previous_known_development_cases_included': False}
with (ROOT / 'BOUND-SOURCE-CATALOGUE.json').open('x') as stream:
    json.dump(catalogue, stream, indent=2, sort_keys=True); stream.write('\n')
successor = {'schema': 'djai.first_voice_experimental_benchmark.admission.v1',
    'predecessor_protocol_sha256': sha(ROOT / 'PROTOCOL-FREEZE.json'), 'policy_source_sha256': protocol['policy_source_sha256'],
    'admission_summary_sha256': sha(SUMMARY), 'bound_source_catalogue_sha256': sha(ROOT / 'BOUND-SOURCE-CATALOGUE.json'),
    'rights_refusals': refusals, 'remaining_new_sources': 7, 'planned_fresh_inference_cases': 8,
    'planned_development_tracks': 4, 'planned_heldout_tracks': 4, 'planned_development_artist_families': 3,
    'planned_heldout_artist_families': 4, 'artist_assignments_unchanged': True,
    'reserve_state': 'Jonny source previously acquired, never inferred; remains closed until explicit root authorization after policy publication.',
    'scope_limit': 'Only7new sources have compatible actual rights, so4new+4new source target is impossible within13leads; reserved uninferred German supplies fourth blindheldout case only if approved.',
    'ground_truth_read': False, 'predictions_seen': False, 'professional_qualified': False, 'production_integration': False,
    'implementation_sha256': sha(Path(__file__))}
with (ROOT / 'PROTOCOL-ADMISSION-FREEZE.json').open('x') as stream:
    json.dump(successor, stream, indent=2, sort_keys=True); stream.write('\n')
print(json.dumps({'admission_protocol_sha256': sha(ROOT / 'PROTOCOL-ADMISSION-FREEZE.json'),
    'catalogue_sha256': sha(ROOT / 'BOUND-SOURCE-CATALOGUE.json'), 'planned': {'development': 4, 'heldout': 4}, 'German_opened_or_inferred': False}, indent=2))
