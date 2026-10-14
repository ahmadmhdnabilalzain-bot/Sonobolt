"""One-use preservation of literal reached observed-word initial RED receipts."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path.cwd()
FAMILY = ROOT/'development/observed-word-planner-candidate'
DEST = ROOT/'evidence/cloud/2026-10-08/post83eadaa/observed-word-initial-red'
REGISTRY = ROOT/'evidence/cloud/2026-10-07/RECEIPTS.json'


def identity(raw):
    return {'bytes':len(raw), 'sha256':hashlib.sha256(raw).hexdigest()}


def main():
    assert ROOT == Path(r'C:\Users\Opera\Projects\DJAI')
    assert not DEST.exists()
    old_raw = REGISTRY.read_bytes()
    registry = json.loads(old_raw)
    before = deepcopy(registry['files'])
    assert len(before) == 1135
    raw = {name:(ROOT/('.runtime/cloud-reports/observed-word-initial-red-'+name)).read_bytes()
           for name in ('result.json','stdout.txt','stderr.txt','tests.xml')}
    guard = json.loads(raw['result.json'])
    assert guard['status'] == 'failed' and guard['returncode'] == 1
    assert guard['output_directory'].endswith('guarded-5617b376bbc74ca1bfbfa3ec308f9c6c')
    assert guard['limits'] == {'process_tree_mib':3072,'available_floor_mib':256,
                              'deadline_seconds':600,'minimum_launch_mib':1536}
    assert 'source_inventory_unchanged' not in guard
    assert 'stdout_sha256' not in guard and 'stderr_sha256' not in guard
    pins = json.loads((ROOT/'development/MUSIC-PLANNING-PRODUCTION-PINS.json').read_bytes())['files']
    launch = {name.removeprefix('/workspaces/djai-engine/'):value
              for name,value in guard['source_hashes_at_launch'].items()}
    assert launch == {name:row['sha256'] for name,row in pins.items() if name.startswith('src/djai/')}
    cases = list(ET.fromstring(raw['tests.xml']).iter('testcase'))
    failed = [row for row in cases if row.find('failure') is not None]
    assert len(cases) == 16 and len(failed) == 8
    assert not any(row.find('error') is not None or row.find('skipped') is not None for row in cases)
    assert b'8 failed, 8 passed in 21.10s' in raw['stdout.txt'] and raw['stderr.txt'] == b''
    freeze_raw = (FAMILY/'INITIAL-RED-FREEZE.json').read_bytes()
    assert identity(freeze_raw) == {'bytes':28609,'sha256':'a8a2179d0be44e1f0079455d5b005765af07c731dd42e2e26e41a3f21cf96d6f'}
    manifest = {
        'schema':'observed-word-initial-red-literal-receipts-v1',
        'status':'reached_feature_failures_not_success',
        'guard_id':'5617b376bbc74ca1bfbfa3ec308f9c6c',
        'cases':16,'failures':8,'passes':8,'errors':0,'skips':0,
        'junit_seconds':21.099,'guard_seconds':guard['elapsed_seconds'],
        'sampled_peak_tree_mib':guard['peak_process_tree_rss_mib'],
        'command':guard['command'],
        'raw_files':{name:identity(value) for name,value in raw.items()},
        'initial_freeze':{'path':'development/observed-word-planner-candidate/frozen-initial-red-epoch/INITIAL-RED-FREEZE.json',
                          **identity(freeze_raw),'members':161},
        'separate_parent_preflight_and_postflight':{'checked':161,'errors':0},
        'launch_production_sources_matched':len(launch),
        'guard_final_source_assertion_or_terminal_digests':False,
        'failure_attributions':[{'name':row.attrib['name'],'message':row.find('failure').attrib.get('message','')}
                                for row in failed],
        'scope':'Explicit owned software controls with real analysis/render/core. No lyric accuracy, singing benchmark, production activation or musical quality.'}
    DEST.mkdir(parents=True,exist_ok=False)
    for name,value in raw.items():
        (DEST/name).write_bytes(value)
    (DEST/'MANIFEST.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    for path in sorted(DEST.iterdir()):
        relative = path.relative_to(ROOT).as_posix()
        assert relative not in registry['files']
        registry['files'][relative] = identity(path.read_bytes())
    assert all(registry['files'][key] == row for key,row in before.items())
    assert len(registry['files']) == 1140 and REGISTRY.read_bytes() == old_raw
    REGISTRY.write_text(json.dumps(registry,indent=2,ensure_ascii=False,allow_nan=False)+'\n',encoding='utf-8')
    print(json.dumps({'literal_and_derived_preserved':5,'registry_before':1135,'registry_after':1140,
                      'prior_rows_unchanged':True,'destination':str(DEST)}))


if __name__ == '__main__':
    main()
