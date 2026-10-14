from pathlib import Path
import ast
import hashlib

root = Path(r'C:\Users\Opera\Projects\DJAI')
prior = root / '.runtime/retain_pulse_natural_seventeen_stream.py'
body = prior.read_bytes()
assert len(body) == 5009 and hashlib.sha256(body).hexdigest() == 'ff59a20df970b73ddad436ce7f7dce80243b841ee41c9c141afbc1915e8140af'
source = body.decode()
source = source.replace('first17', 'connected110')
source = source.replace('pulse-natural-seventeen-cwd-stream-actual-1649de3b076a40448c32f102c3b0cb84', 'prepared-mix-connected110-stream-actual-9c848a203985436588c8700e8f371ed7')
source = source.replace('PULSE_NATURAL_SEVENTEEN_METADATA_', 'PREPARED_MIX_CONNECTED_110_METADATA_')
source = source.replace("job_name = re.compile(r'jobs/[0-3]/(?:result\\.json|request\\.json|map-[0-2]\\.json|planning\\.json|prepared/(?:natural-result|unsupported|planning)\\.json)')", "job_name = re.compile(r'jobs/[0-4]/(?:result\\.json|request\\.json|map-[0-2]\\.json|planning\\.json|ORDER-CONNECTED-(?:RESULT|PCM-OBSERVATION)\\.json|prepared/(?:natural-result|unsupported|planning)\\.json)')\nproducer_name = re.compile(r'producer/(?:NOT-A-(?:MODEL|RUNTIME)\\.json|learned-[0-1]\\.json|producer/native-identity-[0-1]\\.json|producer/residual-worker-[0-1]/(?:voice-activity|job-status)\\.json)')\ndecoder_name = re.compile(r'decoder/[0-5]/normalized-pcm\\.json')")
source = source.replace('<= 64', '<= 96')
source = source.replace('name in fixed or job_name.fullmatch(name)', 'name in fixed or job_name.fullmatch(name) or producer_name.fullmatch(name) or decoder_name.fullmatch(name)')
source = source.replace('pulse-natural-seventeen-original-metadata-stream-v1', 'prepared-mix-connected-110-original-metadata-stream-v1')
source = source.replace("'candidate_rows': 143", "'candidate_rows': 158")
source = source.replace("'candidate_source_count': 137", "'candidate_source_count': 142")
source = source.replace('root-pulse-natural-seventeen-original-retention-v1', 'root-prepared-mix-connected110-original-retention-v1')
ast.parse(source)
assert 'pulse-natural-seventeen' not in source and 'PULSE_NATURAL' not in source
assert 'producer_name.fullmatch' in source and 'decoder_name.fullmatch' in source
path = root / '.runtime/retain_prepared_mix_connected110_stream.py'
with path.open('xb') as handle:
    handle.write(source.encode())
raw = path.read_bytes()
print(str(path), len(raw), hashlib.sha256(raw).hexdigest())
