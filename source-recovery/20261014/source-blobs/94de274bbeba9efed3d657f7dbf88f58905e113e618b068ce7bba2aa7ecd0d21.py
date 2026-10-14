from pathlib import Path
code = Path('/tmp/djai-el-haraka-diagnose-candidates-20261014.py').read_text().split('rows = []')[0]
exec(compile(code.replace('phase-final-20261014','phase-delivery-20261014'),'<setup>','exec'))
from djai import intro_preparation as api
actual = api.audit_intro_handoff
rows = []
def observe(path,cue):
    report = actual(path,cue)
    rows.append({'file':Path(path).name,'status':report['status'],'M':report['momentary_delta_lu'],
                 'S':report['short_term_delta_lu'],'peak':report['meter']['summary']['true_peak_dbfs']})
    return report
api.audit_intro_handoff = observe
try:
    prefix,junction = api.prepare_prefix_with_level_review(base,effect,preroll,header.samplerate,
        construction['final_bar_start_frame'],selection['beats_per_bar'],reference)
    print(json.dumps(junction,indent=2))
except ValueError as error:
    print(str(error))
print(json.dumps(rows,indent=2))
