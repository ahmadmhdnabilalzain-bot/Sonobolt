"""Self-contained local visualization of an analysis report; no external assets."""
from html import escape
import json
from pathlib import Path


def voice_display_envelope(activity, bins=800, *, source_duration_seconds=None):
    """Bound score display by the source clock; terminal centers have no duration."""
    import math
    if isinstance(bins,bool) or not isinstance(bins,int) or not 1<=bins<=1000:
        raise ValueError('Display bins must be1..1000')
    finite=lambda value:not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value)
    if not isinstance(activity,dict):return None
    times=activity.get('frame_centers_seconds',[])
    canonical=activity.get('canonical')
    if not isinstance(canonical,dict):return None
    duration=canonical.get('duration_seconds')
    if not isinstance(times,list) or not 1<=len(times)<=84001 or not finite(duration) or not 0<duration<=1200:
        return None
    if any(not finite(t) or not 0<=t<=duration for t in times) or any(a>=b for a,b in zip(times,times[1:])):return None
    source_duration=duration if source_duration_seconds is None else source_duration_seconds
    if not finite(source_duration) or not 0<source_duration<=1200:return None
    covered_end=min(duration,source_duration)
    result={'duration_seconds':source_duration,'canonical_duration_seconds':duration,
            'unknown_tail_seconds':max(0,source_duration-duration),
            'aggregation':'Minimum and maximum of score centers in each time bin; narrow peaks and troughs retained. Terminal centers are points with no duration.',
            'curves':{},'terminal_center_scores':[]}
    for name in ('raw_scores','author_smoothed_scores'):
        values=activity.get(name)
        if not isinstance(values,list) or len(values)!=len(times):return None
        groups={}
        for t,v in zip(times,values):
            if not finite(v) or not 0<=v<=1:return None
            if t>=covered_end:continue
            i=min(bins-1,int(t/source_duration*bins))
            if i not in groups:groups[i]=[v,v]
            else:groups[i]=[min(groups[i][0],v),max(groups[i][1],v)]
        result['curves'][name]=[{'start_seconds':i*source_duration/bins,'end_seconds':min(covered_end,(i+1)*source_duration/bins),'min':v[0],'max':v[1]} for i,v in sorted(groups.items())]
    result['terminal_center_scores']=[{'time_seconds':t,'raw_scores':activity['raw_scores'][i],'author_smoothed_scores':activity['author_smoothed_scores'][i]} for i,t in enumerate(times) if t==duration and t<=source_duration]
    return result


def write_html(report: dict, path: Path, audio_path: Path | None = None) -> None:
    """Write an inspectable music map, preserving nulls and escaping untrusted data."""
    activity=report.get('analysis',{}).get('dedicated_voice_activity')
    if activity is not None:
        report={**report,'analysis':{**report['analysis'],'dedicated_voice_activity':{**activity,'display_envelope':voice_display_envelope(activity,source_duration_seconds=report.get('source',{}).get('duration_seconds'))}}}
    payload = json.dumps(report, ensure_ascii=False, allow_nan=False)
    payload = payload.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    audio = '<p class="muted">Playback is not attached to this report.</p>'
    if audio_path is not None:
        uri = escape(Path(audio_path).resolve().as_uri(), quote=True)
        audio = f'<audio id="player" controls preload="metadata" src="{uri}">Your browser cannot play this recording.</audio><p class="hint">Original file · audio stays on this PC. Playback depends on browser format support.</p>'
    document = _TEMPLATE.replace("__AUDIO__", audio).replace("__REPORT_DATA__", payload)
    stems = report.get('analysis',{}).get('sources',{}).get('stems',[])
    players = ''
    if stems:
        players = '<section><h2>Derived broad stems</h2><p class="hint">Aligned source estimates. Leakage and artifacts can remain. Float audio is not independently normalized.</p>'
        for stem in stems:
            uri = escape(Path(stem['path']).resolve().as_uri(),quote=True)
            players += '<h3>'+escape(stem['name'])+'</h3><audio controls preload="none" src="'+uri+'"></audio>'
        players += '</section>'
    document = document.replace('__STEM_PLAYERS__',players)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(document, encoding="utf-8")


_TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark"><title>DJAI · Music map</title>
<style>
:root{--bg:#101820;--card:#18232e;--line:#354450;--ink:#f4f1e8;--muted:#adbbc5;--mint:#90e1c3;--amber:#f2bf6b}*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 system-ui,-apple-system,"Segoe UI",sans-serif}main{max-width:1180px;margin:auto;padding:36px 28px 70px}
header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--line);padding-bottom:20px}.brand{font-size:20px;font-weight:800;letter-spacing:.16em}.pill{border:1px solid var(--line);border-radius:99px;padding:5px 12px;font-size:12px;color:var(--mint)}
h1{font-size:clamp(30px,5vw,54px);line-height:1.15;margin:12px 0 18px;overflow-wrap:anywhere}h2{font-size:20px;margin:0 0 12px}h3{font-size:15px;margin:0 0 6px}.eyebrow{text-transform:uppercase;letter-spacing:.18em;color:var(--mint);font-size:11px;font-weight:700;margin:34px 0 10px}
p{margin:8px 0}.muted,.hint{color:var(--muted)}.hint{font-size:12px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:24px 0}.card,section{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:21px}section{margin-top:18px}.value{font-size:27px;letter-spacing:-.04em;font-weight:650;margin:5px 0}.label{font-size:12px;color:var(--muted)}.split{display:grid;grid-template-columns:1.5fr 1fr;gap:18px}.split section{min-width:0}.row{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap}.toggles{display:flex;gap:16px;font-size:12px}input{accent-color:var(--mint)}label{cursor:pointer}audio{width:100%;margin-top:16px}
.plot{display:block;width:100%;height:auto;background:#121d26;border-radius:8px}.interactive{cursor:crosshair}.interactive:focus{outline:2px solid var(--mint);outline-offset:3px}.axis{display:flex;justify-content:space-between;font:11px ui-monospace,monospace;color:var(--muted);margin-top:5px}.plot-label{display:flex;justify-content:space-between;font-size:12px;color:var(--muted);margin:16px 0 6px}.legend{display:flex;gap:18px;font-size:12px;color:var(--muted)}.dot{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:6px;background:var(--mint)}.dot.amber{background:var(--amber)}
.notice{border-left:3px solid var(--amber);padding:8px 14px;background:#25282a;font-size:13px;border-radius:4px;margin-top:10px}.capability{border-top:1px solid var(--line);padding:12px 0}.capability:first-child{border-top:0}.status{font-size:11px;color:var(--amber)}.status.available{color:var(--mint)}details{margin-top:18px;color:var(--muted);font-size:12px}summary{cursor:pointer;color:var(--ink);padding:8px 0}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.6 ui-monospace,monospace}.chroma-labels{display:grid;grid-template-columns:repeat(12,1fr);text-align:center;color:var(--muted);font-size:10px}.empty{color:var(--muted);font-size:13px}footer{margin-top:24px;color:var(--muted);font-size:12px}.sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;border:0}
@media(max-width:760px){main{padding:22px 16px 45px}.cards{grid-template-columns:repeat(2,1fr)}.split{grid-template-columns:1fr}.card,section{padding:16px}.value{font-size:24px}.toggles{gap:10px}.pill{font-size:10px}}
</style></head><body><main>
<header><div class="brand">DJAI <span class="muted" style="font-weight:400;font-size:13px;letter-spacing:0">/ Music map</span></div><span class="pill">LOCAL ANALYSIS · BASELINE</span></header>
<p class="eyebrow">Inside the recording</p><h1 id="track-name">Music map</h1><p class="muted" id="source-meta"></p>
<div class="cards"><div class="card"><div class="label">Duration</div><div class="value" id="duration"></div><div class="hint">Original recording</div></div><div class="card"><div class="label">Approximate BPM estimate</div><div class="value" id="bpm"></div><div class="hint" id="tempo-hint"></div></div><div class="card"><div class="label">Sample peak</div><div class="value" id="peak"></div><div class="hint">Level before processing</div></div><div class="card"><div class="label">Change candidates</div><div class="value" id="changes"></div><div class="hint">Possible changes in sound</div></div></div>
<section aria-labelledby="timeline-title"><div class="row"><h2 id="timeline-title">Recording timeline</h2><div class="toggles"><label><input id="show-beats" type="checkbox" checked> Estimated beats</label><label><input id="show-changes" type="checkbox" checked> Change candidates</label></div></div>
<p class="hint">Waveform overview. Change candidates are acoustic changes, not verified verses or choruses.</p>
<svg id="waveform" class="plot interactive" viewBox="0 0 1000 180" tabindex="0" role="slider" aria-label="Recording playback position" aria-valuemin="0" aria-valuenow="0" aria-describedby="seek-help"></svg><div class="axis"><span>0:00</span><span id="position" aria-live="off">0:00</span><span id="end-time"></span></div>
<p class="hint" id="seek-help">Click to seek. When focused, use left/right arrows to seek 5 seconds; Space plays or pauses.</p>
__AUDIO__
<div class="legend"><span><i class="dot"></i>Waveform / estimated beats</span><span><i class="dot amber"></i>Change candidates</span></div></section>
<div class="split"><section aria-labelledby="features-title"><h2 id="features-title">Energy &amp; texture</h2><p class="hint">Measurements across the recording; these do not label emotion or genre.</p>
<div class="plot-label"><span>Energy · RMS level</span><span>dBFS</span></div><svg id="energy" class="plot" viewBox="0 0 1000 100" role="img" aria-label="Energy over time"></svg>
<div class="plot-label"><span>Brightness · spectral centroid</span><span>Hz</span></div><svg id="brightness" class="plot" viewBox="0 0 1000 100" role="img" aria-label="Spectral brightness over time"></svg>
<div class="plot-label"><span>Low-frequency energy share</span><span>0–100%</span></div><svg id="bass" class="plot" viewBox="0 0 1000 100" role="img" aria-label="Low-frequency energy share over time"></svg><p class="hint" id="feature-summary"></p></section>
<section aria-labelledby="pitch-title"><h2 id="pitch-title">Pitch-class profile</h2><p class="hint">Average chroma energy in 12 pitch classes. This is not a key, chord, tuning, or maqam diagnosis.</p><svg id="chroma" class="plot" viewBox="0 0 600 240" role="img" aria-label="Average energy in twelve pitch classes"></svg><div class="chroma-labels" id="chroma-labels"></div><p class="hint" id="chroma-summary"></p><h3 style="margin-top:25px">Timing evidence</h3><p id="rhythm-summary"></p><p class="hint">Periodicity evidence is uncalibrated. It is not a probability of correctness.</p></section></div>
<div class="split"><section aria-labelledby="quality-title"><h2 id="quality-title">Source quality</h2><div id="quality"></div><div id="warnings"></div></section><section aria-labelledby="coverage-title"><h2 id="coverage-title">Capabilities &amp; limitations</h2><p class="hint">This build measures audio and proposes candidates. Unsupported musical analyses stay explicit.</p><div id="capabilities"></div></section></div>
<section><details><summary>Analysis methods &amp; provenance</summary><pre id="methods"></pre></details></section>
<section id="sound-section" hidden><h2>Vocal &amp; instrument candidates</h2><p class="hint" id="sound-context">Independent sound evidence. Names and content types are provisional; low scores do not prove absence.</p><div id="sound-rows"></div></section>
<section id="voice-activity-section" hidden><h2>Dedicated voice activity · experimental</h2><p class="hint">Raw detector scores and author-smoothed scores, from 0 to 1. This detector produced false voice evidence on guitar controls; low scores remain uncertain and do not prove voice absence. These observations do not change lyric gates.</p><p class="hint">Blue: raw. Amber: smoothed. Dashed line: diagnostic threshold 0.51 (strictly greater). Display uses minimum/maximum per time bin to retain narrow peaks and troughs; it is not exact vocal duration. Terminal centers appear as points with no duration.</p><svg id="voice-activity-plot" class="plot interactive" viewBox="0 0 1000 160" role="img" aria-label="Experimental raw and smoothed voice scores with diagnostic threshold" aria-describedby="voice-activity-summary"></svg><p id="voice-activity-summary" class="hint"></p></section>
<section id="lyrics-section" hidden><h2>Original-script text candidates</h2><p class="hint">Estimated words and timing. Select a phrase to seek the original recording. Unknown passages remain explicit.</p><div id="lyric-rows"></div></section>
__STEM_PLAYERS__
<section id="semantic-section" hidden><h2>Functional section candidates</h2><p class="hint">Trained model labels and provisional occurrence counts. These are not verified chorus instructions.</p><div id="semantic-rows"></div></section>
<section id="harmony-section" hidden><h2>Harmony and repeated passages</h2><p class="hint">Restricted major/minor chord candidates and acoustic repetitions. These do not establish key, maqam or chorus roles.</p><div id="harmony-rows"></div><div id="repeat-rows"></div></section>
<section id="timing-section" hidden><h2>Attack timing</h2><p class="hint">Acoustic attacks measured against the estimated beats. Grid proximity does not establish musical style or intended groove.</p><div id="timing-rows"></div></section>
<section id="notes-section" hidden><h2>Overlapping note candidates</h2><p class="hint">Each block is an estimated note. Overlapping blocks may represent simultaneous pitches; instrument identities are not assigned here.</p><svg id="note-roll" class="plot" viewBox="0 0 1000 220" role="img" aria-label="Estimated notes over the recording"></svg><p id="note-summary" class="hint"></p></section>
<section id="tracked-pitch-section" hidden><h2>Periodic pitch trajectory</h2><p class="hint">A single-pitch estimate. Gaps show unpitched decisions; this does not distinguish voices from instruments.</p><svg id="tracked-pitch" class="plot" viewBox="0 0 1000 200" role="img" aria-label="Periodic pitch estimate over time"></svg></section>
<section id="bass-pitch-section" hidden><h2>Estimated bass-stem pitch</h2><p class="hint">Periodic pitch between 30 and 600 Hz from the estimated bass stem. Leakage and octave errors can occur; the stem name does not prove instrument identity.</p><svg id="bass-pitch" class="plot" viewBox="0 0 1000 160" role="img" aria-label="Estimated bass-stem pitch over time"></svg></section>
<section id="activity-section" hidden><h2>Separated source activity</h2><p class="hint">Measured level of each estimated stem. Leakage can occur; these curves do not establish instrument identity or musical role.</p><div id="activity-plots"></div></section>
<section id="modulation-section" hidden><h2>Periodic pitch-modulation candidates</h2><p class="hint">Measured pitch oscillation in overlapping two-second windows. Tracking or separation errors can mimic vibrato; intentional expression is not established.</p><div id="modulation-rows"></div></section>
<section id="loops-section" hidden><h2>Loop boundary observations</h2><p class="hint">Candidate spans follow estimated pulses. Sample continuity and nearby sound similarity help assess an edit, but do not establish musical suitability. Missing word or note evidence remains unknown.</p><div id="loop-rows"></div></section>
<section id="cycles-section" hidden><h2>Pulse cycles and interval variation</h2><p class="hint">Counts follow the estimated beat and downbeat positions. The musical value of one pulse is unknown, so these counts do not establish a time signature. Missed detections can mimic cycle changes.</p><div id="cycle-rows"></div></section>
<section id="pitch-distribution-section" hidden><h2>Pitch within the octave</h2><p class="hint">Observed pitch durations in cents relative to A at 440 Hz, folded across octaves. Positions are not forced into twelve notes. Tracking errors, glides and multiple sources can distort this profile; it does not identify a tuning system, scale or maqam.</p><div id="pitch-distribution-plots"></div></section>
<footer id="footer"></footer>
<noscript><p class="notice">Enable JavaScript to display the interactive map. The adjacent JSON report contains the analysis data.</p></noscript>
</main><script id="report-data" type="application/json">__REPORT_DATA__</script><script>
'use strict';
const data=JSON.parse(document.getElementById('report-data').textContent), $=id=>document.getElementById(id);
const source=data.source||{},tech=data.technical||{},analysis=data.analysis||{},rhythm=analysis.rhythm||{},timbre=analysis.timbre||{},structure=analysis.structure||{};
const finite=x=>typeof x==='number'&&Number.isFinite(x), fmt=(x,n=1)=>finite(x)?x.toFixed(n):'Unavailable', duration=finite(source.duration_seconds)?Math.max(0,source.duration_seconds):0;
const time=x=>!finite(x)?'Unavailable':Math.floor(Math.max(0,x)/60)+':'+String(Math.floor(Math.max(0,x)%60)).padStart(2,'0');
const set=(id,value)=>$(id).textContent=value, beats=(rhythm.beats_seconds||[]).filter(finite), changes=structure.boundary_candidates||[], frames=timbre.frames||[];
set('track-name',source.name||'Untitled recording'); set('source-meta',[finite(source.sample_rate_hz)?source.sample_rate_hz.toLocaleString()+' Hz':'Sample rate unavailable',finite(source.channels)?source.channels+' channels':'Channels unavailable','Original audio preserved'].join(' · '));
set('duration',time(source.duration_seconds));set('bpm',fmt(rhythm.bpm));set('peak',finite(tech.sample_peak_dbfs)?fmt(tech.sample_peak_dbfs)+' dBFS':'Unavailable');set('changes',String(changes.length));set('end-time',time(source.duration_seconds));
set('tempo-hint',finite(rhythm.bpm)?'Tentative · inspect timing evidence':'No reliable estimate');
function textNode(parent,tag,text,cls){const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;parent.appendChild(el);return el;}
function svg(parent,tag,attrs){const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);parent.appendChild(el);return el;}
const x=t=>duration?Math.max(0,Math.min(1000,t/duration*1000)):0;
const wave=$('waveform');svg(wave,'line',{x1:0,x2:1000,y1:90,y2:90,stroke:'#354450'});
for(const point of tech.waveform||[]){if([point.time_seconds,point.min,point.max].every(finite))svg(wave,'line',{x1:x(point.time_seconds),x2:x(point.time_seconds),y1:90-Math.min(1,point.max)*74,y2:90-Math.max(-1,point.min)*74,stroke:'#90e1c3','stroke-width':1});}
const beatLayer=svg(wave,'g',{}),changeLayer=svg(wave,'g',{});
for(const beat of beats)svg(beatLayer,'line',{x1:x(beat),x2:x(beat),y1:154,y2:176,stroke:'#90e1c3',opacity:.55});
for(const beat of rhythm.downbeats_seconds||[])if(finite(beat))svg(beatLayer,'line',{x1:x(beat),x2:x(beat),y1:135,y2:176,stroke:'#c8b6ff','stroke-width':3});
for(const change of changes){if(finite(change.time_seconds))svg(changeLayer,'line',{x1:x(change.time_seconds),x2:x(change.time_seconds),y1:5,y2:150,stroke:'#f2bf6b','stroke-dasharray':'4 4'});}
const playhead=svg(wave,'line',{x1:0,x2:0,y1:0,y2:180,stroke:'#f4f1e8','stroke-width':2});
$('show-beats').onchange=e=>beatLayer.style.display=e.target.checked?'':'none';$('show-changes').onchange=e=>changeLayer.style.display=e.target.checked?'':'none';
const player=$('player');wave.setAttribute('aria-valuemax',duration);if(!player){wave.setAttribute('aria-disabled','true');wave.removeAttribute('tabindex');set('seek-help','Playback is not attached. The timeline remains available for inspection.');}
if(analysis.pulse_cycles){
  $('cycles-section').hidden=false;
  const cycles=analysis.pulse_cycles;
  textNode($('cycle-rows'),'p',(cycles.intervals||[]).length+' pulse intervals; '+(cycles.cycles||[]).length+' cycles between matched downbeats.');
  if(!(cycles.cycles||[]).length)textNode($('cycle-rows'),'p','Cycle counts are unavailable from this reference.','hint');
  for(const row of cycles.pulse_count_hypotheses||[])textNode($('cycle-rows'),'p',row.pulse_count+' pulses: '+row.cycle_count+' cycles ('+fmt(row.fraction*100,1)+'% of observed cycles).','hint');
}
if(analysis.loop_regions){
  $('loops-section').hidden=false;
  for(const row of analysis.loop_regions.candidates||[]){
    const card=textNode($('loop-rows'),'div','','capability');
    const button=textNode(card,'button',time(row.start_seconds)+' – '+time(row.end_seconds)+' · '+row.pulse_count+' pulses');
    button.disabled=!player;
    button.onclick=()=>{if(player)player.currentTime=row.start_seconds;};
    textNode(card,'p','Join jump RMS '+fmt(row.seam?.jump_rms,6)+' · Nearby derivative RMS '+fmt(row.seam?.nearby_derivative_rms,6)+' · Boundary level difference '+fmt(row.boundary?.level_difference_db,2)+' dB · Pulse wrap mismatch '+fmt(row.pulse_wrap?.mismatch_seconds*1000,2)+' ms','hint');
    const crossing=(kind)=>{const evidence=row.crossings?.[kind];return !evidence||evidence.status==='unknown'?'unknown':(evidence.start_count??'unknown')+' at start, '+(evidence.end_count??'unknown')+' at end';};
    textNode(card,'p','Note crossings: '+crossing('notes')+' · Word crossings: '+crossing('words'),'hint');
    if(row.low_information?.length)textNode(card,'p',row.low_information.join(' · '),'hint');
  }
  if(!(analysis.loop_regions.candidates||[]).length)textNode($('loop-rows'),'p','No candidate spans were available from this pulse map.','hint');
}
for(const [branch,label] of [['pitch_tracking','Original-audio pitch'],['bass_pitch','Estimated bass-stem pitch']]){
  const distribution=analysis[branch]?.pitch_distribution;
  if(distribution){
    $('pitch-distribution-section').hidden=false;
    textNode($('pitch-distribution-plots'),'h3',label);
    const plot=svg($('pitch-distribution-plots'),'svg',{class:'plot',viewBox:'0 0 1000 140',role:'img','aria-label':label+' octave-folded pitch distribution'});
    const bins=distribution.bins||[],maximum=Math.max(0,...bins.map(b=>b.pitched_fraction||0));
    for(const bin of bins){const height=maximum?120*(bin.pitched_fraction||0)/maximum:0;svg(plot,'rect',{x:bin.cents_relative_to_a/1200*1000,y:125-height,width:1000/Math.max(1,bins.length)-1,height,fill:'#c8b6ff'});}
    textNode($('pitch-distribution-plots'),'p','0 to 1200 cents · Estimated pitched support '+fmt(distribution.pitched_support_seconds,2)+' s · Unpitched support '+fmt(distribution.unpitched_support_seconds,2)+' s · Unknown time '+fmt(distribution.unknown_seconds,2)+' s','hint');
  }
  const modulation=analysis[branch]?.modulation;
  if(!modulation)continue;
  $('modulation-section').hidden=false;
  const events=modulation.events||[];
  textNode($('modulation-rows'),'h3',label);
  textNode($('modulation-rows'),'p',events.length+' candidate windows across '+modulation.eligible_windows+' eligible windows.','hint');
  for(const row of events.slice(0,40))textNode($('modulation-rows'),'p',time(row.start_seconds)+'–'+time(row.end_seconds)+' · '+fmt(row.rate_hz,1)+' Hz · '+fmt(row.sinusoidal_peak_to_peak_cents,1)+' cents peak to peak.');
  if(events.length>40)textNode($('modulation-rows'),'p','First 40 windows shown; all observations are retained in the JSON.','hint');
}
if(analysis.bass_pitch){
  $('bass-pitch-section').hidden=false;let points=[];
  const flush=()=>{if(points.length)svg($('bass-pitch'),'polyline',{points:points.join(' '),fill:'none',stroke:'#f2bf6b','stroke-width':1.5});points=[];};
  for(const row of analysis.bass_pitch.frames||[]){
    if(!finite(row.frequency_hz)||row.frequency_hz<30||row.frequency_hz>600){flush();continue;}
    points.push(x(row.time_seconds)+','+(145-130*Math.log(row.frequency_hz/30)/Math.log(20)));
  }
  flush();
}
if(analysis.source_activity){
  $('activity-section').hidden=false;
  for(const name of ['drums','bass','vocals','other']){
    textNode($('activity-plots'),'h3',name.charAt(0).toUpperCase()+name.slice(1));
    const plot=svg($('activity-plots'),'svg',{viewBox:'0 0 1000 100',class:'plot',role:'img','aria-label':name+' estimated-stem RMS level'});
    const points=[];
    for(const window of analysis.source_activity.windows||[]){
      const value=window.stems?.[name]?.rms_dbfs;
      const y=90-80*(Math.max(-80,Math.min(0,finite(value)?value:-80))+80)/80;
      points.push(x(window.start_seconds)+','+y,x(window.end_seconds)+','+y);
    }
    svg(plot,'polyline',{points:points.join(' '),fill:'none',stroke:'#90e1c3','stroke-width':1.5});
    textNode($('activity-plots'),'p','RMS scale: −80 to 0 dBFS. Exact silence is drawn at the lower edge.','hint');
  }
}
function updatePosition(){const t=player&&finite(player.currentTime)?player.currentTime:0;playhead.setAttribute('x1',x(t));playhead.setAttribute('x2',x(t));for(const plot of [wave,$('voice-activity-plot')]){if(plot.getAttribute?.('role')==='slider'||plot===wave){plot.setAttribute('aria-valuenow',t.toFixed(1));plot.setAttribute('aria-valuetext',time(t));}}set('position',time(t));}
function seek(t){if(player&&Number.isFinite(player.duration)){player.currentTime=Math.max(0,Math.min(player.duration,t));updatePosition();}}
wave.onclick=e=>{const rect=wave.getBoundingClientRect();seek((e.clientX-rect.left)/rect.width*duration);};
wave.onkeydown=e=>{if(!player)return;if(['ArrowLeft','ArrowRight','Home','End',' '].includes(e.key)){e.preventDefault();if(e.key===' ')player.paused?player.play().catch(()=>{}):player.pause();else seek(e.key==='Home'?0:e.key==='End'?duration:player.currentTime+(e.key==='ArrowLeft'?-5:5));}};
if(player){player.ontimeupdate=updatePosition;player.onloadedmetadata=updatePosition;player.onerror=()=>set('seek-help','The browser could not play the original file. Open it in a local audio player; the analysis is still available.');}
function series(id,key,low,high,color,axisScale=1){const plot=$(id),valid=frames.filter(f=>finite(f.time_seconds)&&finite(f[key]));if(!valid.length){svg(plot,'text',{x:20,y:55,fill:'#adbbc5','font-size':16}).textContent='Unavailable';return;}
svg(plot,'line',{x1:0,x2:1000,y1:90,y2:90,stroke:'#354450'});const points=valid.map(f=>x(f.time_seconds)+','+(90-Math.max(0,Math.min(1,(f[key]-low)/(high-low)))*80)).join(' ');svg(plot,'polyline',{points,fill:'none',stroke:color,'stroke-width':2});svg(plot,'text',{x:8,y:16,fill:'#adbbc5','font-size':12}).textContent=fmt(high*axisScale,0);svg(plot,'text',{x:8,y:87,fill:'#adbbc5','font-size':12}).textContent=fmt(low*axisScale,0);}
const energyValues=frames.map(f=>f.rms_dbfs).filter(finite),brightnessValues=frames.map(f=>f.spectral_centroid_hz).filter(finite);
series('energy','rms_dbfs',Math.min(-60,...energyValues),0,'#90e1c3');series('brightness','spectral_centroid_hz',0,Math.max(1000,...brightnessValues),'#f2bf6b');series('bass','low_band_ratio',0,1,'#90e1c3',100);
set('feature-summary',frames.length+' sampled frames · lines are descriptive measurements, not instrument separation.');
const timing=analysis.timing||{},attacks=analysis.attacks||{};
if(analysis.attacks){$('timing-section').hidden=false;textNode($('timing-rows'),'p',(attacks.events||[]).length+' acoustic attack candidates.');
for(const row of timing.subdivision_alternatives||[])textNode($('timing-rows'),'p',row.subdivisions_per_beat+' subdivisions per beat: '+fmt(row.median_absolute_residual_ms)+' ms median distance from the grid.');}
const notes=(analysis.polyphonic_notes||{}).note_events||[];
if(analysis.polyphonic_notes){$('notes-section').hidden=false;
for(const note of notes.slice(0,3000)){if([note.start_seconds,note.end_seconds,note.midi_pitch].every(finite))svg($('note-roll'),'rect',{x:x(note.start_seconds),y:210-(note.midi_pitch-21)/87*200,width:Math.max(.8,x(note.end_seconds)-x(note.start_seconds)),height:3,fill:'#f2bf6b'});}
set('note-summary',notes.length+' estimated notes. Vertical range: MIDI pitches 21–108. '+(notes.length>3000?'The first 3,000 notes are shown; the JSON contains all events.':''));}
const tracked=(analysis.pitch_tracking||{}).frames||[];
if(analysis.pitch_tracking){$('tracked-pitch-section').hidden=false;let points=[];
const flush=()=>{if(points.length)svg($('tracked-pitch'),'polyline',{points:points.join(' '),fill:'none',stroke:'#90e1c3','stroke-width':1.5});points=[];};
tracked.forEach((row,index)=>{if(!finite(row.frequency_hz)||row.frequency_hz<=0){flush();return;}if(index%10===0)points.push(x(row.time_seconds)+','+(190-Math.max(0,Math.min(1,Math.log(row.frequency_hz/65)/Math.log(1800/65)))*180));});flush();}
const chroma=timbre.chroma_mean||[],pitchNames=['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'],chromaMax=Math.max(0,...chroma.filter(finite));
pitchNames.forEach((name,i)=>{textNode($('chroma-labels'),'span',name);if(finite(chroma[i])&&chromaMax>0){const h=chroma[i]/chromaMax*205;svg($('chroma'),'rect',{x:i*50+10,y:225-h,width:30,height:h,rx:4,fill:'#90e1c3'});}});
set('chroma-summary',chromaMax>0?'Relative energy, scaled to the strongest pitch class.':'Pitch-class energy unavailable.');
set('rhythm-summary',finite(rhythm.bpm)?fmt(rhythm.bpm)+' BPM · '+beats.length+' estimated beat positions. Alternative rates: '+(rhythm.alternatives_bpm||[]).map(v=>fmt(v)).join(', ')+'. Periodicity score: '+fmt(rhythm.periodicity_score,3)+'.':'No reliable rhythmic pulse reported.');
if((rhythm.downbeats_seconds||[]).length)textNode($('rhythm-summary'),'span',' '+rhythm.downbeats_seconds.length+' estimated downbeats (tall purple markers). Local tempo intervals are included in analysis.json.');
const quality=$('quality');textNode(quality,'p','Average RMS: '+(finite(tech.rms_dbfs)?fmt(tech.rms_dbfs)+' dBFS':'Unavailable'));textNode(quality,'p','Near full scale: '+(finite(tech.near_full_scale_fraction)?fmt(100*tech.near_full_scale_fraction,3)+'% of samples':'Unavailable'));textNode(quality,'p','Detected silence intervals: '+(tech.silence_intervals||[]).length);textNode(quality,'p','Near-full-scale samples can indicate limited headroom; they do not alone prove clipping.','hint');
for(const warning of data.warnings||[])textNode($('warnings'),'p',warning,'notice');
if(tech.loudness){textNode(quality,'p','Integrated loudness: '+fmt(tech.loudness.integrated_lufs)+' LUFS');textNode(quality,'p','True peak: '+fmt(tech.loudness.true_peak_dbfs)+' dBFS');textNode(quality,'p','Loudness range: '+fmt(tech.loudness.loudness_range_lu)+' LU');textNode(quality,'p','Loudness is gated; silence is unavailable. Short recordings may not give a meaningful loudness range.','hint');}
for(const capability of data.capabilities||[]){const box=textNode($('capabilities'),'div','','capability');textNode(box,'strong',capability.name||'Unnamed capability');textNode(box,'div',String(capability.status||'Unavailable').replaceAll('_',' '),'status'+(['available','implemented','baseline'].includes(capability.status)?' available':''));textNode(box,'p',capability.detail||'No details provided.','hint');}
set('methods',JSON.stringify({engine:data.engine,schema_version:data.schema_version,source,processing:data.processing,rhythm:{method:rhythm.method,status:rhythm.status,score_kind:rhythm.score_kind,limitations:rhythm.limitations},timbre:{method:timbre.method},structure:{method:structure.method,status:structure.status,limitations:structure.limitations}},null,2));
set('footer','DJAI '+(data.engine?.version||'baseline')+' · Processed locally in '+fmt(data.processing?.elapsed_seconds,2)+' seconds · Synthetic checks do not establish accuracy across genres.');
if(analysis.semantic_structure){$('semantic-section').hidden=false;for(const row of analysis.semantic_structure.segments||[]){const label=row.candidate_label?row.candidate_label+' · occurrence candidate '+row.candidate_occurrence_number:'Uncertain';const button=textNode($('semantic-rows'),'button',time(row.start_seconds)+'–'+time(row.end_seconds)+' · '+label);button.type='button';button.onclick=()=>seek(row.start_seconds);textNode($('semantic-rows'),'p',row.alternatives.map(a=>a.label+' '+fmt(a.score,2)).join(' / '),'hint');}}
if(analysis.harmony){$('harmony-section').hidden=false;for(const row of analysis.harmony.intervals||[]){textNode($('harmony-rows'),'p',time(row.start_seconds)+'–'+time(row.end_seconds)+' · '+(row.label||'Uncertain')+' · '+row.alternatives.map(a=>a.label+' '+fmt(a.similarity,2)).join(' / '));}for(const row of structure.repetition?.pairs||[]){textNode($('repeat-rows'),'p','Similar passages: '+time(row.first_start_seconds)+' and '+time(row.second_start_seconds)+' · '+row.duration_seconds+' seconds · similarity '+fmt(row.similarity,3));}}
if(analysis.sound_evidence){$('sound-section').hidden=false;set('sound-context','Independent sound evidence in '+fmt(analysis.sound_evidence.window_seconds,0)+'-second windows. Names and content types are provisional; low scores do not prove absence.');for(const row of analysis.sound_evidence.intervals||[]){const box=textNode($('sound-rows'),'details','');textNode(box,'summary',time(row.start_seconds)+'–'+time(row.end_seconds)+' · '+row.candidate_content_type.replaceAll('_',' '));textNode(box,'p','Vocal evidence '+fmt(row.vocal_score,3)+' · Instrument evidence '+fmt(row.instrument_score,3)+' (uncalibrated scores)');const candidates=(row.instrument_candidates||[]).filter(c=>c.score>=.1).slice(0,4);textNode(box,'p',candidates.length?candidates.map(c=>c.label+' '+fmt(c.score,3)).join(' · '):'No instrument candidate exceeds the display threshold; identity remains uncertain.');}}
if(analysis.dedicated_voice_activity){
  $('voice-activity-section').hidden=false;
  const activity=analysis.dedicated_voice_activity, display=activity.display_envelope, plot=$('voice-activity-plot');
  if(display){
    const voiceDuration=display.duration_seconds,vx=t=>20+960*t/voiceDuration, vy=v=>140-120*v;
    for(const [key,color] of [['raw_scores','#68b9dc'],['author_smoothed_scores','#e8ac62']]){
      const rows=display.curves[key];let path='';
      for(const row of rows){const cx=vx((row.start_seconds+row.end_seconds)/2);path+=`M${vx(row.start_seconds)},${vy(row.min)}L${vx(row.end_seconds)},${vy(row.min)}M${cx},${vy(row.min)}L${cx},${vy(row.max)}M${vx(row.start_seconds)},${vy(row.max)}L${vx(row.end_seconds)},${vy(row.max)} `;}
      svg(plot,'path',{d:path,fill:'none',stroke:color,'stroke-width':1.5});
      for(const point of display.terminal_center_scores||[])svg(plot,'circle',{cx:vx(point.time_seconds),cy:vy(point[key]),r:2,fill:color});
    }
    svg(plot,'line',{x1:20,x2:980,y1:vy(.51),y2:vy(.51),stroke:'#d6dce0','stroke-dasharray':'6 5'});
    for(const value of [0,.51,1])svg(plot,'text',{x:2,y:vy(value),fill:'#adbbc5','font-size':10}).textContent=value;
    if(display.unknown_tail_seconds>0)svg(plot,'rect',{x:vx(display.canonical_duration_seconds),y:20,width:980-vx(display.canonical_duration_seconds),height:120,fill:'#adbbc5',opacity:.25});
    if(player){
      plot.setAttribute('role','slider');plot.setAttribute('tabindex','0');plot.setAttribute('aria-label','Recording playback position on experimental voice score plot');plot.setAttribute('aria-valuemin','0');plot.setAttribute('aria-valuemax',voiceDuration);plot.setAttribute('aria-valuenow','0');
      plot.onclick=e=>{const rect=plot.getBoundingClientRect();seek(Math.max(0,Math.min(voiceDuration,((e.clientX-rect.left)/rect.width*1000-20)/960*voiceDuration)));};
      plot.onkeydown=wave.onkeydown;
    }
    set('voice-activity-summary',(player?'Click or focus the curve and use arrow keys to seek, Home/End to jump, or Space to play/pause. ':'Playback is not attached. ')+(display.unknown_tail_seconds>0?'A short source tail has unknown coverage (gray area). ':'')+'Display bins summarize scores; frame centers are not verified voice boundaries.');
  }else set('voice-activity-summary','Voice score display unavailable: incomplete or invalid timeline.');
}
if(analysis.lyrics){$('lyrics-section').hidden=false;for(const window of analysis.lyrics.windows||[]){textNode($('lyric-rows'),'p',time(window.start_seconds)+'–'+time(window.end_seconds)+' · '+window.status.replaceAll('_',' '),'hint');for(const segment of window.segments||[]){const button=textNode($('lyric-rows'),'button',time(segment.start_seconds)+' · '+segment.text);button.type='button';button.dir='auto';button.style.cssText='display:block;background:#223741;color:#f4f1e8;border:1px solid #49616b;border-radius:6px;padding:10px;margin:6px 0;text-align:start;cursor:pointer';button.onclick=()=>seek(segment.start_seconds);}}}
</script></body></html>'''
