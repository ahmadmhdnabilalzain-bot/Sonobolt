"""Bootstrap isolated Python against an explicitly selected experiment source."""
from pathlib import Path
import runpy
import sys

root=Path(sys.argv[1]).resolve(strict=True)
script=Path(sys.argv[2]).resolve(strict=True)
sys.path.insert(0,str(root/'src'))
sys.argv=[str(script),*sys.argv[3:]]
runpy.run_path(str(script),run_name='__main__')
