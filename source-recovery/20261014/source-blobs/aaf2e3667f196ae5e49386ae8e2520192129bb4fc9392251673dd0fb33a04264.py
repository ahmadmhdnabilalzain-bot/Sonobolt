"""Read-only code audit, no target import, audio/model/cloud execution."""
import hashlib
import json
from pathlib import Path
ROOT=Path('C:/Users/Opera/Projects/DJAI');HERE=Path(__file__).parent
PROVEN=ROOT/'.runtime/prepared-mix-render-recovery-preparation/module-binding-four-successor/packet'
def ref(path):
    body=path.read_bytes();return {'path':path.relative_to(ROOT).as_posix(),'bytes':len(body),'sha256':hashlib.sha256(body).hexdigest()}
paths=[ROOT/'src/djai/mix_instructions.py',ROOT/'src/djai/set_planner.py',ROOT/'src/djai/mix_job.py',ROOT/'src/djai/semantic.py',ROOT/'src/djai/structure_worker.py',ROOT/'src/djai/fusion.py',ROOT/'src/djai/lyric_recurrence.py',ROOT/'src/djai/structure_evaluation.py',ROOT/'development/second-chorus-control-candidate/control_contract.py',PROVEN/'src/djai/prepared_set/natural_producer.py',PROVEN/'src/djai/prepared_set/natural_program.py',PROVEN/'src/djai/prepared_set/natural_render_contract.py',PROVEN/'src/djai/prepared_set/natural_methods.json',PROVEN/'src/djai/prepared_set/decoded_source.py']
record={'schema':'three-real-song-second-chorus-instruction-source-audit-v1','status':'readonly_audit_no_actual_audio_or_implementation_claim',
 'scope':'Only actual three-song demo with automatic second-chorus handoffs, copied same-song8-bar instrumental intros,4–8-bar overlaps,bass handoff,tempo sync and one vocal owner. Broad full-regression/CI work preserved and deferred.',
 'inspected_sources':[ref(p) for p in paths],
 'current_flow':[
  {'symbol':'mix_instructions.parse_mix_instructions','location':'src/djai/mix_instructions.py','behavior':'Recognizes exact English clause switch after the second chorus of each song; produces exit_after_section/chorus/ordinal2/all_tracks. Parsing supplies no timing or chorus evidence.'},
  {'symbol':'mix_job.create_mix','location':'src/djai/mix_job.py','behavior':'Parses caller instructions before genuine reports and prepared-set path; the proven142 prepared-set route executes before ordinary plan_mix.'},
  {'symbol':'set_planner.plan_mix','location':'src/djai/set_planner.py:199-206','behavior':'Public ordinary planner refuses exit_after_section because verified chorus identity/occurrence boundaries unavailable.'},
  {'symbol':'natural_producer.produce','location':'proven142/prepared_set/natural_producer.py:72-94','behavior':'Empty application catalogue has no admitted method; subsequent positive source branch explicitly refuses all nonempty instructions.'},
  {'symbol':'natural_program.build_natural_program','location':'proven142/prepared_set/natural_program.py','behavior':'No section constraint is consumed. Outgoing options are full original bars, starting earliest then advancing for requested duration; selection has no relationship to chorus2 end.'}
 ],
 'automatic_section_input':{'path':'report.analysis.semantic_structure.segments','producer':'structure_worker.work -> semantic.section_candidates -> fusion.attach_derived',
  'fields':['start_seconds','end_seconds','candidate_label','raw_label','alternatives','status','candidate_occurrence_number'],
  'identity':'Saved actual sections worker artifact plus automatic analysis closure source hash/timeline/model/implementation references.',
  'limits':'All-In-One fold0 segment means use existing uncalibrated .5 top score/.15 margin guards. Consecutive equal labels count one candidate; uncertain earlier coverage or unknown split can change ordinal. These are predictions, not independent chorus truth.'},
 'available_reuse':[
  {'symbol':'structure_evaluation._chorus_timeline/_chorus_runs','use':'Existing pure interval merge/unknown-before bookkeeping; concept reusable for model estimates, evaluation gold must not become caller/production authority.'},
  {'symbol':'natural_program geometry + natural_execution renderer + natural_render_contract','use':'Existing real DSP/rational clocks/component assets, complete4–8-bar overlap and one original dry/wet owner. Retain these mechanics and original-source proofs; this source audit does not independently qualify their earlier runtime receipts.'},
  {'symbol':'decoded_source.normalize_render_source','use':'Full-file decoder/wrapper source exists; original-to-analysis musical phase and actual producer adoption remain separate. Analyze and render one canonical WAV rather than rewriting an original MP3 report hash.'}
 ],
 'not_actual_song_resolvers':[
  {'symbol':'ControlReferenceAuthority.resolve','location':'development/second-chorus-control-candidate/control_contract.py','reason':'Pinned independent-owned TEST composition truth with supplied functional interval template. Cannot qualify actual-song candidate labels or manual timestamps.'},
  {'symbol':'lyric_recurrence.correlate_recurrence','location':'src/djai/lyric_recurrence.py','reason':'Corroborated repetition candidates keep section_role unknown and verified_occurrence_number None; repeated ASR text alone is not a chorus.'}
 ],
 'smallest_missing_links':[
  {'change':'Add an automatic source/report-bound second-chorus estimate resolver','inputs':'Only saved genuine semantic model report/worker closure, existing lyric/word evidence and parsed caller constraint. No supplied timestamps/functional profile/customer coaching.',
   'output':'Per logical track original/canonical source identity, contiguous chorus candidate runs, second run start/end frames, upstream model/artifact provenance, uncertainty and unresolved reason. Merge adjacent same-label segments, preserve unknown earlier coverage. Never invent chorus or relabel a verse/repetition.'},
  {'change':'Constrain natural allocator with resolved outgoing protection','details':'For first two outgoing tracks choose the first usable complete-bar transition start at or after protected second-chorus end, with room for approach and full4–8bar overlap. Preserve whole protected passage. Last track completion must preserve its required chorus; exact requested total duration conflicts must be explained, not padded or silently shortened.'},
  {'change':'Separate instrumental copy location from original body ingress','details':'Current returns start uses prepared[0], and incoming original geometry starts at beats[start]. A late8-bar copy therefore also skips earlier original content. Keep intro_copy_source_interval independent of original_body_ingress/full-source timeline and chorus2 ordinal; preserve original pickup or record actual automatic safe-ingress evidence.'},
  {'change':'Wire one canonical full-file decode into the actual three-song path','details':'Actual files are MP3, while natural_producer currently requires44.1kHz stereo native WAV. Keep original encoded file identities and decoder owner manifest; analyze and render the same canonical WAV so section/stem/beat frames share a coordinate system. Do not forge report source hashes or generalize prior two-file phase proof.'}
 ],
 'demo_boundary':'Application catalogue.methods=[] remains a genuine production blocker. A clearly identified experimental demo may expose actual model-estimated sections/bar choices and measured rendering, but must not manufacture a calibrated policy or label its candidate chorus/cleanliness as verified truth. Actual installed models/reports and outputs must be observed by root before claiming success.',
 'checks':['Source reads and SHA256 metadata only. No target imports, numerical work, media analysis/upload, model downloads, cloud actions, paid APIs, canonical edits, full-suite job or new wide proof packet.'],
 'unverified':['No actual semantic report for selected three songs was examined in this audit.','No actual second chorus identified, intro generated or mix rendered by this agent.']}
body=(json.dumps(record,indent=2,sort_keys=True)+'\n').encode();path=HERE/'SOURCE-AUDIT-CURRENT.json'
with path.open('xb') as f:f.write(body)
assert path.read_bytes()==body
print(json.dumps(ref(path)))
