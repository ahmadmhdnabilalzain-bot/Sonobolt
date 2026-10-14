"""Inactive opening-30s residual detector prototype; no absence/entry decision.

Called only inside the root-owned shared experiment. Imports numerical/project
modules only on construction/execution, never for source preparation. Genuine
baseline caches, failed journals and complete branch results are admitted once;
no combined report/closure is fabricated. No original analysis or separation
call occurs. The caller owns a new diagnostic process/resource guard.
"""
from copy import deepcopy
from contextlib import ExitStack
import json
import hashlib
import math
import os
from pathlib import Path
import stat
import time

RATE = 44100
FRAMES = 30 * RATE
POLICY = 'opening-accompaniment-voice-diagnostic-v1'
STEM_NAMES = ('drums', 'bass', 'other')


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode('utf-8')


def parent_identity(path):
    rows=[]
    for p in Path(path).parents:
        s=p.lstat()
        if not stat.S_ISDIR(s.st_mode) or p.resolve(strict=True)!=p:
            raise ValueError('An original evidence parent is aliased or missing.')
        rows.append((str(p),s.st_dev,s.st_ino,s.st_mode))
    return tuple(rows)


class ResidualVoiceSession:
    """Two original completed branch pairs; one residual inference per source.

    This is an experimental diagnostic API, not a public qualification gate.
    The shared coordinator records pending voice/beat obligations and passes
    their actual remaining count; it must not manufacture a fresh deadline.
    """
    def __init__(self, branch_inputs, context, folder):
        from djai.mix_execution import ExecutionContext
        from djai.automatic_analysis import _queue_file_identity
        from djai.audio import ROOT
        if (not isinstance(context,ExecutionContext) or context._launch is not None or context._closures
                or context.deadline!=context.started+600
                or not isinstance(branch_inputs,dict)
                or branch_inputs.get('schema')!='completed-branches-natural-diagnostic-pair-v1'
                or branch_inputs.get('original_guard_id')!='bbbfc508e9674516876cabf5996c0e81'
                or branch_inputs.get('whole_automatic_reports_complete') is not False
                or branch_inputs.get('original_pair_run_complete') is not False
                or len(branch_inputs.get('pair',[]))!=2):
            raise ValueError('Require the declared original branch pair and a new diagnostic600 context, never an old customer launch.')
        context.guard()
        self.context, self.budget = context, context.analysis_budget()
        if (self.budget.reserve_render != 90 or self.budget.reserve_baseline != 10
                or self.budget.memory_mib != 3072 or context.available_floor_mib != 256):
            raise ValueError('Original analysis/render/resource policy changed.')
        self.identity = (context.started, context.deadline, context.clock, context._supervisor_guard,
                         context.memory_mib, context.available_floor_mib, context._launch,
                         self.budget.deadline, self.budget.clock, self.budget.supervisor_guard,
                         self.budget.reserve_render, self.budget.reserve_baseline, self.budget.memory_mib)
        self.launch_bytes = None if context._launch is None else (str(context._launch[0]),context._launch[1],encoded(context._launch[2]))
        self.inputs = branch_inputs
        self.input_bytes = encoded(self.inputs)
        self.context_closures = encoded(context._closures)
        self.input_copy=deepcopy(branch_inputs)
        self.reports,self.separations,self.original_voice,self.original_journals=[],[],[],[]
        self.original_documents=[]
        self.proofs, self.prepared, self.attempted = {}, {}, set()
        self.prepared_originals, self.preparation_attempted = {}, set()
        self.terminal_attempted=False;self.terminal_epoch=None
        self.file_identity = _queue_file_identity
        self.folder = Path(folder)
        if not self.folder.is_absolute() or self.folder.resolve() != self.folder:
            raise ValueError('Use a direct exclusive experiment directory.')
        self.folder.mkdir(exist_ok=False)
        self.folder_parents = parent_identity(self.folder/'uncreated-leaf')
        self.current_code=tuple(sorted((Path(ROOT)/'src/djai').glob('*.py')))
        if len(self.current_code)!=116:raise ValueError('Current diagnostic worker epoch must contain116 source files.')
        for path in self.current_code:self.retain(path)
        self.retain(Path(__file__).resolve())
        for ref in self.input_copy['probe_audio_references']:
            self.retain(ref['path'],ref)
        historical={}
        for row in self.input_copy['historical_implementation_references']:
            path=row['original_producer_path'];ref=row['retained_body_reference']
            if (path in historical or row['role']!='historical_producer_body_not_current_implementation'
                    or ref['sha256']!=row['original_producer_sha256']):
                raise ValueError('Historical worker source authority is ambiguous.')
            self.retain(ref['path'],ref);historical[path]=row['original_producer_sha256']
        if len(historical)!=116:raise ValueError('Retain all116 original producer source identities separately.')
        assets={r['path']:r for r in self.input_copy['model_asset_references']}
        if len(assets)!=len(self.input_copy['model_asset_references']):raise ValueError('Duplicate model asset.')
        for row in assets.values():self.retain(row['path'],row)
        for slot,row in enumerate(self.input_copy['pair']):
            if row['upload_slot']!=slot or row['original_status']!='failed':
                raise ValueError('Preserve original failed slot order and status.')
            self.retain(row['source_reference']['path'],row['source_reference'])
            cache=self.read_record(row['baseline_cache_reference'])
            journal=self.read_record(row['failed_journal_reference'])
            report=cache['report'];source=report['source'];self.reports.append(report)
            self.original_journals.append(journal)
            if (journal['status']!='failed' or journal['source_sha256']!=source['sha256']
                    or cache['audio_hash']!=source['sha256'] or journal['upload_slot']!=slot
                    or source['sha256']!=row['source_reference']['sha256']
                    or source['path']!=row['source_reference']['path'] or source['duration_seconds']<30
                    or {'sources','dedicated_voice_activity'} & set(report['analysis'])):
                raise ValueError('Original baseline/journal/source association differs; no combined report may be fabricated.')
            for branch in ('stems','dedicated_voice'):
                records=[x for x in journal['branches'] if x['name']==branch]
                if len(records)!=1:raise ValueError('Exactly one original branch record required.')
                record=records[0];declared=row['branches'][branch]
                artifact=self.read_record(declared['artifact_reference'])
                request=self.read_record(declared['job_request_reference'])
                status=self.read_record(declared['job_status_reference'])
                if (record['status']!='complete' or record['worker_attempts']!=1
                        or record['result_path']!=declared['artifact_reference']['path']
                        or record['artifact_sha256']!=declared['artifact_reference']['sha256']
                        or record['artifact_semantic_sha256']!=hashlib.sha256(encoded(artifact)).hexdigest()
                        or record['selection_sha256']!=hashlib.sha256(encoded(record['selection'])).hexdigest()
                        or artifact['status']!='complete' or artifact['source_sha256']!=source['sha256']
                        or artifact['model']!=record['selection']['model']
                        or artifact['supervision']['implementation_hashes']!=historical
                        or artifact['supervision']['cleanup_complete'] is not True
                        or request['source_sha256']!=source['sha256'] or request['source']!=source['path']
                        or status['status']!='complete' or status['cleanup_complete'] is not True
                        or status['result_sha256']!=declared['artifact_reference']['sha256']
                        or status['request_sha256']!=declared['job_request_reference']['sha256']):
                    raise ValueError('Complete original branch/request/status/source binding differs.')
                for asset in record['selection']['local_assets']:
                    if assets.get(asset['path'])!=asset:raise ValueError('Original selected asset is absent or changed.')
                if branch=='stems':self.separations.append(artifact)
                else:self.original_voice.append(artifact)
        self.document_bytes=encoded(self.original_documents)
        self.view_bytes=encoded((self.reports,self.separations,self.original_voice,self.original_journals))
        if self.reports[0]['source']['sha256'] == self.reports[1]['source']['sha256']:
            raise ValueError('The fixed pair must retain two distinct originals.')
        self.guard()

    def read_record(self, reference):
        path=Path(reference['path']);self.retain(path,reference)
        if reference['bytes']>16*1024**2:raise ValueError('Original metadata leaf exceeds16MiB.')
        raw=path.read_bytes()
        if (len(raw)!=reference['bytes'] or hashlib.sha256(raw).hexdigest()!=reference['sha256']
                or self.file_identity(path)!=self.proofs[path]):
            raise ValueError('Original metadata changed during semantic read.')
        value=json.loads(raw,parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        if not isinstance(value,dict):raise ValueError('Original metadata object required.')
        self.original_documents.append(value)
        return value

    def retain(self, path, expected=None):
        path = Path(path)
        if path in self.proofs:
            proof=self.proofs[path]
            self.prove_continuity(path,proof)
        else:
            proof=self.file_identity(path)
        if expected is not None and (proof[2] != expected['sha256']
                or ('bytes' in expected and proof[0][4] != expected['bytes'])):
            raise ValueError('Declared original evidence bytes differ.')
        if path in self.proofs and self.proofs[path] != proof:
            raise ValueError('An original evidence owner was replaced.')
        self.proofs[path] = proof
        return {'path':str(path),'bytes':proof[0][4],'sha256':proof[2]}

    def prove_continuity(self,path,proof):
        # Reuse only the original digest. No new leaf or parent can be adopted.
        s=path.lstat()
        original=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if (original!=proof[0] or parent_identity(path)!=proof[1]
                or path.is_symlink() or path.resolve(strict=True)!=path):
            raise ValueError('Original residual evidence continuity changed after an observer.')

    def pure(self, *, full=False):
        c,b = self.context,self.budget
        if (c.started,c.deadline,c.clock,c._supervisor_guard,c.memory_mib,c.available_floor_mib,c._launch,
                b.deadline,b.clock,b.supervisor_guard,b.reserve_render,b.reserve_baseline,b.memory_mib) != self.identity:
            raise ValueError('Original context or analysis deadline changed.')
        launch_bytes=None if c._launch is None else (str(c._launch[0]),c._launch[1],encoded(c._launch[2]))
        if launch_bytes!=self.launch_bytes:raise ValueError('Original launch semantics changed.')
        if (encoded(self.inputs)!=self.input_bytes or encoded(self.input_copy)!=self.input_bytes
                or encoded(self.original_documents)!=self.document_bytes
                or encoded((self.reports,self.separations,self.original_voice,self.original_journals))!=self.view_bytes):
            raise ValueError('Original diagnostic inputs or failed journal/complete branch semantics changed.')
        if encoded(c._closures)!=self.context_closures:
            raise ValueError('Original execution context closures changed.')
        if self.prepared != self.prepared_originals:
            raise ValueError('Prepared accompaniment lineage changed.')
        if tuple(sorted(self.current_code[0].parent.glob('*.py')))!=self.current_code:
            raise ValueError('Current diagnostic implementation membership changed.')
        if parent_identity(self.folder/'uncreated-leaf') != self.folder_parents:
            raise ValueError('Original experiment directory changed.')
        for path, proof in self.proofs.items():
            if full:
                if self.file_identity(path) != proof:
                    raise ValueError('Original residual evidence bytes or physical identity changed.')
            else:
                self.prove_continuity(path,proof)

    def guard(self):
        if self.terminal_attempted:raise ValueError('No callback after the terminal content proof.')
        self.context.guard()
        self.context.verify_dependencies()
        self.budget.guard_analysis()
        self.pure()

    def final(self):
        # Sample callback-capable clock first; all semantic/file proofs follow it.
        if self.terminal_attempted:raise ValueError('No callback after the terminal content proof.')
        observed = self.budget.clock()
        started = time.monotonic()
        self.pure()
        elapsed = time.monotonic()-started
        if (isinstance(observed,bool) or not isinstance(observed,(int,float))
                or not math.isfinite(observed) or not math.isfinite(elapsed) or elapsed < 0
                or observed+elapsed >= self.identity[7]-90):
            raise TimeoutError('The original analysis allowance expired; render reserve remains intact.')

    def final_full(self):
        """Exactly one terminal full-content pass after the last observer."""
        if self.terminal_attempted:raise ValueError('Terminal content proof cannot be retried.')
        self.terminal_attempted=True
        observed=self.budget.clock();started=time.monotonic()
        self.pure(full=True)
        elapsed=time.monotonic()-started
        if (isinstance(observed,bool) or not isinstance(observed,(int,float))
                or not math.isfinite(observed) or not math.isfinite(elapsed) or elapsed<0
                or observed+elapsed>=self.identity[7]-90):
            raise TimeoutError('Original analysis allowance expired during terminal content proof.')
        self.terminal_epoch=(observed,started)

    def terminal_continuity(self):
        """Callback-free original proof and deadline check after publication."""
        if self.terminal_epoch is None:raise ValueError('Terminal content proof has not completed.')
        observed,started=self.terminal_epoch
        self.pure()
        elapsed=time.monotonic()-started
        if not math.isfinite(elapsed) or elapsed<0 or observed+elapsed>=self.identity[7]-90:
            raise TimeoutError('Original analysis allowance expired during terminal publication.')

    def prepare(self, index):
        """One reusable exact FLOAT accompaniment sum, shared with beat/entry code."""
        import numpy as np
        import soundfile as sf
        if type(index) is not int or index not in (0,1) or index in self.preparation_attempted:
            raise ValueError('Prepare each admitted original exactly once.')
        self.preparation_attempted.add(index)
        self.guard()
        report = self.reports[index]
        separation = self.separations[index]
        if (not isinstance(separation,dict) or separation.get('status') != 'complete'
                or separation.get('source_sha256') != report['source']['sha256']
                or type(separation.get('canonical_frames')) is not int
                or separation['canonical_frames'] < FRAMES):
            raise ValueError('Full same-source completed separation covering30s is required.')
        separation_ref=self.retain(separation['result_path'])
        if (separation_ref['bytes']>16*1024**2
                or json.loads(Path(separation_ref['path']).read_bytes())!=separation):
            raise ValueError('Saved original separation differs from supplied report.')
        rows = separation['stems']
        if len(rows) != 4 or {r['name'] for r in rows} != {'drums','bass','other','vocals'}:
            raise ValueError('Original four-stem membership required.')
        selected = [next(r for r in rows if r['name']==name) for name in STEM_NAMES]
        for row in selected:
            if (row['frames'] != separation['canonical_frames'] or row['sample_rate_hz'] != RATE
                    or row['channels'] != 2 or row['time_origin_seconds'] != 0
                    or row['normalization_applied'] is not False):
                raise ValueError('No stem shifting, resampling, independent gain or unequal coverage allowed.')
            self.retain(row['path'],row)
        path = self.folder/f'accompaniment-{index}-opening30.wav'
        ancestry=parent_identity(path)
        owner = None
        try:
            with path.open('xb') as raw:
                s=os.fstat(raw.fileno());owner=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink)
                leaf=path.lstat()
                if (not stat.S_ISREG(s.st_mode) or s.st_nlink!=1 or parent_identity(path)!=ancestry
                        or (leaf.st_dev,leaf.st_ino,leaf.st_mode,leaf.st_nlink)!=owner):
                    raise ValueError('Accompaniment writer lost original path ownership.')
                with ExitStack() as stack:
                    inputs=[stack.enter_context(sf.SoundFile(r['path'])) for r in selected]
                    if any((x.frames,x.samplerate,x.channels,x.subtype)!=(separation['canonical_frames'],RATE,2,'FLOAT') for x in inputs):
                        raise ValueError('Stem native headers disagree with original separation.')
                    output=stack.enter_context(sf.SoundFile(raw,mode='w',samplerate=RATE,channels=2,
                        format='WAV',subtype='FLOAT',closefd=False))
                    for start in range(0,FRAMES,65536):
                        self.context.guard();self.budget.guard_analysis();self.pure(full=False)
                        count=min(65536,FRAMES-start)
                        blocks=[f.read(count,dtype='float64',always_2d=True) for f in inputs]
                        if any(x.shape!=(count,2) or not np.isfinite(x).all() for x in blocks):
                            raise ValueError('Incomplete/nonfinite accompaniment stem block.')
                        summed=np.asarray(blocks[0]+blocks[1]+blocks[2],dtype=np.float32)
                        if not np.isfinite(summed).all():raise ValueError('Nonfinite accompaniment sum.')
                        output.write(summed)
                raw.flush();os.fsync(raw.fileno())
                s=os.fstat(raw.fileno());fd=(s.st_dev,s.st_ino,s.st_mode,s.st_nlink,s.st_size,s.st_mtime_ns)
                if fd[:4]!=owner:raise ValueError('Original accompaniment writer changed.')
            ref=self.retain(path)
            if self.proofs[path][0][:6]!=fd or self.proofs[path][1]!=ancestry:
                raise ValueError('Accompaniment path differs from original writer.')
            lineage={'schema':'source-bound-accompaniment-opening-v1','source':deepcopy(report['source']),
                'baseline_report_semantic_sha256':hashlib.sha256(encoded(report)).hexdigest(),
                'separation_source_sha256':separation['source_sha256'],
                'separation_reference':separation_ref,
                'stems':deepcopy(selected),'derivative':ref,'sample_rate_hz':RATE,'channels':2,
                'start_canonical_frame':0,'end_canonical_frame':FRAMES,
                'sum_rule':'float32(float64(drums)+float64(bass)+float64(other))',
                'gain':1,'resampling':'none','native_source_frame_equivalence':'not_asserted',
                'original_native_timeline':deepcopy(self.original_voice[index]['source_timeline']),
                'baseline_only_report':True,'original_pair_status':'failed',
                'canonical_interval_seconds':[0,30],
                'mapping_scope':'Separation canonical44100 frame clock starts0; original native frame identity/resampler phase not inferred.',
                'semantic_stem_isolation_verified':False,'vocal_absence_certified':False}
            self.prepared[index]=encoded(lineage)
            self.prepared_originals[index]=encoded(lineage)
            self.final()
            return deepcopy(lineage)
        except BaseException as primary:
            try:
                if owner is not None and os.path.lexists(path):
                    s=path.lstat()
                    if ((s.st_dev,s.st_ino,s.st_mode,s.st_nlink)==owner
                            and parent_identity(path)==ancestry and not path.is_symlink()):path.unlink()
            except BaseException as secondary:
                primary.add_note('Owned accompaniment cleanup failed: '+str(secondary))
            raise

    def observe(self, index, *, pending_obligations):
        """One genuine residual inference; original mixture scores are reused only."""
        from djai.jobs import run_worker
        from djai.voice_activity_query import query_voice_activity
        from djai.automatic_analysis import _queue_publish
        if (type(index) is not int or index not in self.prepared or index in self.attempted or type(pending_obligations) is not int
                or not 1<=pending_obligations<=4):
            raise ValueError('Require one unattempted source and exact pending beat/voice obligation count.')
        self.attempted.add(index)
        self.guard()
        lineage=json.loads(self.prepared[index]);report=self.reports[index]
        allowance=self.budget.allowance(self.budget.deadline-90,pending_obligations)
        proof_started=time.monotonic()
        self.pure(full=False)
        allowance=max(0.,allowance-(time.monotonic()-proof_started))
        if allowance<5:
            self.final()
            return {'status':'deferred_budget','reason':'Existing5s voice startup floor unavailable',
                    'grant_seconds':allowance,'lineage':lineage,'vocal_absence_certified':False}
        artifact=run_worker(Path(lineage['derivative']['path']),self.folder/f'voice-{index}',
            module='djai.veracity_activity_worker',result_name='voice-activity.json',parameters={},
            timeout_seconds=allowance,memory_mib=3072)
        # Fatal worker failures propagate; no retry, score substitution or success fallback.
        artifact_ref=self.retain(artifact['result_path'])
        self.retain(artifact['canonical']['path'],artifact['canonical'])
        if artifact_ref['bytes']>16*1024**2 or json.loads(Path(artifact['result_path']).read_bytes())!=artifact:
            raise ValueError('Returned detector evidence differs from original saved result.')
        worker_folder=Path(artifact['result_path']).parent
        worker_records={leaf:self.retain(worker_folder/leaf) for leaf in ('job.json','job-status.json')}
        residual=query_voice_activity(artifact,source_sha256=lineage['derivative']['sha256'],start_seconds=0,end_seconds=30)
        original=self.original_voice[index]
        original_query=None
        if original is not None:
            original_query=query_voice_activity(original,source_sha256=report['source']['sha256'],start_seconds=0,end_seconds=30)
            if original['model']!=artifact['model']:raise ValueError('Original/residual detector model differs.')
        count=artifact['frame_count'];frames=artifact['canonical']['frames']
        boundary={'raw_nominal_support_canonical_samples':[-18467,18466],
            'smoothed_nominal_support_canonical_samples':[-27287,26971],
            'artificial_crop_end_affected_smoothed_indices':[k for k in range(count) if k*315+26971>=frames],
            'start_is_original_recording_edge':True,'end_is_artificial_crop':True,
            'resampler_support_calibrated':False,'frame_bins_are_vocal_intervals':False}
        result={'schema':POLICY,'status':'residual_detector_observations_only','lineage':lineage,
            'execution_scope':'new_whole600_diagnostic_context_not_original_customer_completion',
            'original_failed_journal_reference':deepcopy(self.input_copy['pair'][index]['failed_journal_reference']),
            'voice_artifact':artifact_ref,'residual_query':residual,'original_mixture_query':original_query,
            'worker_records':worker_records,
            'context_boundary':boundary,'grant_seconds':allowance,'pending_obligations_at_grant':pending_obligations,
            'comparison_scope':'Original mixture had full recording context; residual has an artificial30s edge and separate canonical downmix/resampling. Score differences are descriptive, not a causal leakage measurement.',
            'worker_resources':deepcopy(artifact['resources']),'original_deadline':self.identity[1],
            'analysis_deadline':self.identity[1]-90,'vocal_absence_certified':False,
            'entry_eligible':False,'arabic_accuracy_verified':False,'production_activation':False}
        output=self.folder/f'residual-observation-{index}.json';proof=None
        try:
            self.guard()
            proof=_queue_publish(output,result)
            self.proofs[output]=proof
            self.final()
            return result
        except BaseException as primary:
            try:
                if proof is not None and self.file_identity(output)==proof:output.unlink()
            except BaseException as secondary:
                primary.add_note('Owned observation cleanup failed: '+str(secondary))
            raise
