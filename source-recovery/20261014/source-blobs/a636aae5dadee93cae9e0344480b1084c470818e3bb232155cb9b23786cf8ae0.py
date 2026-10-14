import copy
import json
from pathlib import Path
import zipfile
import soundfile as sf
from djai.cache import file_hash
from djai.intro_preparation import _verify_canonical_source
root = Path.cwd()
runtime = root/'.runtime/el-haraka-intro-20261014'
target = runtime/'returned-final'
assert not target.exists()
with zipfile.ZipFile(runtime/'final-return.zip') as bundle:
    assert sum(item.file_size for item in bundle.infolist()) <= 512*1024**2
    for item in bundle.infolist():
        assert (target/item.filename).resolve().is_relative_to(target.resolve())
        assert not item.is_dir() and item.file_size <= 150*1024**2
    bundle.extractall(target)
for parent in (runtime/'returned',target):
    for name, identity in json.loads((parent/'RETURN-HASHES.json').read_text()).items():
        assert file_hash(parent/name) == identity,name
result = json.loads((target/'result.json').read_text())
assert result['status'] == 'complete' and result['preparation_status'] == 'prepared_experimental'
source = Path('C:/Users/Opera/OneDrive/Documents/ChatGPT/DJ Software/AI-DJ-Mixing-System/songs/El Haraka de.mp3')
assert file_hash(source) == result['source_sha256']
for raw, identity in result['supervision']['implementation_hashes'].items():
    path = root/'src/djai'/Path(raw).name
    assert file_hash(path) == identity,str(path)
bound = copy.deepcopy(result)
remote = Path('/tmp/djai-el-haraka-phase-release-20261014')
for key, raw in result['audio'].items():
    path = target/Path(raw).relative_to(remote)
    assert path.is_file() and file_hash(path) == result['output_sha256'][path.name]
    bound['audio'][key] = str(path)
separation_path = next((runtime/'returned/output/analysis').rglob('separation.json'))
separation = json.loads(separation_path.read_text())
assert separation['source_sha256'] == file_hash(source)
previous = Path('/tmp/djai-el-haraka-intro-20261014')
canonical = runtime/'returned'/Path(separation['canonical_path']).relative_to(previous)
assert file_hash(canonical) == separation['canonical_sha256']
separation['canonical_path'] = str(canonical)
separation['source'] = str(source)
for row in separation['stems']:
    path = runtime/'returned'/Path(row['path']).relative_to(previous)
    assert file_hash(path) == row['sha256']
    row['path'] = str(path)
_verify_canonical_source(source,canonical,sf.info(canonical))
bound['local_rebinding'] = {'return_hashes_verified':True,'original_decode_matches_canonical':True,
    'implementation_matches_current_local_source':True,'original_remote_receipt_sha256':file_hash(target/'result.json')}
for name,value in [('final-local-result.json',bound),('final-local-separation.json',separation)]:
    with (runtime/name).open('x',encoding='utf-8') as stream: json.dump(value,stream,indent=2)
print(json.dumps({'status':'passed','intro_seconds':result['cue_output_frame']/result['sample_rate_hz'],
                  'cue_source_seconds':result['cue_source_frame']/result['sample_rate_hz'],
                  'junction':result['junction'],'output_loudness':result['output_loudness'],
                  'M_delta':result['handoff_levels']['momentary_delta_lu'],
                  'S_delta':result['handoff_levels']['short_term_delta_lu']},indent=2))
