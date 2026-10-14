import hashlib,json,os,pathlib,stat
root=pathlib.Path('/workspaces/djai-engine')
selection={'schema': 'root-resolved-spectral-observation-operator-v1', 'manifest_reference': {'path': 'development/spectral-original-pair-observation-candidate/WRAPPER-MANIFEST.json', 'bytes': 2042, 'sha256': 'd15de8c23b6765440a5f201cc860cdee0a8ad638bdb34da8efcb440719cd5963'}, 'qualification_reference': {'path': '/workspaces/djai-engine/.runtime/spectral-pair-consumer6-controls-actual/QUALIFIED.json', 'bytes': 7166, 'sha256': 'fe231fdc08a1705e67e033103d2b65793853db17511db757df3497d4d44dac6d'}, 'source_freeze_reference': {'path': 'development/spectral-original-pair-observation-candidate/SOURCE-FREEZE.json', 'bytes': 11462, 'sha256': '3bd67540910e36d77c09fdbbc3ca571a85824ac3f416b3de0247b5758d7a6639'}, 'command': ['/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', '/workspaces/djai-engine/.venv/bin/python', '-B', '/workspaces/djai-engine/development/spectral-original-pair-observation-candidate/run_observation.py', '--observe', '--freeze-bytes', '11462', '--freeze-sha256', '3bd67540910e36d77c09fdbbc3ca571a85824ac3f416b3de0247b5758d7a6639', '--output', '/workspaces/djai-engine/.runtime/spectral-original-pair-observations/observe-794472a0bd8e4234b992427c78f1140f', '--controls-qualification', '/workspaces/djai-engine/.runtime/spectral-pair-consumer6-controls-actual/QUALIFIED.json', '--controls-qualification-bytes', '7166', '--controls-qualification-sha256', 'fe231fdc08a1705e67e033103d2b65793853db17511db757df3497d4d44dac6d'], 'environment': {'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONPATH': '/workspaces/djai-engine/src'}, 'output': '/workspaces/djai-engine/.runtime/spectral-original-pair-observations/observe-794472a0bd8e4234b992427c78f1140f', 'limits': {'available_floor_mib': 256, 'deadline_seconds': 600, 'minimum_launch_mib': 1536, 'process_tree_mib': 3072}, 'phase': 'G0a_only', 'clock_activation': False}
for field in ('manifest_reference','qualification_reference','source_freeze_reference'):
    row=selection[field];p=root/row['path'];raw=p.read_bytes()
    assert (len(raw),hashlib.sha256(raw).hexdigest())==(row['bytes'],row['sha256'])
output=pathlib.Path(selection['output']);parent=output.parent
assert parent==root/'.runtime/spectral-original-pair-observations'
for p in parent.parents:
    info=p.lstat();assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) and p.resolve(strict=True)==p
if not os.path.lexists(parent):parent.mkdir()
info=parent.lstat();assert stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode) and parent.resolve(strict=True)==parent
assert not os.path.lexists(output), 'One-use output exists; refuse'
os.chdir(root);environment=dict(os.environ);environment.update(selection['environment'])
assert environment['PYTHONDONTWRITEBYTECODE']=='1' and environment['PYTHONPATH']==str(root/'src')
print(json.dumps({'output_absent':str(output),'direct_physical_parent_chain':True,'admission_then_exec_same_process':True,'command':selection['command']}),flush=True)
os.execvpe(selection['command'][0],selection['command'],environment)
