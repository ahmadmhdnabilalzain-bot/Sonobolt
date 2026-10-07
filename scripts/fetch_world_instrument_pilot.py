"""Acquire three frozen Commons originals; inspect containers, never decode PCM.

The references carry publisher-asserted positive instrument identities only.
They are a small exploratory pilot, not expert activity or absence annotations.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import socket
import struct
import subprocess
import threading
import time
import urllib.parse
import urllib.request

from djai.audio import ROOT, executable, _hidden


DEST = ROOT / 'benchmarks' / 'world-instrument-pilot'
METADATA = DEST / 'metadata' / 'review-a2a589b3bb794a7b92d3485abe12f915'
METADATA_SHA256 = '186a96d21a2b094ece083e31296f3a91c90075c10a5914146e2a44f6d8df1ecd'
DOWNLOAD_CAP = 16 * 1024 ** 2
ASSETS = [
    {'id': 'arabic-qanun', 'title': 'File:ArabicQanunSample.ogg',
     'label': 'qanun', 'aliases': ['kanun'], 'author': 'Ariel Qassis / Qanunji',
     'url': 'https://upload.wikimedia.org/wikipedia/commons/4/49/ArabicQanunSample.ogg',
     'bytes': 1370208, 'sha1': '22801bcab6df17976d2f3510e28fb4617100970e',
     'duration_seconds': 77.87698412698413, 'revision_id': 1187189417,
     'license': 'CC BY-SA 2.5', 'license_url': 'https://creativecommons.org/licenses/by-sa/2.5/',
     'provenance_note': 'Own work by original uploader; Hebrew Wikipedia original upload '
                        '2007-03-28 09:54, transferred to Commons 2017-11-19. '
                        'Original creation date 2007-03-22; no separate upstream composition identified.'},
    {'id': 'darbuka', 'title': 'File:Darbuka.ogg',
     'label': 'darbuka', 'aliases': ['doumbek'], 'author': 'Cassa342',
     'url': 'https://upload.wikimedia.org/wikipedia/commons/e/ed/Darbuka.ogg',
     'bytes': 253362, 'sha1': '3bbd08b9fcb3d3dd3d8a212e4711fdd7ea053cd7',
     'duration_seconds': 16.636281179138322, 'revision_id': 1048719859,
     'license': 'CC BY-SA 4.0', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
     'provenance_note': 'Own work; uploader describes their aluminum darbuka from Egypt. '
                        'Created/uploaded 2020-01-18. No upstream derivative linked.'},
    {'id': 'riq', 'title': 'File:Riq demo.ogg',
     'label': 'riq', 'aliases': ['riqq'], 'author': 'Derbake',
     'url': 'https://upload.wikimedia.org/wikipedia/commons/d/db/Riq_demo.ogg',
     'bytes': 323222, 'sha1': 'c0774b3449b8f011cf20b038ffbaafeb870e0880',
     'duration_seconds': 34.71147392290249, 'revision_id': 1008340694,
     'license': 'CC BY-SA 4.0', 'license_url': 'https://creativecommons.org/licenses/by-sa/4.0/',
     'provenance_note': 'Own work; description says sound of an Egyptian riq. Created/uploaded '
                        '2020-02-23. Container tags indicate conversion/inherited M4A/Google '
                        'metadata; no upstream original recording/video linked. This provenance '
                        'uncertainty is retained without inferring a different author.'},
]


def now():
    return datetime.now(timezone.utc).isoformat()


def write_new(path, value):
    with path.open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')


def hashes(path):
    sha1, sha256 = hashlib.sha1(), hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(65536), b''):
            sha1.update(block)
            sha256.update(block)
    return {'bytes': path.stat().st_size, 'sha1': sha1.hexdigest(), 'sha256': sha256.hexdigest()}


def freeze():
    raw = METADATA / 'commons-imageinfo.json'
    if hashes(raw)['sha256'] != METADATA_SHA256:
        raise ValueError('Frozen primary metadata identity changed')
    pages = {page['title']: page for page in json.loads(raw.read_text(encoding='utf-8-sig'))['query']['pages']}
    assets = []
    for asset in ASSETS:
        page = pages[asset['title']]
        info = page['imageinfo'][0]
        if info['size'] != asset['bytes'] or info['sha1'] != asset['sha1']:
            raise ValueError('Expected publisher file edition differs from retained metadata')
        if page['revisions'][0]['revid'] != asset['revision_id']:
            raise ValueError('Description revision mismatch')
        title = urllib.parse.quote(asset['title'].replace(' ', '_'), safe=':')
        assets.append({**asset, 'source_page': 'https://commons.wikimedia.org/wiki/' + title,
                       'source_page_permanent': 'https://commons.wikimedia.org/w/index.php?title='
                       + title + '&oldid=' + str(asset['revision_id']),
                       'publisher_upload_timestamp': info['timestamp'],
                       'description_revision_timestamp': page['revisions'][0]['timestamp'],
                       'publisher_metadata': info,
                       'reference_semantics': {'positive_label_basis': 'publisher_assertion',
                           'expert_validated': False, 'negative_labels': 'unknown',
                           'single_instrument_verified': False, 'activity_intervals': 'unknown'},
                       'selection': {'rule': 'first_10_seconds_frozen_before_predictions',
                           'start_inclusive_frame': 0, 'end_exclusive_frame': 441000,
                           'sample_rate_hz': 44100, 'start_seconds': 0, 'end_seconds': 10,
                           'excerpt_created': False}})
    if sum(asset['bytes'] + 1 for asset in assets) > DOWNLOAD_CAP:
        raise ValueError('Fixed selection exceeds transfer cap')
    manifest = {'protocol': 'world-instrument-reference-pilot-v1',
                'metadata_path': str(raw), 'metadata_sha256': METADATA_SHA256,
                'download_cap_bytes': DOWNLOAD_CAP, 'expected_original_bytes': sum(a['bytes'] for a in assets),
                'selection_role': 'exploratory_only_no_model_predictions_used',
                'unsupported_targets': ['oud', 'ney'], 'assets': assets}
    path = DEST / 'frozen-selection.json'
    if path.exists():
        existing = json.loads(path.read_text(encoding='utf-8'))
        if {key: value for key, value in existing.items() if key != 'frozen_utc'} != manifest:
            raise ValueError('Existing frozen selection differs; refusing overwrite')
    else:
        write_new(path, {**manifest, 'frozen_utc': now()})
    return assets


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError('Unexpected redirect from frozen official original URL')


def download(asset, path, record, budget):
    request = urllib.request.Request(asset['url'], headers={
        'User-Agent': 'DJAI-local-reference-pilot/1.0 (licensed reference acquisition)',
        'Accept-Encoding': 'identity'})
    deadline = time.monotonic() + 120
    with urllib.request.build_opener(NoRedirects()).open(request, timeout=30) as source:
        record['http'] = {'status': source.status, 'url': source.geturl(),
                          'headers': dict(source.headers), 'checked_utc': now()}
        if source.status != 200 or source.geturl() != asset['url']:
            raise ValueError('Unexpected response status or URL')
        if int(source.headers.get('Content-Length', -1)) != asset['bytes']:
            raise ValueError('Unexpected published Content-Length')
        if source.headers.get_content_type() not in {'application/ogg', 'audio/ogg'}:
            raise ValueError('Unexpected original response type')
        if source.headers.get('Content-Encoding', 'identity') != 'identity':
            raise ValueError('Unexpected transfer content encoding')

        def expire():
            try:
                source.fp.raw._sock.shutdown(socket.SHUT_RDWR)
            except (AttributeError, OSError):
                pass

        timer = threading.Timer(max(0, deadline - time.monotonic()), expire)
        timer.daemon = True
        timer.start()
        try:
            count = 0
            with path.open('xb') as target:
                while True:
                    if time.monotonic() > deadline:
                        raise TimeoutError('Original acquisition exceeded 120 seconds')
                    block = source.read(min(65536, asset['bytes'] + 1 - count))
                    if not block:
                        break
                    count += len(block)
                    budget[0] += len(block)
                    target.write(block)
                    if count > asset['bytes'] or budget[0] > DOWNLOAD_CAP:
                        raise ValueError('Original exceeded exact size or total transfer cap')
        finally:
            timer.cancel()


def inspect_original(path, asset):
    identity = hashes(path)
    if identity['bytes'] != asset['bytes'] or identity['sha1'] != asset['sha1']:
        raise ValueError('Original does not match publisher exact bytes/SHA1')
    # Only compressed container headers are read. This does not decode samples.
    with path.open('rb') as stream:
        header = stream.read(27)
        if len(header) != 27 or header[:4] != b'OggS' or header[4] != 0 or not header[5] & 2:
            raise ValueError('Unexpected Ogg beginning-of-stream header')
        segments = stream.read(header[26])
        if len(segments) != header[26] or not segments or segments[0] == 255:
            raise ValueError('Unexpected initial Ogg packet layout')
        packet = stream.read(segments[0])
        if len(packet) != 30 or packet[:7] != b'\x01vorbis':
            raise ValueError('Expected Vorbis identification packet')
        version, channels, rate = struct.unpack_from('<IBI', packet, 7)
        if (version, channels, rate) != (0, 2, 44100):
            raise ValueError('Unexpected Vorbis version/channel/rate')
    result = subprocess.run([executable('ffprobe'), '-v', 'error', '-protocol_whitelist', 'file,pipe',
        '-show_entries', 'stream=index,codec_name,codec_type,sample_rate,channels,duration:format=format_name,duration,size',
        '-of', 'json', str(path)], capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=30, **_hidden())
    if result.returncode or result.stderr.strip():
        raise ValueError('ffprobe rejected original: ' + result.stderr[-1000:])
    info = json.loads(result.stdout)
    streams = info['streams']
    if len(streams) != 1 or streams[0]['codec_name'] != 'vorbis' or streams[0]['codec_type'] != 'audio':
        raise ValueError('Unexpected codec or additional streams')
    if int(streams[0]['sample_rate']) != 44100 or streams[0]['channels'] != 2 or info['format']['format_name'] != 'ogg':
        raise ValueError('Unexpected ffprobe format/channel/rate')
    if abs(float(info['format']['duration']) - asset['duration_seconds']) > .001:
        raise ValueError('Original duration differs from publisher metadata')
    if hashes(path) != identity:
        raise ValueError('Original changed during metadata inspection')
    return {**identity, 'ogg_identification': {'version': version, 'channels': channels,
            'sample_rate_hz': rate}, 'ffprobe': info, 'pcm_decoded': False}


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    assets = freeze()  # Written before any acquisition request.
    (DEST / 'originals').mkdir(exist_ok=True)
    run = DEST / ('acquisition-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    run.mkdir()
    budget, results = [0], []
    for asset in assets:
        path = DEST / 'originals' / (asset['id'] + '.ogg')
        partial = run / (asset['id'] + '.partial.ogg')
        record = {'id': asset['id'], 'url': asset['url'], 'started_utc': now()}
        try:
            if path.exists():
                record['acquisition'] = 'existing_file_verified_no_network'
                verified = inspect_original(path, asset)
            else:
                record['acquisition'] = 'official_original_direct_get'
                download(asset, partial, record, budget)
                verified = inspect_original(partial, asset)
                if path.exists():
                    raise FileExistsError('Original appeared during acquisition; refusing overwrite')
                partial.rename(path)
            record.update(status='verified', path=str(path), verification=verified)
        except Exception as error:
            record.update(status='failed', error_type=type(error).__name__, error=str(error))
            if hasattr(error, 'code'):
                record['http_failure_status'] = error.code
            if hasattr(error, 'headers'):
                record['http_failure_headers'] = dict(error.headers)
            if partial.exists():
                record['retained_partial'] = {'path': str(partial), **hashes(partial)}
        record['finished_utc'] = now()
        results.append(record)
        write_new(run / (asset['id'] + '.json'), record)
        print(asset['id'] + ': ' + record['status'], flush=True)
    output = {'protocol': 'world-instrument-reference-pilot-v1',
              'frozen_selection_path': str(DEST / 'frozen-selection.json'),
              'frozen_selection_sha256': hashes(DEST / 'frozen-selection.json')['sha256'],
              'transferred_bytes_this_run': budget[0], 'download_cap_bytes': DOWNLOAD_CAP,
              'pcm_decoded': False, 'model_inference_run': False, 'results': results}
    write_new(run / 'results.json', output)
    print(str(run / 'results.json'), flush=True)
    return 0 if all(row['status'] == 'verified' for row in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
