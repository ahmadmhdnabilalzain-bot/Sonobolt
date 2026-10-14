"""Held compiler-only operator. --dispatch is root-owned; --build requires its guard.

No audio arguments are accepted. The outer guarded check owns the original caps.
All native aliases are observed explicitly; system symlinks are not silently removed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time

ROOT = Path('/workspaces/djai-engine')
FAMILY = ROOT / 'development/rubberband-anchor-aligned-cli-candidate'
FREEZE_SIZE = 2977
FREEZE_SHA = 'f1bf7501d28f8478dc98e4ab271924c9626ee1654dd5bbd7c23171a4afb0b99e'
COMPILER_SHA = 'dd91977c184e327710578363ad93ebb175c3a457b6236b874fd3911b7c055c65'
LIBRARIES = {
    '/usr/lib/x86_64-linux-gnu/librubberband.so.2.2.1':
        (374792, '19de330194228641586effced7e870d331746dbdf782280984bb6d1f1da6e8c1'),
    '/usr/lib/x86_64-linux-gnu/libsndfile.so.1.0.35':
        (554160, '3441ea8e0666f733a9b17d152aa43950b500678f484070e8654afa0c30b686dd'),
}
LIMITS = {'deadline_seconds': 600, 'process_tree_mib': 3072,
          'available_floor_mib': 256, 'minimum_launch_mib': 1536}
FIELDS = ('st_dev', 'st_ino', 'st_mode', 'st_nlink', 'st_size',
          'st_mtime_ns', 'st_ctime_ns')


def require(value, message):
    if not value:
        raise ValueError(message)


def stamp(s):
    return tuple(getattr(s, k) for k in FIELDS)


def clean_environment(home, temporary):
    # No inherited compiler flags, search directories, loader injections, or wrappers.
    return {'PATH': '/usr/bin:/bin', 'LANG': 'C', 'LC_ALL': 'C',
            'HOME': str(home), 'TMPDIR': str(temporary), 'TMP': str(temporary),
            'TEMP': str(temporary), 'PYTHONUTF8': '1',
            'PYTHONDONTWRITEBYTECODE': '1', 'OMP_NUM_THREADS': '2',
            'MKL_NUM_THREADS': '2', 'OPENBLAS_NUM_THREADS': '2'}


def alias_chain(path):
    """Retain original lexical ancestors/links and final target ancestors."""
    p = Path(path)
    # GCC can spell genuine headers with parent components. Retain that exact
    # traversal and its aliases; owned output/source paths have stricter checks.
    require(p.is_absolute() and len(p.parts) <= 128, 'Non-absolute native input')
    entries = []
    for candidate in [*reversed(p.parents), p]:
        s = candidate.lstat()
        if stat.S_ISLNK(s.st_mode):
            entries.append({'path': str(candidate), 'kind': 'symlink',
                            'physical': stamp(s), 'target': os.readlink(candidate)})
        elif stat.S_ISDIR(s.st_mode):
            entries.append({'path': str(candidate), 'kind': 'directory',
                            'physical': (s.st_dev, s.st_ino, s.st_mode)})
        else:
            require(candidate == p and stat.S_ISREG(s.st_mode),
                    'Native input includes an unsupported ancestor')
    resolved = p.resolve(strict=True)
    for candidate in [*reversed(resolved.parents)]:
        s = candidate.lstat()
        require(stat.S_ISDIR(s.st_mode) and not stat.S_ISLNK(s.st_mode),
                'Resolved native ancestor is not a directory')
        entries.append({'path': str(candidate), 'kind': 'resolved_directory',
                        'physical': (s.st_dev, s.st_ino, s.st_mode)})
    return resolved, entries


def encoded(value):
    return (json.dumps(value, indent=2, allow_nan=False) + '\n').encode()


class Ledger:
    """Hold actual original read descriptors, bytes and aliases until terminal proof."""
    def __init__(self):
        self.rows = {}

    def retain(self, path, expected=None):
        p = Path(path)
        key = str(p)
        if key in self.rows:
            self.prove_one(self.rows[key])
            r = self.rows[key]
        else:
            real, aliases = alias_chain(p)
            s = real.lstat()
            require(stat.S_ISREG(s.st_mode) and 0 <= s.st_size <= 256*1024*1024,
                    'Input is not a bounded regular file')
            handle = real.open('rb')
            try:
                require(stamp(os.fstat(handle.fileno())) == stamp(s),
                        'Native descriptor differs from original leaf')
                digest = hashlib.sha256()
                while True:
                    block = handle.read(1024*1024)
                    if not block:
                        break
                    digest.update(block)
                require(stamp(real.lstat()) == stamp(s) and
                        alias_chain(p) == (real, aliases), 'Input changed during capture')
                r = {'path': key, 'resolved_path': str(real), 'bytes': s.st_size,
                     'sha256': digest.hexdigest(), 'physical': stamp(s),
                     'aliases': aliases, 'handle': handle}
                # A repeated resolved leaf cannot replace an earlier original expectation.
                for old in self.rows.values():
                    if old['resolved_path'] == r['resolved_path']:
                        require((old['bytes'], old['sha256'], old['physical']) ==
                                (r['bytes'], r['sha256'], r['physical']),
                                'Contradictory original native aliases')
                self.rows[key] = r
            except BaseException:
                handle.close()
                raise
        if expected is not None:
            size, sha = expected
            require((size is None or r['bytes'] == size) and r['sha256'] == sha,
                    'Pinned input bytes differ: ' + key)
        return self.public(r)

    @staticmethod
    def public(row):
        return {k: v for k, v in row.items() if k != 'handle'}

    def prove_one(self, row):
        p = Path(row['path']); real = Path(row['resolved_path'])
        require(alias_chain(p) == (real, row['aliases']) and
                stamp(real.lstat()) == row['physical'] and
                stamp(os.fstat(row['handle'].fileno())) == row['physical'],
                'Original input physical authority changed: ' + str(p))
        row['handle'].seek(0)
        digest = hashlib.sha256()
        while True:
            block = row['handle'].read(1024*1024)
            if not block:
                break
            digest.update(block)
        require(digest.hexdigest() == row['sha256'] and
                stamp(real.lstat()) == row['physical'] and
                alias_chain(p) == (real, row['aliases']),
                'Original input bytes/aliases changed: ' + str(p))

    def prove(self):
        for row in self.rows.values():
            self.prove_one(row)

    def read_original(self, path, ceiling):
        """Decode only a bounded buffer from the retained original descriptor."""
        row = self.rows[str(Path(path))]
        require(row['bytes'] <= ceiling, 'Original metadata exceeds read bound')
        self.prove_one(row)
        row['handle'].seek(0)
        body = row['handle'].read(row['bytes']+1)
        require(len(body) == row['bytes'] and
                hashlib.sha256(body).hexdigest() == row['sha256'],
                'Original metadata buffer changed')
        self.prove_one(row)
        return body

    def public_rows(self):
        return [self.public(self.rows[k]) for k in sorted(self.rows)]

    def close(self):
        for row in self.rows.values():
            row['handle'].close()


def owner(path, descriptor=None):
    p = Path(path); real, parents = alias_chain(p.parent)
    require(real == p.parent and all(e['kind'] != 'symlink' for e in parents),
            'Output parents contain aliases')
    s = os.fstat(descriptor) if descriptor is not None else p.lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'Output owner is not regular')
    return {'path': str(p), 'identity': (s.st_dev, s.st_ino, s.st_mode, s.st_nlink),
            'parents': parents}


def prove_owner(original):
    p = Path(original['path']); s = p.lstat()
    require(not stat.S_ISLNK(s.st_mode) and
            (s.st_dev, s.st_ino, s.st_mode, s.st_nlink) == original['identity'] and
            alias_chain(p.parent) == (p.parent, original['parents']),
            'Original output owner or ancestors changed')


def remove_original(original):
    try:
        prove_owner(original)
        Path(original['path']).unlink()
    except (OSError, ValueError):
        pass  # Never remove an independently replaced leaf or ancestor.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dispatch', action='store_true')
    mode.add_argument('--build', action='store_true')
    parser.add_argument('--self-bytes', required=True, type=int)
    parser.add_argument('--self-sha256', required=True)
    parser.add_argument('--original-start', type=float)
    args = parser.parse_args()
    require(sys.platform == 'linux' and Path.cwd() == ROOT, 'Wrong host/workspace')
    require(0 < args.self_bytes <= 1024*1024 and
            re.fullmatch('[0-9a-f]{64}', args.self_sha256), 'Invalid original operator pin')
    ledger = Ledger(); complete_owner = None
    original = None; result_path = None; stages = []
    try:
        script = Path(__file__).resolve()
        ledger.retain(script, (args.self_bytes, args.self_sha256))
        ledger.retain(FAMILY/'SOURCE-FREEZE.json', (FREEZE_SIZE, FREEZE_SHA))
        frozen = json.loads(ledger.read_original(FAMILY/'SOURCE-FREEZE.json', 1024*1024))
        require(frozen['schema'] == 'rubberband-anchor-aligned-cli-source-freeze-v1'
                and frozen['rows'] == 13 and not frozen['external'], 'Wrong source freeze')
        for row in frozen['owned']:
            p = ROOT/row['path']
            require(p.is_relative_to(FAMILY) and '..' not in p.parts,
                    'Frozen path escapes native source family')
            retained = ledger.retain(p, (row['bytes'], row['sha256']))
            require(retained['resolved_path'] == str(p) and
                    all(e['kind'] != 'symlink' for e in retained['aliases']),
                    'Frozen source includes an alias')
        expected_source_members = {row['path'] for row in frozen['owned']} | {
            str((FAMILY/'SOURCE-FREEZE.json').relative_to(ROOT))}

        def source_members():
            actual = {str(p.relative_to(ROOT)) for p in FAMILY.rglob('*')
                      if p.is_file() or p.is_symlink()}
            require(actual == expected_source_members,
                    'Native source membership changed (including possible precompiled headers)')

        source_members()
        proposal = json.loads(ledger.read_original(FAMILY/'BUILD-PROPOSAL.json', 1024*1024))
        require(proposal['schema'] == 'rubberband-anchor-aligned-cli-build-proposal-v1'
                and proposal['status'] == 'inactive_requires_root_build_admission'
                and proposal['limits'] == LIMITS, 'Build proposal changed')
        argv = proposal['argv']; output = Path(proposal['exclusive_output_directory'])
        require(output.parent == ROOT/'.runtime' and
                re.fullmatch('rubberband-anchor-cli-build-[0-9a-f]{32}', output.name),
                'Unexpected one-use build folder')
        expected = ['/usr/bin/g++', '-std=c++11', '-O2', '-DNDEBUG',
                    '-DNO_TIMING_COMPLETE_NOOP', '-I', str(FAMILY/'include'),
                    str(FAMILY/'main/main.cpp'), *LIBRARIES, '-o',
                    str(output/'rubberband-anchor-aligned')]
        require(argv == expected, 'Original compiler command changed')
        guard = ROOT/'scripts/run_guarded_check.py'
        ledger.retain(guard)
        python = ROOT/'.venv/bin/python'
        ledger.retain(python)
        if args.dispatch:
            require(args.original_start is None and not os.path.lexists(output),
                    'Dispatch output already exists or original clock supplied')
            alias_chain(output.parent)
            ledger.prove()
            started = time.monotonic()  # Conservative: before the unchanged outer guard begins.
            child = [str(python), '-I', '-B', str(script), '--build',
                     '--self-bytes', str(args.self_bytes), '--self-sha256', args.self_sha256,
                     '--original-start', format(started, '.17g')]
            outer = [str(python), '-B', str(guard), '--minimum-launch-mib', '1536', '--', *child]
            print(json.dumps({'schema': 'rubberband-compiler-dispatch-v1',
                              'limits': LIMITS, 'argv': outer,
                              'source_freeze_sha256': FREEZE_SHA,
                              'audio_execution': False}), flush=True)
            ledger.prove()
            os.execve(str(python), outer, clean_environment(ROOT, ROOT/'.runtime/temp'))
        require(args.original_start is not None and
                0 < args.original_start <= time.monotonic() < args.original_start+600,
                'Original dispatch clock absent or expired')
        deadline = args.original_start+600
        parent_pid = os.getppid()
        parent_command = (Path('/proc')/str(parent_pid)/'cmdline').read_bytes().split(b'\0')
        parent_command = [s.decode() for s in parent_command if s]
        child = [str(python), '-I', '-B', str(script), '--build',
                 '--self-bytes', str(args.self_bytes), '--self-sha256', args.self_sha256,
                 '--original-start', format(args.original_start, '.17g')]
        require(parent_command == [str(python), '-B', str(guard),
                '--minimum-launch-mib', '1536', '--', *child],
                'Build is not the exact original outer guarded child')
        parent_stat = (Path('/proc')/str(parent_pid)/'stat').read_text()
        parent_birth_ticks = int(parent_stat[parent_stat.rfind(')')+2:].split()[19])
        ledger.retain('/usr/bin/g++', (None, COMPILER_SHA))
        for path, pin in LIBRARIES.items():
            ledger.retain(path, pin)
        require(not os.path.lexists(output), 'One-use build output exists')
        parent_real, parent_chain = alias_chain(output.parent)
        require(parent_real == output.parent and
                all(e['kind'] != 'symlink' for e in parent_chain), 'Aliased build parent')
        output.mkdir(mode=0o700)
        s = output.lstat()
        original = (s.st_dev, s.st_ino, s.st_mode)
        require(alias_chain(output.parent) == (parent_real, parent_chain),
                'Build parent changed during reservation')
        for name in ('home', 'temporary'):
            (output/name).mkdir(mode=0o700)
        build_subdirectories = {
            name: alias_chain(output/name) for name in ('home', 'temporary')}
        env = clean_environment(output/'home', output/'temporary')

        def boundary():
            s = output.lstat()
            require((s.st_dev, s.st_ino, s.st_mode) == original and
                    alias_chain(output.parent) == (parent_real, parent_chain),
                    'Original build folder/parents changed')
            require(all(alias_chain(output/name) == value
                        for name, value in build_subdirectories.items()),
                    'Original compiler HOME/TMP directory changed')
            now_command = (Path('/proc')/str(parent_pid)/'cmdline').read_bytes().split(b'\0')
            require([s.decode() for s in now_command if s] == parent_command,
                    'Original outer guard command changed')
            text = (Path('/proc')/str(parent_pid)/'stat').read_text()
            require(int(text[text.rfind(')')+2:].split()[19]) == parent_birth_ticks,
                    'Original outer guard identity changed')
            require(time.monotonic() < deadline, 'Original outer allowance expired')
            source_members()
            ledger.prove()

        def run(name, command, codes=(0,), ceiling=4*1024*1024):
            require(re.fullmatch('[a-z0-9-]+', name), 'Invalid native metadata stage')
            boundary()
            out = output/(name+'-stdout.txt'); err = output/(name+'-stderr.txt')
            with out.open('xb') as so, err.open('xb') as se:
                oo = owner(out, so.fileno()); eo = owner(err, se.fileno())
                result = subprocess.run(command, cwd=ROOT, env=env,
                    stdin=subprocess.DEVNULL, stdout=so, stderr=se,
                    timeout=max(.001, deadline-time.monotonic()), check=False)
                so.flush(); se.flush(); os.fsync(so.fileno()); os.fsync(se.fileno())
                prove_owner(oo); prove_owner(eo)
            require(out.stat().st_size <= ceiling and err.stat().st_size <= ceiling,
                    'Native metadata stream exceeds declared bound')
            out_ref = ledger.retain(out); prove_owner(oo)
            err_ref = ledger.retain(err); prove_owner(eo)
            stages.append({'stage': name, 'command': command, 'returncode': result.returncode,
                           'stdout': out_ref, 'stderr': err_ref})
            boundary()
            require(result.returncode in codes, 'Native build stage failed: '+name)
            return ledger.read_original(out, ceiling), ledger.read_original(err, ceiling)

        # Resolve finite compiler helpers using the pinned compiler's own declarations.
        for name in ('cc1plus', 'collect2', 'as', 'ld'):
            stdout, _ = run('locate-'+name, ['/usr/bin/g++', '-print-prog-name='+name])
            value = stdout.decode().strip()
            require(value and '\n' not in value, 'Ambiguous compiler helper')
            path = value if Path(value).is_absolute() else shutil.which(value, path=env['PATH'])
            require(path is not None, 'Compiler helper cannot be resolved')
            ledger.retain(path)
        flags = argv[1:argv.index(str(FAMILY/'main/main.cpp'))+1]
        # Header identities become original authorities before the actual compile.
        dep_command = ['/usr/bin/g++', *flags, '-M', '-MT', 'djai_build_dependencies']
        dep, _ = run('headers-before', dep_command)

        def dependency_paths(body):
            text = body.decode('utf-8').replace('\\\n', ' ')
            require(text.startswith('djai_build_dependencies:') and '$' not in text,
                    'Unexpected GCC dependency format')
            paths = shlex.split(text.split(':', 1)[1])
            require(paths and len(paths) <= 2048 and
                    all(Path(p).is_absolute() for p in paths), 'Unbounded/relative header closure')
            return sorted(set(paths))

        header_paths = dependency_paths(dep)
        for path in header_paths:
            ledger.retain(path)
        # Finite implicit link inputs, observed by GCC, not a fabricated whole-OS inventory.
        link_inputs = []
        for name in ('Scrt1.o', 'crti.o', 'crtn.o', 'crtbeginS.o', 'crtendS.o',
                     'libstdc++.so', 'libgcc.a', 'libgcc_s.so'):
            stdout, _ = run('locate-'+name.replace('.', '-').replace('+', 'p').replace('_', '-').lower(),
                            ['/usr/bin/g++', '-print-file-name='+name])
            value = stdout.decode().strip()
            require(Path(value).is_absolute() and '\n' not in value,
                    'Implicit link input not resolved: '+name)
            link_inputs.append(ledger.retain(value))
        run('compile', argv)
        executable = output/'rubberband-anchor-aligned'
        executable_owner = owner(executable)
        executable_ref = ledger.retain(executable)
        require(os.access(executable, os.X_OK), 'Compiler did not produce an executable')
        dep_after, _ = run('headers-after', dep_command)
        require(dependency_paths(dep_after) == header_paths,
                'Complete header dependency membership changed during compile')
        readelf = shutil.which('readelf', path=env['PATH'])
        ldd = shutil.which('ldd', path=env['PATH'])
        require(readelf and ldd, 'Native ELF inspection tools unavailable')
        ledger.retain(readelf); ledger.retain(ldd)
        elf, _ = run('elf', [readelf, '--file-header', '--dynamic', str(executable)])
        require(b'ELF64' in elf and b'X86-64' in elf and
                b'[librubberband.so.2]' in elf and b'[libsndfile.so.1]' in elf,
                'Built ELF/library declarations differ from proposal')
        dynamic, _ = run('dynamic-libraries', [ldd, str(executable)])
        require(b'not found' not in dynamic, 'Built native dependency unavailable')
        native = []
        for line in dynamic.decode().splitlines():
            if 'linux-vdso.so.1' in line:
                continue
            match = re.search(r'(?:=>\s*)?(/[^\s]+)\s+\(', line)
            require(match is not None, 'Unrecognized dynamic library line')
            native.append(ledger.retain(match.group(1)))
        for path in LIBRARIES:
            require(any(r['resolved_path'] == str(Path(path).resolve(strict=True))
                        for r in native), 'Linked library differs from original admitted file')
        version_out, version_err = run('version', [str(executable), '--version'])
        require(version_out == b'' and version_err == b'3.1.2\n', 'Native CLI version differs')
        run('help', [str(executable), '--help'], codes=(0, 2))
        prove_owner(executable_owner)
        boundary()
        record = {'schema': 'rubberband-anchor-cli-build-observation-v1',
                  'status': 'complete_compiler_and_metadata_observation_only',
                  'source_freeze': {'path': str(FAMILY/'SOURCE-FREEZE.json'),
                                    'bytes': FREEZE_SIZE, 'sha256': FREEZE_SHA},
                  'limits': LIMITS, 'original_dispatch_start': args.original_start,
                  'conservative_deadline': deadline,
                  'outer_guard': {'pid': parent_pid, 'birth_ticks': parent_birth_ticks,
                                  'argv': parent_command},
                  'compiler_command': argv, 'executable': executable_ref,
                  'executable_original_owner': executable_owner,
                  'header_dependency_paths': header_paths,
                  'implicit_link_inputs': link_inputs, 'dynamic_libraries': native,
                  'stages': stages, 'retained_original_dependencies': ledger.public_rows(),
                  'environment': env, 'audio_processed': False,
                  'waveform_remedy_qualified': False, 'activation': False,
                  'limitations': ['Source/ELF/public CLI metadata only, no waveform control.',
                    'Header/tool/library identities held before/after actual compiler use.',
                    'Implicit link inputs are a finite declared inventory, not all compiler filesystem syscalls.',
                    'Supplied anchor boundaries do not guarantee exact R3 consumed-anchor timing.',
                    'Independent original outer guard terminal result and streams remain required.']}
        result_path = output/'BUILD-OBSERVATION.json'
        body = encoded(record)
        with result_path.open('xb') as handle:
            complete_owner = owner(result_path, handle.fileno())
            handle.write(body); handle.flush(); os.fsync(handle.fileno())
            prove_owner(complete_owner)
        result_ref = ledger.retain(result_path)
        require(ledger.read_original(result_path, 16*1024*1024) == body,
                'Original build observation readback differs')
        boundary(); prove_owner(executable_owner); prove_owner(complete_owner)
        print(json.dumps({'schema': 'rubberband-anchor-cli-build-terminal-v1',
                          'observation': result_ref, 'executable': executable_ref,
                          'audio_processed': False, 'waveform_remedy_qualified': False}), flush=True)
        boundary(); prove_owner(complete_owner)
        return 0
    except BaseException as error:
        if complete_owner is not None:
            remove_original(complete_owner)
        # Retain original raw stage streams and unqualified build products.
        print(json.dumps({'status': 'failed', 'error': type(error).__name__+': '+str(error),
                          'stages_completed': len(stages), 'audio_processed': False}),
              file=sys.stderr, flush=True)
        return 1
    finally:
        ledger.close()


if __name__ == '__main__':
    raise SystemExit(main())
