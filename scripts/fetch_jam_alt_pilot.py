"""Freeze and acquire four original Jam-ALT MP3s; never decode or infer.

Consumes retained primary metadata, not repository code. Exact source selection
and line excerpts precede acquisition. Metadata retrieval URLs/hashes are retained
separately; resources blocked by the web tool are not retried here.
"""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import time
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'benchmarks/jam-alt-pilot'
METADATA = OUT / 'metadata'
SELECTION = OUT / 'selection-frozen.json'
REPLACEMENT = OUT / 'replacement-selection-frozen.json'
REVISION = '28302224954ef050fe752d1628dd9bac4fc8c02b'
SEED = 'DJAI-JAM-ALT-PILOT-V1'
BASE = 'https://huggingface.co/datasets/jamendolyrics/jam-alt/resolve/' + REVISION + '/'
LANGUAGES = {'en': 'English', 'fr': 'French', 'de': 'German', 'es': 'Spanish'}
LICENSES = {'CC BY', 'CC BY-SA'}
DOWNLOAD_CAP = 40_000_000
CLIP_CAP = 128_000_000
RATE = 16000
DEADLINE_SECONDS = 600


def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            digest.update(block)
    return digest.hexdigest()


def save_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def finite(value):
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def checked_metadata():
    retrieval = json.loads((METADATA / 'retrieval.json').read_text(encoding='utf-8'))
    if retrieval['revision'] != REVISION:
        raise ValueError('Metadata revision mismatch')
    names = set()
    for item in retrieval['files']:
        name = item['file']
        if Path(name).name != name or name in names:
            raise ValueError('Unsafe or duplicated metadata filename')
        names.add(name)
        path = METADATA / name
        if path.stat().st_size != item['bytes'] or sha(path) != item['sha256']:
            raise ValueError('Retained metadata changed: ' + name)
        if name in {'metadata.csv', 'metadata.jsonl'}:
            headers = {k.lower(): v for k, v in item['headers'].items()}
            if headers.get('x-repo-commit') != REVISION:
                raise ValueError('Metadata response revision mismatch')
            data = path.read_bytes()
            git_sha = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
            if headers.get('etag', '').strip('"') != git_sha:
                raise ValueError('Metadata publisher Git-blob identity mismatch')
        if name.endswith('-audio-tree.json') and item['headers'].get('Link'):
            raise ValueError('Unconsumed audio metadata pagination')
    expected = {'metadata.csv', 'metadata.jsonl', 'original-song-data-LICENSE.txt',
                *[code + '-audio-tree.json' for code in LANGUAGES]}
    if names != expected:
        raise ValueError('Unexpected primary metadata inventory')
    with (METADATA / 'metadata.csv').open(encoding='utf-8-sig', newline='') as stream:
        csv_rows = list(csv.DictReader(stream))
    rows = [json.loads(line) for line in (METADATA / 'metadata.jsonl').read_text(encoding='utf-8').splitlines()]
    if len(csv_rows) != 79 or len(rows) != 79:
        raise ValueError('Expected the pinned 79-song dataset')
    by_name = {r['name']: r for r in rows}
    if len(by_name) != 79 or len({r['Filepath'] for r in csv_rows}) != 79:
        raise ValueError('Duplicated source name')
    trees = {}
    for code in LANGUAGES:
        items = json.loads((METADATA / (code + '-audio-tree.json')).read_text(encoding='utf-8'))
        if any(i['path'] in trees for i in items):
            raise ValueError('Duplicated source tree path')
        trees.update({i['path']: i for i in items})
    for csv_row in csv_rows:
        name = csv_row['Filepath']
        if not name.endswith('.mp3') or PurePosixPath(name).name != name or '\\' in name:
            raise ValueError('Unsafe source basename')
        row = by_name[name[:-4]]
        if row['language'] not in LANGUAGES or LANGUAGES[row['language']] != csv_row['Language']:
            raise ValueError('CSV/JSONL language disagreement')
        for left, right in [('Artist', 'artist'), ('Title', 'title'), ('Genre', 'genre'), ('LicenseType', 'license_type')]:
            if csv_row[left] != row[right]:
                raise ValueError('CSV/JSONL attribution disagreement: ' + name)
        if row['file_name'] != f"subsets/{row['language']}/audio/{name}":
            raise ValueError('Unexpected real source location')
        entry = trees[row['file_name']]
        if entry['type'] != 'file' or entry['size'] != entry['lfs']['size'] or not re.fullmatch('[0-9a-f]{64}', entry['lfs']['oid']):
            raise ValueError('Expected actual pinned LFS audio, not a symlink/pointer')
        lines = row['lines']
        if not isinstance(lines, list) or not 1 <= len(lines) <= 2000:
            raise ValueError('Invalid line annotation count')
        previous = -1
        for line in lines:
            if set(line) != {'start', 'end', 'text'} or not isinstance(line['text'], str):
                raise ValueError('Unexpected line annotation schema')
            if not all(finite(line[k]) for k in ('start', 'end')) or not 0 <= line['start'] < line['end'] <= 1200 or line['start'] < previous:
                raise ValueError('Invalid or unordered line annotations')
            previous = line['start']
        if ''.join(line['text'] for line in lines).rstrip('\n') != row['text'].rstrip('\n'):
            raise ValueError('Line text does not reconstruct the published full transcript')
    inventory = {str(path.relative_to(OUT)): {'bytes': path.stat().st_size, 'sha256': sha(path)}
                 for path in sorted(METADATA.iterdir()) if path.is_file()}
    return csv_rows, by_name, trees, inventory


def line_excerpts(row):
    selected = []
    for index, line in enumerate(row['lines']):
        if not line['text'].strip() or line['end'] - line['start'] > 30:
            continue
        # An individual-line clip cannot claim a complete isolated reference if
        # another annotated line intersects it, including backing-vocal text.
        if any(j != index and max(line['start'], other['start']) < min(line['end'], other['end'])
               for j, other in enumerate(row['lines'])):
            continue
        start = int((Decimal(str(line['start'])) * RATE).to_integral_value(rounding=ROUND_FLOOR))
        end = int((Decimal(str(line['end'])) * RATE).to_integral_value(rounding=ROUND_CEILING))
        if not 0 < end - start <= 30 * RATE:
            continue
        selected.append({'id': row['language'] + '-line-' + str(index).zfill(3),
            'line_index': index, 'reference': line['text'],
            'source_start_seconds': line['start'], 'source_end_seconds': line['end'],
            'planned_sample_rate_hz': RATE, 'planned_start_frame': start,
            'planned_end_frame_exclusive': end, 'planned_frame_count': end - start,
            'planned_duration_seconds': (end - start) / RATE,
            'start_grid_offset_seconds': start / RATE - line['start'],
            'end_grid_offset_seconds': end / RATE - line['end'],
            'word_timing_reference': None, 'overlapping_other_annotated_lines': []})
        if len(selected) == 2:
            break
    return selected


def make_selection(excluded_files=()):
    csv_rows, by_name, trees, inventory = checked_metadata()
    candidates = [r for r in csv_rows if r['LicenseType'] in LICENSES]
    if len(candidates) != 13:
        raise ValueError('Expected exactly 13 permissively labelled songs')
    songs, rankings = [], {}
    for code, language in LANGUAGES.items():
        ranked = sorted([r for r in candidates if r['Language'] == language],
                        key=lambda r: hashlib.sha256((SEED + '\0' + r['Filepath']).encode('utf-8')).hexdigest())
        rankings[code] = [{'file': r['Filepath'], 'selection_sha256': hashlib.sha256((SEED + '\0' + r['Filepath']).encode('utf-8')).hexdigest()} for r in ranked]
        if not ranked:
            raise ValueError('No eligible song for ' + code)
        available = [row for row in ranked if row['Filepath'] not in excluded_files]
        if not available:
            raise ValueError('No remaining eligible song for ' + code)
        csv_row = available[0]
        row = by_name[csv_row['Filepath'][:-4]]
        excerpts = line_excerpts(row)
        if not excerpts:
            raise ValueError('Selected song has no eligible complete lines; no automatic substitute')
        audio = trees[row['file_name']]
        songs.append({'id': row['name'], 'language': code, 'artist': row['artist'], 'title': row['title'],
            'genre': row['genre'], 'source_page': csv_row['URL'], 'csv_metadata': csv_row,
            'license': {'type': row['license_type'], 'version': None, 'version_status': 'not supplied in retained CSV/JSONL',
                'basis': 'Original JamendoLyrics LICENSE assigns lyrics/mp3 data to each CSV LicenseType; CSV and JSONL agree.',
                'license_source': 'metadata/original-song-data-LICENSE.txt',
                'reuse_conditions': 'Attribution required; preserve source/terms and identify excerpt changes.' +
                    (' Share alike applies when distributing adaptations.' if row['license_type'] == 'CC BY-SA' else '')},
            'original': {'repository_path': row['file_name'], 'url': BASE + urllib.parse.quote(row['file_name'], safe='/'),
                'bytes': audio['size'], 'sha256': audio['lfs']['oid'], 'publisher_git_pointer_oid': audio['oid'],
                'local_path': str(OUT / 'original' / csv_row['Filepath'])},
            'annotation': {'line_count': len(row['lines']), 'latest_annotated_end_seconds': max(l['end'] for l in row['lines']),
                'line_text_reconstructs_full_text_except_final_newline': True, 'reference_scope': 'Revised transcript with corrected line timing; not word-alignment truth.'},
            'excerpts': excerpts})
    audio_bytes = sum(s['original']['bytes'] for s in songs)
    metadata_bytes = sum(i['bytes'] for i in inventory.values())
    clip_bytes = sum(e['planned_frame_count'] * 4 + 4096 for s in songs for e in s['excerpts'])
    if audio_bytes + metadata_bytes > DOWNLOAD_CAP or clip_bytes > CLIP_CAP:
        raise ValueError('Pilot resource budget exceeded before acquisition')
    return {'status': 'frozen_before_audio_acquisition_and_predictions', 'revision': REVISION, 'seed': SEED,
        'selection_policy': 'One first SHA256(seed+NUL+CSV Filepath) song per language among exact CC BY/CC BY-SA labels. No ranking by predictions or listening.',
        'excerpt_policy': 'First up to two nonempty complete annotated lines in source order, each <=30 seconds and intersecting no other annotated line. No lyric-content filter, deduplication, padding, fades or inferred word cuts.',
        'planned_pcm_policy': 'Future mono FLOAT32 at 16000 Hz; start floor/end ceil on original-source sample timeline. No PCM is created by this script.',
        'rankings': rankings, 'songs': songs, 'metadata_inventory': inventory, 'script_sha256': sha(Path(__file__)),
        'budgets': {'original_audio_bytes': audio_bytes, 'retained_primary_metadata_bytes': metadata_bytes,
            'total_network_bytes_upper_bound': audio_bytes + metadata_bytes, 'download_cap_bytes': DOWNLOAD_CAP,
            'planned_excerpt_float_wav_bytes_upper_bound': clip_bytes, 'eventual_clip_cap_bytes': CLIP_CAP,
            'per_acquisition_deadline_seconds': DEADLINE_SECONDS},
        'limitations': ['Four recordings, one per language; eight dependent line excerpts do not establish language-wide performance.',
            'Training overlap with any pretrained model is unknown; no held-out claim.',
            'Reference-assisted line cropping is easier than discovering vocals/lines in a complete song; end-to-end detection is not evaluated.',
            'Line timings were transferred and manually corrected by the dataset authors; no word timing or sample-exact boundary accuracy claim.',
            'Song license family is supplied but version is unspecified; do not relabel these songs as MIT or invent CC 4.0.',
            'Vocables, repeated text, spelling, accents and formatting are retained unchanged.',
            'No negative controls are supplied by this four-song pilot; existing controls need explicit identity/coverage if later reused.',
            'Original MP3 header/duration and actual excerpt integrity require a later bounded decode stage; metadata alone is not PCM verification.']}


def freeze():
    OUT.mkdir(parents=True, exist_ok=True)
    selection = make_selection()
    save_new(SELECTION, selection)
    print(json.dumps({'selection_sha256': sha(SELECTION), 'songs': [s['id'] for s in selection['songs']], 'budgets': selection['budgets']}, indent=2))


def check():
    frozen = json.loads(SELECTION.read_text(encoding='utf-8'))
    current = make_selection()
    if current['script_sha256'] != frozen['script_sha256']:
        snapshot = OUT / 'frozen-code/fetch_jam_alt_pilot-v1.py'
        if not snapshot.is_file() or sha(snapshot) != frozen['script_sha256']:
            raise ValueError('Original frozen script snapshot changed')
        current['script_sha256'] = frozen['script_sha256']
    if current != frozen:
        raise ValueError('Frozen selection/code/primary metadata changed')
    return frozen


def make_replacement():
    original = check()
    tags_path = OUT / 'container-tag-observations.json'
    tags = json.loads(tags_path.read_text(encoding='utf-8'))['observations']
    indexed = {row['id']: row for row in tags}
    excluded = []
    previous_bytes = 0
    for song in original['songs']:
        audio = song['original']
        path = Path(audio['local_path'])
        if path.stat().st_size != audio['bytes'] or sha(path) != audio['sha256']:
            raise ValueError('Original acquired audio changed')
        previous_bytes += audio['bytes']
        observation = indexed[song['id']]
        if observation['source_sha256'] != audio['sha256']:
            raise ValueError('Tag observation source mismatch')
        copyright_urls = [f['text'] for f in observation['frames'] if f['id'] in {'TCOP', 'WCOP'}]
        expected = '/licenses/by-sa/' if song['license']['type'] == 'CC BY-SA' else '/licenses/by/'
        if not copyright_urls or any(expected not in url for url in copyright_urls):
            excluded.append({'id': song['id'], 'file': song['csv_metadata']['Filepath'],
                'reason': 'Embedded copyright/license evidence conflicts with or fails to corroborate CSV family.',
                'csv_license': song['license']['type'], 'embedded_copyright_urls': copyright_urls})
    if [e['id'] for e in excluded] != ["l'abandon_-_flo"]:
        raise ValueError('Unexpected exclusion set; preserve evidence and review a separate protocol')
    replacement = make_selection([e['file'] for e in excluded])
    replacement['status'] = 'replacement_frozen_before_replacement_audio_acquisition_and_any_predictions'
    replacement['replaces_selection_sha256'] = sha(SELECTION)
    replacement['exclusion_evidence_sha256'] = sha(tags_path)
    replacement['exclusions'] = excluded
    replacement['replacement_reason'] = 'Conflicting embedded license evidence, not model output, listening or perceived quality; next originally ranked French candidate.'
    old_ids = {s['id'] for s in original['songs']}
    new_bytes = sum(s['original']['bytes'] for s in replacement['songs'] if s['id'] not in old_ids)
    budgets = replacement['budgets']
    budgets['previously_acquired_audio_bytes_including_excluded'] = previous_bytes
    budgets['additional_audio_bytes'] = new_bytes
    budgets['cumulative_network_bytes_upper_bound'] = previous_bytes + new_bytes + budgets['retained_primary_metadata_bytes']
    if budgets['cumulative_network_bytes_upper_bound'] > DOWNLOAD_CAP:
        raise ValueError('Replacement exceeds cumulative acquisition budget')
    return replacement


def freeze_replacement():
    selection = make_replacement()
    save_new(REPLACEMENT, selection)
    print(json.dumps({'selection_sha256': sha(REPLACEMENT), 'songs': [s['id'] for s in selection['songs']], 'budgets': selection['budgets']}, indent=2))


def check_replacement():
    frozen = json.loads(REPLACEMENT.read_text(encoding='utf-8'))
    if make_replacement() != frozen:
        raise ValueError('Replacement selection/code/evidence changed')
    return frozen


def acquire(replacement=False):
    selection_path = REPLACEMENT if replacement else SELECTION
    checker = check_replacement if replacement else check
    frozen = checker()
    folder = OUT / ('acquisition-' + uuid.uuid4().hex)
    folder.mkdir()
    (OUT / 'original').mkdir(exist_ok=True)
    started = time.monotonic()
    spent = frozen['budgets']['retained_primary_metadata_bytes'] + frozen['budgets'].get('previously_acquired_audio_bytes_including_excluded', 0)
    results = {'selection_sha256': sha(selection_path), 'started_utc': datetime.now(timezone.utc).isoformat(),
               'status': 'running', 'audio_decoded': False, 'cases': []}
    failed = False
    for song in frozen['songs']:
        original = song['original']
        row = {'id': song['id'], 'source': original, 'status': 'not_attempted'}
        if failed:
            results['cases'].append(row)
            continue
        target = Path(original['local_path'])
        partial = folder / (song['id'] + '.mp3.part')
        try:
            if target.exists():
                if target.stat().st_size != original['bytes'] or sha(target) != original['sha256']:
                    raise ValueError('Existing original differs; never overwrite')
                row.update(status='verified_existing', bytes=target.stat().st_size, sha256=sha(target))
            else:
                if time.monotonic() - started >= DEADLINE_SECONDS:
                    raise TimeoutError('Acquisition deadline')
                digest = hashlib.sha256()
                count = 0
                with urllib.request.urlopen(original['url'], timeout=min(30, DEADLINE_SECONDS - (time.monotonic() - started))) as response, partial.open('xb') as stream:
                    header_size = response.headers.get('Content-Length')
                    if header_size is not None and int(header_size) != original['bytes']:
                        raise ValueError('Unexpected original Content-Length')
                    row['response'] = {'status': response.status, 'content_length': header_size,
                        'content_type': response.headers.get('Content-Type'), 'final_host': urllib.parse.urlparse(response.url).hostname}
                    while True:
                        if time.monotonic() - started >= DEADLINE_SECONDS:
                            raise TimeoutError('Acquisition deadline')
                        block = response.read(min(65536, original['bytes'] - count + 1))
                        if not block:
                            break
                        count += len(block)
                        spent += len(block)
                        if count > original['bytes'] or spent > DOWNLOAD_CAP:
                            raise ValueError('Original length/download budget exceeded')
                        digest.update(block)
                        stream.write(block)
                if count != original['bytes'] or digest.hexdigest() != original['sha256']:
                    raise ValueError('Publisher LFS length/SHA256 mismatch')
                with partial.open('rb') as stream:
                    header = stream.read(10)
                id3 = header[:3] == b'ID3'
                mpeg_sync = len(header) >= 2 and header[0] == 255 and header[1] & 224 == 224
                if not id3 and not mpeg_sync:
                    raise ValueError('Expected MP3 ID3 or MPEG sync header; no decode attempted')
                partial.rename(target)
                row.update(status='acquired_verified', bytes=count, sha256=digest.hexdigest(),
                           header_kind='ID3' if id3 else 'MPEG_sync', container_decode_validation='pending')
            if sha(selection_path) != results['selection_sha256']:
                raise ValueError('Selection changed during acquisition')
        except Exception as error:
            row.update(status='failed', error=str(error), retained_partial=str(partial) if partial.exists() else None)
            failed = True
        results['cases'].append(row)
        print(song['id'] + ' ' + row['status'], flush=True)
    checker()
    results.update(status='complete_with_failure' if failed else 'complete_no_decode',
                   total_bytes_transferred_including_retained_metadata=spent,
                   elapsed_seconds=time.monotonic() - started)
    save_new(folder / 'results.json', results)
    print(folder / 'results.json')
    if failed:
        raise RuntimeError('Acquisition failed; retained originals/partials and explicit not-attempted coverage')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--freeze', action='store_true')
    action.add_argument('--check', action='store_true')
    action.add_argument('--acquire', action='store_true')
    action.add_argument('--freeze-replacement', action='store_true')
    action.add_argument('--acquire-replacement', action='store_true')
    action.add_argument('--check-replacement', action='store_true')
    args = parser.parse_args()
    if args.freeze:
        freeze()
    elif args.acquire:
        acquire()
    elif args.freeze_replacement:
        freeze_replacement()
    elif args.acquire_replacement:
        acquire(replacement=True)
    elif args.check_replacement:
        check_replacement()
        print('Replacement selection verified: ' + sha(REPLACEMENT))
    else:
        check()
        print('Original frozen selection verified: ' + sha(SELECTION))
