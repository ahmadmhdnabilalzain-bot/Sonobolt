"""No subprocess: fixed dispatcher and genuine script __main__ via runpy.

The script delegation fixture substitutes only its sibling dispatcher, recording
the exact argv; this is not a model or bound-request execution proof.
"""
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys

import pytest

SPEC = importlib.util.spec_from_file_location('_spleeter_main_red',
    Path(__file__).with_name('isolated_main.py'))
subject = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(subject)


def test_fixed_dispatcher_calls_default_bound_entry_once_with_original_hash(tmp_path,monkeypatch):
    path = tmp_path/'original-request.json'; path.write_bytes(b'{}')
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    calls = []; result = {'status':'explicit-entry-spy'}
    def entry(request,expected): calls.append((Path(request),expected)); return result
    monkeypatch.setattr(subject._ENTRY,'run_bound_request',entry)
    assert subject.main(['--request-sha256',digest,str(path)]) is result
    assert calls == [(path,digest)]


def test_default_dispatcher_uses_process_argv_without_mutating_it(tmp_path,monkeypatch):
    path = tmp_path/'request with spaces.json'; path.write_bytes(b'{}')
    argv = ['isolated_worker.py','--request-sha256','a'*64,str(path)]
    monkeypatch.setattr(sys,'argv',argv)
    calls = []
    monkeypatch.setattr(subject._ENTRY,'run_bound_request',lambda p,s:calls.append((Path(p),s)))
    subject.main()
    assert calls == [(path,'a'*64)] and sys.argv == argv


@pytest.mark.parametrize('argv',[[],['request.json'],['--request-sha256','a'*64],
    ['--request-sha256','A'*64,'request.json'],['--request-sha256','broken','request.json'],
    ['--request-sha256','a'*64,'request.json','--module','arbitrary'],
    ['--request-sha256','a'*64,'--request-sha256','b'*64,'request.json'],
    ['--request-sha','a'*64,'request.json'],[False,'a'*64,'request.json']])
def test_invalid_or_duplicate_dispatch_controls_never_reach_bound_entry(monkeypatch,argv):
    def forbidden(*args,**kwargs): pytest.fail('Invalid argv reached the bound entry')
    monkeypatch.setattr(subject._ENTRY,'run_bound_request',forbidden)
    with pytest.raises((ValueError,SystemExit)): subject.main(argv)


def test_genuine_worker_main_delegates_to_sibling_dispatcher_without_process_launch(tmp_path,monkeypatch):
    directory = Path(__file__).parent
    for name in ['isolated_worker.py','runtime_candidate.py','external_contract.py']:
        (tmp_path/name).write_bytes((directory/name).read_bytes())
    receipt = tmp_path/'dispatch-observed.json'
    spy = ('import json,sys\nfrom pathlib import Path\n'
           'def main(argv=None):\n'
           '    supplied=sys.argv[1:] if argv is None else argv\n'
           '    Path('+repr(str(receipt))+').write_text(json.dumps(supplied))\n')
    (tmp_path/'isolated_main.py').write_text(spy,encoding='utf-8')
    request = tmp_path/'request.json'; request.write_bytes(b'{}')
    argv = [str(tmp_path/'isolated_worker.py'),'--request-sha256','a'*64,str(request)]
    monkeypatch.setattr(sys,'argv',argv)
    runpy.run_path(str(tmp_path/'isolated_worker.py'),run_name='__main__')
    assert receipt.exists(),'The actual script main never reached its dispatcher.'
    assert json.loads(receipt.read_text()) == argv[1:]
