"""Root-executed finite terminal metadata transport; no media/maps/models or project imports."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile
MIB=1024**2
MAX_TOTAL=32*MIB
REMOTE_ROOT=PurePosixPath('/workspaces/djai-engine')
POLICY='actual-public-cli-supervised-automatic-analysis-v2'
ROOT=Path(str(REMOTE_ROOT))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def directories(path):
    require(path.is_absolute() and path.resolve() == path, 'Metadata path is aliased.')
    rows = []
    for parent in reversed(path.parents):
        value = parent.lstat()
        require(stat.S_ISDIR(value.st_mode) and not stat.S_ISLNK(value.st_mode)
                and not getattr(value, 'st_file_attributes', 0) & 0x400, 'Metadata ancestor is aliased.')
        rows.append((str(parent), value.st_dev, value.st_ino))
    return tuple(rows)

def physical(path, limit):
    ancestors = directories(path)
    value = path.lstat()
    require(stat.S_ISREG(value.st_mode) and value.st_nlink == 1
            and not getattr(value, 'st_file_attributes', 0) & 0x400
            and 0 <= value.st_size <= limit, 'Metadata must be a bounded original regular file: ' + path.name)
    return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns), ancestors

def read_original(path, limit):
    before = physical(path, limit)
    with path.open('rb') as stream:
        value = os.fstat(stream.fileno())
        require((value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns) == before[0],
                'Opened metadata identity differs.')
        raw = stream.read(limit + 1)
    require(len(raw) == before[0][2] and physical(path, limit) == before, 'Metadata changed during original read.')
    return raw, before


def decode(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out, 'Duplicate metadata JSON key.')
            out[key] = value
        return out
    def invalid(value):
        raise ValueError('Nonfinite JSON value: ' + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)


def admit_reference(ref, retained):
    require(isinstance(ref, dict) and set(ref) == {'path', 'bytes', 'sha256'}, 'Reference fields differ.')
    require(isinstance(ref['bytes'], int) and not isinstance(ref['bytes'], bool)
            and 0 <= ref['bytes'] <= 4*MIB and re.fullmatch('[0-9a-f]{64}', ref['sha256']), 'Reference pin differs.')
    original = PurePosixPath(ref['path'])
    require(original.is_absolute() and original.is_relative_to(REMOTE_ROOT), 'Reference escaped reviewed repo.')
    path = ROOT / original.relative_to(REMOTE_ROOT)
    require(path.suffix in {'.json', '.py'} and ('development' in path.parts), 'Unreviewed reference kind.')
    raw, stamp = read_original(path, 4*MIB)
    require((len(raw), digest(raw)) == (ref['bytes'], ref['sha256']), 'Reviewed reference bytes differ.')
    retained[path] = (raw, stamp, 4*MIB)
    return raw


def admit(args):
    require(re.fullmatch('[0-9a-f]{64}', args.admission_sha256), 'Exact root admission SHA required.')
    path = args.admission.absolute()
    raw, stamp = read_original(path, MIB)
    require(digest(raw) == args.admission_sha256, 'Root terminal admission differs.')
    value = decode(raw)
    require(value['schema'] == 'public20-terminal-export-admission-v1' and value['status'] == 'root_bound_terminal_metadata',
            'Root terminal admission is inactive.')
    require(re.fullmatch('[0-9a-f]{32}', value['guard_id']) and re.fullmatch('[0-9a-f]{32}', value['evaluation_id']),
            'Actual run identifiers required.')
    require(value['guard_status'] in {'complete', 'failed'} and isinstance(value['returncode'], int)
            and not isinstance(value['returncode'], bool), 'Actual terminal conclusion required.')
    require((value['guard_status'] == 'complete') == (value['returncode'] == 0), 'Terminal status/returncode differ.')
    require(value['limits']['process_tree_mib'] == 3072 and value['limits']['available_floor_mib'] == 256
            and value['limits']['deadline_seconds'] == 600
            and value['limits']['minimum_launch_mib'] in {256,1536}, 'Original guard limits changed.')
    require(value['evaluation_status'] in {'complete', 'failed'} and isinstance(value['command'], list), 'Terminal command/result missing.')
    retained = {path: (raw, stamp, MIB)}
    origin_raw = admit_reference(value['source_origin_reference'], retained)
    origin = decode(origin_raw)
    require(len(origin['production_members']) == 114 and len(origin['permanent_test_members']) == 125, 'Current epoch membership differs.')
    for category, folder in [('production_members','src'), ('permanent_test_members','tests')]:
        expected = set(origin[category])
        actual = {p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py')}
        require(expected == actual, 'Canonical Python membership differs: ' + folder)
        for name in sorted(expected):
            pin = origin['files'][name]; leaf = ROOT/name
            raw_leaf, stamp_leaf = read_original(leaf, MIB)
            require((len(raw_leaf),digest(raw_leaf)) == (pin['bytes'],pin['sha256']), 'Current source/test bytes differ: ' + name)
            retained[leaf] = (raw_leaf,stamp_leaf,MIB)
    driver = admit_reference(value['driver_reference'], retained)
    require((len(driver),digest(driver)) == (30538,'f7552f80f1552cb851eeafcfcb04ad413cdbec70f162770bf17c06b9488aaf1a'),
            'Original public20 driver changed.')
    protocol_raw = admit_reference(value['original_protocol_reference'],retained)
    require((len(protocol_raw),digest(protocol_raw)) == (37015,'465f4fc194d1768858db06b9158ef477cde1fae13c223fad212c8e3f2b178721'),
            'Original20 fixture protocol changed.')
    protocol = decode(protocol_raw)
    expected_sources = [str(REMOTE_ROOT/'benchmarks/autonomous-mix/evaluation-f6019b9121944f5c9b3b780a6cd495d1/sources'/('synthetic-%02d.wav'%i)) for i in range(1,21)]
    chosen = {'case':'20-source','sources':expected_sources,'duration_seconds':120.456}
    require([c for c in protocol['cases'] if c['case']=='20-source'] == [chosen]
            and set(protocol['source_hashes']) == set(expected_sources), 'Original20 source order/hash authorities differ.')
    value['_production_members']=origin['production_members']
    value['_permanent_test_members']=origin['permanent_test_members']
    value['_original_case'] = chosen
    value['_original_source_hashes'] = protocol['source_hashes']
    value['_source_hashes'] = {str(REMOTE_ROOT/name):origin['files'][name]['sha256'] for name in origin['production_members']}
    return value, raw, retained


def reproof(retained):
    for path,(raw,stamp,limit) in retained.items():
        again, after = read_original(path,limit)
        require(again==raw and after==stamp, 'Original metadata/source authority changed: ' + path.name)


def epoch_membership(admission):
    for key,folder in [('_production_members','src'),('_permanent_test_members','tests')]:
        require({p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py')}==set(admission[key]), 'Source/test membership changed after admission.')


def bases(admission):
    guard = REMOTE_ROOT/'.runtime/verification'/('guarded-'+admission['guard_id'])
    evaluation = REMOTE_ROOT/'benchmarks/autonomous-mix'/('evaluation-'+admission['evaluation_id'])
    case = evaluation/'cli-cases/20-source'
    selections = {
        'guard-result.json':(guard/'result.json',MIB,True),
        'guard-stdout.txt':(guard/'stdout.txt',MIB,True),
        'guard-stderr.txt':(guard/'stderr.txt',MIB,True),
        'evaluation-results.json':(evaluation/'results.json',4*MIB,True),
        'worker-results.json':(evaluation/'worker-results.json',4*MIB,False),
        'worker.log':(evaluation/'worker.log',4*MIB,True),
        'protocol.json':(evaluation/'protocol.json',MIB,True),
        'public-stdout.json':(case/'public-stdout.json',4*MIB,False),
        'public-stderr.log':(case/'public-stderr.log',4*MIB,False),
    }
    return guard,evaluation,case,selections



def extras(case, discovered):
    require(set(discovered)=={'ui','mix','automatic','job'}, 'Discovery fields differ.')
    ui=PurePosixPath(discovered['ui']);mix=PurePosixPath(discovered['mix'])
    require(ui.parent==case and re.fullmatch('ui-job-[0-9a-f]{32}',ui.name), 'UI escaped admitted case.')
    require(mix.parent==ui/'worker' and re.fullmatch('mix-job-[0-9a-f]{32}',mix.name), 'Core escaped admitted UI.')
    chosen={
        'controller-result.json':(ui/'controller-result.json',4*MIB,True),
        'ui-request.json':(ui/'ui-request.json',MIB,True),
        'worker-launch.json':(ui/'worker-launch.json',4*MIB,True),
        'controller-cli-result.json':(ui/'cli-result.json',4*MIB,False),
        'controller-cli-error.log':(ui/'cli-error.log',4*MIB,False),
        'core-result.json':(mix/'result.json',4*MIB,True),
        'core-request.json':(mix/'request.json',MIB,True),
        'core-planning.json':(mix/'planning.json',4*MIB,False),
    }
    autos=discovered['automatic'];require(isinstance(autos,list) and len(autos)<=20,'Automatic inventory exceeds20.')
    require(len({x['directory'] for x in autos})==len(autos) and len({x['source_path'] for x in autos})==len(autos), 'Automatic/source duplication.')
    for item in autos:
        require(set(item)=={'directory','source_path','source_sha256','source_index'},'Automatic discovery fields differ.')
        auto=PurePosixPath(item['directory']);index=item['source_index']
        require(auto.parent==mix/'analysis' and re.fullmatch('automatic-map-[0-9a-f]{32}',auto.name)
                and isinstance(index,int) and not isinstance(index,bool) and 1<=index<=20,'Automatic path/source index differs.')
        chosen['automatic-%02d-result.json'%index]=(auto/'result.json',MIB,True)
    job=discovered['job']
    if job is not None:
        require(set(job)=={'directory','automatic_index'},'Optional job discovery fields differ.')
        match=[x for x in autos if x['source_index']==job['automatic_index']];require(len(match)==1,'Job without automatic authority.')
        path=PurePosixPath(job['directory']);require(path.parent==PurePosixPath(match[0]['directory']) and re.fullmatch('job-[0-9a-f]{32}',path.name),'Job escaped automatic root.')
        chosen.update({'optional-job.json':(path/'job.json',MIB,True),'optional-job-status.json':(path/'job-status.json',MIB,True),
                       'optional-worker.log':(path/'worker.log',4*MIB,False)})
    return chosen



def validate(admission,buffers,discovered):
    guard,evaluation,case,selections=bases(admission);selections.update(extras(case,discovered))
    require(len(selections)<=48, 'Literal metadata file count exceeds finite scope.')
    g=decode(buffers['guard-result.json']);e=decode(buffers['evaluation-results.json']);p=decode(buffers['protocol.json'])
    for name,key in [('guard-result.json','guard_result_reference'),('evaluation-results.json','evaluation_result_reference'),('protocol.json','generated_protocol_reference')]:
        ref=admission[key];require(ref['path']==str(selections[name][0]) and (ref['bytes'],ref['sha256'])==(len(buffers[name]),digest(buffers[name])),
                                 'Actual root-inspected terminal pin differs: '+name)
    require(g['output_directory']==str(guard) and g['command']==admission['command'] and g['limits']==admission['limits']
            and g['status']==admission['guard_status'] and g['returncode']==admission['returncode']
            and g['source_hashes_at_launch']==admission['_source_hashes'], 'Actual guard association/source epoch differs.')
    if g['status']=='complete':
        require(g.get('source_inventory_unchanged') is True and g['stdout_sha256']==digest(buffers['guard-stdout.txt'])
                and g['stderr_sha256']==digest(buffers['guard-stderr.txt']), 'Successful guard terminal proofs differ.')
    require(e['output_directory']==str(evaluation) and e['status']==admission['evaluation_status']
            and e['protocol_sha256']==digest(buffers['protocol.json']), 'Evaluation result/protocol association differs.')
    require(p['status']=='frozen_before_execution' and p['driver_policy']==POLICY and p['cases']==[admission['_original_case']]
            and p['source_hashes']==admission['_original_source_hashes'] and p['archived_code_hashes']==p['code_hashes'],
            'Generated original20 protocol differs.')
    code=dict(admission['_source_hashes']);code[admission['driver_reference']['path']]=admission['driver_reference']['sha256']
    require(p['code_hashes']==code and p['original_fixture_protocol']['sha256']==admission['original_protocol_reference']['sha256']
            and p['original_fixture_protocol']['path']==admission['original_protocol_reference']['path']
            and p['limits']=={'timeout_seconds':600,'process_tree_rss_mib':3072,'available_floor_mib':256}, 'Generated protocol code/limits differ.')
    if e.get('cases'):
        require(len(e['cases'])==1 and e['cases'][0]['case']=='20-source', 'Original evaluated case differs.')
        original_case=e['cases'][0];identities=original_case['artifact_identities']
        require(isinstance(identities,dict) and len(identities)<=1024, 'Original case identity scope exceeds bound.')
        require(original_case['manifest_path']==str(selections['core-result.json'][0])
                and original_case['manifest_sha256']==digest(buffers['core-result.json']), 'Original evaluation/core byte pin differs.')
        for name,content in buffers.items():
            path=str(selections[name][0])
            if path in identities:
                pin=identities[path]
                require((len(content),digest(content))==(pin['bytes'],pin['sha256']), 'Original case metadata byte pin differs: '+name)
        for name,path_key,sha_key in [('public-stdout.json','stdout_path','stdout_sha256'),('public-stderr.log','stderr_path','stderr_sha256')]:
            if name in buffers:
                require(original_case[path_key]==str(selections[name][0]) and original_case[sha_key]==digest(buffers[name]), 'Original public stream association differs.')
    if 'worker-results.json' in buffers and 'worker_results_sha256' in e:
        require(e['worker_results_sha256']==digest(buffers['worker-results.json']), 'Original worker-results byte pin differs.')
    c=decode(buffers['controller-result.json']);m=decode(buffers['core-result.json'])
    require(c['controller_schema_version']=='1.0' and c['manifest_path']==str(selections['controller-result.json'][0])
            and c['worker_manifest_path']==str(selections['core-result.json'][0])
            and c['worker_launch_path']==str(selections['worker-launch.json'][0])
            and c['worker_launch_sha256']==digest(buffers['worker-launch.json']), 'Controller/core/launch association differs.')
    require(m['job_schema_version']=='1.0' and m['manifest_path']==str(selections['core-result.json'][0])
            and m['request_path']==str(selections['core-request.json'][0]), 'Core/request association differs.')
    launch=decode(buffers['worker-launch.json']);require(launch['paths']==admission['_original_case']['sources']
           and launch['duration_seconds']==120.456 and launch['instructions'] is None,'Original20 launch selection differs.')
    if 'worker-results.json' in buffers:
        worker=decode(buffers['worker-results.json']);require(worker['driver_policy']==POLICY and len(worker['cases'])==1
             and worker['cases'][0]['case']=='20-source' and worker['cases'][0]['requested_frames']==5312110
             and worker['cases'][0]['manifest_path']==str(selections['core-result.json'][0])
             and worker['cases'][0]['manifest_sha256']==digest(buffers['core-result.json']), 'Worker/core byte association differs.')

    automatic=discovered['automatic']
    if admission['evaluation_status']=='complete':
        require(len(automatic)==20 and len(m['automatic_analysis'])==20 and m['status']=='complete'
                and c['status']=='complete','Completed public case must retain20 automatic authorities.')
    entries=m.get('automatic_analysis',[])
    request=decode(buffers['core-request.json']);tracks=request['tracks']
    require(len(tracks)==20 and [x['source_path'] for x in tracks]==admission['_original_case']['sources'], 'Core track source order differs.')
    for item in automatic:
        index=item['source_index'];name='automatic-%02d-result.json'%index;a=decode(buffers[name])
        require(item['source_path']==admission['_original_case']['sources'][index-1]
                and item['source_sha256']==admission['_original_source_hashes'][item['source_path']]
                and a['manifest_path']==str(selections[name][0]) and a['policy_version']=='automatic-evidence-bridge-v1'
                and a['source_path']==item['source_path'] and a['source_sha256']==item['source_sha256'], 'Automatic source/path association differs.')
        matching=[x for x in entries if x['track_id']==tracks[index-1]['track_id']]
        if matching:
            require(len(matching)==1,'Duplicate automatic track closure.');closure=matching[0]['closure']
            require(closure['manifest_path']==str(selections[name][0]) and closure['source_sha256']==item['source_sha256'], 'Automatic closure source differs.')
            dependencies=[x for x in closure['dependencies'] if x.get('role')=='automatic_manifest']
            require(len(dependencies)==1 and dependencies[0]['path']==str(selections[name][0])
                    and dependencies[0]['bytes']==len(buffers[name]) and dependencies[0]['sha256']==digest(buffers[name]), 'Automatic original closure byte pin differs.')
        else:
            require(admission['evaluation_status']=='failed' and a['status']=='failed', 'Unclosed automatic result not a failed partial.')
    if discovered['job'] is not None:
        item=next(x for x in automatic if x['source_index']==discovered['job']['automatic_index'])
        job=decode(buffers['optional-job.json']);require(job['source']==item['source_path'] and job['source_sha256']==item['source_sha256']
                and job['destination']==discovered['job']['directory'],'Optional job source/destination differs.')
    return selections



def bounded_directories(folder,pattern,maximum):
    directories(folder/'_unopened_placeholder')
    children=list(folder.iterdir());require(len(children)<=128,'Owned directory exceeds bounded membership.')
    matches=[]
    for path in children:
        if re.fullmatch(pattern,path.name):
            v=path.lstat();require(stat.S_ISDIR(v.st_mode) and not stat.S_ISLNK(v.st_mode), 'Discovered directory aliased.')
            directories(path/'_unopened_placeholder');matches.append(path)
    require(len(matches)<=maximum,'Owned discovery count exceeds scope.')
    return sorted(matches)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--admission',type=Path,required=True);parser.add_argument('--admission-sha256',required=True)
    args=parser.parse_args();require(sys.dont_write_bytecode,'Use -B.')
    require(Path(__file__).resolve()==ROOT/'.runtime/export_public20_selector_terminal.py','Exporter origin differs.')
    admission,admission_raw,authorities=admit(args);guard,evaluation,case,selections=bases(admission)

    evaluation_raw,evaluation_stamp=read_original(Path(str(evaluation/'results.json')),4*MIB)
    ref=admission['evaluation_result_reference'];require(ref['path']==str(evaluation/'results.json')
          and (len(evaluation_raw),digest(evaluation_raw))==(ref['bytes'],ref['sha256']),'Actual evaluation pin differs before discovery.')
    evaluation_record=decode(evaluation_raw);inspected={Path(str(evaluation/'results.json')):(evaluation_raw,evaluation_stamp,4*MIB)}
    if evaluation_record.get('cases'):
        cases=evaluation_record['cases'];require(len(cases)==1 and cases[0]['case']=='20-source','Exactly one original case required.')
        manifest=Path(cases[0]['manifest_path']);mix=[manifest.parent];ui=[manifest.parent.parent.parent]
        require(manifest.name=='result.json' and ui[0].parent==Path(str(case))
                and re.fullmatch('ui-job-[0-9a-f]{32}',ui[0].name) and mix[0].parent==ui[0]/'worker'
                and re.fullmatch('mix-job-[0-9a-f]{32}',mix[0].name),'Actual case/core location differs.')
        identities=cases[0]['artifact_identities'];require(isinstance(identities,dict) and len(identities)<=1024,'Artifact identity scope exceeds bound.')
        paths=[Path(k) for k in identities if re.fullmatch(re.escape(str(mix[0]/'analysis'))+'/automatic-map-[0-9a-f]{32}/result.json',k)]
        require(len(paths)==20 and len(set(paths))==20,'Completed case requires20 explicit automatic results.')
        autos=sorted(path.parent for path in paths)
    else:
        require(admission['evaluation_status']=='failed','Complete result lacks original case.')
        ui=bounded_directories(Path(str(case)),'ui-job-[0-9a-f]{32}',1);require(len(ui)==1,'Expected one failed UI.')
        mix=bounded_directories(ui[0]/'worker','mix-job-[0-9a-f]{32}',1);require(len(mix)==1,'Expected one failed core.')
        autos=bounded_directories(mix[0]/'analysis','automatic-map-[0-9a-f]{32}',20);identities={}
    automatic=[];job=None
    for directory in autos:
        path=directory/'result.json';raw,stamp=read_original(path,MIB);inspected[path]=(raw,stamp,MIB);record=decode(raw)
        require(record['manifest_path']==str(path) and record['policy_version']=='automatic-evidence-bridge-v1'
                and record['source_path'] in admission['_original_source_hashes'],'Automatic membership/source differs.')
        if str(path) in identities:
            pin=identities[str(path)];require((len(raw),digest(raw))==(pin['bytes'],pin['sha256']),'Original automatic artifact pin differs.')
        source_index=admission['_original_case']['sources'].index(record['source_path'])+1
        automatic.append({'directory':str(directory),'source_path':record['source_path'],
                          'source_sha256':record['source_sha256'],'source_index':source_index})
    automatic.sort(key=lambda x:x['source_index'])
    # Optional worker internals are deliberately not selected: model-runtime
    # calibration is independently preserved. No model output/weight read.
    discovered={'ui':str(ui[0]),'mix':str(mix[0]),'automatic':automatic,'job':None}

    selections.update(extras(case,discovered));buffers={};retained={};absent={};total=0
    for name,(path,limit,required) in selections.items():
        try:raw,stamp=read_original(Path(str(path)),limit)
        except FileNotFoundError:
            require(not required,'Required literal metadata missing: '+name);absent[name]={'original_path':str(path),'limit_bytes':limit,'required':False};continue
        total+=len(raw);require(total<=MAX_TOTAL-256*1024,'Literal payload exceeds32MiB archive; HOLD without slimming.')
        buffers[name]=raw;retained[Path(str(path))]=(raw,stamp,limit)
    validate(admission,buffers,discovered)
    manifest={'schema':'public20-terminal-literal-metadata-v1','status':'literal_metadata_export','admission_sha256':digest(admission_raw),
              'guard_id':admission['guard_id'],'evaluation_id':admission['evaluation_id'],'guard_status':admission['guard_status'],
              'returncode':admission['returncode'],'evaluation_status':admission['evaluation_status'],'discovered':discovered,
              'logical_bytes':total,'files':{},'absent_optional':absent,
              'scope':'Literal metadata only. All observed automatic result records (20 required for complete); no full maps/media/models/checkpoints or recognition/artistic claim.'}
    for name,raw in buffers.items():
        path,limit,required=selections[name];stamp=retained[Path(str(path))][1]
        manifest['files'][name]={'original_path':str(path),'bytes':len(raw),'sha256':digest(raw),'limit_bytes':limit,'required':required,
                                  'original_physical':{'leaf':list(stamp[0]),'ancestors':[list(x) for x in stamp[1]]}}
    manifest_raw=(json.dumps(manifest,indent=2,sort_keys=True,allow_nan=False)+'\n').encode();require(len(manifest_raw)<=128*1024,'Manifest oversized.')
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,'w',compression=zipfile.ZIP_STORED) as archive:
        for name,raw in [('MANIFEST.json',manifest_raw),*sorted(buffers.items())]:
            member=zipfile.ZipInfo(name,date_time=(2026,10,9,0,0,0));member.external_attr=0o100600<<16;archive.writestr(member,raw)
    payload=buffer.getvalue();require(len(payload)<=MAX_TOTAL,'Archive exceeds32MiB HOLD.')
    all_retained={**authorities,**inspected,**retained};reproof(all_retained);epoch_membership(admission)
    for name in absent:
        path=Path(str(selections[name][0]));directories(path)
        try:path.lstat()
        except FileNotFoundError:pass
        else:raise ValueError('Absent metadata appeared.')
    # Every discovered result and its original authority is re-proved above.

    destination=ROOT/'.runtime/cloud-reports'/('public20-selector-terminal-'+admission['guard_id']+'.zip');directories(destination)
    with destination.open('xb') as stream:stream.write(payload);stream.flush();os.fsync(stream.fileno())
    saved,_=read_original(destination,MAX_TOTAL);require(saved==payload,'Published ZIP differs.');reproof(all_retained);epoch_membership(admission)
    for name in absent:
        path=Path(str(selections[name][0]));directories(path)
        try:path.lstat()
        except FileNotFoundError:pass
        else:raise ValueError('Absent optional metadata appeared after publication.')
    print(json.dumps({'status':'literal_metadata_export_complete','zip':{'path':str(destination),'bytes':len(payload),'sha256':digest(payload)},
          'manifest_sha256':digest(manifest_raw),'literal_file_count':len(buffers),'absent_optional':sorted(absent),'logical_bytes':total},sort_keys=True))


if __name__=='__main__':main()
