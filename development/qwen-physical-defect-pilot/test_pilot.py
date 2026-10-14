"""Small physical/parser/real-process controls, never model or public audio."""
import json,sys
import numpy as np
import pytest
from pilot import make_control,decision
from supervise import execute
from worker import parse_response

def signal():
    t=np.arange(480000,dtype=np.float64)/48000
    return np.column_stack((.2*np.sin(2*np.pi*137*t),.2*np.sin(2*np.pi*311*t))).astype(np.float32)
@pytest.mark.parametrize('kind,bounds',[('gap',(4,4.5)),('level_jump',(4,6)),('clipping',(3,7))])
def test_saved_frames_and_outside_identity(kind,bounds):
    original=signal();actual,got=make_control(original,kind);a,b=[int(x*48000) for x in bounds]
    assert got==bounds and actual.shape==original.shape and np.array_equal(actual[:a],original[:a]) and np.array_equal(actual[b:],original[b:])
    assert not np.array_equal(actual[a:b],original[a:b])
    if kind=='gap':assert np.count_nonzero(actual[a:b])==0
    if kind=='level_jump':assert np.array_equal(actual[a:b],(original[a:b].astype(np.float64)*10**(.45)).astype(np.float32))
    if kind=='clipping':assert abs(np.sqrt(np.mean(actual[a:b].astype(np.float64)**2))/np.sqrt(np.mean(original[a:b].astype(np.float64)**2))-1)<1e-6
def test_all_labels_and_false_flags_count():
    truth={'kind':'gap','bounds':[4,4.5],'frames':480000,'rate':48000}
    good={'status':'defect','events':[{'type':'gap','start_seconds':4,'end_seconds':4.5}]}
    assert decision(good,truth)
    for bad in ({'status':'uncertain','events':[]},{'status':'defect','events':good['events']*2},{'status':'clean','events':[]}):assert not decision(bad,truth)
    assert not decision({'status':'defect','events':[{'type':'gap','start_seconds':3.749,'end_seconds':4.5}]},truth)
    assert not decision(good,dict(truth,kind='clean'))
def test_physical_error_not_rounded_away():
    truth={'kind':'gap','bounds':[4,4.5],'frames':480000,'rate':48000}
    assert not decision({'status':'defect','events':[{'type':'gap','start_seconds':True,'end_seconds':4.5}]},truth)
    assert not decision({'status':'defect','events':[{'type':'gap','start_seconds':float('nan'),'end_seconds':4.5}]},truth)
@pytest.mark.parametrize('raw',['{"status":"uncertain","status":"clean","events":[]}','{"status":"defect","events":[{"type":"gap","start_seconds":NaN,"end_seconds":4.5}]}','{"status":"clean","events":[]'])
def test_malformed_response_is_not_repaired(raw):assert parse_response(raw) is None
@pytest.mark.parametrize('code,limits,success',[
 ('print("saved control")',{'process_tree_mib':128,'available_floor_mib':1,'minimum_launch_mib':1,'deadline_seconds':3},True),
 ('import time;time.sleep(4)',{'process_tree_mib':128,'available_floor_mib':1,'minimum_launch_mib':1,'deadline_seconds':.15},False),
 ('x=bytearray(64*1024**2);import time;time.sleep(2)',{'process_tree_mib':4,'available_floor_mib':1,'minimum_launch_mib':1,'deadline_seconds':3},False),
 ('raise RuntimeError("actual child failure")',{'process_tree_mib':128,'available_floor_mib':1,'minimum_launch_mib':1,'deadline_seconds':3},False),
 ('print("must not launch")',{'process_tree_mib':128,'available_floor_mib':1,'minimum_launch_mib':10**9,'deadline_seconds':3},False)])
def test_actual_supervision(tmp_path,code,limits,success):
    bound=tmp_path/'input';bound.write_text('frozen physical control')
    if success:execute([sys.executable,'-c',code],tmp_path/'execution',[bound],_test_limits=limits)
    else:
        with pytest.raises(Exception):execute([sys.executable,'-c',code],tmp_path/'execution',[bound],_test_limits=limits)
    status=json.loads((tmp_path/'execution/status.json').read_bytes())
    assert status['status']==('complete' if success else 'failed') and status['cleanup_complete']
    if success:assert status['source_inventory_unchanged']
