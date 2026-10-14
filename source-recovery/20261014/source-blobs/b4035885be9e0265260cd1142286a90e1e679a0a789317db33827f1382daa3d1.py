"""Descriptive observations on existing failed-case assets; no rendering/refit."""
import ast,hashlib,json,sys,stat
from pathlib import Path
from types import ModuleType
from fractions import Fraction
import numpy as np
import soundfile as sf
from importlib import import_module
ROOT=Path('/workspaces/djai-engine');assert Path.cwd()==ROOT
HERE=ROOT/'development/constrained-coherent-retained-upload-candidate'
name='_retained_existing_ramp_observation';assert name not in sys.modules
package=ModuleType(name);package.__path__=[str(HERE)];sys.modules[name]=package
a=import_module(name+'.authority');held=a.verify_origin()
refs=[{'path': '/workspaces/djai-engine/.runtime/verification-workspaces/retained-positive-1992063c2305492faa56514e09c013cf/test_retained_two_originals_sh0/outputs/ui-job-86290358c2de4a339a1ba8ba49934343/worker/local-tempo-c90e79bf96c543eda774a58ed6c80859/clock.json', 'bytes': 297763, 'sha256': 'ebe77bac93d2cc5e297c6b2fc526dc51662c9b78142fd4a0fc3768e2ab419026'}, {'path': '/workspaces/djai-engine/.runtime/verification-workspaces/retained-positive-1992063c2305492faa56514e09c013cf/test_retained_two_originals_sh0/outputs/ui-job-86290358c2de4a339a1ba8ba49934343/worker/local-tempo-c90e79bf96c543eda774a58ed6c80859/asset-0.json', 'bytes': 240993, 'sha256': '8c3819312e999f02b7fee9bbbeae94cb4c870aeedecbbd28dfa64ff332010c00'}, {'path': '/workspaces/djai-engine/.runtime/verification-workspaces/retained-positive-1992063c2305492faa56514e09c013cf/test_retained_two_originals_sh0/outputs/ui-job-86290358c2de4a339a1ba8ba49934343/worker/local-tempo-c90e79bf96c543eda774a58ed6c80859/asset-1.json', 'bytes': 240736, 'sha256': '4eadbd799cbdd0b2dddaf1a851d85a610495bcfe1a27e19fba0646fa515ee41b'}]
values=[]
for ref in refs:
 value,proof=a.read(ref);values.append(value);held.append(proof)
clock=values[0];assets=values[1:];assert len(assets)==2
source=HERE/'test_public_route.py';test_ref={'path':str(source),'bytes':18889,'sha256':'1c6573d04bd97626dab2dcc8507e48a047c521591f480ccc78f911f3b1697c9f'};test_proof=a.prove(test_ref);held.append(test_proof);body=source.read_bytes();assert len(body)==test_ref['bytes'] and hashlib.sha256(body).hexdigest()==test_ref['sha256'];a.prove(test_proof);tree=ast.parse(body);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='estimated_transient_position');module=ast.Module(body=[node],type_ignores=[]);namespace={};a.prove(test_proof);exec(compile(module,str(source),'exec'),namespace);estimate=namespace['estimated_transient_position']
output=ROOT/'.runtime/existing-ramp-observation-9b6ed0023c534dceb40f10ab106cbf29';assert not output.exists();output.mkdir(exist_ok=False)
def directory_identity(path):
 rows=[]
 for p in (path,*path.parents):
  stamp=p.lstat();assert stat.S_ISDIR(stamp.st_mode) and not stat.S_ISLNK(stamp.st_mode) and p.resolve(strict=True)==p
  rows.append((str(p),stamp.st_dev,stamp.st_ino,stamp.st_mode))
 return tuple(rows)
output_identity=directory_identity(output)
def verify_directory():
 assert directory_identity(output)==output_identity, 'Original observation directory or ancestry changed'
observations=[]
for index,(asset,bpm,phase_name) in enumerate(zip(assets,(90,92),('approach','return'))):
 event=asset['event'];assert event==clock['prepared_events'][index]
 owner=asset['original_publication_owner'];held.append(a.prove(owner));data,rate=sf.read(asset['path'],dtype='float64',always_2d=True);assert rate==44100 and data.shape==(asset['frames'],2) and np.isfinite(data).all();a.verify(held)
 original=asset['source_reference'];raw=asset['raw_output_reference'];held.extend([a.prove(original),a.prove(raw)]);native_data,native_rate=sf.read(original['path'],dtype='float64',always_2d=True);raw_data,raw_rate=sf.read(raw['path'],dtype='float64',always_2d=True);assert native_rate==raw_rate==44100 and native_data.shape==(original['frames'],2) and raw_data.shape==data.shape and np.isfinite(native_data).all() and np.isfinite(raw_data).all();a.verify(held)
 phase=next(p for p in event['phase_regions'] if p['phase']==phase_name);knots=event['source_to_output_keyframes'];rows=[]
 for beat in range(int(48*bpm/60)):
  source_frame=round((.2+beat*60/bpm)*44100)+110
  if not phase['source_start_frame']+882<source_frame<phase['source_end_frame']-882:continue
  segment=next((l,r) for l,r in zip(knots,knots[1:]) if l['source_frame']<=source_frame<=r['source_frame'])
  left,right=segment;expected=Fraction(left['output_frame'])+Fraction(source_frame-left['source_frame'])*Fraction(right['output_frame']-left['output_frame'],right['source_frame']-left['source_frame'])
  measured,energy=estimate(data,round(expected)-event['output_start_frame'],event['output_start_frame']);residual=Fraction(measured)-expected;native_measured,native_energy=estimate(native_data,source_frame);raw_measured,raw_energy=estimate(raw_data,round(expected)-event['output_start_frame'],event['output_start_frame'])
  constant=Fraction(phase['output_start_frame'])+Fraction(source_frame-phase['source_start_frame'])*Fraction(phase['output_end_frame']-phase['output_start_frame'],phase['source_end_frame']-phase['source_start_frame']);gap=abs(expected-constant)
  rows.append({'composed_beat_index':beat,'source_frame':source_frame,'native_measured_frame':native_measured,'native_nominal_residual_frames':native_measured-source_frame,'native_peak_band_energy':native_energy,'raw_measured_output_frame':raw_measured,'raw_peak_band_energy':raw_energy,'raw_and_restored_marker_equal':raw_measured==measured,'planned_output':[expected.numerator,expected.denominator],'measured_output_frame':measured,'residual_frames':[residual.numerator,residual.denominator],'absolute_error_frames':float(abs(residual)),'original_88_frame_predicate':abs(residual)<=88,'peak_band_energy':energy,'original_energy_predicate':energy>1e-5,'counterfactual_separation_frames':[gap.numerator,gap.denominator],'original_176_frame_discrimination_predicate':gap>176,'original_keyframe_segment':segment})
 a.verify(held);observations.append({'asset_index':index,'phase':phase,'native_source_reference':original,'raw_output_reference':raw,'restored_output_owner':owner,'observations':rows,'count':len(rows),'above_original_88_count':sum(not z['original_88_frame_predicate'] for z in rows),'maximum_absolute_error_frames':max((z['absolute_error_frames'] for z in rows),default=None)})
result={'schema':'existing-failed-ramp-descriptive-observations-v1','status':'observed_only','scope':'Existing failed-case original/raw/restored assets, unchanged estimator/window/labels/88 and176 predicates; descriptive native and raw positions do not replace nominal labels. No rendering, refit, offset selection or positive testcase pass. Transformed-estimator bias unknown.','original_case_passed':False,'activation':False,'merge_clearance':False,'estimator_source':test_ref,'inputs':refs,'observations':observations}
receipt=None
try:
 a.verify(held);verify_directory();receipt=a.publish(output/'OBSERVATIONS.json',result);verify_directory();a.verify(held+[receipt]);footer=json.dumps({'path':receipt['path'],'bytes':receipt['bytes'],'sha256':receipt['sha256'],'summaries':[{k:r[k] for k in ('asset_index','count','above_original_88_count','maximum_absolute_error_frames')} for r in observations]});verify_directory();a.verify(held+[receipt]);print(footer)
except BaseException:
 if receipt is not None:
  try:a.remove_owned(receipt)
  except BaseException:pass
 raise
