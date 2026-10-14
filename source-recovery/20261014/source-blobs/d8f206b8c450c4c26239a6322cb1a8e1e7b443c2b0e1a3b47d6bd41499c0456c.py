"""Invoke through existing600s/3072MiB/CPU2 guard; original570s grant includes builder."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from build_demo_input import BASE,bind,build,remaining,verify


def main():
    started=time.monotonic();deadline=started+570
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine-source-directory',type=Path,required=True)
    parser.add_argument('--render-driver-directory',type=Path,required=True)
    args=parser.parse_args()
    for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
        if os.environ.get(name)!='2':raise ValueError('Original enclosing CPU2 guard required.')
    proofs={}
    for path in (Path(__file__).resolve(),Path(__file__).resolve().with_name('build_demo_input.py')):
        bind(path,proofs,deadline)
    value=build(args.engine_source_directory,args.render_driver_directory,deadline,proofs)
    folder=BASE/'demo';folder.mkdir(parents=True,exist_ok=True)
    output=folder/'run-v1'
    if output.exists() or output.is_symlink():raise FileExistsError('Originalrun-v1 output exists; refuse overwrite.')
    input_path=folder/'run-v1-input.json'
    body=(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    descriptor=os.open(input_path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    try:
        original=os.fstat(descriptor)
        with os.fdopen(descriptor,'wb',closefd=False) as handle:handle.write(body)
    finally:os.close(descriptor)
    reference,_=bind(input_path,proofs,deadline)
    if reference['sha256']!=hashlib.sha256(body).hexdigest() or (original.st_dev,original.st_ino)!=(input_path.stat().st_dev,input_path.stat().st_ino):
        raise ValueError('Owned demo input publication changed.')
    verify(proofs,deadline)
    command=[sys.executable,'-B',str(args.render_driver_directory/'demo_render.py'),'--input',str(input_path),
             '--output-dir',str(output),'--engine-source-directory',str(args.engine_source_directory),
             '--deadline-monotonic',format(deadline,'.17g')]
    completed=subprocess.run(command,check=False,timeout=remaining(deadline))
    if completed.returncode:raise RuntimeError('Experimental render failed; retain original guard logs and generated receipts.')
    verify(proofs,deadline)
    print(json.dumps({'status':'experimental_stage_command_complete','output_directory':str(output),
                      'elapsed_seconds':time.monotonic()-started,'production_activation':False,
                      'chorus_instruction_verified':False}))


if __name__=='__main__':main()
