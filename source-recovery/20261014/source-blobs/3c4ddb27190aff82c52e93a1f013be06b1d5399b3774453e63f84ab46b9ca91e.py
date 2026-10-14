"""Inactive developer controller; real child process and original canonical caps."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

if __package__ in (None,''):
    from types import ModuleType
    name='_adjacent_set_subprocess_controller'
    package=ModuleType(name);package.__path__=[str(Path(__file__).resolve().parent)]
    if name in sys.modules:raise ValueError('Controller private namespace occupied.')
    sys.modules[name]=package;__package__=name
from . import authority as a
SOURCE_PROOFS=a.verify_origin()+a.verify_prerequisite()
SOURCE_PROOF_BYTES=a.encoded(SOURCE_PROOFS)
from djai import mix_controller as base
from djai.mix_controller import _Cancelled,_read_json
from djai.audio import ROOT,_hidden
from djai.cache import atomic_json,file_hash
from djai.mix_execution import EXECUTION_POLICY
import psutil

TIMEOUT_SECONDS=base.TIMEOUT_SECONDS
MEMORY_MIB=base.MEMORY_MIB
AVAILABLE_FLOOR_MIB=base.AVAILABLE_FLOOR_MIB
TERMINAL={'complete_TEST_set','unsupported','failed','cancelled'}


class IntroController(base.MixController):
    def __init__(self,paths,*,duration_seconds,instructions=None,output_root,test_reference=None):
        super().__init__(paths,duration_seconds=duration_seconds,instructions=instructions,output_root=output_root)
        if len(self.paths)!=2:raise ValueError('All required source IDs must be transported within the original track limit.')
        self._test_reference=deepcopy(test_reference);self._test_descriptor=None
        self._private_proofs=[];self._transport=None;self._output_owners=None;self._pause_completed=False
        self._state.update(candidate_scope='inactive_adjacent_set_subprocess_control',production_activation=False,
            automatic_eight_bar_qualification='unknown')

    def _capture_provenance(self):
        a.verify(SOURCE_PROOFS)
        if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:raise ValueError('Loaded original source proof buffer changed.')
        super()._capture_provenance()
        self._private_proofs=deepcopy(SOURCE_PROOFS)
        a.verify(SOURCE_PROOFS)
        # Bootstrap implementation authority is separate from exact114 inventory.
        archive=self.folder/'private-source';archive.mkdir()
        private=[]
        for index,row in enumerate(self._private_proofs):
            copy=archive/(str(index)+'-'+Path(row['path']).name)
            with Path(row['path']).open('rb') as source,copy.open('xb') as target:
                shutil.copyfileobj(source,target)
            saved=a.reference(copy)
            if (saved['bytes'],saved['sha256'])!=(row['bytes'],row['sha256']):
                raise ValueError('Private source archive differs from original.')
            private.extend((deepcopy(row),saved))
        self._private_proofs=private
        if self._test_reference is not None:
            from .controlled_provider import validate_descriptor
            self._test_descriptor,proof=validate_descriptor(self._test_reference,[str(p) for p in self.paths])
            self._private_proofs.append(proof)
        self._guard();a.verify(self._private_proofs)

    def _launch_extension(self):
        return {'mode':'explicit_owned_TEST_control' if self._test_reference else 'automatic_unknown',
            'private_authorities':deepcopy(self._private_proofs),'test_reference':deepcopy(self._test_reference)}

    def _verify_provenance_files(self,*,resource_checks=False):
        if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:raise ValueError('Loaded original source proof buffer changed.')
        a.verify(SOURCE_PROOFS)
        super()._verify_provenance_files(resource_checks=resource_checks)
        if self._private_proofs:a.verify(self._private_proofs)

    def _progress(self):
        # The original controller's core schema is not reinterpreted as success.
        self._state['candidate_worker_active']=self._process is not None and self._process.poll() is None

    def _pause_admission(self):
        if self._test_descriptor and self._test_descriptor.get('pause_parent_admission') and not self._pause_completed:
            self._pause_completed=True
            self._set(stage='awaiting_explicit_TEST_admission_release')
            release=self.folder/'TEST-admission-release.txt'
            while not release.exists():
                self._guard();self._sample();self._cancel.wait(.05)
            if release.read_bytes()!=b'release':raise ValueError('Invalid TEST admission release.')

    def _pause_final_publication(self):
        if self._test_descriptor and self._test_descriptor.get('pause_final_publication'):
            self._set(stage='awaiting_explicit_TEST_final_publication_release')
            release=self.folder/'TEST-final-publication-release.txt'
            while not release.exists():
                self._guard();self._sample();self._cancel.wait(.05)
            if release.read_bytes()!=b'release':raise ValueError('Invalid TEST final publication release.')

    def _capture_terminal_owners(self):
        """Read a finished child's ownership before any resource/provenance callback.

        This is cleanup authority only, not acceptance of its result or evidence.
        Original stdout descriptor and matching owned receipt are required.
        """
        try:
            row=a.reference(Path(self._state['stdout_path']))
            if row['physical'][:4]!=self._stdout_owner['identity'] or row['physical'][-1]!=self._stdout_owner['parents']:
                return
            value,_=a.read(row);persisted,_=a.read(a.reference(self.worker_root/'transport-result.json'))
            if value!=persisted or value.get('schema')!='adjacent-set-subprocess-worker-envelope-v1':return
            owners=value['original_publication_owners'];core=value['core_result'];folder=Path(core['manifest_path']).parent
            if (not folder.is_relative_to(self.worker_root) or folder.parent!=self.worker_root
                    or not folder.name.startswith('adjacent-set-') or core['manifest_path']!=str(folder/'result.json')
                    or owners['manifest']['path']!=str(folder/'result.json')):return
            if owners['output'] and owners['output']['path']!=str(folder/'mix.wav'):return
            self._output_owners=deepcopy(owners)
        except (OSError,ValueError,KeyError,TypeError):pass

    def _result(self,returncode):
        stdout=a.reference(Path(self._state['stdout_path']))
        if (stdout['physical'][:4]!=self._stdout_owner['identity']
                or stdout['physical'][-1]!=self._stdout_owner['parents']):
            raise ValueError('Original controller stdout descriptor or ancestry changed.')
        value,stdout=a.read(stdout)
        receipt_path=self.worker_root/'transport-result.json'
        receipt=a.reference(receipt_path);persisted,receipt=a.read(receipt)
        if value!=persisted or value.get('schema')!='adjacent-set-subprocess-worker-envelope-v1':
            raise ValueError('Original worker transport/stdout association differs.')
        self._output_owners=deepcopy(value['original_publication_owners'])
        self._retain(stdout);self._retain(receipt)
        self._pause_admission()
        execution=value['execution'];launch=_read_json(Path(self._state['worker_launch_path']))
        for key in ('started_monotonic','deadline_monotonic','supervisor_pid','supervisor_birth'):
            if execution[key]!=launch['execution'][key]:raise ValueError('Worker reset original controller grant.')
        if (execution['supervisor_pid']!=os.getpid() or execution['worker_pid']!=self._process.pid
                or execution['worker_birth']!=self._root_birth or execution['worker_pid']==execution['supervisor_pid']
                or execution['production_source_count']!=116):
            raise ValueError('Worker/controller process identities or full source inventory differ.')
        if execution['launch_reference']['sha256']!=self._state['worker_launch_sha256']:
            raise ValueError('Worker lost its original launch reference.')
        if value['mode']!=launch['set_connection']['mode'] or value['production_activation'] is not False:
            raise ValueError('Worker changed its explicit evidence mode.')
        core=value['core_result'];core_ref=value['core_result_reference'];core_file,core_proof=a.read(core_ref)
        manifest=Path(core['manifest_path'])
        if (core_file!=core or not manifest.is_relative_to(self.worker_root) or manifest.name!='result.json'
                or core_ref['path']!=str(manifest) or core['status']!=value['status']
                or core.get('production_activation') is not False):
            raise ValueError('Owned core result differs from worker transport.')
        owner=self._output_owners['manifest'];physical=core_proof['physical']
        if (physical[:3]!=tuple(owner['identity']) or physical[3]!=owner['nlink']
                or a.encoded(physical[-1])!=a.encoded(owner['parents'])):
            raise ValueError('Original core publication descriptor or ancestors changed.')
        self._verify_core(core,manifest)
        if (core['status']=='complete_TEST_set' and (returncode!=0 or self._test_reference is None)):
            raise ValueError('Unqualified real observation claimed completed TEST output.')
        if core['status']=='unsupported' and returncode!=2:raise ValueError('Unsupported worker exit differs.')
        if core['status'] not in {'unsupported','complete_TEST_set'}:raise ValueError('Unexpected worker terminal state.')
        for row in (stdout,receipt,core_proof):self._retain(row)
        self._transport=deepcopy(value)
        self._set(worker_manifest_path=str(manifest),returncode=returncode)
        return core['status']

    def _bind(self,row,*,owned_root=None):
        path=Path(row['path'])
        if owned_root is not None and not path.is_relative_to(owned_root):raise ValueError('Private publication escaped core folder.')
        value,proof=a.read(row);self._retain(proof)
        return value

    def _retain(self,row):
        path=Path(row['path']);previous=self._pending_authorities.get(path)
        if previous is not None and a.encoded(previous)!=a.encoded(row):
            raise ValueError('Original parent transport authority changed; no rebaseline.')
        self._pending_authorities[path]=deepcopy(row)

    def _verify_core(self,core,folder_manifest):
        from djai.automatic_analysis import verify_dependency_closure
        from djai.contracts import validate_report
        from .connection import load,observe,require_safe
        folder=folder_manifest.parent
        request=self._bind(core['request_reference'],owned_root=folder)
        digest=request['request_sha256'];without={k:v for k,v in request.items() if k!='request_sha256'}
        import hashlib
        if hashlib.sha256(a.encoded(without)).hexdigest()!=digest:raise ValueError('Normalized request digest differs.')
        if (request['target_frames']!=round(self.duration_seconds*44100)
                or request['requested_duration_seconds']!=self.duration_seconds
                or request['instructions']['text']!=(self.instructions or '')
                or [t['source_path'] for t in request['tracks']]!=[str(p) for p in self.paths]):
            raise ValueError('Private normalized customer request changed.')
        maps,closures=core['map_references'],core['automatic_closures']
        if len(maps)!=len(self.paths) or len(closures)!=len(self.paths):raise ValueError('Private source/map closure coverage differs.')
        reports=[]
        for index,(row,closure,source,track) in enumerate(zip(maps,closures,self._sources,request['tracks'])):
            if (track['source_sha256']!=source['sha256'] or track['source_bytes']!=source['size']
                    or Path(row['path'])!=folder/('map-'+track['track_id']+'.json')):
                raise ValueError('Private map changed original upload binding.')
            verify_dependency_closure(closure)
            if closure['source_sha256']!=source['sha256']:raise ValueError('Automatic source closure differs.')
            for dependency in closure['dependencies']:
                if not self._automatic_dependency_allowed(dependency,folder):raise ValueError('Automatic closure dependency escaped original scope.')
                self._retain(a.prove(dependency))
            report=self._bind(row,owned_root=folder);original=self._bind(next(d for d in closure['dependencies'] if d['role']=='automatic_map'),owned_root=folder)
            if report!=original or report['source']['sha256']!=source['sha256']:raise ValueError('Canonical/original report differs.')
            validate_report(report);reports.append(report)
        decision=self._bind(core['automatic_decision_reference'],owned_root=folder)
        if (decision.get('schema')!='adjacent-set-automatic-eligibility-v1' or decision.get('status')!='unsupported'
                or decision.get('track_ids')!=[t['track_id'] for t in request['tracks']]
                or decision.get('original_report_sha256')!=[hashlib.sha256(a.encoded(r)).hexdigest() for r in reports]):
            raise ValueError('Original automatic all-set unsupported decision was promoted or changed.')
        from .natural_profile import observe_natural_profile_requirements
        if decision.get('natural_profile_requirements')!=observe_natural_profile_requirements(request,reports):
            raise ValueError('Natural receipt requirements were relabelled or promoted.')
        if core['status']=='unsupported':
            if 'rendered' in core or list(folder.rglob('mix.wav')):raise ValueError('Unsupported decision published playable output.')
            return
        if core['qualification']!='independently_composed_TEST_only' or core['automatic_eligibility']!='unsupported':
            raise ValueError('TEST result mislabeled musical qualification.')
        clock=self._bind(core['planning_reference'],owned_root=folder);modules=load()
        expected=modules['set_clock'].build_set_clock(deepcopy(clock['clock_input_reference']))
        if a.encoded(expected)!=a.encoded(clock) or clock['status']!='planned_TEST_set':
            raise ValueError('Original all-required-track clock changed.')
        entries=core.get('prepared_entry_references')
        if (type(entries) is not list or len(entries)!=2 or
                {e['track_id'] for e in entries}!={t['track_id'] for t in request['tracks']}):
            raise ValueError('Every original upload must have one prepared entry.')
        for entry in entries:
            if entry['prepared_bar_count']!=8 or entry['audible_occurrence_added'] is not False:
                raise ValueError('Preparation may not add another audible prefix.')
            proof_rows=entry['preparation_authorities']
            modules['intro_contract']._verify(modules['component_deck'].unique_original_proofs(proof_rows))
            for row in proof_rows:self._retain(a.reference(Path(row['path'])))
            packed=self._bind(entry['component_manifest_reference'],owned_root=folder)
            if packed['retained_dependencies']!=proof_rows[:-1]:
                raise ValueError('Prepared entry original dependency association differs.')
            modules['intro_contract']._verify(modules['component_deck'].unique_original_proofs(proof_rows))
        words=self._bind(core['word_observation_reference'],owned_root=folder)
        protected=words['test_protected_intervals']
        if protected!={}:raise ValueError('This transport descriptor does not authorize invented protected intervals.')
        observed=observe(request,reports,clock,protected)
        if a.encoded(words)!=a.encoded(observed):raise ValueError('Original all-set source-word observation changed.')
        require_safe(observed)
        rendered=core['rendered'];output=Path(rendered['path'])
        if output!=folder/'mix.wav' or rendered['frames']!=request['target_frames'] or rendered['sample_rate_hz']!=44100 or rendered['channels']!=2:
            raise ValueError('Rendered output differs from exact customer target.')
        detail=self._bind(rendered['manifest_reference'],owned_root=folder)
        if (detail.get('schema')!='adjacent-all-track-render-v1' or detail.get('status')!='complete_TEST_set'
                or detail['asset_references']!=rendered['asset_references']
                or detail['clock_sha256']!=hashlib.sha256(a.encoded(clock)).hexdigest()
                or any(detail[k]!=rendered[k] for k in ('path','bytes','sha256','frames','sample_rate_hz','channels','global_constant_attenuation'))):
            raise ValueError('Original whole-set rendered manifest association differs.')
        assets=[self._bind(row,owned_root=folder) for row in rendered['asset_references']]
        if len(assets)!=2*len(self.paths)-1 or len(assets)!=len(clock['prepared_events']):
            raise ValueError('Prepared original/copy membership omitted an uploaded track.')
        for asset,event in zip(assets,clock['prepared_events']):
            if a.encoded(asset['event'])!=a.encoded(event):raise ValueError('Prepared source clock event differs.')
        proofs=detail['retained_dependencies']
        for row in proofs:
            checked=(modules['component_deck']._receipt_proof(Path(row['path'])) if row['bytes']==0 else modules['intro_contract']._proof(row))
            if a.encoded(checked['physical'])!=a.encoded(row['physical']):raise ValueError('Original renderer dependency changed.')
            self._retain(a.reference(Path(row['path'])))
        output_rows=[r for r in proofs if r['path']==str(output)]
        if len(output_rows)!=1 or output_rows[0]['sha256']!=rendered['sha256']:raise ValueError('Rendered original output authority differs.')
        import soundfile as sf
        info=sf.info(output)
        if (info.frames,info.samplerate,info.channels,info.subtype)!=(request['target_frames'],44100,2,'FLOAT'):
            raise ValueError('Actual prepared PCM target header differs.')
        # After header callbacks repeat the original output and all dependency proof.
        for row in proofs:
            checked=(modules['component_deck']._receipt_proof(Path(row['path'])) if row['bytes']==0 else modules['intro_contract']._proof(row))
            if a.encoded(checked['physical'])!=a.encoded(row['physical']):raise ValueError('Renderer authority changed after PCM header.')

    def _publish_verified_complete(self):
        if self._result(self._state['returncode'])!='complete_TEST_set':raise ValueError('No verified TEST completion.')
        self._guard();self._verify_provenance_files();a.verify(list(self._pending_authorities.values()))
        rendered=self._transport['core_result']['rendered']
        self._set(status='complete_TEST_set',stage='complete_TEST_set',output_path=rendered['path'],
            output_sha256=rendered['sha256'],frames=rendered['frames'],sample_rate_hz=44100)
        started=time.monotonic();observed=self._clock()
        self._verify_provenance_files();a.verify(list(self._pending_authorities.values()))
        if observed+time.monotonic()-started>=self._started+600:raise TimeoutError('Original controller deadline expired during publication proof.')

    def _retract(self):
        if self._output_owners:a.remove_connection_owners(self._output_owners)
        for key in ('output_path','output_sha256','frames','sample_rate_hz'):self._state.pop(key,None)

    def _run(self):
        self._started = self._clock()
        final_status = None
        try:
            self._set(status='running', stage='preparing')
            self._capture_provenance()
            self._verify_provenance()
            python = Path(sys.executable)
            if python.name.lower() == 'pythonw.exe':
                python = python.with_name('python.exe')
            parent = psutil.Process(os.getpid())
            launch = {'launch_schema_version': '1.0', 'paths': [str(p) for p in self.paths],
                'duration_seconds': self.duration_seconds, 'instructions': self.instructions,
                'output_root': str(self.worker_root), 'execution': {
                'policy_version': EXECUTION_POLICY,
                'started_monotonic': self._started, 'deadline_monotonic': self._started+TIMEOUT_SECONDS,
                'memory_mib': MEMORY_MIB, 'available_floor_mib': AVAILABLE_FLOOR_MIB,
                'worker_root': str(self.worker_root), 'supervisor_pid': parent.pid,
                'supervisor_birth': parent.create_time(), 'source_identities': deepcopy(self._sources),
                'implementation': deepcopy(self._state['implementation'])}, 'set_connection':self._launch_extension()}
            # Freeze the original transport representation before publication.
            # Physical tuples become JSON arrays without changing their values,
            # original grant, source references or controller/worker identity.
            launch = json.loads(a.encoded(launch))
            launch_path = self.folder/'worker-launch.json'
            # Preserve every original JSON value within the unchanged typed-launch cap.
            if len(a.encoded(launch)) > 2*1024**2:
                raise ValueError('Private launch exceeds its unchanged 2 MiB JSON budget.')
            launch_proof = a.publish(launch_path, launch)
            self._private_proofs.append(deepcopy(launch_proof))
            readback, _ = a.read(launch_proof)
            if readback != launch:
                raise ValueError('Private worker launch changed during publication.')
            launch_identity = launch_proof['sha256']
            self._set(worker_launch_path=str(launch_path), worker_launch_sha256=launch_identity)
            args = [str(python), '-B', str(a.HERE/'worker.py'), '--launch', str(launch_path), '--sha256', launch_identity]
            environment = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8',
                               OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
            self._guard()
            with Path(self._state['stdout_path']).open('wb') as out, Path(self._state['stderr_path']).open('wb') as err:
                self._stdout_owner={'identity':(os.fstat(out.fileno()).st_dev,os.fstat(out.fileno()).st_ino,os.fstat(out.fileno()).st_mode,os.fstat(out.fileno()).st_nlink),
                    'parents':a.physical(Path(self._state['stdout_path']))[-1]}
                self._process = subprocess.Popen(args, cwd=ROOT, env=environment, stdin=subprocess.DEVNULL,
                                                 stdout=out, stderr=err, **_hidden())
                with self._lock:
                    self._state.update(cleanup_complete=False, cleanup_state='active')
                try:
                    self._root_birth = psutil.Process(self._process.pid).create_time()
                    self._owned[self._process.pid] = self._root_birth
                except psutil.NoSuchProcess:
                    if self._process.poll() is None:
                        raise RuntimeError('Cannot establish identity of the launched mix process.')
                self._set(cleanup_complete=False, cleanup_state='active')
                while self._process.poll() is None:
                    self._guard()
                    self._sample()
                    self._progress()
                    self._set()
                    self._cancel.wait(.2)
                returncode = self._process.poll()
                self._set(returncode=returncode)
            self._capture_terminal_owners()
            self._guard()
            self._sample()
            self._verify_provenance()
            final_status = self._result(returncode)
        except BaseException as error:
            final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
            self._set_safe(failed_at_stage=self._state['stage'], stage='stopping',
                           error={'type': type(error).__name__, 'message': str(error)[:2000]})
        finally:
            self._set_safe(stage='stopping')
            if self._process is not None:
                try:
                    self._stop_owned()
                    self._set_safe(cleanup_complete=True, cleanup_state='verified')
                except Exception as error:
                    final_status = 'failed'
                    self._set_safe(cleanup_complete=False, cleanup_state='incomplete',
                                   cleanup_error={'type': type(error).__name__, 'message': str(error)[:2000]})
            # A terminal snapshot lets the UI close or launch another job.
            # Publish it only after owned-process termination has finished.
            if self._state.get('persistence_error'):
                final_status = 'failed'
            if final_status == 'complete_TEST_set':
                try:
                    self._guard()
                    self._sample()
                    final_status = self._result(self._state['returncode'])
                except BaseException as error:
                    final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                    self._set_safe(error={'type': type(error).__name__, 'message': str(error)[:2000]})
            if final_status is not None:
                if final_status == 'complete_TEST_set':
                    try:
                        self._publish_verified_complete()
                    except BaseException as error:
                        final_status = 'cancelled' if isinstance(error, (_Cancelled, KeyboardInterrupt)) else 'failed'
                        with self._lock:
                            for name in ('output_path', 'output_sha256', 'frames', 'sample_rate_hz'):
                                self._state.pop(name, None)
                        self._set_safe(status=final_status, stage=final_status,
                                       error={'type': type(error).__name__, 'message': str(error)[:2000]})
                else:
                    self._set_safe(status=final_status, stage=final_status)
            else:
                self._set_safe()
            if final_status not in {'complete_TEST_set','unsupported'}:self._retract()

    def public_result(self):
        state=self.snapshot()
        if state['status'] not in TERMINAL:raise RuntimeError('Private controller is not terminal.')
        if (state['status'] in {'unsupported','complete_TEST_set'} and state.get('cleanup_complete') is True
                and self._transport is not None and not any(state.get(k) for k in ('error','cleanup_error','persistence_error'))):
            try:
                self._verify_provenance_files();a.verify(list(self._pending_authorities.values()));self._check_cancellation_deadline()
                return {'schema':'adjacent-set-subprocess-controller-result-v1','status':state['status'],
                    'worker_envelope':deepcopy(self._transport),'controller_state':state,
                    'production_activation':False,'automatic_eligibility':'unsupported'}
            except BaseException as error:
                self._retract();self._set_safe(status='failed',stage='failed',error={'type':type(error).__name__,'message':str(error)[:2000]})
                state=self.snapshot()
        self._retract()
        return {'schema':'adjacent-set-subprocess-controller-result-v1','status':state['status'],
            'controller_state':state,'accepted_render':None,'production_activation':False,'automatic_eligibility':'unsupported'}


def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--request',required=True);parser.add_argument('--sha256',required=True)
    args=parser.parse_args();request_ref=a.reference(Path(args.request))
    if request_ref['sha256']!=args.sha256:raise ValueError('Controller request differs from argv digest.')
    request,proof=a.read(request_ref)
    if request.get('schema')!='adjacent-set-subprocess-controller-request-v1':raise ValueError('Unknown internal request schema.')
    controller=IntroController(request['paths'],duration_seconds=request['duration_seconds'],instructions=request.get('instructions'),
        output_root=request['output_root'],test_reference=request.get('test_reference'))
    public_receipt=None
    controller.start()
    try:
        while controller._thread.is_alive():
            cancel=Path(request['cancel_path']) if request.get('cancel_path') else None
            if cancel and cancel.exists():controller.cancel()
            controller.join(.1)
        a.prove(proof);result=controller.public_result()
        public_receipt=a.publish(controller.folder/'public-result.json',result)
        if result['status'] in {'unsupported','complete_TEST_set'}:
            controller._pause_final_publication()
            controller._guard()
            observed=controller._clock();proof_started=time.monotonic()
            a.prove(proof);controller._verify_provenance_files();a.verify(list(controller._pending_authorities.values())+[public_receipt])
            if observed+time.monotonic()-proof_started>=controller._started+600:
                raise TimeoutError('Original grant expired during final controller publication proof.')
        else:
            # Failure publication does not re-enter an acceptance cancellation
            # guard or require provenance capture to have completed. It retains
            # only the original CLI, loaded source and owned receipt authority.
            a.prove(proof);a.verify(SOURCE_PROOFS+[public_receipt])
            if a.encoded(SOURCE_PROOFS)!=SOURCE_PROOF_BYTES:
                raise ValueError('Loaded original source proof buffer changed.')
        print(json.dumps(result,ensure_ascii=False,allow_nan=False))
        return 0 if result['status']=='complete_TEST_set' else 2 if result['status']=='unsupported' else 1
    except BaseException as error:
        if public_receipt is not None:a.remove_owned(public_receipt)
        controller.cancel();controller.join();controller._retract()
        controller._set_safe(status='failed',stage='failed',error={'type':type(error).__name__,'message':str(error)[:2000]})
        try:
            a.publish(controller.folder/'public-failure.json',{'schema':'adjacent-set-subprocess-controller-result-v1',
                'status':'failed','accepted_render':None,'controller_state':controller.snapshot(),'production_activation':False})
        except BaseException as secondary:error.add_note('Failure journal unavailable: '+str(secondary)[:1000])
        raise


if __name__=='__main__':
    raise SystemExit(main())
