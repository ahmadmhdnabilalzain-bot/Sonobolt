"""Read public ZIP directory and annotation/rights metadata only; never audio."""
import hashlib
import json
import struct
import urllib.request
import zlib
from pathlib import Path

ROOT = Path('/tmp/djai-genre-expansion-20261014')
ROOT.mkdir(exist_ok=True)
LIMIT = 4 * 1024 * 1024

def fetch(url, start=None, end=None):
    headers = {'User-Agent': 'DJAI-source-research/1.0'}
    if start is not None:
        headers['Range'] = f'bytes={start}-{end}'
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=25) as r:
        length = r.headers.get('Content-Length')
        if length is not None and int(length) > LIMIT:
            raise ValueError('Response exceeds metadata limit; body not read')
        if start is not None:
            expected = f'bytes {start}-{end}/'
            if r.status != 206 or not r.headers.get('Content-Range', '').startswith(expected):
                raise ValueError('Server did not honor exact metadata-only byte range')
        body = r.read(LIMIT + 1)
        if len(body) > LIMIT:
            raise ValueError('Metadata body exceeds limit')
        if start is not None and len(body) != end - start + 1:
            raise ValueError('Truncated metadata range')
        return body

record_bytes = fetch('https://zenodo.org/api/records/2585988')
(ROOT / 'jamendo93-record.json').write_bytes(record_bytes)
record = json.loads(record_bytes)
item = next(f for f in record['files'] if f['key'] == 'jamando.zip')
url, size = item['links']['self'], item['size']
tail_start = max(0, size - 65557)
tail = fetch(url, tail_start, size - 1)
position = tail.rfind(b'PK\x05\x06')
if position < 0:
    raise ValueError('ZIP end directory missing')
eocd = struct.unpack_from('<4s4H2LH', tail, position)
_, disk, cd_disk, disk_entries, entries, cd_size, cd_start, comment_size = eocd
if disk or cd_disk or disk_entries != entries or cd_size > LIMIT or entries == 65535:
    raise ValueError('Unsupported multi-disk or ZIP64 archive')
directory = fetch(url, cd_start, cd_start + cd_size - 1)
records = []
offset = 0
for index in range(entries):
    if directory[offset:offset+4] != b'PK\x01\x02':
        raise ValueError('Malformed central directory')
    header = struct.unpack_from('<4s6H3L5H2L', directory, offset)
    _, _, _, flags, method, _, _, crc, compressed, uncompressed, namelen, extralen, commentlen, _, _, _, local = header
    name = directory[offset+46:offset+46+namelen].decode('utf-8' if flags & 0x800 else 'cp437')
    records.append({'name':name,'method':method,'compressed_bytes':compressed,'uncompressed_bytes':uncompressed,'crc32':crc,'local_header_offset':local,'flags':flags})
    offset += 46 + namelen + extralen + commentlen
if offset != len(directory):
    raise ValueError('Unexpected central directory trailing data')
metadata = []
for row in records:
    name = row['name']
    suffix = Path(name).suffix.lower()
    # Restricted to annotations, plaintext dataset documentation and split lists.
    if suffix not in {'.lab','.txt','.csv','.tsv','.md'} or row['uncompressed_bytes'] > 1048576:
        continue
    start = row['local_header_offset']
    head = fetch(url, start, start + 29)
    if head[:4] != b'PK\x03\x04':
        raise ValueError('Missing local metadata header')
    fields = struct.unpack('<4s5H3L2H', head)
    body_start = start + 30 + fields[-2] + fields[-1]
    compressed = row['compressed_bytes']
    if compressed == 0:
        body = b''
    else:
        payload = fetch(url, body_start, body_start + compressed - 1)
        if row['method'] == 0:
            body = payload
        elif row['method'] == 8:
            body = zlib.decompress(payload, -15)
        else:
            raise ValueError('Unsupported metadata compression')
    if len(body) != row['uncompressed_bytes'] or (zlib.crc32(body) & 0xffffffff) != row['crc32']:
        raise ValueError('Metadata member size/CRC mismatch')
    # Use an independent flat name; never extract a publisher path directly.
    digest = hashlib.sha256(body).hexdigest()
    target = ROOT / ('member-' + hashlib.sha256(name.encode()).hexdigest()[:16] + suffix)
    target.write_bytes(body)
    metadata.append({'member_name':name,'local_path':str(target),'sha256':digest,'bytes':len(body),'text':body.decode('utf-8', errors='replace')})
    print(json.dumps({'metadata_member':name,'bytes':len(body),'sha256':digest}),flush=True)
result={'schema_version':1,'record_url':'https://zenodo.org/records/2585988','record_sha256':hashlib.sha256(record_bytes).hexdigest(),'archive_declared_checksum':item['checksum'],'archive_whole_checksum_verified':False,'directory_sha256':hashlib.sha256(directory).hexdigest(),'audio_acquired':False,'entries':records,'metadata_members':metadata}
(ROOT / 'JAMENDO93-METADATA.json').write_text(json.dumps(result, ensure_ascii=False, indent=2),encoding='utf-8')
print(json.dumps({'complete':True,'entry_count':len(records),'metadata_count':len(metadata),'audio_acquired':False}),flush=True)
