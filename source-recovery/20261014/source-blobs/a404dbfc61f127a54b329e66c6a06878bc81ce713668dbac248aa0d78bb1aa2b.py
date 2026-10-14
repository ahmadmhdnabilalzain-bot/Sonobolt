"""Run the pinned metadata intake from its required workspace directory."""
import os
import subprocess
import sys
os.chdir('/workspaces/djai-engine')
raise SystemExit(subprocess.run(sys.argv[1:], cwd='/workspaces/djai-engine').returncode)
