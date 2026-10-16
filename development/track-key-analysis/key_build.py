"""Pinned public libKeyFinder cloud build; outer600s/3072MiB guard required."""
import argparse,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
URL='https://github.com/mixxxdj/libkeyfinder.git'
COMMIT='b33b5a88e04a5182dd19c38c57762925631118fd'
ADAPTER_SHA='cd04ca6ba56fe9f0ac373b7ac0b0aaae90ead1909d7b90990ad23dce563f74fa'
def need(value):
    if not value:raise ValueError('key_build_binding_invalid')
def identity(path):
    with Path(path).open('rb') as f:return {'bytes':Path(path).stat().st_size,'sha256':hashlib.file_digest(f,'sha256').hexdigest()}
def build(adapter_path,output_root):
    started=time.monotonic();adapter=Path(adapter_path).absolute();root=Path(output_root).absolute()
    need(not any(os.environ.get(k) for k in ('GH_TOKEN','GITHUB_TOKEN','MVSEP_API_KEY')))
    need(adapter.is_file() and not adapter.is_symlink() and not root.exists() and not root.is_symlink())
    need(not adapter.resolve().is_relative_to(root.resolve()) and identity(adapter)['sha256']==ADAPTER_SHA)
    tools={name:Path(shutil.which(name) or '').resolve(strict=True) for name in ('git','cmake','g++','pkg-config')}
    need(all(p.is_file() for p in tools.values()));before={p:identity(p) for p in (adapter,Path(__file__),*tools.values())}
    root.mkdir(parents=True);repo=root/'source';build_dir=root/'build';install=root/'install';binary=root/'keyfinder-pcm'
    env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull)
    commands=[]
    def run(argv):
        remaining=600-(time.monotonic()-started);need(remaining>0)
        result=subprocess.run([str(x) for x in argv],capture_output=True,timeout=remaining,env=env)
        commands.append({'argv':[str(x) for x in argv],'returncode':result.returncode,
            'stdout_sha256':hashlib.sha256(result.stdout).hexdigest(),'stderr_sha256':hashlib.sha256(result.stderr).hexdigest()})
        need(result.returncode==0 and len(result.stdout)<=4*1024**2 and len(result.stderr)<=4*1024**2)
        return result.stdout.decode('utf-8',errors='strict')
    git=lambda *args:run([tools['git'],'-C',repo,*args]).strip()
    versions={name:run([path,'--version']).splitlines()[0] for name,path in tools.items()}
    fftw_version=run([tools['pkg-config'],'--modversion','fftw3']).strip();need(bool(fftw_version))
    run([tools['git'],'clone','--no-checkout','--no-recurse-submodules','--filter=blob:none','--depth','1',URL,repo])
    git('fetch','--depth','1','origin',COMMIT);git('checkout','--detach',COMMIT)
    need(git('remote','get-url','origin')==URL and git('rev-parse','HEAD')==COMMIT)
    need(git('status','--porcelain','--untracked-files=all')=='')
    listing=git('ls-tree','-r','--full-tree','HEAD');need(not any(x.startswith('160000 ') for x in listing.splitlines()))
    tree=git('rev-parse','HEAD^{tree}');need(len(tree)==40)
    tracked=run([tools['git'],'-C',repo,'ls-files','-z']).split('\0');source_files={}
    for name in filter(None,tracked):
        p=repo/name;need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(repo.resolve()));source_files[name]=identity(p)
    need('LICENSE' in source_files and 'CMakeLists.txt' in source_files)
    license_copy=root/'LICENSE.libKeyFinder';shutil.copyfile(repo/'LICENSE',license_copy);need(identity(license_copy)==source_files['LICENSE'])
    run([tools['cmake'],'-S',repo,'-B',build_dir,'-DBUILD_SHARED_LIBS=OFF','-DBUILD_TESTING=OFF',
        '-DCMAKE_BUILD_TYPE=Release','-DCMAKE_INSTALL_PREFIX='+str(install)])
    run([tools['cmake'],'--build',build_dir,'--parallel','2']);run([tools['cmake'],'--install',build_dir])
    manifest=build_dir/'install_manifest.txt';need(manifest.is_file() and not manifest.is_symlink())
    installed=[Path(x) for x in manifest.read_text().splitlines() if x]
    need(installed and all(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(install.resolve()) for p in installed))
    candidates=[p for p in installed if p.name=='libkeyfinder.a'];need(len(candidates)==1);library=candidates[0]
    headers=[p for p in installed if p.name=='keyfinder.h' and p.parent.name=='keyfinder'];need(len(headers)==1)
    before.update({manifest:identity(manifest),**{p:identity(p) for p in installed}})
    run([tools['g++'],'-std=c++11','-O2',adapter,'-I'+str(headers[0].parent.parent),library,'-lfftw3','-pthread','-o',binary])
    need(binary.is_file() and not binary.is_symlink())
    need(git('rev-parse','HEAD')==COMMIT and git('rev-parse','HEAD^{tree}')==tree and git('status','--porcelain','--untracked-files=all')=='')
    need(all(identity(repo/name)==pin for name,pin in source_files.items()) and all(identity(p)==pin for p,pin in before.items()))
    need(time.monotonic()-started<600)
    result={'schema':'pinned_keyfinder_cloud_build_v1','status':'key_build_complete','source':{'repository':URL,'commit':COMMIT,'tree':tree,
        'tracked_file_identities':source_files,'clean_worktree_rechecked':True,'submodules_present':False},
        'license':{'identity':identity(license_copy),'retained_path':str(license_copy),'declared':'GPL-3.0-or-later'},
        'adapter_identity':before[adapter],'static_library':{'path':str(library),'identity':identity(library)},
        'binary':{'path':str(binary),'identity':identity(binary)},'install_manifest':{'path':str(manifest),'identity':identity(manifest)},
        'installed_file_identities':{str(p):before[p] for p in installed},
        'tools':{name:{'path':str(path),'version':versions[name],'identity':before[path]} for name,path in tools.items()},
        'fftw3_pkg_version':fftw_version,'commands':commands,'all_observed_sources_and_tools_unchanged':True,
        'upstream_tests_run':False,'compiled_adapter_controls_run':False,'actual_key_inference_run':False,
        'wrapper_identity':before[Path(__file__)],'renderer_activation':False,'musical_acceptance':False,
        'limitations':['Caller must provide outer600s/3072MiB process-tree guard and existing compiler/CMake/FFTW3 dependencies.',
            'Static libKeyFinder is selected from this build install manifest; FFTW3 is linked through the compiler system library search.',
            'This receipt establishes build provenance, not real-song key accuracy, distribution clearance or cue authority.']}
    with (root/'KEY-BUILD.json').open('x',encoding='utf8',newline='\n') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    return result
def main():
    p=argparse.ArgumentParser();p.add_argument('--cpp',required=True,type=Path);p.add_argument('--work-root',required=True,type=Path);a=p.parse_args()
    try:
        result=build(a.cpp,a.work_root);print(json.dumps({'status':result['status'],'binary':result['binary'],'actual_key_inference_run':False}));return 0
    except Exception as error:print(json.dumps({'status':'key_build_refused','exception_type':type(error).__name__,'renderer_activation':False}));return 1
if __name__=='__main__':raise SystemExit(main())
