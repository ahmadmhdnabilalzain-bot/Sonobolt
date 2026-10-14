"""Explicit new byte admission of immutable historical inputs; no old live continuity."""
import argparse
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType

ROOT=Path('/workspaces/djai-engine')
HERE=ROOT/'development/constrained-coherent-grid-local-tempo-candidate'
INPUT_REFERENCE={
 'path':'/workspaces/djai-engine/.runtime/temp/pytest-of-vscode/pytest-291/test_actual_two_originals_shar0/outputs/ui-job-d5688f1f1036401090efae9003635084/worker/local-tempo-7058d3a87e214365a71473233f2ee30f/clock-inputs.json',
 'bytes':194616,'sha256':'d5d313bf0fab69a98a64847a384ac04d8ef4a1aeec5f41a4f78d084c63eb9c60'}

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


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze-bytes',type=int,required=True)
    parser.add_argument('--freeze-sha256',required=True)
    parser.add_argument('--freeze-name',choices=['SOURCE-FREEZE.json'],required=True)
    parser.add_argument('--output',required=True)
    parser.add_argument('--historical-byte-admission',choices=['original194616-d5d-no-live-continuity'],required=True)
    args=parser.parse_args()
    if sys.platform!='linux' or Path.cwd()!=ROOT or Path(__file__)!=HERE/'publish_historical_models.py':
        raise ValueError('This experiment runs only in the admitted existing cloud workspace.')
    freeze_ref={'path':str(HERE/args.freeze_name),'bytes':args.freeze_bytes,'sha256':args.freeze_sha256}
    freeze_body,freeze_stamp=early_read(freeze_ref);freeze=json.loads(freeze_body)
    rows=freeze['owned']+freeze['external']
    paths=[r['path'] for r in rows]
    if len(set(paths))!=len(paths):raise ValueError('Duplicate source authority.')
    authority_row=next(r for r in rows if r['path']==(HERE/'authority.py').relative_to(ROOT).as_posix())
    authority_pin=dict(authority_row,path=str(ROOT/authority_row['path']))
    authority_body,authority_stamp=early_read(authority_pin)
    name='_coherent_grid_prelabel_publication'
    if name in sys.modules:raise ValueError('Private publication namespace occupied.')
    package=ModuleType(name);package.__path__=[str(HERE)];sys.modules[name]=package
    a=load(name+'.authority',authority_pin,authority_body)
    first_freeze=a.prove(freeze_ref);first_authority=a.prove(authority_pin)
    if (a.encoded(first_freeze['physical'])!=a.encoded(freeze_stamp)
            or a.encoded(first_authority['physical'])!=a.encoded(authority_stamp)):
        raise ValueError('Original bootstrap source or ancestry was replaced; no rebaseline.')
    held=[first_freeze,first_authority]+[a.prove(dict(r,path=str(ROOT/r['path']))) for r in rows]
    origin=a.verify_origin();held.extend(origin)
    from importlib import import_module
    contract=import_module(name+'.reuse').load()
    original,original_proof=a.read(INPUT_REFERENCE);held.append(original_proof)
    if (original.get('schema')!='original-source-local-clock-inputs-v1'
            or len(original['report_references'])!=2 or len(original['source_references'])!=2):
        raise ValueError('The retained original pair differs.')
    original_bytes=a.encoded(original)
    # Historical bytes are newly admitted here. Original physical proofs remain
    # unchanged provenance, never current authority or a device-number exception.
    historical_ledger_bytes=contract._buffer(original['original_contract_proofs'])
    historical_rows=original['original_contract_proofs']
    if len(historical_rows)!=340 or len({r['path'] for r in historical_rows})!=340:
        raise ValueError('The complete original historical ledger differs.')
    old_proofs=[]
    for row in historical_rows:
        checked=contract._proof({k:row[k] for k in ('path','bytes','sha256')})
        old_proofs.append(checked)
    reports=[];sources=[]
    for report_ref,source in zip(original['report_references'],original['source_references']):
        report,proof=a.read({k:report_ref[k] for k in ('path','bytes','sha256')});held.append(proof)
        held.append(a.prove({k:source[k] for k in ('path','bytes','sha256')}))
        if report['source']['sha256']!=source['sha256']:
            raise ValueError('Original report/source association differs.')
        reports.append(report);sources.append(deepcopy(source))
    input_bytes=a.encoded([reports,sources])
    model_module=import_module(name+'.clock.coherent_grid')
    fit=model_module.fit_report_grid
    output=Path(args.output)
    base=ROOT/'.runtime/coherent-grid-model-publications'
    if (not output.is_absolute() or output.parent!=base or output.resolve()!=output
            or not output.name.startswith('pair-') or output.exists()):
        raise ValueError('A fresh literal private model-publication directory is required.')
    def directory_identity(path):
        chain=[path]+list(path.parents);identity=[]
        for directory in chain:
            item=directory.lstat()
            if (not stat.S_ISDIR(item.st_mode) or directory.is_symlink()
                    or directory.resolve()!=directory):
                raise ValueError('The reserved publication directory is indirect.')
            identity.append((str(directory),item.st_dev,item.st_ino,item.st_mode))
        return tuple(identity)
    if not base.is_dir():raise ValueError('Root dispatcher must create the literal parent first.')
    base_identity=directory_identity(base)
    output.mkdir(exist_ok=False)
    output_identity=directory_identity(output)
    if directory_identity(base)!=base_identity:
        raise ValueError('Original publication parent changed during reservation.')
    created=[];terminal=[]
    def verify():
        if (directory_identity(base)!=base_identity or directory_identity(output)!=output_identity):
            raise ValueError('Original publication directory or ancestry changed; no rebaseline.')
        a.verify(held+created);contract._verify(old_proofs)
        if (a.encoded(original)!=original_bytes or a.encoded([reports,sources])!=input_bytes
                or contract._buffer(original['original_contract_proofs'])!=historical_ledger_bytes
                or model_module.fit_report_grid is not fit):
            raise ValueError('Original model inputs or function binding changed.')
    try:
        refs=[];statuses=[]
        for index,(report,source) in enumerate(zip(reports,sources)):
            verify();model=fit(deepcopy(report),deepcopy(source));verify()
            row=a.publish(output/f'model-{index}.json',model);created.append(row)
            verify()
            observed,proof=a.read(row)
            if a.encoded(observed)!=a.encoded(model):raise ValueError('Model publication changed.')
            refs.append({k:row[k] for k in ('path','bytes','sha256')});statuses.append(model['status'])
            verify()
        result={'schema':'constrained-coherent-grid-prelabel-pair-publication-v1',
            'status':'both_models_complete' if all(s=='compatible_constrained_estimated_constant_grid' for s in statuses) else 'both_models_retained_unsupported',
            'model_references':refs,'model_statuses':statuses,
            'source_freeze_reference':freeze_ref,'original_input_reference':INPUT_REFERENCE,
            'report_references':deepcopy(original['report_references']),
            'source_references':sources,
            'model_module_sha256':a.reference(HERE/'clock/coherent_grid.py')['sha256'],
            'solver_sha256':'fb309ea79f1a88e7e11411d3642b4b68996b17d22292d91e33a9ad256281dc6e',
            'historical_admission':{'schema':'explicit-historical-byte-admission-v1',
                'old_live_physical_continuity':False,'old_ledger_sha256':hashlib.sha256(historical_ledger_bytes).hexdigest(),
                'original_contract_proof_count':340,'fresh_current_contract_proofs':deepcopy(old_proofs),
                'original_report_references':deepcopy(original['report_references']),
                'fresh_report_proofs':[deepcopy(p) for p in held if p['path'] in {r['path'] for r in original['report_references']}]},
            'clock_activation':False,'music_quality':'unknown',
            'scope':'Explicit fresh byte admission of immutable historical metadata, then exact constrained all-index least-squares hypotheses. Old live physical continuity is not claimed; no waveform scorer, labels, model inference or beat calibration.'}
        verify();row=a.publish(output/'RESULT.json',result);terminal.append(row)
        verify();a.verify(terminal)
        print(json.dumps(result,allow_nan=False))
        return 0 if result['status']=='both_models_complete' else 2
    except BaseException:
        # Both partial hypothesis files stay visible; only a failed terminal
        # publication owned by this invocation can be retracted.
        for row in terminal:a.remove_owned(row)
        raise


if __name__=='__main__':
    raise SystemExit(main())
