"""One fixed-source runtime measurement; no gold or transcript text publication."""
import hashlib
import json
from pathlib import Path
import time

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT/'benchmarks/jam-alt-pilot/original/Rxbyn_-_Bad_Side.mp3'
SOURCE_SHA = '24090af9ca4886bb0551f7c1896c249af3311cce1c585092054ed5c428834d44'
SOUND = ROOT/'.runtime/verification/guarded-e8ba5575c1874d30bac67b02db88cd1b/worker/analysis/automatic-map-1737dde47e224358a180925aeba77737/job-bbc4d9e7b9b0467a821d465fe5575061/sound-evidence.json'
ACTUAL_MAP = ROOT/'.runtime/verification/guarded-e8ba5575c1874d30bac67b02db88cd1b/worker/analysis/automatic-map-1737dde47e224358a180925aeba77737/result.json'
OUTPUT = ROOT/'.runtime/lyric-runtime-fixed-first-20261008'

def sha(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()

def main():
    assert not OUTPUT.exists(), 'Measurement output already exists; no replay.'
    assert SOURCE.stat().st_size == 5672448 and sha(SOURCE) == SOURCE_SHA
    saved = json.loads(ACTUAL_MAP.read_bytes())
    lyric = next(row for row in saved['branches'] if row['name'] == 'lyrics')
    allowance = lyric['timeout_seconds'] * 5
    assert 223 < allowance < 224
    selected = next(row for row in saved['branches'] if row['name'] == 'sound_candidates')
    assert selected['status'] == 'complete' and sha(SOUND) == selected['artifact_sha256']
    OUTPUT.mkdir(exist_ok=False)
    started = time.monotonic()
    record = {'status': 'running', 'scope': 'one exact source and backend runtime; no transfer bound or accuracy claim',
              'source_sha256': SOURCE_SHA, 'timeout_seconds': allowance,
              'backend': 'base', 'vocal_stage_reused': True,
              'sound_sha256': sha(SOUND), 'map_sha256': sha(ACTUAL_MAP),
              'script_sha256': sha(Path(__file__)),
              'limits': 'Existing enclosing 600-second / 3072-MiB sampled guard; no policy or model options changed.'}
    def save():
        (OUTPUT/'measurement.json').write_text(json.dumps(record, indent=2, allow_nan=False)+'\n', encoding='utf-8')
    save()
    try:
        from djai.lyrics import transcribe
        result = transcribe(SOURCE, OUTPUT, backend='base', timeout_seconds=allowance,
                            memory_mib=3072, vocal_evidence_path=SOUND)
        assert result['status'] == 'complete' and result['source_sha256'] == SOURCE_SHA
        assert sha(SOURCE) == SOURCE_SHA and sha(SOUND) == record['sound_sha256']
        record.update(status='complete_runtime_observation', elapsed_seconds=time.monotonic()-started,
                      duration_seconds=result['duration_seconds'], source_timeline=result.get('source_timeline'),
                      windows=len(result['windows']),
                      accepted_segments=sum(len(row['segments']) for row in result['windows']),
                      window_status_counts={status: sum(row['status'] == status for row in result['windows'])
                                            for status in sorted({row['status'] for row in result['windows']})},
                      result_path=result['result_path'], result_sha256=sha(Path(result['result_path'])),
                      resources=result.get('resources'), configuration=result['configuration'])
        save()
        print(json.dumps(record, sort_keys=True))
    except Exception as error:
        record.update(status='failed', elapsed_seconds=time.monotonic()-started,
                      error={'type': type(error).__name__, 'message': str(error)[:2000]})
        save()
        raise

if __name__ == '__main__':
    main()
