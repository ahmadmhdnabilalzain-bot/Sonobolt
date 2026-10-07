"""Preserve valid music-map branches when an optional worker fails."""
from copy import deepcopy
import time
from .fusion import attach_derived
from .jobs import WorkerFatalError


class OptionalBranches:
    def __init__(self,report):
        self.report=deepcopy(report)
        self.outputs={}
        self.statuses=[]

    def run(self,name,argument,producer):
        started=time.monotonic()
        try:
            result=producer()
            if not isinstance(result,dict) or result.get('status')!='complete':
                raise ValueError('Optional branch did not produce complete evidence.')
            attached=attach_derived(self.report,**{argument:result})
        except WorkerFatalError:
            raise
        except (ValueError,RuntimeError,OSError,ImportError,KeyError,TypeError) as error:
            self.statuses.append({'name':name,'status':'failed','error':str(error),
                                  'elapsed_seconds':time.monotonic()-started})
            self.report['warnings'].append(name+' failed: '+str(error))
            self.report['capabilities'].append({'name':name,'status':'failed','detail':str(error)})
            return None
        self.report=attached
        self.outputs[name]=result
        self.statuses.append({'name':name,'status':'complete','elapsed_seconds':time.monotonic()-started})
        return result

    def invoke(self,name,argument,module,function,*args,**kwargs):
        def produce():
            import importlib
            return getattr(importlib.import_module(module),function)(*args,**kwargs)
        return self.run(name,argument,produce)

    def finish(self):
        self.report['processing']['optional_branches']=self.statuses
        self.report['processing']['status']='partial' if any(r['status']=='failed' for r in self.statuses) else 'complete'
        return self.report
