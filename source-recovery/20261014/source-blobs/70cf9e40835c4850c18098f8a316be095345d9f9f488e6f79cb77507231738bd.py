"""Both spectral observations, then every conditional affine run; never a clock."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction
import argparse
import hashlib
import importlib.machinery
import importlib.metadata
import json
import math
import os
from pathlib import Path
import stat
import sys
from types import ModuleType

ROOT = Path('/workspaces/djai-engine')
HERE = ROOT/'development/spectral-original-pair-observation-candidate'
BASE = ROOT/'development/original-source-fine-phase-observation-design-candidate'
COMPANION = ROOT/'development/original-source-fine-phase-measurement-candidate'
RUNTIME = {'path': str(ROOT/'.runtime/cloud-reports/artbeat-timing-diagnostic-extent-runtime-admission.json'),
           'bytes': 7880943, 'sha256': '842ab4edac16ede5a5f901a25c4e8a5d0861e2153f9785deb9ab3df3ab2ef62d'}
RUNTIME_QUALIFICATION = {'path': str(ROOT/'.runtime/timing-extent-runtime429-independent-actual/QUALIFIED.json'),
    'bytes': 18801, 'sha256': '06221781b169b63a5da8de5ad5b21aa4c04d4b23270b0880a7e368243c00daf2'}
A_PIN = {'path': str(COMPANION/'authority.py'), 'bytes': 4606,
         'sha256': '340876da074e0484b5796b55141d805ee93ed8664e4ec7e7b8c03b62b1446bea'}
C_PIN = {'path': str(ROOT/'development/generated-intro-tempo-candidate/intro_contract.py'),
         'bytes': 12689, 'sha256': 'ccfc10fbab938475a392355c0473d5803303effc456a8e12a65b2802fe7ee470'}
COMPANION_FREEZE = {'path': str(COMPANION/'SOURCE-PAIR-ORDER-SUCCESSOR-FREEZE.json'),
                    'bytes': 51036, 'sha256': '106a7846cb605f100208b3460bc5427c19826d4108cbc5f9f93ea913b0c086d6'}
INPUTS = {'path': str(BASE/'INPUTS.json'), 'bytes': 9446,
          'sha256': '2c7c1c4329d0ee73c2ee68349d4b97b0d377781be80bbe6c7521c6cc62a50551'}
LIMITS = {'process_tree_mib': 3072, 'available_floor_mib': 256,
          'deadline_seconds': 600, 'minimum_launch_mib': 1536}


def early_read(row):
    """Read only pinned stdlib bootstrap code before its original authority exists."""
    p = Path(row['path']); before = p.lstat()
    if p.resolve() != p or p.is_symlink() or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError('Indirect bootstrap source.')
    parents = [(str(x), x.lstat().st_dev, x.lstat().st_ino, x.lstat().st_mode) for x in p.parents]
    if any(x.is_symlink() or x.resolve() != x or not x.is_dir() for x in p.parents):
        raise ValueError('Indirect bootstrap parent.')
    with p.open('rb') as f:
        fd = os.fstat(f.fileno())
        if (fd.st_dev, fd.st_ino, fd.st_mode, fd.st_nlink, fd.st_size, fd.st_mtime_ns) != (
                before.st_dev, before.st_ino, before.st_mode, before.st_nlink, before.st_size, before.st_mtime_ns):
            raise ValueError('Bootstrap descriptor changed.')
        data = f.read(row['bytes']+1)
    after = p.lstat()
    fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size', 'st_mtime_ns', 'st_ctime_ns')
    if (tuple(getattr(before, k) for k in fields) != tuple(getattr(after, k) for k in fields)
            or parents != [(str(x), x.lstat().st_dev, x.lstat().st_ino, x.lstat().st_mode) for x in p.parents]
            or len(data) != row['bytes'] or hashlib.sha256(data).hexdigest() != row['sha256']):
        raise ValueError('Original bootstrap identity changed.')
    return data, tuple(getattr(before, k) for k in fields) + (tuple(parents),)


def load(name, row, body):
    if name in sys.modules:
        raise ValueError('Private observation namespace is occupied.')
    module = ModuleType(name); module.__file__ = row['path']; module.__package__ = name.rpartition('.')[0]
    sys.modules[name] = module
    try:
        exec(compile(body, row['path'], 'exec'), module.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def verify_controls(qualification, manifest, freeze_row, manifest_row, *, read, hold, runtime, held, authority):
    """Validate the independently selected actual controls, with no future pins invented."""
    core = lambda row: {key: row[key] for key in ("path", "bytes", "sha256")}
    absolute_core = lambda row: {**core(row), "path": str(ROOT/row["path"]) if not Path(row["path"]).is_absolute() else row["path"]}
    expected = manifest["expected_cases"]
    ids = [(row["classname"], row["name"]) for row in expected]
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Control manifest cases must be finite and unique.")
    if (any(type(value) is not int for value in qualification["counts"].values())
            or qualification["schema"] != "spectral-original-pair-controls-qualified-v1"
            or qualification["status"] != "qualified_actual_consumer_controls"
            or qualification["counts"] != {"passed": len(ids), "failed": 0, "errors": 0, "skipped": 0}
            or qualification["exact_cases"] != expected
            or absolute_core(qualification["source_freeze_reference"]) != core(freeze_row)
            or absolute_core(qualification["control_manifest_reference"]) != core(manifest_row)
            or qualification["producer_source_inventory_unchanged"] is not True
            or qualification["scope"] != "finite_consumer_software_only_not_clock_or_music_accuracy"):
        raise ValueError("Original independent controls qualification does not admit this source epoch.")
    refs = qualification["original_cloud_records"]
    if set(refs) != {"guard", "stdout", "stderr", "junit"} or any(set(row) != {"path", "bytes", "sha256"} for row in refs.values()):
        raise ValueError("Controls require exactly four literal original cloud records.")
    for row in refs.values():
        if not Path(row["path"]).is_relative_to(ROOT) or row["bytes"] > 4*1024**2:
            raise ValueError("Controls metadata is outside its bounded original workspace.")
        hold(row)
    guard = read(refs["guard"])
    directory = Path(guard["output_directory"])
    if (directory.parent != ROOT/".runtime/verification" or not directory.name.startswith("guarded-")
            or refs["guard"]["path"] != str(directory/"result.json")
            or refs["stdout"]["path"] != str(directory/"stdout.txt")
            or refs["stderr"]["path"] != str(directory/"stderr.txt")
            or refs["junit"]["path"] != manifest["command"][manifest["command"].index("--junitxml")+1]
            or guard["status"] != "complete" or type(guard["returncode"]) is not int or guard["returncode"] != 0
            or guard["source_inventory_unchanged"] is not True or guard["limits"] != LIMITS
            or manifest["limits"] != LIMITS or guard["command"] != manifest["command"]
            or guard["stdout_sha256"] != refs["stdout"]["sha256"]
            or guard["stderr_sha256"] != refs["stderr"]["sha256"]):
        raise ValueError("Actual controls guard/command/streams differ.")
    expected_source = {str(ROOT/name): held[str(ROOT/name)]["sha256"] for name in runtime["source_members"]}
    if guard["source_hashes_at_launch"] != expected_source:
        raise ValueError("Actual controls ran on a different canonical114 source epoch.")
    for key in ("elapsed_seconds", "peak_process_tree_rss_mib", "minimum_sampled_available_memory_mib"):
        value = guard[key]
        if type(value) not in (int,float) or not math.isfinite(value) or value < 0:
            raise ValueError("Control resource evidence is not finite.")
    if (guard["elapsed_seconds"] > 600 or guard["peak_process_tree_rss_mib"] > 3072
            or guard["minimum_sampled_available_memory_mib"] < 256):
        raise ValueError("Actual controls exceeded original resource bounds.")
    # The root-pinned independent qualifier parsed this exact original XML.
    # Retain its literal bytes/physical authority without loading unadmitted
    # _elementtree/pyexpat native extensions into the frozen429 runtime.
    early_read(refs["junit"])
    authority.verify([held[row["path"]] for row in refs.values()])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe', action='store_true', required=True)
    parser.add_argument('--freeze-bytes', type=int, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--controls-qualification', required=True)
    parser.add_argument('--controls-qualification-bytes', type=int, required=True)
    parser.add_argument('--controls-qualification-sha256', required=True)
    args = parser.parse_args()
    if sys.platform != 'linux' or Path.cwd() != ROOT or Path(__file__) != HERE/'run_observation.py':
        raise ValueError('This observation is root-guarded cloud-only.')
    if not 1 <= args.freeze_bytes <= 65536:
        raise ValueError('The direct source freeze must be bounded.')
    with Path(__file__).open('rb') as f: self_raw = f.read(65537)
    if len(self_raw) > 65536:
        raise ValueError('Wrapper source exceeds its fixed bootstrap bound.')
    _, self_physical = early_read({'path': __file__, 'bytes': len(self_raw),
                                   'sha256': hashlib.sha256(self_raw).hexdigest()})
    prefix = '_spectral_original_pair_observation'
    if prefix in sys.modules:
        raise ValueError('Private observation package namespace is occupied.')
    package = ModuleType(prefix); package.__path__ = [str(COMPANION)]; sys.modules[prefix] = package
    a_body, a_physical = early_read(A_PIN); a = load(prefix+'.authority', A_PIN, a_body)
    held = {}

    def absolute(row):
        return {**row, 'path': str(ROOT/row['path']) if not Path(row['path']).is_absolute() else row['path']}

    def hold(row):
        expected = absolute(row)
        if expected['path'] in held:
            original = held[expected['path']]
            if any(original[k] != expected[k] for k in ('path', 'bytes', 'sha256')):
                raise ValueError('Contradictory original authority.')
            a.prove(original)
            if 'physical' in expected and a.encoded(original['physical']) != a.encoded(expected['physical']):
                raise ValueError('Original A physical association changed.')
            return original
        original = a.prove(expected); held[original['path']] = original
        return original

    def read(row):
        return a.read(hold(row))[0]

    hold(A_PIN)
    if Path(A_PIN['path']).read_bytes() != a_body or a.encoded(held[A_PIN['path']]['physical']) != a.encoded(a_physical):
        raise ValueError('Loaded original authority source changed.')
    source_freeze = read({'path': str(HERE/'SOURCE-FREEZE.json'),
                          'bytes': args.freeze_bytes, 'sha256': args.freeze_sha256})
    if source_freeze['schema'] != 'spectral-original-pair-wrapper-source-v1':
        raise ValueError('Wrong direct wrapper source epoch.')
    for row in source_freeze['files'] + source_freeze['external_files']:
        hold(row)
    if (str(HERE/'run_observation.py') not in held or Path(__file__).read_bytes() != self_raw
            or a.encoded(held[__file__]['physical']) != a.encoded(self_physical)):
        raise ValueError('Running wrapper source is not independently admitted.')
    own_freeze_buffer = a.encoded(source_freeze)
    cf = read(COMPANION_FREEZE)
    if len(cf['files']) + len(cf['external_files']) != 277:
        raise ValueError('Unexpected companion epoch.')
    for row in cf['files'] + cf['external_files']:
        hold(row)
    origin = read(hold(a.reference(COMPANION/'SOURCE-ORIGIN.json')))
    inputs = read(INPUTS)
    failed = read(inputs['failed_precision_qualification'])
    if failed['counts'] != {'errors': 0, 'failed': 2, 'passed': 6, 'skipped': 0}:
        raise ValueError('The original failed precision gate must remain explicit.')
    runtime = read(RUNTIME)
    runtime_qualification = read(RUNTIME_QUALIFICATION)
    if (runtime_qualification['runtime'] != RUNTIME
            or runtime_qualification['status'] != 'qualified_metadata_composition_original_captured_stream_scope'):
        raise ValueError('The independent dependency-runtime qualification differs.')
    if runtime['schema'] != 'artbeat-timing-diagnostic-runtime-admission-v1' or len(runtime['files']) != 20709:
        raise ValueError('The qualified dependency runtime differs.')
    runtime_paths = [row['path'] for row in runtime['files']]
    runtime_path_set = set(runtime_paths)
    if len(runtime_path_set) != len(runtime_paths):
        raise ValueError('Duplicate runtime authority.')
    for row in runtime['files']:
        hold(row)

    def membership():
        for key, folder, count, other in [('source_members', 'src/djai', 114, 'production_source_members'),
                                          ('test_members', 'tests', 125, 'permanent_test_members')]:
            actual = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/folder).rglob('*.py'))
            if actual != runtime[key] or actual != origin[other] or len(actual) != count:
                raise ValueError('Original source membership changed.')
        for name, expected in runtime['import_roots'].items():
            spec = importlib.machinery.PathFinder.find_spec(name)
            if spec is None or spec.origin != expected:
                raise ValueError('Original import root differs: '+name)
        for name, row in runtime['distribution_closure'].items():
            distribution = importlib.metadata.distribution(name)
            actual = sorted((str(x), str(Path(distribution.locate_file(x)).resolve())) for x in distribution.files or []
                            if not str(x).endswith(('.pyc','.pyo')) and '__pycache__' not in str(x))
            expected = sorted((x['record_member'], x['resolved_path']) for x in row['members'])
            if actual != expected or distribution.version != row['version']:
                raise ValueError('Original installed distribution differs: '+name)
        if len(runtime['distribution_closure']) != 45 or len(runtime['fingerprint_metadata']) != 18:
            raise ValueError('Original runtime membership counts differ.')
        for name, row in runtime['fingerprint_metadata'].items():
            distribution = importlib.metadata.distribution(name)
            metadata = [str(Path(distribution.locate_file(x)).resolve()) for x in distribution.files or []
                        if str(x).endswith('.dist-info/METADATA')]
            if row['status'] != 'present' or metadata != [row['metadata_path']] or distribution.version != row['version']:
                raise ValueError('Original metadata fingerprint differs: '+name)
    membership()
    control_manifest_row = hold(source_freeze["roles"]["control_manifest"])
    control_manifest = read(control_manifest_row)
    qualification_path = Path(args.controls_qualification)
    if (not qualification_path.is_relative_to(ROOT/".runtime")
            or not 1 <= args.controls_qualification_bytes <= 65536):
        raise ValueError("An actual independently pinned ignored controls qualification is required.")
    qualification_row = hold({"path": str(qualification_path), "bytes": args.controls_qualification_bytes,
                              "sha256": args.controls_qualification_sha256})
    control_qualification = read(qualification_row)
    verify_controls(control_qualification, control_manifest,
                    held[str(HERE/"SOURCE-FREEZE.json")], control_manifest_row,
                    read=read, hold=hold, runtime=runtime, held=held, authority=a)
    controls_seal = a.encoded([control_manifest, control_qualification])

    # The unchanged parent owns the sole600-second allowance. No inner reset.
    parent = os.getppid(); proc = Path('/proc')
    birth = (proc/str(parent)/'stat').read_text().rsplit(')', 1)[1].split()[19]
    stdout_path = Path(os.readlink(proc/'self/fd/1')); stderr_path = Path(os.readlink(proc/'self/fd/2'))
    guard_path = stdout_path.parent/'result.json'
    if (stdout_path.name != 'stdout.txt' or stderr_path != stdout_path.with_name('stderr.txt')
            or stdout_path.parent.parent != ROOT/'.runtime/verification'
            or not stdout_path.parent.name.startswith('guarded-')):
        raise ValueError('Original guard streams are not bound.')
    def stream_identity(fd, path):
        leaf = path.lstat(); descriptor = os.fstat(fd)
        fields = ('st_dev', 'st_ino', 'st_mode', 'st_nlink')
        identity = tuple(getattr(leaf, k) for k in fields)
        if (not stat.S_ISREG(leaf.st_mode) or leaf.st_nlink != 1 or path.resolve() != path
                or identity != tuple(getattr(descriptor, k) for k in fields)):
            raise ValueError('Original guard stream descriptor differs.')
        parents = tuple((str(x), x.lstat().st_dev, x.lstat().st_ino, x.lstat().st_mode) for x in path.parents)
        if any(x.resolve() != x or x.is_symlink() or not x.is_dir() for x in path.parents):
            raise ValueError('Original guard stream ancestor differs.')
        return identity, parents
    stream_owners = (stream_identity(1, stdout_path), stream_identity(2, stderr_path))
    command = (proc/'self/cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
    parent_command = (proc/str(parent)/'cmdline').read_bytes()
    if str(ROOT/'scripts/run_guarded_check.py').encode()+b'\0' not in parent_command:
        raise ValueError('A genuine original parent guard is required.')

    def guard():
        value = json.loads(guard_path.read_bytes())
        if (os.getppid() != parent or (proc/str(parent)/'stat').read_text().rsplit(')', 1)[1].split()[19] != birth
                or (proc/str(parent)/'cmdline').read_bytes() != parent_command
                or Path(os.readlink(proc/'self/fd/1')) != stdout_path
                or Path(os.readlink(proc/'self/fd/2')) != stderr_path
                or (stream_identity(1, stdout_path), stream_identity(2, stderr_path)) != stream_owners
                or value.get('status') != 'running' or value.get('limits') != LIMITS
                or value.get('command') != command):
            raise ValueError('Original guard association changed.')
        expected = {str(ROOT/name): held[str(ROOT/name)]['sha256'] for name in runtime['source_members']}
        if value.get('source_hashes_at_launch') != expected:
            raise ValueError('Guard did not launch the original114 source epoch.')
        return value
    guard()

    # All original runtime bytes are admitted before these genuine target imports.
    from djai.contracts import validate_report
    from djai.automatic_analysis import verify_dependency_closure
    bindings = (validate_report, verify_dependency_closure)
    c_body, c_physical = early_read(C_PIN); hold(C_PIN)
    if a.encoded(held[C_PIN['path']]['physical']) != a.encoded(c_physical):
        raise ValueError('Original helper changed before load.')
    C = load(prefix+'.original_contract', C_PIN, c_body)
    selected = {row['archive_name']: row for row in inputs['selected_original_metadata']}
    historical = read(inputs['failure_qualification'])
    collected_rows = {row['archive_name']: row for row in historical['payload']['files']}
    for member, row in selected.items():
        declared = collected_rows[member]
        if any(row[k] != declared[k] for k in ('path', 'bytes', 'sha256')):
            raise ValueError('Selected original metadata association differs.')
        current = hold(row)
        # Collector schema is root-first ancestors and a seven-field leaf stamp.
        # Compare its original fields explicitly; never rewrite the old record.
        if (a.encoded(current['physical'][:7]) != a.encoded(declared['physical'])
                or a.encoded(current['physical'][7]) != a.encoded(list(reversed(declared['ancestors'])))):
            raise ValueError('Original collected metadata physical identity changed.')
    clock_inputs = read(selected[inputs['clock_input_member']])
    if clock_inputs.get('schema') != 'original-source-local-clock-inputs-v1':
        raise ValueError('Original input document differs.')
    request = read(clock_inputs['request_reference'])
    c_proofs = []
    for row in clock_inputs['original_contract_proofs']:
        checked = C._proof(row)
        if C._buffer(checked['physical']) != C._buffer(row['physical']):
            raise ValueError('Original C physical proof differs; no rebaseline.')
        c_proofs.append(checked)
        hold({k: row[k] for k in ('path', 'bytes', 'sha256')})
    records = []; closures = []; reports = []
    for i, case in enumerate(inputs['cases']):
        source = clock_inputs['source_references'][i]
        report = read(clock_inputs['report_references'][i]); validate_report(report)
        closure = clock_inputs['original_closures'][i]; verify_dependency_closure(closure)
        if (source != case['source_reference'] or source['path'] != request['tracks'][i]['source_path']
                or source['sha256'] != request['tracks'][i]['source_sha256']
                or report['source']['sha256'] != source['sha256'] or closure['source_sha256'] != source['sha256']
                or report['analysis']['rhythm']['status'] != 'estimated'
                or len(report['analysis']['rhythm']['beats_seconds']) != case['historical_declared_pulse_count']):
            raise ValueError('Original pair/source/report association differs.')
        for dependency in closure['dependencies']:
            hold({k: dependency[k] for k in ('path', 'bytes', 'sha256')})
        automatic_row = next(row for row in closure['dependencies'] if row['path'] == closure['map_path'])
        if a.encoded(read(automatic_row)) != a.encoded(report):
            raise ValueError('Original automatic and copied map values differ.')
        records.append({'source_reference': hold({k: source[k] for k in ('path', 'bytes', 'sha256')}),
                        'report_reference': hold(clock_inputs['report_references'][i])})
        closures.append(closure); reports.append(report)
    if len(records) != 2 or len(request['tracks']) != 2:
        raise ValueError('Exactly the original pair is required.')
    input_seal = a.encoded([runtime, runtime_qualification, inputs, clock_inputs, request, records, closures, reports])
    for name in ('fine_phase', 'observe_originals'):
        row = held[str(COMPANION/(name+'.py'))]
        body, physical = early_read(row)
        if a.encoded(physical) != a.encoded(row['physical']):
            raise ValueError('Original companion source changed before load.')
        load(prefix+'.'+name, row, body)
    measure = sys.modules[prefix+'.observe_originals']
    output = Path(args.output)
    if (output.parent != ROOT/'.runtime/spectral-original-pair-observations' or output.exists()
            or not output.name.startswith('observe-') or len(output.name) != 40):
        raise ValueError('Require a new one-use observation output leaf.')
    int(output.name[8:], 16)
    parents = measure._directories(output.parent); output.mkdir(); directories = measure._directories(output)
    if directories[1:] != parents:
        raise ValueError('Original output parent changed.')
    owners = []; published = []

    def terminal_proof():
        import djai.contracts as contracts
        import djai.automatic_analysis as automatic
        if bindings != (contracts.validate_report, automatic.verify_dependency_closure):
            raise ValueError('Canonical verifier bindings changed.')
        guard(); membership()
        if a.encoded([runtime, runtime_qualification, inputs, clock_inputs, request, records, closures, reports]) != input_seal:
            raise ValueError('Original observation buffers changed.')
        if a.encoded([control_manifest, control_qualification]) != controls_seal:
            raise ValueError('Original control admission buffers changed.')
        if a.encoded(source_freeze) != own_freeze_buffer or measure._directories(output) != directories:
            raise ValueError('Original output/source authority changed.')
        # Fresh mapping membership must stay within the originally admitted runtime.
        for line in (proc/'self/maps').read_text().splitlines():
            parts = line.split(maxsplit=5)
            if len(parts) == 6 and parts[5].startswith('/'):
                path = str(Path(parts[5]).resolve())
                if path not in held or path not in runtime_path_set:
                    raise ValueError('An unadmitted native mapping was loaded: '+path)
        for closure in closures: verify_dependency_closure(closure)
        C._verify(c_proofs)
        a.verify(list(held.values()) + published)
        guard()  # Native metadata comparison only, no observer or source rebaseline.

    # New modules are loaded only after the unchanged full runtime/source/input proof.
    modules = {}
    for role, name in (("spectral_observer", "spectral"), ("consumer", "consumer"), ("affine_solver", "affine")):
        row = hold(source_freeze["roles"][role])
        body, physical = early_read(row)
        if a.encoded(physical) != a.encoded(row["physical"]):
            raise ValueError("Original new component changed before loading.")
        modules[name] = load(prefix+"."+name, row, body)
    spectral = modules["spectral"]; consumer = modules["consumer"]; affine = modules["affine"]
    component_bindings = (measure.native_decode, spectral.observe_locations,
                          consumer.consume_observation, affine.solve_affine_pulses)

    def observation_proof():
        guard()
        if measure._directories(output) != directories:
            raise ValueError("Original observation output ancestry changed.")
        if component_bindings != (measure.native_decode, spectral.observe_locations,
                                  consumer.consume_observation, affine.solve_affine_pulses):
            raise ValueError("Original observer/consumer/solver bindings changed.")
        if a.encoded([runtime, runtime_qualification, inputs, clock_inputs, request, records, closures, reports]) != input_seal:
            raise ValueError("Original observation input buffers changed.")
        C._verify(c_proofs)
        for closure in closures: verify_dependency_closure(closure)
        a.verify([proof for record in records for proof in record.values()] + published)

    try:
        observation_refs = []
        # NO consumer, solver, label or scorer runs inside this first loop.
        for index, (case, record, report) in enumerate(zip(inputs["cases"], records, reports)):
            observation_proof()
            gate = measure.ReferenceGate()  # Kept closed; unchanged native_decode never opens it.
            pcm = measure.native_decode(Path(record["source_reference"]["path"]), gate)
            if pcm.shape != (case["source_reference"]["frames"], 2):
                raise ValueError("Original complete source extent differs.")
            coordinates = [Fraction(str(value))*44100 for value in report["analysis"]["rhythm"]["beats_seconds"]]
            observation = spectral.observe_locations(pcm, coordinates, sample_rate_hz=44100)
            del pcm
            if (observation["reported_event_count"] != case["historical_declared_pulse_count"]
                    or observation["native_frames"] != case["source_reference"]["frames"]
                    or observation["sample_rate_hz"] != 44100 or observation["channels"] != 2
                    or [row["index"] for row in observation["events"]] != list(range(len(coordinates)))
                    or [row["reported_native_frame"] for row in observation["events"]] !=
                       [[p.numerator, p.denominator] for p in coordinates]):
                raise ValueError("Complete original event coordinates were not preserved.")
            reference = a.publish(output/f"{index}-spectral-observation.json", observation)
            published.append(deepcopy(reference)); observation_refs.append(deepcopy(reference))
            observed, _ = a.read(reference)
            if a.encoded(observed) != a.encoded(observation):
                raise ValueError("Saved spectral observation readback differs.")
            observation_proof()
        observation_index = a.publish(output/"observations.json", {
            "schema": "spectral-original-pair-observations-v1",
            "status": "both_complete_observations_saved_before_sequence_analysis",
            "source_observations": observation_refs, "original_inputs": records,
            "reported_event_counts": [case["historical_declared_pulse_count"] for case in inputs["cases"]],
            "clock_activation": False, "calibrated_error_bound": False})
        published.append(deepcopy(observation_index))
        saved_observations = [a.read(reference)[0] for reference in observation_refs]
        observation_proof()  # Both full original documents are durable before ALL sequence work.

        source_summaries = []
        for index, (case, observation, reference) in enumerate(zip(inputs["cases"], saved_observations, observation_refs)):
            observation_buffer = a.encoded(observation)
            consumed = consumer.consume_observation(observation)
            if a.encoded(observation) != observation_buffer:
                raise ValueError("Consumer changed the original saved observation buffer.")
            if (consumed["observation_content_sha256"] != hashlib.sha256(a.encoded(observation)).hexdigest()
                    or consumed["original_event_count"] != case["historical_declared_pulse_count"]):
                raise ValueError("Consumer did not preserve the full original observation.")
            consumed_reference = a.publish(output/f"{index}-consumption.json", consumed)
            published.append(deepcopy(consumed_reference))
            run_results = []
            for run_index, run in enumerate(consumed["runs"]):
                original_indices = run["original_indices"]
                exact_intervals = [[Fraction(*bound) for bound in row] for row in run["intervals_original"]]
                if len(original_indices) != len(exact_intervals) or not original_indices:
                    raise ValueError("Original run mapping differs.")
                if len(exact_intervals) == 1:
                    solved = {"status": "insufficient_single_event", "reason": "at_least_two_complete_intervals_required",
                              "selected_witness": None, "clock_activation": False}
                else:
                    solved = affine.solve_affine_pulses(exact_intervals)
                    if solved["intervals_original"] != run["intervals_original"]:
                        raise ValueError("Solver intervals differ from the complete original run.")
                value = {"schema": "spectral-original-run-affine-result-v1", "run_index": run_index,
                         "event_indices_original": original_indices, "intervals_original": run["intervals_original"],
                         "local_index_zero_original_event": original_indices[0], "affine_result": solved,
                         "source_observation": reference, "consumption_reference": consumed_reference,
                         "calibrated_error_bound": False, "beat_truth": "unknown", "clock_activation": False}
                run_reference = a.publish(output/f"{index}-run-{run_index}.json", value)
                published.append(deepcopy(run_reference)); run_results.append((deepcopy(run_reference), solved["status"]))
            source_summaries.append({"source_observation": reference, "consumption_reference": consumed_reference,
                "source_reference": records[index]["source_reference"], "report_reference": records[index]["report_reference"],
                "reported_bpm_unchanged": case["historical_reported_bpm"],
                "original_event_count": consumed["original_event_count"], "original_status_counts": dict(Counter(e["status"] for e in observation["events"])),
                "run_count": len(consumed["runs"]), "run_result_references": [ref for ref, status in run_results],
                "run_status_counts": dict(Counter(status for ref, status in run_results))})
            observation_proof()
        summary = a.publish(output/"summary.json", {"schema": "spectral-original-pair-conditional-summary-v1",
            "sources": source_summaries, "reported_event_count": sum(x["original_event_count"] for x in source_summaries),
            "all_maximal_runs_retained": True, "observations_reference": observation_index,
            "failed_precision_qualification": inputs["failed_precision_qualification"],
            "phase_precision_validated": False, "clock_activation": False, "beat_truth": "unknown",
            "scope": "Conditional source-position hypotheses only; no selected span, witness, clock or G0b/G1 admission."})
        owners.append(deepcopy(summary)); published.append(deepcopy(summary))
        terminal = a.publish(output/"result.json", {"schema": "spectral-original-pair-observation-result-v1",
            "status": "all_observations_and_conditional_runs_complete_not_a_clock",
            "summary_reference": summary, "observations_reference": observation_index,
            "runtime_dependency_reference": RUNTIME, "runtime_role_relabelled": False,
            "actual_controls_qualification_reference": qualification_row,
            "source_freeze_reference": held[str(HERE/"SOURCE-FREEZE.json")],
            "guard_result_path": str(guard_path), "guard_parent_pid": parent, "guard_parent_birth_ticks": birth,
            "scope": "Exact retained constructed originals and automatic reports; no labels, scorer, model inference or renderer.",
            "phase_precision_validated": False, "clock_activation": False})
        owners.append(deepcopy(terminal)); published.append(deepcopy(terminal))
        observation_proof()
        terminal_proof()  # All callback-capable work precedes original full source/runtime/output proof.
        print(a.encoded({"status": "all_observations_and_conditional_runs_complete_not_a_clock",
                         "result_reference": terminal}).decode(), flush=True)
    except BaseException:
        for owner in reversed(owners): a.remove_owned(owner)
        raise
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
