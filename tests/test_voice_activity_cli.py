from pathlib import Path


def test_voice_activity_dispatch_uses_guarded_dedicated_worker(monkeypatch, capsys):
    from djai.cli import main
    import djai.jobs as jobs
    calls = []
    def run(source, output, **options):
        calls.append((source, output, options))
        return {'result_path': 'voice-activity.json', 'status': 'complete',
                'evidence_kind': 'dedicated_voice_activity', 'frame_count': 71,
                'smoothed_max': .5, 'author_threshold_pass_frames': 0,
                'resources': {}, 'limitations': ['Synthetic dispatch test only.']}
    monkeypatch.setattr(jobs, 'run_worker', run)
    assert main(['voice-activity', 'input.wav', '--output', 'out', '--timeout-seconds', '42']) == 0
    assert calls == [(Path('input.wav'), Path('out'), {
        'module': 'djai.veracity_activity_worker', 'result_name': 'voice-activity.json',
        'parameters': {}, 'timeout_seconds': 42., 'memory_mib': 3072})]
    assert 'dedicated_voice_activity' in capsys.readouterr().out


def test_analyze_explicit_voice_option_runs_one_separate_branch(monkeypatch, tmp_path):
    from djai.cli import main
    import djai.engine as engine
    import djai.jobs as jobs
    import djai.optional_branches as optional
    calls = []
    report = {'processing': {'elapsed_seconds': 0, 'status': 'complete'},
              'analysis': {'rhythm': {'bpm': None}}}
    def analyze(source, **options):
        assert not options.get('voice_activity')  # CLI owns its optional stage.
        return report
    class Branches:
        def __init__(self, value):
            self.report = value
        def run(self, name, argument, producer):
            calls.append((name, argument))
            return producer()
        def finish(self):
            return self.report
    def run(source, output, **options):
        calls.append(options)
        return {'status': 'complete'}
    monkeypatch.setattr(engine, 'analyze', analyze)
    monkeypatch.setattr(engine, 'save_report', lambda *args: tmp_path)
    monkeypatch.setattr(optional, 'OptionalBranches', Branches)
    monkeypatch.setattr(jobs, 'run_worker', run)
    assert main(['analyze', 'input.wav', '--output', str(tmp_path), '--voice-activity']) == 0
    assert calls == [('Dedicated voice activity', 'dedicated_voice_activity'), {
        'module': 'djai.veracity_activity_worker', 'result_name': 'voice-activity.json',
        'parameters': {}, 'timeout_seconds': 600, 'memory_mib': 3072}]
