"""Source-bound passage-query integration replay; no new inference or accuracy."""
import json
from pathlib import Path
import uuid

from djai.audio import ROOT
from djai.cache import atomic_json, file_hash
from djai.voice_activity_query import query_voice_activity


def main():
    parent = ROOT / 'benchmarks/veracity-streaming-probe/evaluation-8cb87ed5aec44c56a6c21e1e5d9c0a3b/results.json'
    prepared = ROOT / 'benchmarks/jam-alt-pilot/prepared.json'
    read = lambda path: json.loads(path.read_text(encoding='utf-8'))
    result = read(parent)
    if result['status'] != 'complete' or result['final_freeze_verified'] is not True:
        raise ValueError('Verified completed parent required.')
    artifact_path = Path(result['result_path'])
    if file_hash(artifact_path) != result['result_sha256']:
        raise ValueError('Parent voice evidence changed.')
    if file_hash(prepared) != '20c226ed421bf420de40725b6f82868f10bf7def4aca0e08ea11ca10ea1b521d':
        raise ValueError('Prepared reference changed.')
    artifact = read(artifact_path)
    song = next(item for item in read(prepared)['items'] if item['id'] == result['source']['id'])
    if song['canonical']['canonical_sha256'] != artifact['source_sha256']:
        raise ValueError('Reference and scored source do not match.')
    bound = [parent, prepared, artifact_path, Path(__file__).resolve(), ROOT/'src/djai/voice_activity_query.py']
    identities = {str(path): file_hash(path) for path in bound}
    rows = []
    requests = [(clip['id'], clip['source_start_seconds'], clip['source_end_seconds'])
                for clip in song['excerpts']]
    requests.append(('complete_source', 0., artifact['source_duration_seconds']))
    for name, start, end in requests:
        rows.append({'id': name, 'query': query_voice_activity(
            artifact, source_sha256=artifact['source_sha256'], start_seconds=start, end_seconds=end)})
    if any(file_hash(Path(path)) != digest for path, digest in identities.items()):
        raise ValueError('Replay inputs changed.')
    folder = ROOT/'benchmarks/voice-activity-queries'/('replay-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    output = {'status': 'complete', 'input_hashes': identities, 'queries': rows,
              'limitations': ['Saved complete-recording evidence queried without new inference.',
                              'Line bounds select passages, not voice-activity frame truth.',
                              'Different context, resampling boundaries and frame alignment prevent claiming exact equivalence to separately decoded short clips.',
                              'Thresholded display-bin duration is not actual vocal duration or accuracy.']}
    atomic_json(folder/'results.json', output)
    print(folder/'results.json')
    print(json.dumps([{'id': row['id'], 'smoothed': row['query']['observations']['author_smoothed'],
                       'unknown_seconds': row['query']['unknown_requested_seconds']} for row in rows], indent=2))


if __name__ == '__main__':
    main()
