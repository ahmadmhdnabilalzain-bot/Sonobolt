"""Hidden real Tk/customer-job exercise; no visual or artistic acceptance claim.

Run only through run_guarded_check.py after lifecycle fixes/integration. Dialog
choices and the external player boundary are substituted; actual Tk widgets,
controller subprocess, analysis, planning, renderer and save-copy execute.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import struct
import sys
import time
import uuid
import wave

import psutil

ROOT = Path(__file__).resolve().parents[1]
TERMINAL = {'complete', 'unsupported', 'infeasible', 'failed', 'cancelled'}


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(1024*1024), b''):
            value.update(block)
    return value.hexdigest()


def code_inventory():
    return {str(path): digest(path) for path in
            [Path(__file__).resolve(), *sorted((ROOT/'src/djai').rglob('*.py'))]}


def save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    temporary.replace(path)


def fixture(path, frequency):
    rate = 16000
    with wave.open(str(path), 'wb') as output:
        output.setparams((2, 2, rate, 0, 'NONE', 'not compressed'))
        for second in range(14):
            block = bytearray()
            for index in range(second*rate, (second+1)*rate):
                t = index/rate
                phase = t % .5
                signal = .35*math.sin(2*math.pi*70*phase)*math.exp(-phase*40)
                signal += .045*math.sin(2*math.pi*frequency*t)
                sample = round(signal*32767)
                block.extend(struct.pack('<hh', sample, round(sample*.95)))
            output.writeframes(block)


def widget_state(widget):
    # ttk can return a Tcl_Obj rather than a Python string.
    return str(widget.cget('state'))


def require_stopped(controller):
    controller.join(timeout=6)
    # This is driver-only evidence, not a product API: join() returns no status.
    thread = getattr(controller, '_thread', None)
    if thread is None or thread.is_alive():
        raise AssertionError('The supervisor thread has not verifiably stopped.')
    snapshot = controller.snapshot()
    if snapshot.get('cleanup_complete') is not True:
        raise AssertionError('Owned process cleanup is not explicitly verified: '+repr(snapshot))
    if snapshot.get('status') not in TERMINAL:
        raise AssertionError('Supervisor stopped without a terminal result: '+repr(snapshot))
    process = getattr(controller, '_process', None)
    if process is not None and process.poll() is None:
        raise AssertionError('The launched worker handle still reports a live process.')
    # Read identities retained by the controller; never kill or adopt a reused
    # PID. AccessDenied is an evidence failure, not proof of process exit.
    for pid, birth in dict(getattr(controller, '_owned', {})).items():
        try:
            owned = psutil.Process(pid)
            if owned.create_time() == birth and owned.is_running():
                raise AssertionError('A remembered owned process is still alive: '+str(pid))
        except psutil.NoSuchProcess:
            pass
    manifest = Path(snapshot['manifest_path'])
    published = json.loads(manifest.read_text(encoding='utf-8'))
    if published != snapshot:
        raise AssertionError('The terminal supervisor snapshot differs from its persisted manifest.')
    return snapshot


def check_tk_callbacks(root):
    errors = getattr(root, '_verification_callback_errors', [])
    if errors:
        error, traceback = errors[0]
        raise error.with_traceback(traceback)


def wait_for(window, root, *, cancel_when_analyzing=False, evidence=None):
    started = time.monotonic()
    cancelled = False
    terminal_since = None
    previous = None
    if evidence is None:
        evidence = []
    while True:
        root.update()
        check_tk_callbacks(root)
        snapshot = window.presenter.poll()
        if snapshot is not None:
            observed = {key: snapshot.get(key) for key in
                        ('status', 'stage', 'cleanup_complete', 'cleanup_state', 'completed_analyses')}
            if observed != previous:
                evidence.append(dict(observed, elapsed_seconds=round(time.monotonic()-started, 3)))
                previous = observed
            if cancel_when_analyzing and not cancelled and snapshot.get('stage') == 'analyzing':
                assert snapshot['status'] not in TERMINAL, snapshot
                assert widget_state(window.cancel_button) == 'normal'
                window.cancel_button.invoke()
                check_tk_callbacks(root)
                assert window.presenter.cancel_requested is True
                cancelled = True
                evidence.append({'event': 'cancel_widget_invoked', 'observed_stage': 'analyzing',
                                 'elapsed_seconds': round(time.monotonic()-started, 3)})
            if snapshot['status'] in TERMINAL:
                if cancel_when_analyzing and not cancelled:
                    raise AssertionError('Real analysis stage was not observed before terminal state.')
                if not isinstance(snapshot.get('cleanup_complete'), bool):
                    raise AssertionError('The native gate requires the explicit cleanup_complete lifecycle contract.')
                if terminal_since is None:
                    terminal_since = time.monotonic()
                if snapshot['cleanup_complete']:
                    final = require_stopped(window.presenter.controller)
                    # Reapply the fresh terminal result to the actual widgets.
                    assert window.presenter.poll() == final
                    return final
                if time.monotonic()-terminal_since > 15:
                    raise AssertionError('Terminal job did not verify cleanup within the bounded cleanup wait.')
        if time.monotonic()-started > 610:
            window.presenter.cancel()
            raise AssertionError('Native-flow verification exceeded its bounded wait.')
        time.sleep(.025)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Native verification requires enabled Python assertions; do not use -O.')
    if not args.run:
        parser.error('Use --run through the guarded runner; no GUI/job was started.')
    if psutil.virtual_memory().available < 1536*1024**2:
        raise ValueError('Native verification requires 1536 MiB launch headroom.')
    folder = ROOT/'benchmarks/native-mix'/('evaluation-'+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    sources = [folder/'أغنية أولى.wav', folder/'second.wav']
    for path, carrier in zip(sources, (220, 252)):
        fixture(path, carrier)
    before = code_inventory()
    source_hashes = {str(path): digest(path) for path in sources}
    archive = folder/'frozen-code'
    archive.mkdir()
    import shutil
    for name in before:
        saved=archive/Path(name).relative_to(ROOT);saved.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(name, saved)
    if {name: digest(archive/Path(name).relative_to(ROOT)) for name in before} != before:
        raise ValueError('Frozen native-flow source archive changed before launch.')
    protocol = {'status': 'frozen_before_execution', 'code_hashes': before,
                'source_hashes': source_hashes, 'duration_seconds': 12.123,
                'runtime': {'python': sys.version, 'python_sha256': digest(sys.executable),
                            'packages': {dist.metadata['Name']: dist.version for dist in importlib.metadata.distributions()
                                         if dist.metadata['Name']}},
                'limitations': ['Hidden real Tk widgets; no screenshot, visual layout, manual dialog or external player verification.',
                                'Synthetic regular pulses; no musical-quality or genre/language understanding claim.',
                                'Cancellation exercises observed analysis and a new generation after verified cleanup; not all stages or persistent resume.']}
    save(folder/'protocol.json', protocol)
    record = {'status': 'running', 'protocol_sha256': digest(folder/'protocol.json'), 'cases': []}
    save(folder/'result.json', record)
    root = None
    window = None
    primary_error = None
    primary_traceback = None
    cleanup_errors = []
    controllers = []
    original_dialogs = None
    try:
        import tkinter as tk
        from djai import mix_gui
        root = tk.Tk()
        root.withdraw()
        root._verification_callback_errors = []
        root.report_callback_exception = lambda kind, error, traceback: root._verification_callback_errors.append((error, traceback))
        window = mix_gui.MixWindow(root)
        window.presenter.output_root = folder/'ui-jobs'
        opened = []
        window.presenter.opener = lambda path: opened.append(path)
        original_dialogs = (mix_gui.filedialog.askopenfilenames, mix_gui.filedialog.asksaveasfilename)
        # Substitute only the OS picker; actual widget callback/wiring executes.
        mix_gui.filedialog.askopenfilenames = lambda **kwargs: tuple(str(path) for path in sources)
        window.add_button.invoke()
        check_tk_callbacks(root)
        assert window.file_list.size() == 2
        assert window.presenter.paths == sources
        window.duration.set(str(protocol['duration_seconds']))
        window.generate_button.invoke()
        check_tk_callbacks(root)
        controllers.append(window.presenter.controller)
        assert widget_state(window.generate_button) == 'disabled'
        completion_trace = []
        complete = wait_for(window, root, evidence=completion_trace)
        assert complete['status'] == 'complete', complete
        assert widget_state(window.generate_button) == 'normal'
        assert widget_state(window.save_button) == 'normal'
        copy = folder/'exported mix.wav'
        mix_gui.filedialog.asksaveasfilename = lambda **kwargs: str(copy)
        window.save_button.invoke()
        check_tk_callbacks(root)
        assert copy.is_file() and digest(copy) == complete['output_sha256']
        window.open_button.invoke()
        check_tk_callbacks(root)
        assert opened == [complete['output_path']]
        record['cases'].append({'case': 'files_duration_generate_export', 'status': 'complete',
                                'supervisor': complete, 'export_path': str(copy), 'export_sha256': digest(copy),
                                'observations': completion_trace,
                                'external_open_boundary': 'captured path; player was not launched'})
        save(folder/'result.json', record)
        window.instructions.insert('1.0', 'make it amazing')
        window.generate_button.invoke()
        check_tk_callbacks(root)
        controllers.append(window.presenter.controller)
        unsupported_trace = []
        unsupported = wait_for(window, root, evidence=unsupported_trace)
        assert unsupported['status'] == 'unsupported', unsupported
        assert widget_state(window.save_button) == 'disabled'
        assert widget_state(window.open_button) == 'disabled'
        assert 'cannot interpret' in window.status.get()
        record['cases'].append({'case': 'unresolved_instruction', 'status': 'complete', 'supervisor': unsupported,
                                'observations': unsupported_trace})
        save(folder/'result.json', record)
        window.instructions.delete('1.0', 'end')
        window.generate_button.invoke()
        check_tk_callbacks(root)
        controllers.append(window.presenter.controller)
        cancellation_trace = []
        cancelled = wait_for(window, root, cancel_when_analyzing=True, evidence=cancellation_trace)
        assert cancelled['status'] == 'cancelled', cancelled
        assert widget_state(window.generate_button) == 'normal' and widget_state(window.save_button) == 'disabled'
        assert widget_state(window.open_button) == 'disabled'
        record['cases'].append({'case': 'cancel_observed_analysis', 'status': 'complete', 'supervisor': cancelled,
                                'observations': cancellation_trace})
        save(folder/'result.json', record)
        cancelled_controller = window.presenter.controller
        window.generate_button.invoke()
        check_tk_callbacks(root)
        controllers.append(window.presenter.controller)
        assert window.presenter.controller is not cancelled_controller
        assert widget_state(window.generate_button) == 'disabled'
        assert widget_state(window.save_button) == 'disabled'
        assert widget_state(window.open_button) == 'disabled'
        recovery_trace = []
        recovered = wait_for(window, root, evidence=recovery_trace)
        assert recovered['status'] == 'complete', recovered
        assert recovered['manifest_path'] != cancelled['manifest_path']
        assert require_stopped(cancelled_controller) == cancelled
        assert widget_state(window.generate_button) == 'normal'
        assert widget_state(window.save_button) == 'normal'
        assert digest(recovered['output_path']) == recovered['output_sha256']
        record['cases'].append({'case': 'generate_after_verified_cancellation', 'status': 'complete',
                                'supervisor': recovered, 'observations': recovery_trace,
                                'previous_cancelled_manifest': cancelled['manifest_path']})
        record.update(status='complete', tk_patchlevel=str(root.tk.call('info', 'patchlevel')))
    except BaseException as error:
        primary_error, primary_traceback = error, error.__traceback__
        record.update(status='failed', error=f'{type(error).__name__}: {error}')
    finally:
        # Cleanup or diagnostic failures must not replace the original failure.
        current = window.presenter.controller if window is not None else None
        if current is not None and all(current is not item for item in controllers):
            controllers.append(current)
        record['final_cleanup'] = []
        for controller in controllers:
            if controller is None:
                continue
            try:
                state = controller.snapshot()
                if state['status'] not in TERMINAL or state.get('cleanup_complete') is False:
                    controller.cancel()
                controller.join(timeout=6)
                if controller.snapshot().get('cleanup_complete') is False:
                    refresh = getattr(controller, 'refresh_cleanup', None)
                    if callable(refresh):
                        refresh()
                final = require_stopped(controller)
                record['final_cleanup'].append({'manifest_path': final['manifest_path'],
                                                'cleanup_complete': True, 'supervisor_thread_stopped': True,
                                                'remembered_owned_processes': [
                                                    {'pid': pid, 'creation_time': birth, 'same_identity_alive': False}
                                                    for pid, birth in dict(getattr(controller, '_owned', {})).items()]})
            except BaseException as error:
                cleanup_errors.append({'operation': 'controller_cleanup', 'error': f'{type(error).__name__}: {error}'})
                if primary_error is None:
                    primary_error, primary_traceback = error, error.__traceback__
        if root is not None:
            try:
                root.destroy()
            except BaseException as error:
                cleanup_errors.append({'operation': 'destroy_tk', 'error': f'{type(error).__name__}: {error}'})
                if primary_error is None:
                    primary_error, primary_traceback = error, error.__traceback__
        if original_dialogs is not None:
            try:
                mix_gui.filedialog.askopenfilenames, mix_gui.filedialog.asksaveasfilename = original_dialogs
            except BaseException as error:
                cleanup_errors.append({'operation': 'restore_dialogs', 'error': f'{type(error).__name__}: {error}'})
                if primary_error is None:
                    primary_error, primary_traceback = error, error.__traceback__
        try:
            assert code_inventory() == before
            assert {str(path): digest(path) for path in sources} == source_hashes
            assert {name: digest(archive/Path(name).relative_to(ROOT)) for name in before} == before
            if record['cases']:
                first = record['cases'][0]
                assert digest(first['export_path']) == first['export_sha256']
            for controller in controllers:
                if controller is not None:
                    result = controller.snapshot()
                    if result['status'] == 'complete':
                        assert digest(result['output_path']) == result['output_sha256']
            record['frozen_inputs_unchanged'] = True
        except BaseException as error:
            cleanup_errors.append({'operation': 'post_cleanup_integrity', 'error': f'{type(error).__name__}: {error}'})
            if primary_error is None:
                primary_error, primary_traceback = error, error.__traceback__
        if primary_error is not None:
            record.update(status='failed', error=f'{type(primary_error).__name__}: {primary_error}')
        if cleanup_errors:
            record['secondary_errors'] = cleanup_errors
        try:
            save(folder/'result.json', record)
        except BaseException as error:
            if primary_error is None:
                primary_error, primary_traceback = error, error.__traceback__
            try:
                print('Native result manifest could not be persisted: '+f'{type(error).__name__}: {error}', file=sys.stderr)
            except BaseException:
                pass
        try:
            print(folder/'result.json')
        except BaseException:
            if primary_error is None:
                raise
    if primary_error is not None:
        raise primary_error.with_traceback(primary_traceback)


if __name__ == '__main__':
    main()
