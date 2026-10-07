from copy import deepcopy
from djai.report import voice_display_envelope,write_html
import json
import re
import shutil
import subprocess
from pathlib import Path
import pytest

def test_bounded_envelope_preserves_narrow_extrema():
    n=84001;v=[.4]*n;v[1]=1.;v[2]=0.
    a={'frame_centers_seconds':[i/70 for i in range(n)],'canonical':{'duration_seconds':1200},'raw_scores':v,'author_smoothed_scores':[.5]*n}
    original=deepcopy(a);r=voice_display_envelope(a)
    assert len(r['curves']['raw_scores'])<=800
    assert r['curves']['raw_scores'][0]['min']==0 and r['curves']['raw_scores'][0]['max']==1
    assert a==original

def test_invalid_display_is_unavailable():
    assert voice_display_envelope({'canonical':{'duration_seconds':1},'frame_centers_seconds':[0],'raw_scores':[float('nan')],'author_smoothed_scores':[0]}) is None
    assert voice_display_envelope({'canonical':None}) is None
    assert voice_display_envelope({'canonical':{'duration_seconds':False}}) is None

def test_maximum_bins_and_source_clipping():
    a={'canonical':{'duration_seconds':1},'frame_centers_seconds':[0,.5,1], 'raw_scores':[.2,.3,1], 'author_smoothed_scores':[.2,.3,.9]}
    r=voice_display_envelope(a,bins=1000,source_duration_seconds=.99)
    assert len(r['curves']['raw_scores'])<=1000
    assert all(row['end_seconds']<=.99 for row in r['curves']['raw_scores'])
    assert r['terminal_center_scores']==[] and r['unknown_tail_seconds']==0
    with pytest.raises(ValueError):voice_display_envelope(a,bins=1001)

@pytest.mark.parametrize('times,values', [([False,.1],[0,1]),([.1,0],[0,1]),([0,0],[0,1]),([0,.1],[False,1])])
def test_malformed_clock_and_boolean_scores_unavailable(times,values):
    assert voice_display_envelope({'canonical':{'duration_seconds':.1},'frame_centers_seconds':times,'raw_scores':values,'author_smoothed_scores':[0,1]}) is None

def test_terminal_score_is_a_point_not_duration_and_source_tail_unknown():
    a={'canonical':{'duration_seconds':1},'frame_centers_seconds':[0,.5,1], 'raw_scores':[.2,.3,1], 'author_smoothed_scores':[.2,.3,.9]}
    r=voice_display_envelope(a,source_duration_seconds=1.01)
    assert max(row['max'] for row in r['curves']['raw_scores'])==.3
    assert r['terminal_center_scores'][0]['raw_scores']==1
    assert r['unknown_tail_seconds']==pytest.approx(.01)
    assert r['duration_seconds']==1.01

@pytest.mark.parametrize('attached',[True,False])
def test_node_display_source_clock_keyboard_and_escaping(tmp_path,attached):
    configured=shutil.which('node')
    node=Path(configured) if configured else Path('C:/Program Files/nodejs/node.exe')
    if not node.exists():pytest.skip('Node runtime unavailable')
    malicious='</script><script>throw Error("injected")</script>'
    a={'canonical':{'duration_seconds':1},'frame_centers_seconds':[0,.5,1], 'raw_scores':[.2,.3,1], 'author_smoothed_scores':[.2,.3,.9]}
    p=tmp_path/'map.html'
    write_html({'source':{'name':malicious,'duration_seconds':1.01},'analysis':{'dedicated_voice_activity':a}},p,audio_path=tmp_path/'song.wav' if attached else None)
    html=p.read_text(encoding='utf-8')
    payload=re.search(r'<script id="report-data" type="application/json">(.*?)</script>',html,re.S).group(1)
    code=re.findall(r'<script>(.*?)</script>',html,re.S)[0]
    assert malicious not in html
    fixture='''const assert=require('node:assert/strict'); const nodes={};
function el(){return {attrs:{},children:[],style:{},setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k];},removeAttribute(k){delete this.attrs[k];},appendChild(v){this.children.push(v);},getBoundingClientRect(){return {left:0,width:1000};}};}
const attached=ATTACHED;
const document={getElementById(id){if(id==='player'&&!attached)return null;return nodes[id]||(nodes[id]=el());},createElement:el,createElementNS:el};
nodes['report-data']=el(); nodes['report-data'].textContent=PAYLOAD;
nodes.player=el(); Object.assign(nodes.player,{duration:1.01,currentTime:0,paused:true,play(){this.paused=false;return Promise.resolve();},pause(){this.paused=true;}});
CODE
const plot=nodes['voice-activity-plot'];
if(attached){assert.equal(plot.attrs.role,'slider'); assert.equal(plot.attrs.tabindex,'0');
plot.onkeydown({key:'End',preventDefault(){}});assert.equal(nodes.player.currentTime,1.01);
assert.equal(plot.attrs['aria-valuenow'],'1.0');
plot.onkeydown({key:'Home',preventDefault(){}});assert.equal(nodes.player.currentTime,0);
plot.onkeydown({key:' ',preventDefault(){}});assert.equal(nodes.player.paused,false);
}else {assert.equal(plot.attrs.tabindex,undefined);assert.equal(plot.onclick,undefined);assert.match(nodes['voice-activity-summary'].textContent,/Playback is not attached/);}
for(const child of plot.children)assert(!JSON.stringify(child.attrs).match(/NaN|Infinity/));
assert.equal(nodes['track-name'].textContent,NAME);
assert.match(nodes['voice-activity-summary'].textContent,/unknown/);
'''.replace('PAYLOAD',json.dumps(payload)).replace('CODE',code).replace('NAME',json.dumps(malicious)).replace('ATTACHED',str(attached).lower())
    script=tmp_path/'fixture.cjs';script.write_text(fixture,encoding='utf-8')
    result=subprocess.run([str(node),str(script)],capture_output=True,text=True)
    assert result.returncode==0,result.stderr

def test_optional_html_section_and_input_preservation(tmp_path):
    a={'frame_centers_seconds':[0,.1],'canonical':{'duration_seconds':.1},'raw_scores':[0,1],'author_smoothed_scores':[.2,.8]}
    report={'source':{},'analysis':{'dedicated_voice_activity':a}};old=deepcopy(report);p=tmp_path/'map.html';write_html(report,p)
    text=p.read_text(encoding='utf-8')
    assert 'Dedicated voice activity' in text and 'false voice evidence on guitar' in text
    assert 'display_envelope' in text and 'strictly greater' in text
    assert report==old
