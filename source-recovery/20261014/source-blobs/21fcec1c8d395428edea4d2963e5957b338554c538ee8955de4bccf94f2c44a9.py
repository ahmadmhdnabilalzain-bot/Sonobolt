"""Catch explicit prepared-policy refusal falling through to ordinary planning.

Real create_mix/from_reports and original baseline analyses are used. Only the
external optional-provider boundary, observation and unsafe fallback sentinel
are controlled. No renderer, worker or controller status is promoted.
"""
from copy import deepcopy
import json
import os
from pathlib import Path
import time
import pytest
from . import controlled_sources as f


@pytest.fixture(scope="module")
def collection(subjects,tmp_path_factory):
    job,prepared,_=subjects
    from djai.automatic_analysis import LocalAdapters
    from djai.mix_execution import ExecutionContext
    import psutil
    started=time.monotonic();pid=os.getpid();birth=psutil.Process(pid).create_time()
    def supervisor():
        process=psutil.Process(pid)
        assert process.create_time()==birth and process.is_running()
        assert sum(p.memory_info().rss for p in [process,*process.children(recursive=True)] if p.is_running())<=3072*1024**2
        assert psutil.virtual_memory().available>=256*1024**2
    context=ExecutionContext(started_monotonic=started,deadline_monotonic=started+600,supervisor_guard=supervisor)
    rows=f.make_sources(tmp_path_factory.mktemp("originals"));original=f.raw(rows)
    class Unavailable(LocalAdapters):
        def discover(self,branch):return None
    original_analysis=job.analyze_automatic;original_observer=prepared.observe_entry_evidence;original_planner=job.plan_mix
    calls=[];fallback=[];observations=[];active={};outcomes=[]
    def analyze(path,**kwargs):
        calls.append(str(Path(path).resolve()))
        return original_analysis(path,**kwargs,adapters=Unavailable())
    def observe(request,reports,folder):
        observation={"schema":"prepared-entry-policy-observation-v1","status":"unsupported",
            "purpose":"controlled_uncertainty_boundary_only","reason":"Meter and residual vocal authority remain unknown.",
            "source_sha256":[r["source"]["sha256"] for r in reports],"meter":None,
            "residual_voice":{"status":"uncalibrated","clip_score":0.1,"voice_absence":None},
            "unknown_extension":{"must_remain":"original","count":17},"accepted_instrumental_entry_policy":False}
        if active["explicit"]:observation["refuse_playable_output"]=True
        observations.append(deepcopy(observation));return observation
    def forbid_fallback(request,reports):
        fallback.append({"source_sha256":[r["source"]["sha256"] for r in reports],"target_frames":request["target_frames"]})
        raise ValueError("controlled_nonrender_fallback_reached")
    def execute(explicit):
        assert len(outcomes)<2
        active["explicit"]=explicit;before=len(calls);fallback_before=len(fallback)
        result=job.create_mix([r["source"]["path"] for r in rows],duration_seconds=75,
            output_root=tmp_path_factory.mktemp("explicit-refusal" if explicit else "default-unsupported"),execution_context=context)
        assert calls[before:]==[r["source"]["path"] for r in rows]
        assert result["completed_analyses"]==len(result["automatic_analysis"])==len(result["map_paths"])==3
        policy=result["prepared_entry_policy"];saved=json.loads(Path(policy["observation_reference"]["path"]).read_bytes())
        observation=observations[-1]
        assert saved==policy["policy_observation"]==observation
        observed={"schema":"prepared-refusal-route-observation-v1","explicit_refusal":explicit,
            "result":result,"original_observation":observation,"fallback_calls":deepcopy(fallback[fallback_before:]),
            "genuine_analysis_calls":calls[before:],"render_count":0,"natural_acceptance":False}
        f.save(Path(result["output_directory"])/"REFUSAL-ROUTE-OBSERVATION.json",observed)
        outcomes.append(result)
        return result,policy,len(fallback)-fallback_before
    job.analyze_automatic=analyze;prepared.observe_entry_evidence=observe;job.plan_mix=forbid_fallback
    try:yield execute
    finally:
        job.analyze_automatic=original_analysis;prepared.observe_entry_evidence=original_observer;job.plan_mix=original_planner
        assert f.raw(rows)==original
        for row in rows:assert f.ref(row["source"]["path"])=={k:row["source"][k] for k in ("path","bytes","sha256")}
        context.guard();context.verify_dependencies()


def test_explicit_prepared_refusal_never_reaches_ordinary_planning(collection):
    result,policy,fallback_calls=collection(True)
    assert result["status"]=="unsupported",json.dumps({"status":result["status"],"error":result.get("error"),"fallback_calls":fallback_calls})
    assert policy["refuse_playable_output"] is True and fallback_calls==0
    assert result["planning"]["reason"]=="Meter and residual vocal authority remain unknown."
    assert result["planning"]["status"]=="unsupported" and "render" not in result
    assert not list(Path(result["output_directory"]).rglob("*.wav"))
    assert policy["accepted_instrumental_entry_policy"] is False


def test_unsupported_without_explicit_refusal_preserves_existing_default(collection):
    result,policy,fallback_calls=collection(False)
    assert result["status"]=="failed" and result["error"]["message"]=="controlled_nonrender_fallback_reached"
    assert fallback_calls==1 and policy.get("refuse_playable_output") is not True
    assert "render" not in result and not list(Path(result["output_directory"]).rglob("*.wav"))
