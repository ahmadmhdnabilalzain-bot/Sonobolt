"""RED baseline: repeat the existing single-recording pattern, not a real CLI.

Do not execute this with real models. It intentionally retains fresh budgets,
default selection and lacks comparison-wide final authority checks. Frozen RED
fixtures reach these concrete failures through actual automatic orchestration.
No __main__, downloads, installation or production-route change is present.
"""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import time

from djai.automatic_analysis import (LocalAdapters, SharedJobBudget, FatalAnalysisError,
    analyze_automatic, capture_dependency_closure, verify_dependency_closure)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKENDS = ('base', 'turbo-int8')
LIMITS = {'deadline_seconds':600, 'memory_mib':3072, 'available_floor_mib':256}


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publication = _load(HERE/'publication.py', 'arabic_comparison_publication')


def load_references():
    return _load(HERE/'reference_candidate.py', 'arabic_comparison_references')


def load_backend(project_root):
    return _load(Path(project_root)/'development/arabic-backend-comparison-candidate/backend_candidate.py',
                 'arabic_comparison_backend')


def frozen_code(project_root):
    root=Path(project_root)
    paths=[Path(__file__),Path(publication.__file__),HERE/'reference_candidate.py',
           root/'development/arabic-backend-comparison-candidate/backend_candidate.py',
           root/'development/arabic-diagnostic-candidate/arabic_candidate.py',
           *sorted((root/'src/djai').glob('*.py'))]
    return [publication._identity(path) for path in paths]


def runtime_inventory():
    """Future fixed package-code inventory; no runtime import or network allowed."""
    raise NotImplementedError('Actual installed package closure requires the connected driver RED.')


def run_comparison(project_root, *, output_root, supervisor_guard, clock=time.monotonic):
    """Unsafe RED scaffold with no CLI: parent must run only frozen tiny tests."""
    if not callable(supervisor_guard):raise ValueError('A live enclosing supervisor guard is required.')
    started=clock()
    root=Path(project_root).resolve();folder=Path(output_root).resolve()
    folder.mkdir(parents=True,exist_ok=False)
    references=load_references()
    bundle=references.prepare_references(root)
    runtime=runtime_inventory();code=frozen_code(root)
    result={'status':'running','scope':deepcopy(bundle['scope']),'limits':dict(LIMITS),'cases':[]}
    for index, reference in enumerate(bundle['references']):
        for backend in BACKENDS:
            result['cases'].append({'source_index':index,'backend':backend,'status':'pending',
                'recording_family':reference['provenance']['recording_family'],'diagnostic':None})
    protocol={'references':bundle,'runtime':runtime,'code':code,'limits':dict(LIMITS),
              'planned_cases':deepcopy(result['cases']),'started_monotonic':started}
    publication._save_bound(folder/'protocol.json',protocol)
    references.verify_references(bundle)
    backend_helper=load_backend(root)
    class Scope(LocalAdapters):
        def discover(self,branch):
            return super().discover(branch) if branch.name in {'sound_candidates','lyrics'} else None
    for row in result['cases']:
        reference=bundle['references'][row['source_index']]
        source=Path(reference['source']['path'])
        case_folder=folder/f"case-{row['source_index']:02d}-{row['backend']}"
        case_folder.mkdir()
        try:
            profile=backend_helper.prepare_profile(source,backend=row['backend'])
            row['profile_path']=str(case_folder/'profile.json')
            publication._save_bound(Path(row['profile_path']),profile)
            # Current single-recording behavior: a fresh600seconds and default
            # adapters. These are the genuine intended RED defects.
            budget=SharedJobBudget(deadline_monotonic=clock()+600,
                supervisor_guard=supervisor_guard,clock=clock,memory_mib=3072)
            report=analyze_automatic(source,output_root=case_folder,budget=budget,
                                     remaining_tracks=0,adapters=Scope())
            closure=capture_dependency_closure(report,source_path=source,owned_root=folder)
            verify_dependency_closure(closure)
            row['closure_path']=str(case_folder/'closure.json')
            publication._save_bound(Path(row['closure_path']),closure)
            row['map_path']=report['processing']['automatic_manifest_path']
            rows={item['name']:item for item in report['processing']['automatic_branches']}
            row['branch_status']={name:rows[name]['status'] for name in ('sound_candidates','lyrics')}
            if rows['lyrics']['status']=='complete':
                item=rows['lyrics']
                artifact,identity=publication._read_bound_json(item['result_path'],item['artifact_sha256'])
                row['artifact']=identity
                row['diagnostic']=references.score_reference(reference,artifact)
                row['status']='complete'
            else:
                row['status']=rows['lyrics']['status']
                row['diagnostic']=references.score_reference(reference,{'status':'failed','error':rows['lyrics']})
        except FatalAnalysisError:
            raise
        except (ValueError,RuntimeError,OSError,KeyError,TypeError) as error:
            row.update(status='failed',error={'type':type(error).__name__,'message':str(error)})
        publication._save_bound(case_folder/'case.json',row)
    result.update(status='complete_diagnostic_execution_only',elapsed_seconds=clock()-started)
    publication._save_bound(folder/'results.json',result)
    return result
