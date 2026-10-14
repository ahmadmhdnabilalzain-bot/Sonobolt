from pathlib import Path
import hashlib,json
r=Path.cwd();p=r/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json';d=json.loads(p.read_bytes())
q=r/'.runtime/beat-this-final0-controls-qualification/QUALIFIED.json';b=q.read_bytes()
assert (len(b),hashlib.sha256(b).hexdigest())==(6391,'9322e37cd40a425154a96d08a4006e0fd40021eb5255b1fa574ef335370af35a')
d['final0_controls']={'status':'actual complete0 independently qualified','passed':13,'source_pre_post_rows':142,'guard':'e1a05e78ec0c4f79a500eab5cddb18ed','qualification':{'path':q.relative_to(r).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'scope':'controlled software; no installed inference or musical acceptance'}
q=r/'.runtime/cloud-reports/b03-final0-dbn-runtime-admission1.json';b=q.read_bytes();m=json.loads(b)
assert (len(b),hashlib.sha256(b).hexdigest())==(7781337,'4d1f71baf527188ea0abb6efc0e3ed261e7279435190c0de46117d566939cdbe')
d['final0_runtime_composition']={'status':'actual composer33437 completed0 metadata-only; runtimecopied0; footer transport retry12356 pending; independentreviewpending','runtime':{'path':q.relative_to(r).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()},'rows':len(m['files']),'distributions':45,'fingerprint_states':18,'historical_rows_preserved':20299,'composer_source':'9831/d8da9034b124bb9f476307b3ee6de09ccf1160cd3eeeb62e0f32696e1d183ea2','model_loaded':False,'inference_performed':False}
d['current_numerical_job']={'status':'no numericaljob; sole metadata composer closed0; footercopyretry12356 pending','session':None,'another_numeric_job_allowed':False}
d['next']='Close rawfooter12356 copy and independently qualify exact20339 runtime; then original600/3072 two-source final0 minimal/DBN actualcomparison. Publicconnection inactive source work independent; no merges.'
p.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8')
print('actual controls and metadata-runtime status recorded; no inference outcome claimed')
