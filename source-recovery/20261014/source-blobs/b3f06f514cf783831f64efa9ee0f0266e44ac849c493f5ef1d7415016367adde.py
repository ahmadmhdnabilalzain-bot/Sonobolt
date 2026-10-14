"""Verify the exact collected suite in four exhaustive bounded file partitions."""
from pathlib import Path
import json,subprocess,sys,hashlib,os,argparse
parser=argparse.ArgumentParser()
parser.add_argument('--repository',type=Path,default=Path('/tmp/djai-intro-combined-candidate-20261014'))
root=parser.parse_args().repository.resolve(strict=True)
python='/workspaces/djai-engine/.venv/bin/python'
os.chdir(root);os.environ.update(PYTHONPATH=str(root/'src'),PYTHONDONTWRITEBYTECODE='1')
out=root/'suite-partitions';out.mkdir(exist_ok=False)
collected=subprocess.run([python,'-B','-m','pytest','tests','--collect-only','-q'],capture_output=True,text=True,timeout=120)
(out/'collection.stdout').write_text(collected.stdout);(out/'collection.stderr').write_text(collected.stderr)
assert collected.returncode==0,collected.stderr
nodes=[line.strip() for line in collected.stdout.splitlines() if line.startswith('tests/') and '::' in line]
assert nodes and len(nodes)==len(set(nodes))
by_file={}
for node in nodes:by_file.setdefault(node.split('::',1)[0],[]).append(node)
groups=[[] for _ in range(4)];counts=[0]*4
for name in sorted(by_file,key=lambda name:(-len(by_file[name]),name)):
    index=min(range(4),key=lambda i:(counts[i],i));groups[index].append(name);counts[index]+=len(by_file[name])
assert set(name for group in groups for name in group)==set(by_file)
assert sum(map(len,groups))==len(by_file)
plan={'source_freeze_sha256':hashlib.sha256((root/'SOURCE-FREEZE.json').read_bytes()).hexdigest(),
      'candidate_commit':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
      'collected_nodes':nodes,'partitions':[{'files':sorted(group),'node_count':count} for group,count in zip(groups,counts)],
      'ci_qualified':False}
(out/'PLAN.json').write_text(json.dumps(plan,indent=2))
receipts=[]
for index,group in enumerate(groups):
    command=[python,'-B','scripts/run_guarded_check.py','--',python,'-B','-m','pytest',*sorted(group),'-q',
             '--junitxml='+str(out/f'partition-{index+1}.xml')]
    completed=subprocess.run(command,capture_output=True,text=True,timeout=630)
    (out/f'partition-{index+1}.stdout').write_text(completed.stdout)
    (out/f'partition-{index+1}.stderr').write_text(completed.stderr)
    receipts.append({'partition':index+1,'returncode':completed.returncode,'guard_stdout':completed.stdout.strip(),'expected_nodes':counts[index]})
    (out/'RESULTS.json').write_text(json.dumps({'status':'running','results':receipts,'ci_qualified':False},indent=2))
    print(json.dumps(receipts[-1]),flush=True)
final={'status':'all_partition_commands_passed' if all(r['returncode']==0 for r in receipts) else 'failed',
       'results':receipts,'collected_nodes':len(nodes),'ci_qualified':False,
       'limitations':['Partitioned suite execution is not exact-head GitHub CI or integration release clearance.']}
(out/'RESULTS.json').write_text(json.dumps(final,indent=2));print(json.dumps(final),flush=True)
raise SystemExit(0 if final['status']=='all_partition_commands_passed' else 1)
