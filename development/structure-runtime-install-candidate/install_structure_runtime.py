"""Fixed offline structure dependency installation and declared-file closure."""
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parent.parent
PRIMARY = ROOT/'.venv'
INPUT = ROOT/'.runtime/structure-modern-wheelhouse'
OUTPUT = ROOT/'.runtime/structure-runtime-installed.json'
KEEP = {'numpy':'2.2.6','scipy':'1.15.3','torch':'2.8.0+cpu','torchaudio':'2.8.0+cpu',
        'openai-whisper':'20250625','faster-whisper':'1.2.1','ctranslate2':'4.8.2'}
WANTED = {'all-in-one-infer':'3.1.0','hydra-core':'1.3.2','omegaconf':'2.3.0',
          'antlr4-python3-runtime':'4.9.3','demucs-infer':'4.2.2','madmom-infer':'0.2.0'}
COPY_LIST_PIN = (14469,'23e2f470b165162b9fc28d08fc873ca7acf0fe4e3b6e9305d332d04567f46230')
LOCK_PIN = (1723,'1d52e62c393bd36e1452df5656ca4db6eb89bad0dab1b3a721542dd99b29345f')


def normalized(name):
    return name.lower().replace('_','-').replace('.','-')


def stamp(info):
    return [info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns]


def file_row(path):
    path = Path(os.path.abspath(path))
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode):
        raise ValueError('Declared runtime asset must be a physical regular file.')
    digest = hashlib.sha256()
    size = 0
    with path.open('rb') as stream:
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Asset changed before its byte read.')
        while block := stream.read(1024*1024):
            size += len(block)
            if size > before.st_size:
                raise ValueError('Runtime asset grew during read.')
            digest.update(block)
        if stamp(os.fstat(stream.fileno())) != stamp(before):
            raise ValueError('Asset changed during byte read.')
    if size != before.st_size or stamp(path.lstat()) != stamp(before):
        raise ValueError('Asset changed after its byte read.')
    return {'bytes':size,'sha256':digest.hexdigest(),'physical':stamp(before)}


def inventory():
    packages,paths = {},set()
    site = PRIMARY/f'lib/python{sys.version_info.major}.{sys.version_info.minor}/site-packages'
    for selected in metadata.distributions(path=[str(site)]):
        name = normalized(selected.metadata['Name'])
        if name in packages:
            raise ValueError('Duplicate installed distribution metadata.')
        packages[name] = selected.version
        if selected.files is None:
            raise ValueError('Installed distribution has no declared file inventory.')
        for item in selected.files:
            path = Path(os.path.abspath(selected.locate_file(item)))
            if not path.is_relative_to(PRIMARY):
                raise ValueError('Declared distribution file escaped the primary environment.')
            paths.add(path)
    # Check shared ancestors once; full byte reads still cover every declared file.
    for parent in {p for path in paths for p in path.parents}:
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError('Runtime asset ancestor is linked or not a directory.')
    return packages,{str(path):file_row(path) for path in sorted(paths)}


def main():
    started = time.monotonic()
    if sys.argv[1:] != ['--run'] or sys.platform != 'linux' or not sys.dont_write_bytecode or Path(sys.prefix) != PRIMARY:
        raise ValueError('Use fixed primary Linux Python -B --run under the project guard.')
    if OUTPUT.exists():
        raise ValueError('Preserve the existing installed closure before another installation.')
    # This acquisition packet is reviewed and pinned by the parent before launch.
    lock = INPUT/'requirements-offline.txt'
    original_lock = file_row(lock)
    if (original_lock['bytes'],original_lock['sha256']) != LOCK_PIN:
        raise ValueError('Original reviewed requirements differ from their fixed pin.')
    copy_list_path = INPUT/'COPY-LIST.json'
    copy_list_row = file_row(copy_list_path)
    if (copy_list_row['bytes'],copy_list_row['sha256']) != COPY_LIST_PIN:
        raise ValueError('Reviewed wheel/notice transfer inventory differs.')
    transferred = json.loads(copy_list_path.read_bytes())
    transfer_files = {}
    for wanted in transferred['files']:
        path = ROOT/wanted['path']
        if not path.is_relative_to(ROOT) or '..' in path.parts:
            raise ValueError('Reviewed transfer path is unsafe.')
        row = file_row(path)
        if (row['bytes'],row['sha256']) != (wanted['bytes'],wanted['sha256']):
            raise ValueError('Reviewed wheel, metadata or original notice changed.')
        transfer_files[str(path)] = row
    script = file_row(Path(__file__))
    interpreter_path = Path(sys.executable).resolve()
    interpreter = file_row(interpreter_path)
    packages,originals = inventory()
    if any(packages.get(name) != version for name,version in KEEP.items()):
        raise ValueError('Original numerical/speech versions differ from their fixed pins.')
    if any(name in packages for name in WANTED):
        raise ValueError('A structure package is already installed; inspect it instead of overwriting.')
    snapshot = ROOT/'.runtime/structure-primary-original-files.json'
    with snapshot.open('x',encoding='utf8') as stream:
        json.dump({'packages':packages,'files':originals},stream,sort_keys=True,allow_nan=False)
    snapshot_row = file_row(snapshot)
    env = dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
    subprocess.run([sys.executable,'-B','-m','pip','--isolated','--no-cache-dir','install',
        '--no-index','--no-deps','--no-compile','--require-hashes','--find-links',str(INPUT),
        '-r',str(lock)],env=env,check=True,timeout=max(.01,600-(time.monotonic()-started)))
    subprocess.run([sys.executable,'-B','-m','pip','--isolated','check'],env=env,check=True,
        timeout=max(.01,600-(time.monotonic()-started)))
    installed,files = inventory()
    if any(installed.get(name) != version for name,version in packages.items()):
        raise ValueError('An original installed package version changed.')
    if any(files.get(path) != row for path,row in originals.items()):
        raise ValueError('An original primary distribution file changed.')
    if any(installed.get(name) != version for name,version in WANTED.items()):
        raise ValueError('A required modern structure package is not installed exactly.')
    if (file_row(lock) != original_lock or file_row(Path(__file__)) != script
            or file_row(interpreter_path) != interpreter or file_row(snapshot) != snapshot_row):
        raise ValueError('Original installation authority changed.')
    if file_row(copy_list_path) != copy_list_row or any(file_row(path) != row for path,row in transfer_files.items()):
        raise ValueError('Original reviewed package/notice transfer changed during installation.')
    if time.monotonic()-started >= 600:
        raise TimeoutError('Original whole installation allowance expired.')
    record = {'schema':'djai.structure-runtime-installed.v1','status':'offline_installed_not_model_verified',
        'packages':installed,'files':files,'interpreter':dict(path=str(interpreter_path),**interpreter),
        'original_inventory':dict(path=str(snapshot),**snapshot_row),
        'requirements':dict(path=str(lock),**original_lock),'script':dict(path=str(Path(__file__)),**script),
        'reviewed_transfer':dict(path=str(copy_list_path),**copy_list_row),
        'original_package_versions_unchanged':True,'original_declared_files_unchanged':True,
        'elapsed_seconds':time.monotonic()-started,
        'limits':'Declared files of distributions in the exact primary site-packages only. Editable project source is separately bound by the model probe. No exhaustive OS/loader or loaded-instruction attestation. Outer guard success is required.'}
    with OUTPUT.open('x',encoding='utf8') as stream:
        json.dump(record,stream,sort_keys=True,allow_nan=False)
    if file_row(lock) != original_lock or file_row(snapshot) != snapshot_row or time.monotonic()-started >= 600:
        raise ValueError('Final installation authority or deadline changed.')
    print(json.dumps({'output':str(OUTPUT),'identity':file_row(OUTPUT),'packages':len(installed),
        'files':len(files),'original_files_preserved':len(originals),'elapsed_seconds':time.monotonic()-started}),flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
