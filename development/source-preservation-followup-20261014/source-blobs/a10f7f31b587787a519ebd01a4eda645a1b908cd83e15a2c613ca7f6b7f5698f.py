"""Bounded read-only view of frozen cohort outcomes, without transcript contents."""
from pathlib import Path
import json
for directory in ('djai-intro-corpus-results-development-20261014-v3','djai-intro-corpus-candidate-development-20261014'):
    root=Path('/tmp')/directory
    report=json.loads((root/'SUMMARY.json').read_text())
    print(json.dumps({'root':str(root),'completed':report['completed_cases'],'counts':report['counts'],
          'cases':[{'id':r['case_id'],'status':r['status'],'reason':r.get('refusal_reason'),
                    'error':r.get('error'),'stage':r.get('failure_stage')} for r in report['cases']]}))
