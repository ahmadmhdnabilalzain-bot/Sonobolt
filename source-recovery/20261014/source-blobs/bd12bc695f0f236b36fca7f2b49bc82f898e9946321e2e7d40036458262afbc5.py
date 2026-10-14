import json
from pathlib import Path

p = Path(r'C:\Users\Opera\Projects\DJAI\.runtime\CURRENT-GITHUB-EXECUTION-CHECKPOINT.json')
d = json.loads(p.read_bytes())
d['current_numerical_job'] = {'session_id': 88669, 'status': 'RUNNING', 'scope': 'eight fixed beat-unit controls, not natural music qualification'}
d['genuine_subprocess_transport184'] = {
    'status': 'RED', 'session_id': 4587, 'exit_code': 1,
    'guard': '872ff549d3964444b74bbca8e374d315', 'passed': 2, 'failed': 4,
    'source_postflight': '184 rows unchanged, exit 0',
    'worker_error': 'Six-channel asset lacks its original aligned generated-component publication.',
    'scope': 'unsupported and active cancellation passed; render and three late integrity boundaries failed before reaching acceptance',
    'next': 'preserve literal failed receipts; reviewed narrow metadata handoff successor, no unchanged rerun'
}
d['artbeat_link_successor20'] = {'status': 'source root and peer clear; cloud preflight 0; acquisition not dispatched', 'freeze_sha256': 'd8f3c1ad550dbd021d9c9153495a0537c1835b150d4893758704cddebfddd5ba'}
d['saved_logit_audit195'] = {'status': 'cloud preflight 195 exit 0; controls running 88669; no fresh runtime or two-source audit yet'}
d['merge_performed'] = False
d['next'] = ['close and qualify original eight-control run', 'repair and verify reviewed subprocess handoff', 'bounded ARTBeaT reference acquisition', 'fresh runtime admission only after actual eight controls pass', 'connected adjacent-tempo whole-set candidate remains unfinished']
p.write_text(json.dumps(d, indent=2) + '\n', encoding='utf-8')
