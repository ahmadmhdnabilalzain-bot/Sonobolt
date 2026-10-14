"""Bounded metadata/source analysis; does not load logits, audio, models or targets."""
from pathlib import Path
import hashlib,json,math,statistics
R=Path.cwd();H=R/'.runtime/natural-observation-next-improvement'
A=R/'.runtime/joint-logit-decoder-stream-actual-be4714bd8ce249ebb2a2c7abcc2bc067/metadata'
S=R/'.runtime/beat-this-installed-objective-source-current'
held={}
def load(path):
 p=R/path;b=p.read_bytes();held[p]=b;return json.loads(b)
def ref(p):
 b=held.get(p,p.read_bytes());return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
pred=load((A/'PREDICTIONS-SEALED.json').relative_to(R));assessment=load((A/'ASSESSMENT-RESULT.json').relative_to(R))
source=load((S/'RETAINED.json').relative_to(R))
for row in source['source_rows']:
 rel=row['path'].split('/site-packages/beat_this/',1)[1];p=S/'source'/rel;b=p.read_bytes();assert(len(b),hashlib.sha256(b).hexdigest())==(row['bytes'],row['sha256']);held[p]=b
cases=[]
for i,(c,a) in enumerate(zip(pred['cases'],assessment['assessments'])):
 score={r['prediction_id']:r for r in a['all_retained_alternative_scores']}
 def compact(row):
  return {'prediction_id':row['prediction_id'],'group_hypothesis':row['group_count_hypothesis'],'pulse_count':len(row['beat_frames']),
   'downbeat_count':len(row['downbeat_frames']),'period_min_max_frames':[min(row['pulse_intervals_frames']),max(row['pulse_intervals_frames'])],
   'period_median_frames':statistics.median(row['pulse_intervals_frames']),'gap_from_primary':row['log_likelihood_gap_from_primary'],
   'nonpositive_beat_events':len(row['nonpositive_beat_logit_event_frames']),'nonpositive_downbeat_events':len(row['nonpositive_downbeat_logit_event_frames']),
   'original_scores':score[row['prediction_id']]}
 primary=c['candidates'][0]
 positives=[r for r in c['candidates'] if score[r['prediction_id']]['windows_passing']>0]
 cases.append({'source_index':i,'id':a['id'],'primary':compact(primary),
  'first_reference_positive_retained_path_for_diagnosis_only':compact(positives[0]) if positives else None,
  'original_reference_pulse_count':a['primary_scores']['beat_score']['reference_count'],
  'original_minimal_F1':{k:a['unchanged_minimal_baseline_scores'][k]['f1'] for k in ('beat_score','downbeat_score')},
  'primary_F1':{k:a['primary_scores'][k]['f1'] for k in ('beat_score','downbeat_score')},
  'candidate_count':len(c['candidates']),'comparable_count':sum(r['comparable_retained_likelihood'] for r in c['candidates'])})
gtzan=load('benchmarks/gtzan-features-pilot/evaluation-461fef16eb2a4449a5286f645be6fa32/results.json')
gtzan_manifest=load('benchmarks/gtzan-features-pilot/manifest.json')
gtzan_selection=load('benchmarks/gtzan-features-pilot/selection.json')
artbeat=load('.runtime/artbeat-eight-assessment-actual-review/QUALIFIED.json')
art_protocol=load('development/artbeat-eight-assessment-candidate/PROTOCOL.json')
for name in ['benchmarks/gtzan-features-pilot/FEATURE-LICENSE.txt','benchmarks/gtzan-features-pilot/ANNOTATION-LICENSE','benchmarks/jam-alt-pilot/ATTRIBUTION.md','.runtime/natural-observation-joint-decoder/payload/joint_decoder.py']:
 p=R/name;held[p]=p.read_bytes()
q={'schema':'saved-joint-decoder-objective-diagnosis-v1','status':'source_and_retained_metadata_diagnosis_no_new_execution',
 'actual_result':'Five software controls passed, but preregistered primary passed zero of eight natural windows and regressed both sources versus original minimal predictions. Original result remains unchanged.',
 'cases':cases,
 'source_grounded_findings':[
  {'finding':'Exact-frame independent Bernoulli interpretation is unsupported by the installed training objective.',
   'source':'model/loss.py ShiftTolerantBCELoss.forward/spread/crop',
   'detail':'The positive loss uses temporally max-pooled logits; negatives near target events are masked, and edges are cropped. Default class tolerance3 is not yet independently recovered final0 checkpoint configuration. Penalizing a weak exact event frame while ignoring nearby evidence is a different criterion.'},
  {'finding':'Beat/downbeat outputs are not established independent posterior probabilities.',
   'source':'model/beat_tracker.py SumHead.forward; inference.py load_model',
   'detail':'Default SumHead outputs beat=base_beat+downbeat. The experimental downbeat-event score adds exported beat and exported downbeat logits. This reuses coupled evidence; it is not a calibrated joint probability. It is not by itself proof the summed training losses should be removed or reweighted. Actual checkpoint hyperparameters can override model defaults and have not been loaded here.'},
  {'finding':'The duration prior has a pulse-count-dependent MAP cost.',
   'source':'joint_decoder.py _enumerate transition penalty and terminal maximum',
   'detail':'Each interior transition contributes -ln3. For24 versus48 interior pulses the extra24 transitions cost24*ln3 before emissions. The actual source0 primary and48-pulse alternatives are interior paths. This is a chosen latent-path prior, not an empirically justified musical tempo prior; it can favor fewer events. No ablation was run, so it is a causal candidate rather than a proven sole cause.',
   'arithmetic_only_extra_transition_cost':24*math.log(3)},
  {'finding':'Good geometry exists among retained alternatives but the likelihood rank is not a truth selector.',
   'detail':'Source0 group4/pulse48 path1.193 behind primary has3/4 reference windows; source1 group4/pulse48 path1.527 behind primary has4/4. They are comparable under the already fixed criterion. Choosing them now from reference scores, enforcing4/4 because these files have it, or fitting a count reward would invalidate development evaluation.'},
  {'finding':'The bound itself imposes a tempo-dynamics prior in event/frame units.',
   'detail':'One-frame change per event has different relative speed and per-second effects at periods23 and46. Stable output phase and complete eight-cycle geometry therefore cannot be inferred merely from the bounded recurrence or exact software oracle.'}],
 'smallest_defensible_next_step':{
  'decision':'Keep this decoder inactive and retain all alternatives. Do not tune penalty, meter, offset, threshold or head weight on these two references.',
  'conditional_algorithmic_option':'After exact published loss setup is source-established, compare a fixed loss-consistency energy using its temporal max-pooling, target-neighborhood mask and positive weights against the independent-frame hypothesis. Call it model compatibility, not posterior likelihood; preserve all original candidate paths and ambiguity. The published training objective is a principled source of constants, not permission to select from observed reference scores.',
  'required_before_any_candidate_or_run':'Inspect installed PL training module and official postprocessor source. Establish whether actual checkpoint setup is available as already retained metadata; otherwise retain unknown values and do not invent them. Freeze any new algorithm before an independent-training benchmark comparison.',
  'alternative_baseline':'The historical saved DBN comparison used FFmpeg22050 input, while the new logits use native-soxr. If the exact existing official postprocessor can consume these same retained native logits, that is a separate zero-model-call baseline, not a repeat of the old different-frontend result. No claimed improvement or dispatch is authorized by this document.',
  'product_connection':'Continue exact native/canonical-coordinate and prepared-waveform work on existing licensed JamALT full mixes; it can establish technical phase continuity independently of rhythm truth. Unknown meter/residual-vocal authority still requires explicit refusal.'},
 'existing_benchmark_options':[
  {'name':'GTZAN publisher features, fixed10 genre selection','source_manifest_reference':ref(R/'benchmarks/gtzan-features-pilot/manifest.json'),
   'existing_model':gtzan['model'],'ids':gtzan_selection['ids'],
   'rights_scope':'Publisher spectrogram CC BY4.0 declaration and retained annotation MIT notice. Original recordings were not acquired; no waveform redistribution/render license asserted.',
   'independence_scope':'Official retained README says small*/final* exclude GTZAN training. These10 were already inspected as exploratory, not an unseen test after this work. Exact recording-level cross-dataset overlap remains unverified.',
   'usable_scope':'Independent-training multi-genre full-mix-derived features and saved small0 outputs, not current final0/native-audio predictions. Ten existing raw logit files are listed by historical output descriptors; no arrays or model bodies read here.',
   'gap':'Need current root-host presence/identity and exact original prediction authority for any saved-logit use; cannot rebrand old small0 results as final0 or a new blind benchmark.'},
  {'name':'ARTBeaT fixed8 rhythmic examples','qualification_reference':ref(R/'.runtime/artbeat-eight-assessment-actual-review/QUALIFIED.json'),
   'rights_scope':'Retained protocol credits Rico Rosenbusch2024, CC BY4.0. This is not an Arabic-music dataset.',
   'earned_scope':'Existing eight actual final0+DBN publisher-timestamp measurements range F1=0 to1; case23 remains0. Publisher CSV derivation is unknown; no bar/phrase truth or item-level heldout claim.',
   'usable_scope':'Stress behavior including tempo changes and odd rhythm; not substitute natural full-mix bar accuracy.'},
  {'name':'Existing JamALT original full mixes','attribution_reference':ref(R/'benchmarks/jam-alt-pilot/ATTRIBUTION.md'),
   'rights_scope':'Rxbyn Bad Side and CHRISTMAS AVEC TOI retained CC BY3.0 song provenance; original sources and exact native-coordinate mappings now exist.',
   'usable_scope':'Connected technical preparation/phase/ramp/music-output inspection on genuine recordings. No independently authored beat/downbeat/bar labels are established, so this cannot score rhythm accuracy or verify comparable tempo from reference truth.',
   'proposed_selection_boundary':'Use the already admitted pair for technical continuity, avoiding new data. Any comparable-tempo claim must come from a separately fixed observation or reference criterion, not post hoc successful rendering.'}],
 'unknowns':['Exact final0 checkpoint positive loss weights and tolerance not recovered from checkpoint metadata here.','No unique corrective tempo prior or calibrated head probability follows from training source alone.','No existing licensed natural waveform benchmark with independent complete eight-bar labels was established by this bounded inventory.'],
 'references':[ref(p) for p in held],
 'no_new_model_audio_or_decoder_execution':True,'sealed_decoder_mutated':False,'production_activation':False}
for p,b in held.items():assert p.read_bytes()==b
out=H/'DECODER-OBJECTIVE-DIAGNOSIS.json'
with out.open('xb') as f:f.write((json.dumps(q,indent=2,sort_keys=True,allow_nan=False)+'\n').encode())
print(json.dumps(ref(out)))
