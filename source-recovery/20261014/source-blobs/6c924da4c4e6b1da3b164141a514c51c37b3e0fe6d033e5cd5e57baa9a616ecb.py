import copy
import json
from pathlib import Path
import zipfile
from djai.cache import file_hash
from djai.intro_preparation import _verify_canonical_source
import soundfile as sf

root = Path.cwd()
runtime = root/'.runtime/el-haraka-intro-20261014'
target = runtime/'returned'
assert not target.exists()
with zipfile.ZipFile(runtime/'return.zip') as bundle:
    total = 0
    for item in bundle.infolist():
        assert (target/item.filename).resolve().is_relative_to(target.resolve())
        total += item.file_size
        assert not item.is_dir() and item.file_size <= 150*1024**2
    assert total <= 1024**3
    bundle.extractall(target)
hashes = json.loads((target/'RETURN-HASHES.json').read_text())
for name, identity in hashes.items():
    assert file_hash(target/name) == identity, name
original = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/El Haraka de.mp3')
manifest = json.loads((runtime/'INPUTS-tmp.json').read_text())
assert file_hash(original) == manifest['source_sha256']
result = json.loads((target/'result.json').read_text())
assert result['source_sha256'] == manifest['source_sha256']
assert result['preparation_status'] == 'prepared_experimental'
remote = Path('/tmp/djai-el-haraka-intro-20261014')
def local(raw):
    relative = Path(raw).relative_to(remote)
    path = target/relative
    assert path.is_file()
    return path
bound = copy.deepcopy(result)
for key, raw in result['audio'].items():
    path = local(raw)
    assert file_hash(path) == result['output_sha256'][path.name]
    bound['audio'][key] = str(path)
separation = list((target/'output/analysis').rglob('separation.json'))
assert len(separation) == 1
raw_sep = json.loads(separation[0].read_text())
assert raw_sep['source_sha256'] == result['source_sha256']
bound_sep = copy.deepcopy(raw_sep)
canonical = local(raw_sep['canonical_path'])
assert file_hash(canonical) == raw_sep['canonical_sha256']
bound_sep['canonical_path'] = str(canonical)
bound_sep['source'] = str(original)
for row in bound_sep['stems']:
    path = local(row['path'])
    assert file_hash(path) == row['sha256']
    row['path'] = str(path)
_verify_canonical_source(original, canonical, sf.info(canonical))
bound['local_rebinding'] = {'remote_result_sha256':file_hash(target/'result.json'),
    'return_file_hashes_verified':True,'canonical_matches_local_original_decode':True,
    'note':'Audio paths relocated only; original cloud receipts and supervision paths preserved.'}
(runtime/'local-result.json').write_text(json.dumps(bound,indent=2))
(runtime/'local-separation.json').write_text(json.dumps(bound_sep,indent=2))
print(json.dumps({'status':'passed','returned_files':len(hashes),'source_unchanged':True,
                  'original_decode_matches_canonical':True,
                  'intro_seconds':bound['cue_output_frame']/bound['sample_rate_hz'],
                  'source_cue_seconds':bound['cue_source_frame']/bound['sample_rate_hz'],
                  'levels':bound['construction']['level_matching'],
                  'handoff_M':bound['handoff_levels']['momentary_delta_lu'],
                  'handoff_S':bound['handoff_levels']['short_term_delta_lu']},indent=2))
