"""Native local customer interface for the bounded automatic-mix pilot."""
from __future__ import annotations

import math
import os
from pathlib import Path
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .audio import ROOT, EXTENSIONS
from .cache import file_hash
from .mix_controller import MixController, TERMINAL


def describe_status(snapshot, track_count):
    status = snapshot.get('status', 'queued')
    if status in TERMINAL and snapshot.get('cleanup_complete') is not True:
        return 'Mix generation stopped; process cleanup is not yet verified. Use Cancel to retry cleanup.'
    if status == 'complete':
        return 'Your mix is ready. Open it or save a copy.'
    if status == 'cancelled':
        return 'Mix generation cancelled. Your original songs are unchanged.'
    if status in {'failed', 'unsupported', 'infeasible'}:
        reason = snapshot.get('planning_reason')
        error = snapshot.get('persistence_error') or snapshot.get('error') or snapshot.get('worker_error')
        if not reason and isinstance(error, dict):
            reason = error.get('message')
        if status == 'unsupported' and reason in (
                'Natural instrumental entry, physical bar geometry and full vocal-tail authority remain unqualified; playable output is refused.',
                'Natural physical bars, instrumental residual quality, complete dry/wet vocal occupancy and safe content feasibility have no admitted independent policy.'):
            return ('Automatic mixing with generated instrumental intros and vocal protection '
                    'is not available in this build yet. No mix was created. '
                    'Your original songs are unchanged.')
        if status == 'unsupported' and reason == 'Vocal tail authority is unknown; no prepared output accepted.':
            return ('DJAI could not determine where the singing and its reverb end, '
                    'so it could not protect the transition from overlapping vocals. '
                    'No mix was created. Your original songs are unchanged.')
        if reason == 'unresolved_instruction_syntax':
            reason = ('This pilot cannot interpret these optional instructions. '
                      'You can leave them blank or use "keep upload order".')
        label = {'failed': 'Mix generation stopped', 'unsupported': 'This request needs additional music support',
                 'infeasible': 'The requested duration cannot fit this mix'}[status]
        return label+(': '+str(reason) if reason else '.')
    stage = snapshot.get('stage', 'queued')
    if stage == 'analyzing':
        completed = snapshot.get('completed_analyses', 0)
        return f'Understanding your songs: {completed} of {track_count} analyzed.'
    return {'queued': 'Preparing to create your mix...', 'preparing': 'Checking your songs...',
            'planning': 'Choosing passages and transitions...', 'rendering': 'Mixing your songs...',
            'stopping': 'Stopping mix generation...'}.get(stage, 'Creating your mix...')


def validate_form(paths, duration_text, instructions):
    if not 2 <= len(paths) <= 20:
        raise ValueError('Choose 2-20 songs to create a mix.')
    try:
        duration = float(duration_text)
    except (TypeError, ValueError) as error:
        raise ValueError('Enter the total duration as positive seconds, up to 1200.') from error
    if not math.isfinite(duration) or not 0 < duration <= 1200 or round(duration*44100) < 2:
        raise ValueError('Enter the total duration as positive seconds, up to 1200.')
    if not isinstance(instructions, str) or len(instructions) > 8192:
        raise ValueError('Optional instructions may contain at most 8192 characters.')
    try:
        instructions.encode('utf-8')
    except UnicodeEncodeError as error:
        raise ValueError('Optional instructions must contain valid Unicode text.') from error
    return duration, instructions if instructions else None


class MixPresenter:
    """Pure view/controller wiring, independently testable without a Tk window."""
    def __init__(self, view, *, output_root=ROOT/'outputs', controller_factory=MixController, opener=None):
        self.view = view
        self.output_root = Path(output_root)
        self.controller_factory = controller_factory
        self.opener = opener if opener is not None else getattr(os, 'startfile', None)
        self.paths = []
        self.controller = None
        self.last_result = None
        self.cancel_requested = False

    def running(self):
        if self.controller is None:
            return False
        result = self.controller.snapshot()
        return result['status'] not in TERMINAL or result.get('cleanup_complete') is not True

    def add_files(self, paths):
        if self.running():
            self.view.show_error('Wait for this mix to finish or cancel it before changing songs.')
            return False
        proposed = list(self.paths)
        for value in paths:
            path = Path(value).resolve()
            if path not in proposed:
                proposed.append(path)
        if len(proposed) > 20:
            self.view.show_error('This pilot supports up to 20 songs. Remove songs before adding more.')
            return False
        self.paths = proposed
        self.view.set_tracks(self.paths)
        return True

    def remove_files(self, indices):
        if self.running():
            self.view.show_error('Wait for this mix to finish or cancel it before changing songs.')
            return False
        remove = set(indices)
        self.paths = [path for index, path in enumerate(self.paths) if index not in remove]
        self.view.set_tracks(self.paths)
        return True

    def generate(self):
        if self.running():
            self.view.show_error('A mix is already running.')
            return False
        try:
            duration, instructions = validate_form(self.paths, self.view.get_duration(), self.view.get_instructions())
            controller = self.controller_factory(list(self.paths), duration_seconds=duration,
                                                 instructions=instructions, output_root=self.output_root)
            self.controller = controller
            self.last_result = None
            self.cancel_requested = False
            self.view.set_outputs(False)
            self.view.set_busy(True)
            self.view.set_state('Preparing to create your mix...', controller.snapshot())
            controller.start()
            return True
        except (OSError, ValueError, RuntimeError, MemoryError) as error:
            self.controller = None
            self.view.set_busy(False)
            self.view.show_error(str(error))
            return False

    def cancel(self):
        if self.running():
            self.cancel_requested = True
            self.controller.cancel()
            self.view.set_state('Stopping the mix...')

    def poll(self):
        if self.controller is None:
            return None
        result = self.controller.snapshot()
        if result['status'] in TERMINAL and result.get('cleanup_complete') is False:
            refresh = getattr(self.controller, 'refresh_cleanup', None)
            if callable(refresh):
                refresh()
                result = self.controller.snapshot()
        if result['status'] in TERMINAL and result == self.last_result:
            return result
        message = ('Stopping the mix...' if self.cancel_requested and result['status'] not in TERMINAL
                   else describe_status(result, len(self.paths)))
        self.view.set_state(message, result)
        if result['status'] in TERMINAL:
            self.last_result = result
            cleanup_verified = result.get('cleanup_complete') is True
            self.view.set_busy(not cleanup_verified)
            self.view.set_outputs(result['status'] == 'complete' and cleanup_verified)
        return result

    def _verified_output(self):
        if (self.last_result is None or self.last_result.get('status') != 'complete'
                or self.last_result.get('cleanup_complete') is not True):
            raise ValueError('A completed mix is needed before opening or saving audio.')
        result = self.last_result
        path = Path(result['output_path']).resolve()
        folder = Path(result['output_directory']).resolve()
        if not path.is_relative_to(folder/'worker') or path.name != 'mix.wav' or not path.is_file():
            raise ValueError('The saved mix is missing or outside its original output folder.')
        if file_hash(path) != result['output_sha256']:
            raise ValueError('The saved mix changed after generation. Create a new mix.')
        return path

    def open_mix(self):
        try:
            path = self._verified_output()
            if self.opener is None:
                raise ValueError('Opening audio from this interface requires the Windows desktop.')
            self.opener(str(path))
            return True
        except (OSError, ValueError) as error:
            self.view.show_error(str(error))
            return False

    def save_mix(self, destination):
        created = False
        target = Path(destination).resolve()
        try:
            source = self._verified_output()
            if target in self.paths or target == source:
                raise ValueError('Choose a new destination so the original songs and generated mix stay intact.')
            with source.open('rb') as incoming:
                with target.open('xb') as out:
                    created = True
                    shutil.copyfileobj(incoming, out, 1024*1024)
                    out.flush()
                    os.fsync(out.fileno())
            identity = self.last_result['output_sha256']
            if file_hash(source) != identity or file_hash(target) != identity:
                raise ValueError('Audio changed while its copy was being saved.')
            self.view.set_state('Mix copy saved: '+str(target), self.last_result)
            return True
        except (OSError, ValueError) as error:
            if created and target.is_file():
                try:
                    target.unlink()
                except OSError as cleanup_error:
                    self.view.show_error(str(error)+' A partial copy remains at '+str(target)+
                                         ': '+str(cleanup_error))
                    return False
            self.view.show_error(str(error))
            return False


class MixWindow:
    def __init__(self, root):
        self.root = root
        self.root.title('DJAI — create a mix')
        self.root.geometry('780x650')
        self.root.minsize(620, 550)
        self.presenter = MixPresenter(self)
        self.closing = False
        self.duration = tk.StringVar(value='600')
        self.status = tk.StringVar(value='Choose your songs and the total duration.')
        self.resources = tk.StringVar(value='')
        self.frame = ttk.Frame(root, padding=18)
        self.frame.pack(fill='both', expand=True)
        ttk.Label(self.frame, text='Create your DJ mix', font=('Segoe UI', 19, 'bold')).pack(anchor='w')
        ttk.Label(self.frame, text='Choose songs, set the total duration, and Generate.').pack(anchor='w', pady=(4, 14))
        file_controls = ttk.Frame(self.frame)
        file_controls.pack(fill='x')
        self.add_button = ttk.Button(file_controls, text='Add songs', command=self.choose_files)
        self.add_button.pack(side='left')
        self.remove_button = ttk.Button(file_controls, text='Remove selected', command=self.remove_selected)
        self.remove_button.pack(side='left', padx=8)
        self.file_list = tk.Listbox(self.frame, selectmode='extended', height=8, font=('Segoe UI', 10))
        self.file_list.pack(fill='both', expand=True, pady=(8, 14))
        duration_row = ttk.Frame(self.frame)
        duration_row.pack(fill='x')
        ttk.Label(duration_row, text='Total mix duration (seconds)').pack(side='left')
        self.duration_entry = ttk.Entry(duration_row, textvariable=self.duration, width=14)
        self.duration_entry.pack(side='left', padx=10)
        ttk.Label(self.frame, text='Optional instructions').pack(anchor='w', pady=(14, 5))
        self.instructions = tk.Text(self.frame, height=3, wrap='word', font=('Segoe UI', 11))
        self.instructions.pack(fill='x')
        controls = ttk.Frame(self.frame)
        controls.pack(fill='x', pady=15)
        self.generate_button = ttk.Button(controls, text='Generate mix', command=self.presenter.generate)
        self.generate_button.pack(side='left')
        self.cancel_button = ttk.Button(controls, text='Cancel', command=self.presenter.cancel, state='disabled')
        self.cancel_button.pack(side='left', padx=8)
        self.open_button = ttk.Button(controls, text='Open mix', command=self.presenter.open_mix, state='disabled')
        self.open_button.pack(side='left', padx=(15, 8))
        self.save_button = ttk.Button(controls, text='Save mix as...', command=self.save_copy, state='disabled')
        self.save_button.pack(side='left')
        self.progress = ttk.Progressbar(self.frame, mode='indeterminate')
        self.progress.pack(fill='x', pady=(0, 10))
        ttk.Label(self.frame, textvariable=self.status, wraplength=720).pack(anchor='w')
        ttk.Label(self.frame, textvariable=self.resources).pack(anchor='w', pady=(5, 10))
        ttk.Label(self.frame, text='Local technical pilot: 2-20 songs, up to 20 minutes of output.\n'
                  'Generation stops after 10 minutes or if memory is insufficient. Artistic quality is still being developed.',
                  wraplength=720).pack(anchor='w')
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(150, self.tick)

    def get_duration(self):
        return self.duration.get()

    def get_instructions(self):
        return self.instructions.get('1.0', 'end-1c')

    def set_tracks(self, paths):
        self.file_list.delete(0, 'end')
        for path in paths:
            self.file_list.insert('end', path.name)

    def set_busy(self, value):
        state = 'disabled' if value else 'normal'
        for widget in (self.add_button, self.remove_button, self.duration_entry,
                       self.instructions, self.generate_button, self.file_list):
            widget.configure(state=state)
        self.cancel_button.configure(state='normal' if value else 'disabled')
        if value:
            self.progress.start(12)
        else:
            self.progress.stop()

    def set_outputs(self, value):
        for widget in (self.open_button, self.save_button):
            widget.configure(state='normal' if value else 'disabled')

    def show_error(self, message):
        self.status.set(message)

    def set_state(self, message, snapshot=None):
        self.status.set(message)
        resource = snapshot.get('resources', {}) if isinstance(snapshot, dict) else {}
        elapsed = resource.get('elapsed_seconds')
        self.resources.set(f'Elapsed: {elapsed:.1f} seconds' if isinstance(elapsed, (int, float)) else '')

    def choose_files(self):
        paths = filedialog.askopenfilenames(parent=self.root, title='Choose songs',
            filetypes=[('Audio files', ' '.join('*'+extension for extension in sorted(EXTENSIONS))), ('All files', '*.*')])
        if paths:
            self.presenter.add_files(paths)

    def remove_selected(self):
        self.presenter.remove_files(self.file_list.curselection())

    def save_copy(self):
        destination = filedialog.asksaveasfilename(parent=self.root, title='Save your mix',
            defaultextension='.wav', initialfile='DJAI mix.wav', filetypes=[('WAV audio', '*.wav')])
        if destination:
            self.presenter.save_mix(destination)

    def tick(self):
        self.presenter.poll()
        if self.closing and not self.presenter.running():
            self.root.destroy()
            return
        self.root.after(150, self.tick)

    def close(self):
        if self.presenter.running():
            self.closing = True
            self.presenter.cancel()
            # Keep Cancel accessible if the initial cleanup attempt fails.
        else:
            self.root.destroy()


def main():
    root = tk.Tk()
    try:
        MixWindow(root)
        root.mainloop()
        return 0
    except Exception as error:
        messagebox.showerror('DJAI could not open', str(error), parent=root)
        root.destroy()
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
