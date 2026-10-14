"""Metadata-only family and experimental criterion freeze; no audio/GT reads."""
import hashlib
import json
from pathlib import Path
import unicodedata

ROOT = Path('/tmp/djai-acoustic-first-voice-benchmark-20261014')
ROSTER = ROOT / 'MANUAL-THIRTEEN-BLIND-METADATA-ROSTER.json'
from policy import POLICY

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

assert not (ROOT / 'PROTOCOL-FREEZE.json').exists()
raw = ROSTER.read_bytes(); roster = json.loads(raw)
assert roster['ground_truth_included'] is False if 'ground_truth_included' in roster else True
assert len(roster['tracks']) == 13 and roster['new_source_count'] == 10
rows = [row for row in roster['tracks'] if not row['previous_known_case']]
assert len(rows) == 10 and all(row['ground_truth_included'] is False for row in rows)
group = lambda row: unicodedata.normalize('NFKC', row['artist']).strip().casefold()
artists = sorted({group(row) for row in rows}, key=lambda name: hashlib.sha256(('DJAI-firstvoice-artist-split-v1|20261014|' + name).encode()).hexdigest())
assert len(artists) == 9
roles = {name: 'development' if index < 4 else 'heldout' for index, name in enumerate(artists)}
selected = [{**row, 'artist_family': group(row), 'split': roles[group(row)]} for row in rows]
assert len({row['recording_family_id'] for row in selected}) == 10
assert sum(row['split'] == 'development' for row in selected) >= 4
assert sum(row['split'] == 'heldout' for row in selected) >= 4
assert not ({row['artist_family'] for row in selected if row['split'] == 'development'} & {row['artist_family'] for row in selected if row['split'] == 'heldout'})
law = [row for row in selected if row['recording_family_id'] in ('jamendo:964535', 'jamendo:964542')]
assert len(law) == 2 and len({row['split'] for row in law}) == 1
frozen = {'schema': 'djai.first_voice_experimental_benchmark.v1', 'status': 'frozen_requires_root_publication_before_inference',
    'metadata_roster_sha256': sha(ROSTER), 'policy': POLICY, 'policy_source_sha256': sha(ROOT / 'policy.py'),
    'split_rule': 'Normalize artist NFKC/casefold; sort9new artist groups by SHA256(DJAI-firstvoice-artist-split-v1|20261014|artist); first4groups development, remaining5heldout. Never split same artist across roles.',
    'tracks': selected, 'development_tracks': sum(row['split'] == 'development' for row in selected),
    'heldout_tracks': sum(row['split'] == 'heldout' for row in selected), 'existing_known_cases_excluded': ['jamendo:1556580', 'existing_kptn'],
    'existing_german_holdout': {'recording_family_id': 'jamendo:1219578', 'closed': True,
        'opening_requires_root_exact_published_policy_authorization': True, 'not_in_new10_denominator': True},
    'source_revision': '40f9399db8844d3a1d04e94c8c5c821d0df8d49e',
    'inference_plan': {'source_svd': 'Existing original-source full-recording Veracity worker, author smoothing, unchanged strict>.51,150ms persistence; only0–120s eligible for decision; retain full timeline and later intervals.',
        'separation': 'Existing installed HDEMUCS_HIGH_MUSDB broad stems,2s chunks/25percent overlap; native source clock alignment checked, no new model.',
        'words': 'Existing installed Turbo INT8, original source first120s in30s nonoverlapping windows, native mapping; no language hints, prompt, VAD filter or ASR retries.',
        'baseline': 'Published40f _bound_vocal_phrase operating only on actual unmodified source-SVD and original-source word outputs plus actual native vocal stem; engineering first3word minimum.5 remains unchanged; timing proposal only, no full DJ-render qualification.',
        'panns': 'Installed Cnn6 on paired original/stem10s earliest-SVD straddle, preceding control and first retained-phrase window; native stereo arithmetic mono, torchaudio32k, no normalization; no labels.',
        'workers': 1, 'torch_threads': 2, 'process_tree_mib': 3072, 'deadline_per_stage_seconds': 600,
        'minimum_launch_mib': 1536, 'source_audio_destination': 'existing DJAI cloud only'},
    'fixed_refusal_rules': ['Missing/unclosed per-item rights or source/checksum/MP3delay/native-clock identity: refuse; retain in ledger.',
        'Missing/changed installed asset or supervised inference origin: fail; no installation or silent fallback.',
        'No source-SVD interval before120s: acoustic refusal; record later onset if detected, never assert no voice.',
        'Earliest source interval fails fixedPANNs stem midpoint: acoustic refusal; never search later intervals.',
        'A complete10s straddle is impossible for short source: acoustic refusal, retain scope limit.',
        'Earlier precontrol has<10s available: use unpadded available portion≥.25s; mark unequal duration; if<.25s record unavailable.',
        'Missing/short/low-score/contradictory first lexical phrase: preserve baseline refusal; no manufactured words or scores.',
        'Words absent but acoustic rule passes: experimental acoustic decision permitted with earlier-vocalization uncertainty.',
        'Any original/stem/clock mismatch or nonfinite data: fail rather than repair onset from annotations.'],
    'evaluation': {'labels_scope': 'Reviewer-only independently manual timed first lexical word, not confirmed first phonation. Never input to inference or shift predicted onset.',
        'matching': 'Exact pinned recording family and original audio SHA; labels remain on declared native decoded clock; MP3packet delay/skip-samples preserved; unresolved annotation/player clock differences explicitly uncertain, no offset fitted fromGT.',
        'primary_metrics': ['All decisions/refusals/failures by method and split with full denominators', 'Signed and absolute onset error against first-word proxy in native frames/seconds', 'Median/mean/max absolute proxy error among predictions plus coverage', 'Paired acoustic-vs-baseline outcomes on same recordings'],
        'descriptive_error_bands_seconds': [.07, .15, .5, 1.],
        'earlier_acoustic_than_word': 'Report as earlier-vocalization-or-false-detection uncertainty, not automatically correct or false firstphonation.',
        'later_than_first_manual_word': 'Report every positive signed delay and missingword mismatch; thresholds are descriptive bands, not professional approval.',
        'bootstrap': '2000deterministic artist-family paired draws seed20261014, descriptive only; fewer2families CI unsupported.',
        'calibration': 'No threshold fitting in v1. Any future fit needs separate frozen successor, development-only labels, then untouched heldout; knownKPTN/Rxbyn excluded.',
        'qualification': 'No automatic professional or universal pass from this finite test; existing production gate unchanged.'},
    'ground_truth_read': False, 'predictions_seen': False, 'professional_qualified': False, 'production_integration': False,
    'implementation_sha256': sha(Path(__file__))}
with (ROOT / 'PROTOCOL-FREEZE.json').open('x') as stream:
    json.dump(frozen, stream, indent=2, sort_keys=True, allow_nan=False); stream.write('\n')
print(json.dumps({'status': frozen['status'], 'protocol_sha256': sha(ROOT / 'PROTOCOL-FREEZE.json'),
    'policy_source_sha256': frozen['policy_source_sha256'], 'roles': [{key: row[key] for key in ('recording_family_id', 'artist', 'language', 'split')} for row in selected]}, indent=2))
