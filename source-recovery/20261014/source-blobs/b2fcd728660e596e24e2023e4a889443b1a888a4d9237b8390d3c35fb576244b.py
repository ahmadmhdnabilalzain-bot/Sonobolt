import os, subprocess, sys
os.chdir('/workspaces/djai-engine')
raise SystemExit(subprocess.run(sys.argv[1:], cwd='/workspaces/djai-engine').returncode)
