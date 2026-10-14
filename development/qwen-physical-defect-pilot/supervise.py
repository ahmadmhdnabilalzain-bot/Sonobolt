"""Separate fixed large-model profile; original jobs.py/3GiB guards stay unchanged."""
import hashlib,json,os,subprocess,time,sys
from pathlib import Path
import psutil
from djai.jobs import _ObservedTree,WorkerResourceError,WorkerIntegrityError

PROFILE={'process_tree_mib':49152,'available_floor_mib':4096,'minimum_launch_mib':53248,'deadline_seconds':900}
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,data):
    Path(p).write_text(json.dumps(data,indent=2,sort_keys=True,allow_nan=False)+'\n')
def execute(command,folder,bindings,*,deadline_seconds=900,_test_limits=None):
    """Fatal observed PID/birth cleanup; truthful result even on supervisor failure."""
    assert 0<deadline_seconds<=900
    limits=dict(PROFILE,deadline_seconds=deadline_seconds) if _test_limits is None else _test_limits
    if _test_limits is None:
        assert len(command)==4 and command[:2]==[sys.executable,'-B']
        assert Path(command[2]).resolve()==Path(__file__).parent/'worker.py'
    started=time.monotonic()
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    frozen={}
    status={'schema':'qwen-physical-pilot-large-profile-v1','status':'preparing','command':command,
            'limits':limits,'input_source_hashes':frozen,'cleanup_complete':False,
            'containment':'published820e_observed_pid_birth','unobserved_descendants_excluded':True}
    owner=None;process=None;peak=0;error=None
    save(folder/'status.json',status)
    def bounded_sha(path):
        digest=hashlib.sha256()
        with Path(path).open('rb') as stream:
            while True:
                if time.monotonic()-started>limits['deadline_seconds']:raise WorkerResourceError('Input/source binding deadline')
                chunk=stream.read(8*1024**2)
                if not chunk:break
                digest.update(chunk)
        return digest.hexdigest()
    def current():
        if any(bounded_sha(p)!=v for p,v in frozen.items()):raise WorkerIntegrityError('Frozen input/source/dependency drift')
    try:
        for p in bindings:frozen[str(Path(p).resolve())]=bounded_sha(p)
        current()
        if psutil.virtual_memory().available<limits['minimum_launch_mib']*1024**2:raise WorkerResourceError('Insufficient launch headroom')
        if time.monotonic()-started>limits['deadline_seconds']:raise WorkerResourceError('Deadline before worker launch')
        status['status']='running';save(folder/'status.json',status)
        with (folder/'stdout.txt').open('wb') as out,(folder/'stderr.txt').open('wb') as err:
            process=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=out,stderr=err,start_new_session=True)
            owner=_ObservedTree(process);owner.discover(initial=True)
            while True:
                peak=max(peak,owner.rss())
                if peak>limits['process_tree_mib']*1024**2:raise WorkerResourceError('Process tree memory ceiling')
                if psutil.virtual_memory().available<limits['available_floor_mib']*1024**2:raise WorkerResourceError('Available-memory floor')
                if time.monotonic()-started>limits['deadline_seconds']:raise WorkerResourceError('Case deadline')
                if process.poll() is not None:break
                time.sleep(.05)
            if process.returncode:raise RuntimeError('Worker exit '+str(process.returncode))
    except BaseException as failure:error=failure
    finally:
        try:
            if owner:owner.stop()
            elif process:raise RuntimeError('Launched root ownership was not established')
            status['cleanup_complete']=True
        except BaseException as cleanup:
            status['cleanup_error']=repr(cleanup)
            if error is None:error=cleanup
        status.update(status='failed' if error else 'complete',returncode=None if process is None else process.returncode,
                      elapsed_seconds=time.monotonic()-started,peak_process_tree_rss_mib=peak/1024**2,
                      observed_process_identities=[] if owner is None else [{'pid':p,'birth':b} for p,b in owner.owned.items()])
        if error:status['error']=repr(error)
        for name in ('stdout.txt','stderr.txt'):
            if (folder/name).exists():status[name+'_sha256']=sha(folder/name)
        try:current();status['source_inventory_unchanged']=len(frozen)==len(set(str(Path(p).resolve()) for p in bindings))
        except BaseException as binding:
            status['source_inventory_unchanged']=False;status['binding_error']=repr(binding)
            if error is None:error=binding;status['status']='failed'
        if not status['source_inventory_unchanged'] and error is None:error=WorkerIntegrityError('Final binding drift');status['status']='failed'
        if time.monotonic()-started>limits['deadline_seconds'] and error is None:
            error=WorkerResourceError('Final binding exceeded case deadline');status['status']='failed';status['error']=repr(error)
        status['elapsed_seconds']=time.monotonic()-started
        save(folder/'status.json',status)
    if error:raise error
    return status
