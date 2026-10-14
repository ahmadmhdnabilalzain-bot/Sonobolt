from pathlib import Path
import json,hashlib
R=Path.cwd();H=R/'.runtime/official-native-logit-comparison'
def ref(p):
 b=p.read_bytes();return {'path':p.relative_to(R).as_posix(),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
runtime=json.loads((H/'payload/RUNTIME.json').read_bytes())
q={'schema':'official-native-logit-fixed-comparison-semantics-v1','status':'source_grounded_unexecuted_comparison',
 'current_primary_sources':[ref(R/'.runtime/beat-this-installed-decoder-source-current/source/model/pl_module.py'),ref(R/'.runtime/beat-this-installed-decoder-source-current/source/model/postprocessor.py')],
 'training_interpretation':{'module_defaults':{'loss_type':'shift_tolerant_weighted_bce','pos_weights':{'beat':1,'downbeat':1}},'actual_final0_checkpoint_hyperparameters':'Not loaded or verified by this source-only review. Defaults are not asserted as actual trained weights.','loss_constraint':'Shift-tolerant pooled predictions and coupled SumHead do not establish independent calibrated exact-frame Bernoulli emissions. Published training nevertheless explicitly sums both head losses; subtracting logits is not inferred as a justified repair.'},
 'official_minimal':'Unchanged Postprocessor(type=minimal,fps=50). Max-pool seven frames, require positive logits, deduplicate adjacent peaks, snap downbeats to nearest beat. Exact current source used; no copied or tuned implementation.',
 'official_dbn':{'entrypoint':'beat_this.model.postprocessor.Postprocessor(type="dbn", fps=50)',
  'activation':'Each head float64 sigmoid, then probability*(1-1e-5)+1e-5/2. Two columns max(beat_probability-downbeat_probability,1e-5/2) and downbeat_probability. This is the official artificial multiclass conversion, not a new calibrated-probability claim.',
  'explicit_arguments':{'beats_per_bar':[3,4],'min_bpm':55.0,'max_bpm':215.0,'fps':50,'transition_lambda':100},
  'actual_pinned_madmom_defaults':{'num_tempi':60,'observation_lambda':16,'threshold':0.05,'correct':True,'num_threads':1},
  'meaning':'Tempo transition parameter favors steady timing; observation_lambda partitions each beat period into event/non-event states; threshold bounds active span; correction aligns decoded beats to activation peaks.3/4 are competing assumed pulse counts, not evidence of a universal beat unit or meter.2/6 hypotheses are not part of this fixed comparator.',
  'no_model_constructor':'Only the postprocessor and DBN are constructed. No BeatThis model, checkpoint, waveform decoder or feature extractor is invoked.'},
 'dependency_evidence':{'historical_runtime_reference':runtime['historical_inventory_reference'],'historical_actual_ABI_constructor_reference':runtime['historical_actual_constructor_reference'],'versions':runtime['versions'],'required_rows':len(runtime['required_files']),'required_bytes':sum(v['bytes'] for v in runtime['required_files']),'scope':runtime['scope'],'currentness':'The two official BeatThis source bodies were freshly retained by root. Full selected runtime availability is a guarded admission predicate, not inferred from the old inventory; mismatch stops the experiment without installation.'},
 'experiment':'Both methods run on both original complete1117-frame native-soxr arrays. Retain same native frame clock and original acquisition identities. Seal both methods for both sources before JAMS or historical scored qualification parsing, then run the unchanged eight-window assessor and report every result. Minimal prediction equality to the original worker is reported explicitly; no method is selected by gold, no offsets or weights are fitted.',
 'confound_removed':'The earlier saved DBN comparison used a different22050-Hz FFmpeg frontend. This experiment isolates decoder choice using the already produced native-soxr logits, without another audio or model pass.',
 'limits':'Zero model/audio/render calls; original600 seconds/90-second analysis reserve/CPU2/3072MiB/256MiB available floor. GuitarSet training overlap and same-composition scope remain; no Arabic/full-mix/customer readiness inference.',
 'source_proposal_reference':ref(H/'SOURCE-PROPOSAL.json')}
p=H/'OFFICIAL-SEMANTICS.json'
with p.open('xb') as f:f.write((json.dumps(q,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(ref(p)))
