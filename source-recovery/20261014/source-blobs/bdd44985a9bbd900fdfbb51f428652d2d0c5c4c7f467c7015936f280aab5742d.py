"""One explicitly retained-upload waveform rehearsal, after prelabel model admission."""
import argparse, hashlib, json, os, pathlib, stat, subprocess, sys
root = pathlib.Path('/workspaces/djai-engine')
assert sys.platform == 'linux' and pathlib.Path.cwd() == root
parser = argparse.ArgumentParser()
parser.add_argument('--admission-bytes', required=True, type=int)
parser.add_argument('--admission-sha256', required=True)
args = parser.parse_args()
assert 0 < args.admission_bytes < 16 * 1024 * 1024
assert len(args.admission_sha256) == 64 and all(c in '0123456789abcdef' for c in args.admission_sha256)
parent = root / '.runtime/coherent-grid-model-publications/pair-a174072f74e34d1caa56f5814e9482d3'
config_path = parent / 'ADMISSION.json'
def directories(path):
    identity = []
    for p in [path, *path.parents]:
        s = p.lstat()
        assert stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode) and p.resolve(strict=True) == p
        identity.append((str(p), s.st_dev, s.st_ino, s.st_mode))
    return identity
def read(row):
    p = pathlib.Path(row['path']); ancestors = directories(p.parent); s = p.lstat()
    assert stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and p.resolve(strict=True) == p
    with p.open('rb') as f:
        fd = os.fstat(f.fileno())
        assert (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) == (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns)
        body = f.read(row['bytes'] + 1)
    after = p.lstat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    assert tuple(getattr(s,k) for k in fields) == tuple(getattr(after,k) for k in fields)
    assert ancestors == directories(p.parent)
    assert (len(body), hashlib.sha256(body).hexdigest()) == (row['bytes'], row['sha256'])
    return json.loads(body)
config = read({'path':str(config_path), 'bytes':args.admission_bytes, 'sha256':args.admission_sha256})
assert config['schema'] == 'coherent-grid-prepublished-pair-admission-v1'
assert config['production_activation'] is False and config['music_quality'] == 'unknown'
expected_models = [
    {'path': str(parent / 'model-0.json'), 'bytes': 27862, 'sha256': '16376c05fea83fc1511643f56a1d2db7a4079289796f7ebc5d75db8663ed0b60'},
    {'path': str(parent / 'model-1.json'), 'bytes': 28885, 'sha256': '0869b9101867c8661dba50bb45e4208077a5c03e839e1ce01ce6e7480e2cb4ef'}]
assert config['model_references'] == expected_models
assert config['qualification_reference']['path'] == str(parent / 'QUALIFIED.json')
qualification = read(config['qualification_reference'])
assert qualification['schema'] == 'coherent-grid-model-publication-qualified-v1'
assert qualification['status'] == 'qualified_original_report_predictions_only'
assert qualification['model_references'] == expected_models and qualification['clock_activation'] is False
assert qualification['model_module_sha256'] == '7372cc30026f20df157b879e682aed94cd68980ab221f67af69b90bfb5cd28fc'
assert qualification['solver_sha256'] == 'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e'
for row in expected_models:
    model = read(row)
    assert model['schema'] == 'constrained-coherent-reported-grid-model-v1'
    assert model['status'] == 'compatible_constrained_estimated_constant_grid' and model['clock_activation'] is False
subprocess.run([str(root / '.venv/bin/python'), '-I', '-B', '.runtime/preflight_frozen_source_owned.py', str(root), 'development/constrained-coherent-retained-upload-candidate/SOURCE-FREEZE.json', '75334', 'd53ae51230001db85fa04c95a8ce2579f975d571a59fa700035252a38117733d', '401'], check=True)
base = root / '.runtime/verification-workspaces'
old_parent = directories(base.parent)
if not os.path.lexists(base): base.mkdir(exist_ok=False)
assert directories(base.parent) == old_parent
scratch = base / 'retained-positive-1992063c2305492faa56514e09c013cf'
junit = root / '.runtime/cloud-reports/retained-positive-1992063c2305492faa56514e09c013cf.xml'
for path in (scratch, junit):
    directories(path.parent)
    assert not os.path.lexists(path), 'Existing one-use output: refuse dispatch'
env = dict(os.environ, PYTHONPATH=str(root / 'src'), PYTHONDONTWRITEBYTECODE='1',
    DJAI_GRID_MODELS_ADMISSION=str(config_path), DJAI_GRID_MODELS_ADMISSION_BYTES=str(args.admission_bytes), DJAI_GRID_MODELS_ADMISSION_SHA256=args.admission_sha256)
argv = [str(root / '.venv/bin/python'), '-B', 'scripts/run_guarded_check.py', '--minimum-launch-mib', '1536', '--', str(root / '.venv/bin/python'), '-B', '-m', 'pytest', '-q', 'development/constrained-coherent-retained-upload-candidate/test_public_route.py::test_retained_two_originals_shared_tempo_return_and_exact_audio', '--basetemp='+str(scratch), '--junitxml='+str(junit)]
print(json.dumps({'prelabel_models': expected_models, 'admission_sha256':args.admission_sha256, 'one_use_scratch':str(scratch), 'one_use_junit':str(junit), 'argv':argv}), flush=True)
os.execvpe(argv[0], argv, env)
