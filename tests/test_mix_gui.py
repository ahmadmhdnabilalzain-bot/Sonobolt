"""Headless presenter checks: no visible Tk windows, models or audio workers."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


@pytest.fixture
def module(monkeypatch):
    for name in ('mix_controller', 'mix_gui'):
        path = Path(__file__).resolve().parents[1]/'src/djai'/(name+'.py')
        spec = importlib.util.spec_from_file_location('djai.'+name, path)
        instance = importlib.util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, 'djai.'+name, instance)
        spec.loader.exec_module(instance)
    return instance


class View:
    def __init__(self):
        self.duration = '60'
        self.instructions = ''
        self.tracks = []
        self.errors = []
        self.states = []
        self.busy = False
        self.outputs = False
    def get_duration(self): return self.duration
    def get_instructions(self): return self.instructions
    def set_tracks(self, values): self.tracks = values
    def set_busy(self, value): self.busy = value
    def set_outputs(self, value): self.outputs = value
    def show_error(self, message): self.errors.append(message)
    def set_state(self, message, snapshot=None): self.states.append((message, snapshot))


class Controller:
    calls = []
    def __init__(self, paths, **kwargs):
        self.__class__.calls.append((paths, kwargs))
        self.value = {'status': 'queued', 'stage': 'queued'}
        self.cancelled = False
    def start(self): self.value = {'status': 'running', 'stage': 'analyzing', 'completed_analyses': 1}
    def cancel(self): self.cancelled = True
    def snapshot(self): return self.value.copy()


def test_files_duration_and_exact_optional_text_start_without_cues(module, tmp_path):
    Controller.calls = []
    view = View()
    view.instructions = '  بعد الكورس الثاني\nKeep this phrase.  '
    presenter = module.MixPresenter(view, output_root=tmp_path/'out', controller_factory=Controller)
    presenter.add_files([tmp_path/'أ.wav', tmp_path/'b.mp3'])
    assert presenter.generate()
    assert view.busy and not view.outputs
    paths, kwargs = Controller.calls[0]
    assert paths == [tmp_path/'أ.wav', tmp_path/'b.mp3']
    assert kwargs == {'duration_seconds': 60.0, 'instructions': view.instructions, 'output_root': tmp_path/'out'}
    presenter.poll()
    assert '1 of 2' in view.states[-1][0]


def test_file_collection_preserves_order_deduplicates_and_enforces_max(module, tmp_path):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'b.wav', tmp_path/'a.wav', tmp_path/'b.wav'])
    assert presenter.paths == [tmp_path/'b.wav', tmp_path/'a.wav']
    presenter.remove_files([0])
    assert presenter.paths == [tmp_path/'a.wav']
    assert not presenter.add_files([tmp_path/f'{i}.wav' for i in range(20)])
    assert presenter.paths == [tmp_path/'a.wav']
    assert '20' in view.errors[-1]


@pytest.mark.parametrize('duration', ['nan', 'inf', '-1', '0', '1201', '.000001', 'one minute'])
def test_invalid_duration_never_starts_a_job(module, tmp_path, duration):
    Controller.calls = []
    view = View();view.duration = duration
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    assert not presenter.generate()
    assert not Controller.calls
    assert view.errors and not view.busy


def test_unfinished_controller_cannot_start_second_job_or_edit_sources(module, tmp_path):
    Controller.calls = []
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    presenter.generate()
    assert not presenter.generate()
    assert not presenter.add_files([tmp_path/'c.wav'])
    assert not presenter.remove_files([0])
    assert len(Controller.calls) == 1


def test_cancel_changes_status_then_reports_terminal_without_success(module, tmp_path):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav']);presenter.generate()
    presenter.cancel()
    assert presenter.controller.cancelled
    presenter.poll()
    assert 'Stopping' in view.states[-1][0]
    presenter.controller.value = {'status': 'cancelled', 'stage': 'cancelled', 'cleanup_complete': True}
    presenter.poll()
    assert not view.busy and not view.outputs
    assert 'cancelled' in view.states[-1][0].lower()


@pytest.mark.parametrize('status', ['unsupported', 'infeasible', 'failed'])
def test_noncomplete_outcomes_disable_output_actions(module, tmp_path, status):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav']);presenter.generate()
    presenter.controller.value = {'status': status, 'stage': status,
                                  'cleanup_complete': True,
                                  'planning_reason': 'Requested chorus timing is unavailable.'}
    presenter.poll()
    assert not view.busy and not view.outputs
    assert 'chorus' in view.states[-1][0]
    assert not presenter.open_mix()


def test_optional_instruction_limit_matches_core_request(module, tmp_path):
    Controller.calls = []
    view = View();view.instructions = 'ع'*8193
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    assert not presenter.generate()
    assert not Controller.calls
    assert '8192' in view.errors[-1]


def test_failed_thread_start_does_not_lock_retry_or_close(module, tmp_path):
    class FailedController(Controller):
        def start(self): raise RuntimeError('No thread resources')
    view = View()
    presenter = module.MixPresenter(view, controller_factory=FailedController)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    assert not presenter.generate()
    assert not presenter.running()
    assert not view.busy
    assert presenter.remove_files([0])
    assert 'No thread resources' in view.errors[-1]


def test_disappearing_source_does_not_leave_empty_saved_copy(module, tmp_path, monkeypatch):
    view = View()
    presenter = module.MixPresenter(view)
    presenter.last_result = {'status': 'complete', 'output_sha256': '0'*64}
    monkeypatch.setattr(presenter, '_verified_output', lambda: tmp_path/'disappeared.wav')
    destination = tmp_path/'new-copy.wav'
    assert not presenter.save_mix(destination)
    assert not destination.exists()


def test_unresolved_instruction_reason_is_readable_customer_language(module):
    message = module.describe_status({'status': 'unsupported', 'cleanup_complete': True,
        'planning_reason': 'unresolved_instruction_syntax'}, 2)
    assert 'unresolved_instruction_syntax' not in message
    assert 'instructions' in message.lower()


def test_completed_poll_does_not_erase_save_feedback_or_errors(module, tmp_path):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav']);presenter.generate()
    presenter.controller.value = {'status': 'complete', 'stage': 'complete', 'cleanup_complete': True}
    presenter.poll()
    view.set_state('Choose a new destination; this file already exists.')
    presenter.poll()
    assert view.states[-1][0] == 'Choose a new destination; this file already exists.'


def test_partial_copy_cleanup_failure_is_reported_without_callback_exception(module, tmp_path, monkeypatch):
    view = View()
    presenter = module.MixPresenter(view)
    source, target = tmp_path/'mix.wav', tmp_path/'partial.wav'
    source.write_bytes(b'original completed mix')
    presenter.last_result = {'status': 'complete', 'output_sha256': module.file_hash(source)}
    monkeypatch.setattr(presenter, '_verified_output', lambda: source)
    def copy_error(*args, **kwargs):
        raise OSError('Copy could not finish')
    def cleanup_error(path, *args, **kwargs):
        raise PermissionError('Destination is locked')
    monkeypatch.setattr(module.shutil, 'copyfileobj', copy_error)
    monkeypatch.setattr(Path, 'unlink', cleanup_error)
    assert not presenter.save_mix(target)
    assert target.exists()
    assert 'partial' in view.errors[-1].lower()
    assert str(target) in view.errors[-1]


def test_failed_cleanup_keeps_generate_and_close_busy_until_owned_exit(module, tmp_path):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav']);presenter.generate()
    presenter.controller.value = {'status': 'failed', 'stage': 'failed', 'cleanup_complete': False}
    presenter.poll()
    assert presenter.running() and view.busy and not view.outputs
    assert not presenter.generate()
    presenter.cancel()
    assert presenter.controller.cancelled
    presenter.controller.value['cleanup_complete'] = True
    presenter.poll()
    assert not presenter.running() and not view.busy


def test_poll_refreshes_owned_exit_without_changing_failed_outcome(module, tmp_path):
    class RefreshController(Controller):
        def refresh_cleanup(self):
            self.value['cleanup_complete'] = True
    view = View()
    presenter = module.MixPresenter(view, controller_factory=RefreshController)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav']);presenter.generate()
    presenter.controller.value = {'status': 'failed', 'stage': 'failed', 'cleanup_complete': False}
    presenter.poll()
    assert not presenter.running() and not view.busy
    assert presenter.last_result['status'] == 'failed'


def test_manifest_persistence_failure_is_visible_in_status(module):
    message = module.describe_status({'status': 'failed', 'cleanup_complete': True,
        'persistence_error': {'message': 'Supervisor manifest is unwritable'}}, 2)
    assert 'manifest is unwritable' in message


def test_actual_window_close_keeps_failed_cleanup_retry_visible_and_accessible(module, tmp_path):
    class RetryController(Controller):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.cancels = 0
        def cancel(self):
            self.cancels += 1
            if self.cancels == 1:
                self.value = {'status': 'failed', 'stage': 'failed', 'cleanup_complete': False,
                              'cleanup_error': {'message': 'Observed child is still alive'}}
            else:
                self.value['cleanup_complete'] = True
        def refresh_cleanup(self): return self.value.get('cleanup_complete') is True

    class Root:
        def __init__(self): self.visible = True; self.destroyed = False; self.scheduled = []
        def withdraw(self): self.visible = False
        def deiconify(self): self.visible = True
        def destroy(self): self.destroyed = True
        def after(self, delay, callback): self.scheduled.append((delay, callback))

    view = View()
    presenter = module.MixPresenter(view, controller_factory=RetryController)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    assert presenter.generate()
    root = Root()
    # Invoke the actual window methods without constructing widgets or Tk.
    window = SimpleNamespace(root=root, presenter=presenter, closing=False)
    window.tick = lambda: module.MixWindow.tick(window)
    module.MixWindow.close(window)
    module.MixWindow.tick(window)
    assert not root.destroyed and root.visible, 'Cleanup failure must leave the Cancel retry accessible.'
    assert view.busy and not view.outputs and presenter.running()
    assert 'retry' in view.states[-1][0].lower()
    assert presenter.controller.cancels == 1
    presenter.cancel()  # Represents the still-accessible Cancel button command.
    assert presenter.controller.cancels == 2
    module.MixWindow.tick(window)
    assert root.destroyed and not presenter.running()
    assert presenter.last_result['status'] == 'failed'


@pytest.mark.parametrize('kind, cleanup', [
    ('missing', None), ('null', None), ('integer_zero', 0), ('integer_one', 1),
    ('string', 'true'), ('list', []), ('object', {}),
])
def test_output_controls_require_explicit_true_cleanup_evidence(module, tmp_path, kind, cleanup):
    view = View()
    presenter = module.MixPresenter(view, controller_factory=Controller)
    presenter.add_files([tmp_path/'a.wav', tmp_path/'b.wav'])
    assert presenter.generate()
    output = tmp_path/'owned'/'worker'/'render'/'mix.wav'
    output.parent.mkdir(parents=True)
    output.write_bytes(b'completed output identity fixture')
    result = {'status': 'complete', 'stage': 'complete', 'output_directory': str(tmp_path/'owned'),
              'output_path': str(output), 'output_sha256': module.file_hash(output)}
    if kind != 'missing':
        result['cleanup_complete'] = cleanup
    presenter.controller.value = result
    presenter.poll()
    assert not view.outputs, 'Missing or non-Boolean cleanup evidence must never enable output actions.'
    with pytest.raises(ValueError, match='completed|cleanup|verified'):
        presenter._verified_output()
