"""Pinned official archive inspection only: bounded data reads, no extraction."""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
import tarfile
import urllib.request

root = Path('/workspaces/djai-engine')
spec = importlib.util.spec_from_file_location('review_acquire',root/'development/spleeter-evaluation-candidate/acquire_candidate.py')
acquire = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = acquire
spec.loader.exec_module(acquire)
destination = root/'.runtime/spleeter-archive-inspection'
destination.mkdir(exist_ok=False)
compressed,expanded = destination/'official-4stems.tar.gz',destination/'expanded.tar'
with urllib.request.urlopen(acquire.OFFICIAL_URL,timeout=30) as stream:
    acquire._receive(stream,compressed,acquire.OFFICIAL_SPEC)
expanded_size = acquire._expand(compressed,expanded,acquire.MAX_EXPANDED_BYTES)
rows,total = [],0
with tarfile.open(expanded,mode='r:') as archive:
    for member in archive:
        if len(rows) >= 32 or member.size < 0:
            raise ValueError('Inspection member count/size exceeds budget')
        total += member.size
        if total > acquire.MAX_EXPANDED_BYTES:
            raise ValueError('Inspection aggregate size exceeds budget')
        row = {'name':member.name,'type_hex':member.type.hex(),'bytes':member.size,
               'offset':member.offset,'offset_data':member.offset_data}
        if member.isreg():
            digest,count,preview = hashlib.sha256(),0,b''
            with archive.extractfile(member) as stream:
                while True:
                    chunk = stream.read(min(1024**2,member.size-count+1))
                    if not chunk: break
                    count += len(chunk)
                    if count > member.size: raise ValueError('Member exceeded declaration')
                    digest.update(chunk)
                    if member.size <= 4096: preview += chunk
            if count != member.size: raise ValueError('Member truncated')
            row['sha256'] = digest.hexdigest()
            if member.size <= 4096: row['full_small_payload_hex'] = preview.hex()
        rows.append(row)
receipt = {'purpose':'read-only exact official archive inspection; no extraction or inference',
           'url':acquire.OFFICIAL_URL,'archive_bytes':compressed.stat().st_size,
           'archive_sha256':acquire.OFFICIAL_SHA256,'expanded_bytes':expanded_size,
           'member_payload_bytes':total,'members':rows}
(destination/'inventory.json').write_text(json.dumps(receipt,indent=2,allow_nan=False),encoding='utf-8')
print(json.dumps(receipt,indent=2,allow_nan=False))
