"""Inactive natural opening evidence; no beat-truth or vocal-absence authority.

This coordinator reuses genuine baseline caches and separate complete branches
from a failed pair. ResidualVoiceSession owns original proofs and accompaniment.
A new explicitly diagnostic600 context includes preflight and all four calls;
no finalized report/closure or prior customer completion is invented.
"""
from copy import deepcopy
from contextlib import ExitStack
import hashlib
import json
import math
import os
from pathlib import Path
import time

RATE=44100
FRAMES=30*RATE
OBLIGATIONS=((0,'beat'),(0,'voice'),(1,'beat'),(1,'voice'))


def encoded(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()


class NaturalEntryObservation:
    """One fixed pair, exactly four charged observations, no retry/sweep."""
    def __init__(self,branch_inputs,context,folder,*,checkpoint_reference):
        from residual_voice import ResidualVoiceSession
        if (type(checkpoint_reference) is not dict or set(checkpoint_reference)!={'path','bytes','sha256'}
                or type(checkpoint_reference['bytes']) is not int or checkpoint_reference['bytes']<=0
                or not isinstance(checkpoint_reference['sha256'],str)
                or len(checkpoint_reference['sha256'])!=64):
            raise ValueError('Root must supply the exact already-installed BeatThis checkpoint reference.')
        self.session=ResidualVoiceSession(branch_inputs,context,folder)
        self.checkpoint=deepcopy(checkpoint_reference)
        self.checkpoint_bytes=encoded(self.checkpoint)
        self.session.retain(self.checkpoint['path'],self.checkpoint)
        self.session.retain(Path(__file__).resolve())
        self.session.retain(Path(__import__('residual_voice').__file__).resolve())
        self.outputs=[];self.cursor=0;self.started=False;self.prepared={};self.prepared_bytes={}
        self.carrier_controls=None;self.carrier_bytes=None
        from carrier_controls import run_carrier_controls
        from candidate_adapter import candidate_planning_inputs
        import carrier_controls,reference_metrics,candidate_adapter
        self.carrier_call=run_carrier_controls;self.planning_call=candidate_planning_inputs
        self.calls=(self.carrier_call,self.planning_call)
        for module in (carrier_controls,reference_metrics,candidate_adapter):
            self.session.retain(Path(module.__file__).resolve())
        self.output_bytes=[]
        self.session.final()

    def pure(self,*,full=False):
        if encoded(self.checkpoint)!=self.checkpoint_bytes or [encoded(x) for x in self.outputs]!=self.output_bytes:
            raise ValueError('Original provider configuration or observations changed.')
        if (self.carrier_call,self.planning_call)!=self.calls or (self.carrier_controls is not None and encoded(self.carrier_controls)!=self.carrier_bytes):
            raise ValueError('Original carrier metrics or planning method changed.')
        if self.prepared!=self.prepared_bytes:
            raise ValueError('Original prepared beat lineage changed.')
        self.session.pure(full=full)

    def final(self,*,full=False):
        # Last callback-capable clock precedes both original semantic/file proofs.
        observed=self.session.budget.clock();started=time.monotonic()
        self.pure(full=full)
        if (isinstance(observed,bool) or not isinstance(observed,(int,float)) or not math.isfinite(observed)
                or observed+(time.monotonic()-started)>=self.session.identity[1]-90):
            raise TimeoutError('Original analysis allowance expired; 90s render reserve stays intact.')

    def prepare_original(self,index):
        """Reuse the admitted original-mixture separation decode, not a new decode."""
        import numpy as np
        import soundfile as sf
        from residual_voice import parent_identity
        if index in self.prepared or type(index) is not int or index not in (0,1):
            raise ValueError('Each exact opening derivative may be created once only.')
        self.session.guard();self.pure()
        report=self.session.reports[index];separation=self.session.separations[index]
        if (type(separation) is not dict or separation.get('status')!='complete'
                or separation.get('source_sha256')!=report['source']['sha256']
                or type(separation.get('canonical_frames')) is not int or separation['canonical_frames']<FRAMES):
            raise ValueError('Completed same-source separation with full30s canonical coverage required.')
        source=Path(separation['canonical_path'])
        source_ref=self.session.retain(source,{'sha256':separation['canonical_sha256']})
        separation_ref=self.session.retain(separation['result_path'])
        path=self.session.folder/f'original-mixture-{index}-opening30-mono.wav'
        owner=None;parents=parent_identity(path)
        try:
            with path.open('xb') as raw:
                first=os.fstat(raw.fileno());owner=(first.st_dev,first.st_ino,first.st_mode,first.st_nlink)
                stamp=path.lstat()
                if (stamp.st_dev,stamp.st_ino,stamp.st_mode,stamp.st_nlink)!=owner or parent_identity(path)!=parents:
                    raise ValueError('Original beat writer path/parents changed before writing.')
                with ExitStack() as stack:
                    reader=stack.enter_context(sf.SoundFile(source))
                    if (reader.frames,reader.samplerate,reader.channels,reader.subtype)!=(separation['canonical_frames'],RATE,2,'FLOAT'):
                        raise ValueError('Original canonical header disagrees with separation.')
                    writer=stack.enter_context(sf.SoundFile(raw,mode='w',samplerate=RATE,channels=1,
                        format='WAV',subtype='FLOAT',closefd=False))
                    for start in range(0,FRAMES,65536):
                        self.session.context.guard();self.session.budget.guard_analysis();self.session.pure(full=False)
                        count=min(65536,FRAMES-start);block=reader.read(count,dtype='float64',always_2d=True)
                        if block.shape!=(count,2) or not np.isfinite(block).all():
                            raise ValueError('Original canonical samples are incomplete or nonfinite.')
                        mono=np.asarray((block[:,0]+block[:,1])/2,dtype=np.float32)
                        if not np.isfinite(mono).all():raise ValueError('Nonfinite mono diagnostic derivative.')
                        writer.write(mono)
                raw.flush();os.fsync(raw.fileno());last=os.fstat(raw.fileno())
                fd=(last.st_dev,last.st_ino,last.st_mode,last.st_nlink,last.st_size,last.st_mtime_ns)
                if fd[:4]!=owner or parent_identity(path)!=parents:raise ValueError('Original derivative writer/parents changed.')
            ref=self.session.retain(path)
            if self.session.proofs[path][0][:6]!=fd or self.session.proofs[path][1]!=parents or parent_identity(path)!=parents:
                raise ValueError('Derivative path/parents differ from original writer.')
            lineage={'schema':'opening-original-mixture-beat-derivative-v1','source':deepcopy(report['source']),
                'baseline_report_semantic_sha256':hashlib.sha256(encoded(report)).hexdigest(),
                'baseline_only_report':True,'original_pair_status':'failed',
                'separation_reference':separation_ref,'original_canonical_reference':source_ref,'derivative':ref,
                'start_canonical_frame':0,'end_canonical_frame':FRAMES,'sample_rate_hz':RATE,'channels':1,
                'channel_rule':'float32((float64(left)+float64(right))/2)','gain':1,'resampling':'none',
                'native_source_frame_equivalence':'not_asserted','coverage':'opening30s_only',
                'canonical_time_origin_seconds':0,'downbeat_truth_verified':False}
            self.prepared[index]=encoded(lineage);self.prepared_bytes[index]=encoded(lineage);self.final();return deepcopy(lineage)
        except BaseException as primary:
            try:
                if owner is not None and os.path.lexists(path):
                    s=path.lstat()
                    if (s.st_dev,s.st_ino,s.st_mode,s.st_nlink)==owner and not path.is_symlink() and parent_identity(path)==parents:path.unlink()
            except BaseException as secondary:primary.add_note('Owned beat derivative cleanup failed: '+repr(secondary))
            raise

    def observe_beat(self,index,pending):
        from djai.jobs import run_worker
        if index not in self.prepared:raise ValueError('Original beat derivative must be prepared once first.')
        self.session.guard();self.pure()
        lineage=json.loads(self.prepared[index])
        grant=self.session.budget.allowance(self.session.budget.deadline-90,pending)
        started=time.monotonic();self.pure();grant=max(0.,grant-(time.monotonic()-started))
        if grant<1:
            return {'status':'deferred_budget','reason':'Original worker minimum1s unavailable',
                'grant_seconds':grant,'lineage':lineage,'entry_eligible':False}
        artifact=run_worker(Path(lineage['derivative']['path']),self.session.folder/f'beat-{index}',
            module='djai.beat_frontend_worker',result_name='beat-frontends.json',
            parameters={'frontend':'native-soxr','max_source_seconds':30,
                'checkpoint_path':self.checkpoint['path'],'checkpoint_sha256':self.checkpoint['sha256']},
            timeout_seconds=grant,memory_mib=3072)
        # Capture original returned artifact/linked leaves before any new observer.
        artifact_ref=self.session.retain(artifact['result_path'])
        if artifact_ref['bytes']>16*1024**2 or json.loads(Path(artifact['result_path']).read_bytes())!=artifact:
            raise ValueError('Returned beat evidence differs from the original saved result.')
        worker_folder=Path(artifact['result_path']).parent
        worker_records={leaf:self.session.retain(worker_folder/leaf) for leaf in ('job.json','job-status.json')}
        for key in ('prepared_audio','log_mel','raw_logits'):
            self.session.retain(artifact[key]['path'],artifact[key])
        if artifact['source_sha256']!=lineage['derivative']['sha256'] or artifact['configuration']['checkpoint_sha256']!=self.checkpoint['sha256']:
            raise ValueError('Beat worker input or checkpoint differs from original reference.')
        prediction=deepcopy(artifact['prediction'])
        return {'schema':'opening-beat-downbeat-observation-v1','status':'model_observations_only',
            'lineage':lineage,'artifact_reference':artifact_ref,'prediction':prediction,
            'raw_logits_reference':deepcopy(artifact['raw_logits']),'worker_records':worker_records,
            'peak_projection':deepcopy(artifact['peak_projection']),
            'configuration':deepcopy(artifact['configuration']),'worker_resources':deepcopy(artifact['resources']),
            'grant_seconds':grant,'pending_obligations_at_grant':pending,
            'meter_constraint':None,'beat_unit':'unknown','score_kind':'uncalibrated_logits',
            'confidence_calibrated':False,'entry_eligible':False,'production_activation':False}

    def run(self):
        from djai.automatic_analysis import _queue_publish
        if self.started:raise ValueError('No retry or partially completed experiment replay.')
        self.started=True
        self.carrier_controls=self.carrier_call(self.session);self.carrier_bytes=encoded(self.carrier_controls)
        self.final()
        for index,kind in OBLIGATIONS:
            pending=len(OBLIGATIONS)-self.cursor
            # Preparation, evidence proofs and every worker use the same context.
            if kind=='beat':
                self.prepare_original(index)
                value=self.observe_beat(index,pending)
            else:
                self.session.prepare(index)
                value=self.session.observe(index,pending_obligations=pending)
            self.outputs.append(value);self.output_bytes.append(encoded(value));self.cursor+=1
            self.final()
        result={'schema':'natural-entry-four-observations-prototype-v1','status':'diagnostic_observations_only',
            'observations':deepcopy(self.outputs),'obligation_order':[list(x) for x in OBLIGATIONS],
            'original_deadline':self.session.identity[1],'analysis_deadline':self.session.identity[1]-90,
            'execution_scope':'new600_diagnostic_context_not_original_customer_completion',
            'original_pair_status':'failed','combined_reports_or_closures_fabricated':False,
            'reports_or_separation_repeated':False,'whole_track_coverage':False,'render_performed':False,
            'meter_ambiguity':'retained_unknown_requires_independent_annotations',
            'vocal_absence_certified':False,'dry_wet_occupancy_certified':False,'entry_eligible':False,
            'production_activation':False}
        result['carrier_metric_controls']=deepcopy(self.carrier_controls)
        self.session.guard();self.pure()
        result['candidate_selection_inputs']=self.planning_call(deepcopy(result),deepcopy(self.session.reports))
        self.final()
        # Last callback and complete original-content proof precede publication.
        self.session.final_full();self.pure()
        path=self.session.folder/'natural-entry-observations.json';proof=None
        try:
            proof=_queue_publish(path,result);self.session.proofs[path]=proof
            self.pure();self.session.terminal_continuity();return result
        except BaseException as primary:
            try:
                if proof is not None and self.session.file_identity(path)==proof:path.unlink()
            except BaseException as secondary:primary.add_note('Owned final observation cleanup failed: '+repr(secondary))
            raise
