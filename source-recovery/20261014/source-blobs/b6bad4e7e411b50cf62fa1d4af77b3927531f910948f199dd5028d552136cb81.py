from pathlib import Path
import json,subprocess,ast
root=Path.cwd();runtime=root/'.runtime/el-haraka-correction-20261014'
allow=json.loads((runtime/'publication-base-allowlist.json').read_text())
allow+=['PLAN.md','docs/PROGRESS.md','src/djai/cli.py','src/djai/jobs.py','src/djai/quality.py','tests/test_analysis_obligation_queue.py','tests/test_quality.py','docs/AUDIO-REVIEWER-QUALIFICATION.md','docs/DELIVERY-STATUS.md','docs/DJ-REMAKE-ENERGY-POLICY.md','docs/INTRO-KNOWLEDGE-AUDIT.md','docs/INTRO-PREPARATION.md','docs/PRODUCTION-KNOWLEDGE.md']
assert len(allow)==len(set(allow))
for name in allow:
    path=root/name;assert path.is_file() and not path.is_symlink(),name
    raw=path.read_text(encoding='utf-8'); assert '\x00' not in raw
    if name.endswith('.py'):ast.parse(raw,filename=name)
    for line in raw.splitlines():assert line.rstrip()==line,name
(runtime/'publication-allowlist.json').write_text(json.dumps(allow,indent=2))
subprocess.run(['git','add','--',*allow],check=True)
subprocess.run(['git','diff','--cached','--check'],check=True)
print(json.dumps({'syntax_and_whitespace':'passed','allowlisted_files':len(allow)}))
