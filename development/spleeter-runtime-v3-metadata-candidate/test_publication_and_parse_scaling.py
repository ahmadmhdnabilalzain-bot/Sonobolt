"""Causal tests for two observed candidate boundaries, original23 untouched.

Import only the original stdlib/pytest fixture by explicit file path. Actual
copy/tree/hash/publication operations remain in the candidate; no package,
runtime, interpreter, process or numerical boundary is fabricated or launched.
"""
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest


_PATH=Path(__file__).with_name('test_clone_candidate.py')
assert hashlib.sha256(_PATH.read_bytes()).hexdigest()=='9468bdf8b0eafa680422dc0510296ac3acb1f6e1cb32f6d4635497bc3d803ebe'
_SPEC=importlib.util.spec_from_file_location('_frozen_v3_clone_physical_fixture',_PATH)
_FIXTURE=importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_FIXTURE)
case=_FIXTURE.case


class ReceiptWriteInterrupted(RuntimeError):
    pass


@pytest.mark.parametrize('failed_journal',[False,True])
def test_created_complete_receipt_retracted_when_writer_raises_before_return(case,monkeypatch,failed_journal):
    subject,_,before=case
    original=subject.save_new
    observed=[]
    def interrupted(path,value):
        if path.name=='clone-failure.json' and failed_journal:
            raise OSError('secondary journal failure')
        result=original(path,value)
        if path.name=='clone-receipt.json':
            assert path.exists()
            assert json.loads(path.read_bytes())['status']=='copied_not_sealed_not_inference_verified'
            observed.append(result)
            raise ReceiptWriteInterrupted('primary receipt write interrupted after creation')
        return result
    monkeypatch.setattr(subject,'save_new',interrupted)
    with pytest.raises(ReceiptWriteInterrupted,match='primary receipt write interrupted'):
        subject.clone_runtime()
    assert len(observed)==1
    # A failed callback cannot leave an advertised complete clone. This check
    # occurs after the actual source/copy/receipt path reached the observer.
    assert not (subject.OUTPUT/'clone-receipt.json').exists()
    assert not (subject.DESTINATION/'runtime-manifest.json').exists()
    assert subject.DESTINATION.is_dir()  # partial runtime is retained
    _FIXTURE.unchanged(subject,before)


def test_whole_authority_parse_count_is_constant_as_actual_copy_members_grow(case,monkeypatch):
    subject,manifest,_=case
    for number in range(64):
        path=subject.SOURCE/'lib'/('extra-fixture-'+str(number)+'.dat')
        path.write_bytes(('bounded fixture '+str(number)).encode())
        manifest['files'][path.relative_to(subject.SOURCE).as_posix()]=_FIXTURE.file_row(path)
    raw=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
    (subject.SOURCE/'runtime-manifest.json').write_bytes(raw)
    subject.MANIFEST={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
    subject.SOURCE_FILES_COUNT=len(manifest['files'])
    before={p.relative_to(subject.SOURCE).as_posix():_FIXTURE.file_row(p)
            for p in subject.SOURCE.rglob('*') if p.is_file()}
    original=subject.json.loads
    full_authority_reads=[]
    def observed(value,*args,**kwargs):
        # This inspects only the actual argument. It neither parses a second
        # copy nor changes the JSON implementation/result/authority bytes.
        if isinstance(value,(bytes,bytearray)):
            markers=(b'"originals":',b'"expected":',b'"source_files":',b'"release_json":')
        elif isinstance(value,str):
            markers=('"originals":','"expected":','"source_files":','"release_json":')
        else:markers=()
        if markers and all(marker in value for marker in markers):
            full_authority_reads.append(len(value))
        return original(value,*args,**kwargs)
    monkeypatch.setattr(subject.json,'loads',observed)
    receipt=subject.clone_runtime()
    assert len(receipt['files'])==len(manifest['files'])+1
    assert (subject.DESTINATION/'lib/extra-fixture-63.dat').read_bytes()==b'bounded fixture 63'
    assert receipt['files']==_FIXTURE.expected_members(subject,manifest)
    _FIXTURE.unchanged(subject,before)
    assert full_authority_reads  # observer reached the actual private authority
    # The finite number of pre/final authority audits can parse full buffers;
    # file-count-sized copy loops must pass independent small rows instead.
    assert len(full_authority_reads)<=12, full_authority_reads
