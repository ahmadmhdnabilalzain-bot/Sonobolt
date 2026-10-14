"""Root literal metadata preparation after all eight actual qualifications."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parent.parent
pins={
 '02':(6845,'12b89101ad725ef9708b49619b750b9424530342b34c6c21eea09e5254c8eeef'),
 '03':(7248,'55989aaa3f0a4f6b97594de50aadce459d88b1a4b5831e0aa427e3df08330461'),
 '04':(7281,'83522625e1c563c5719083c2f56c865a3ed43fb98ff39f468aa391ee33e82266'),
 '05':(7255,'ae76562e5ede8c54ed5be160f98983b17f6a71fe18516d205c72a9333b6c98c3'),
 '06':(7250,'93421c6f7f0df8f192f9547cd7ec867f6d75998e552cd653745fdee117325f1f'),
 '15':(7616,'5dcb16500e5925168a6cfadefdd74a8f8fd929ab12e602d6271d5d9d9101599a'),
 '16':(7625,'98233fbc5000809626684c507ac5409632958c9f1bd66d8572715438f718643a'),
 '23':(7624,'b5002183980467a7980a3526cafd8c4c898e53f83a4836367a5655a35ac987ba')}
checkpoint=json.loads((root/'.runtime/CURRENT-GITHUB-EXECUTION-CHECKPOINT.json').read_bytes())
assert all(checkpoint['artbeat_prediction_results'][k]['status']=='qualified' for k in pins)
rows=[];guards=[]
for case,pin in pins.items():
 path=f'.runtime/artbeat-eight-prediction-{case}-actual/QUALIFIED.json';raw=(root/path).read_bytes()
 assert (len(raw),hashlib.sha256(raw).hexdigest())==pin
 value=json.loads(raw);assert value['case_id']==case and value['status']=='qualified_actual_prediction_no_reference_score'
 guards.append(value['original_cloud_outcome_descriptor']['guard_reference']['path'])
 rows.append({'id':case,'qualification_reference':{'path':path,'bytes':pin[0],'sha256':pin[1]}})
assert len(set(guards))==8
inputs={'schema':'artbeat-all-eight-assessment-inputs-v1','status':'root_pinned_eight_actual_qualifications','predictions':rows}
raw=(json.dumps(inputs,indent=2,sort_keys=True)+'\n').encode()
path=root/'.runtime/artbeat-eight-assessment-inputs.json'
with path.open('xb') as stream:stream.write(raw)
print(json.dumps({'path':path.relative_to(root).as_posix(),'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'cases':list(pins),'annotation_read':False}))
