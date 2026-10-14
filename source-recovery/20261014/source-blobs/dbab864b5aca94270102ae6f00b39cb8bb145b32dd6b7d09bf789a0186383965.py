"""Cloud-only stdlib identity read of the two existing inference maps."""
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path('/workspaces/djai-engine')
WORKER = ROOT/'.runtime/verification/guarded-aa51f13390a24103a5aa3775ca137948/worker'
EXPECTED = (
    ('automatic-map-e853f20e48ab4bb5a497d9a9aff0ff28',
     '4d13a823e2b8fb4810e4482951d12874e759e3b116efcdd90abcf7701dc197ac',
     'dbe81192957a8de27108f0290e3d5f4e4b6243a7f4f735ba475cdef8b68b7074'),
    ('automatic-map-e8d1927e354545d49bd32ff02cc08711',
     '44a40df4f0ec17d934df3818a1c6e62492740369aa05e9a9db2efd1771623abe',
     '32f2098413f3f3ac45d3648a580d57e2ceaced5f3e11080ea9889d82f06f4e0f'))


def physical(path):
    assert path.is_absolute() and path.resolve(strict=True) == path
    for item in [*path.parents,path]:
        info = item.lstat()
        assert not stat.S_ISLNK(info.st_mode)
    info = path.stat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 16*1024**2
    return {'device':info.st_dev,'inode':info.st_ino,'bytes':info.st_size,
            'mtime_ns':info.st_mtime_ns,'ctime_ns':info.st_ctime_ns,'links':info.st_nlink}


def read(path):
    before = physical(path)
    raw = path.read_bytes()
    assert len(raw) == before['bytes'] and physical(path) == before
    document = json.loads(raw,parse_constant=lambda value:(_ for _ in ()).throw(ValueError(value)))
    return document,{'path':str(path),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'physical':before}


rows = []
for name,expected_raw,expected_semantic in EXPECTED:
    folder = WORKER/'analysis'/name
    report,report_row = read(folder/'analysis.json')
    assert report_row['sha256'] == expected_raw
    semantic = hashlib.sha256(json.dumps(report,sort_keys=True,separators=(',',':'),
                                        ensure_ascii=False,allow_nan=False).encode()).hexdigest()
    assert semantic == expected_semantic
    manifest,manifest_row = read(folder/'result.json')
    lyrics = report['analysis'].get('lyrics') or {}
    rows.append({'map':report_row,'semantic_sha256':semantic,'manifest':manifest_row,
        'manifest_keys':sorted(manifest),'manifest_status':manifest.get('status'),
        'source_sha256':report['source']['sha256'],
        'native_duration_seconds':report['source']['duration_seconds'],
        'lyrics_status':lyrics.get('status'),'coverage_status':lyrics.get('coverage_status'),
        'word_windows':len(lyrics.get('windows',[])),
        'branch_statuses':[{'name':row.get('name'),'status':row.get('status'),
                            'artifacts':row.get('artifacts'),'source_sha256':row.get('source_sha256')}
                           for row in manifest.get('branches',[])],
        'processing_keys':sorted(report['processing'])})
print(json.dumps({'scope':'Original inference JSON metadata identity only; no gold, transcript text, audio decoding or model execution.',
                  'rows':rows},indent=2,allow_nan=False))
