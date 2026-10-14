"""Build a self-contained measured waveform view of the retained intro junction."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote, unquote

import numpy as np
import soundfile as sf


RATE = 44100
INTRO_FRAMES = 613872
CUE_SOURCE_FRAME = 73206
ORIGINAL_START_FRAME = INTRO_FRAMES - CUE_SOURCE_FRAME
FINAL_BAR_START_FRAME = 537138


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def select_full(folder: Path) -> tuple[Path, Path]:
    receipt = json.loads((folder / "RECEIPT.json").read_text(encoding="utf-8-sig"))
    exports = receipt["exports"]
    full = max(exports, key=lambda entry: int(entry["frames"]))
    wav = folder / Path(full["wav"]["path"]).name
    mp3 = folder / Path(full["mp3"]["path"]).name
    if digest(wav) != full["wav"]["sha256"]:
        raise ValueError(f"Receipt identity mismatch: {wav}")
    if digest(mp3) != full["mp3"]["sha256"]:
        raise ValueError(f"Receipt identity mismatch: {mp3}")
    return wav, mp3


def envelope(path: Path, seconds: float = 22.0) -> dict:
    with sf.SoundFile(path) as audio:
        if audio.samplerate != RATE or audio.channels != 2:
            raise ValueError(f"Unexpected audio format: {path}")
        pcm = audio.read(min(audio.frames, round(seconds * RATE)), dtype="float32", always_2d=True)
    if not np.isfinite(pcm).all():
        raise ValueError("Nonfinite waveform")
    bin_frames = RATE // 100
    bins = []
    for start in range(0, len(pcm), bin_frames):
        window = pcm[start : start + bin_frames]
        bins.append([round(float(window.min()), 6), round(float(window.max()), 6),
                     round(float(np.sqrt(np.mean(window.astype(np.float64) ** 2))), 6)])
    return {"bin_seconds": bin_frames / RATE, "frames_read": len(pcm), "sample_rate_hz": RATE,
            "sha256": digest(path), "bins": bins}


def verify_junction_mapping(v5: Path, v6: Path, original: Path) -> dict:
    source, rate = sf.read(original, dtype="float32", always_2d=True)
    if rate != RATE or len(source) <= CUE_SOURCE_FRAME:
        raise ValueError("Original opening is too short for cue verification")
    with sf.SoundFile(v5) as audio:
        audio.seek(INTRO_FRAMES)
        body5 = audio.read(len(source), dtype="float32", always_2d=True)
    with sf.SoundFile(v6) as audio:
        audio.seek(INTRO_FRAMES)
        body6 = audio.read(len(source) - CUE_SOURCE_FRAME, dtype="float32", always_2d=True)
    if not np.array_equal(body5, source):
        raise ValueError("Earlier waveform does not match original at the declared concatenation point")
    if not np.array_equal(body6, source[CUE_SOURCE_FRAME:]):
        raise ValueError("Corrected waveform does not map original cue to bar 9 sample-exactly")
    return {"v5_original_start_pcm_equal": True, "v6_cue_to_bar9_pcm_equal": True,
            "v5_verified_frames": len(body5), "v6_verified_frames": len(body6)}


HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Right Now — intro junction waveform</title>
<style>
:root{color-scheme:dark;font-family:system-ui,sans-serif;background:#0d1321;color:#eaf0ff}body{max-width:1150px;margin:auto;padding:24px}h1{font-size:1.6rem;margin-bottom:8px}p{line-height:1.55;color:#bbc7dd}.controls{display:flex;flex-wrap:wrap;align-items:center;gap:10px;padding:12px 0}button,a{color:#eaf0ff}button{background:#243451;border:1px solid #697d9f;border-radius:6px;padding:10px 14px;cursor:pointer}button:focus-visible,a:focus-visible,canvas:focus-visible{outline:3px solid #75d6f1;outline-offset:3px}.panel{border:1px solid #35435d;border-radius:10px;padding:14px;margin:18px 0;background:#121d30}h2{font-size:1.05rem;margin:0 0 6px}.caption{font-size:.85rem;margin:5px 0 10px}canvas{display:block;width:100%;height:210px;background:#0c1628;touch-action:pan-y;border-radius:5px}audio{width:100%;height:42px;margin-top:12px}.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:.86rem}.swatch{display:inline-block;width:16px;height:10px;margin-right:5px}.status{padding:8px 0;color:#d2dfef;font-variant-numeric:tabular-nums}footer{font-size:.85rem;color:#aebbd0}input{accent-color:#5ce0d0;max-width:100%}@media(max-width:600px){body{padding:14px}canvas{height:190px}h1{font-size:1.3rem}.controls button{padding:10px}}
</style></head><body>
<h1>Intro → original song</h1><p>The song’s opening pickup starts underneath the final intro bar. The estimated first counted song entry meets the start of bar 9. Compare the earlier junction with the corrected placement below.</p>
<div class="controls" role="group" aria-label="Waveform view controls"><button id="left">← Earlier</button><button id="right">Later →</button><button id="zoomIn">Zoom in</button><button id="zoomOut">Zoom out</button><button id="junction">Focus junction</button><button id="overview">Overview</button></div>
<label for="position">View position</label> <input id="position" type="range" min="0" max="22" step="0.01" value="9" aria-label="Waveform window start time">
<div id="status" class="status" role="status" aria-live="polite"></div>
<div class="legend"><span><i class="swatch" style="background:#58cdbd"></i>Measured peaks</span><span><i class="swatch" style="background:#f7d38a"></i>RMS level</span><span><i class="swatch" style="background:#574a81"></i>Final intro bar / cue</span><span><i class="swatch" style="background:#8fd4ff"></i>Song pickup begins</span><span><i class="swatch" style="background:#ffb984"></i>Estimated song entry</span></div>
__ROWS__
<footer><p><strong>Estimated bar grid.</strong> Lines are spaced using the measured intro phrase (1.74 seconds per bar). This view does not certify every beat or downbeat in the recording. Waveforms show actual audio; timing markers show the assembly points. Click a waveform to seek its audio, or use Left/Right while the waveform has keyboard focus. The original-source row is placed on the corrected timeline for comparison.</p></footer>
<script id="waveform-data" type="application/json">__DATA__</script>
<script>
'use strict';
const data=JSON.parse(document.getElementById('waveform-data').textContent);
let start=9,span=9;
const position=document.getElementById('position'),status=document.getElementById('status');
const rows=data.rows.map((r,i)=>({...r,canvas:document.getElementById('wave'+i),audio:document.getElementById('audio'+i)}));
function bounds(){span=Math.max(1,Math.min(22,span));start=Math.max(0,Math.min(22-span,start));position.max=22-span;position.value=start;}
function paint(row){const canvas=row.canvas,c=canvas.getContext('2d'),dpr=window.devicePixelRatio||1,w=canvas.clientWidth,h=canvas.clientHeight;canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);c.scale(dpr,dpr);c.clearRect(0,0,w,h);const top=45,bottom=h-30,mid=(top+bottom)/2,scale=(bottom-top)/2;const x=t=>(t-start)*w/span;
 c.fillStyle='#574a8155';c.fillRect(x(data.final_bar_start),top,x(data.cue_output)-x(data.final_bar_start),bottom-top);
 c.lineWidth=1;c.strokeStyle='#263b57';c.beginPath();c.moveTo(0,mid);c.lineTo(w,mid);c.stroke();
 for(let t=0,bar=1;t<=22;t+=data.bar_seconds,bar++){if(t<start-.01||t>start+span+.01)continue;c.strokeStyle=bar===9?'#ffb984':'#3a4d6b';c.beginPath();c.moveTo(x(t),top);c.lineTo(x(t),bottom);c.stroke();c.fillStyle=bar===9?'#ffb984':'#bbc7dd';c.font='12px system-ui';c.fillText('Bar '+bar,x(t)+4,19);c.fillStyle='#8ea4c3';c.fillText(t.toFixed(2)+'s',x(t)+4,h-10);}
 const env=row.envelope,step=env.bin_seconds;let first=Math.max(0,Math.floor((start-row.offset)/step)),last=Math.min(env.bins.length,Math.ceil((start+span-row.offset)/step));
 c.beginPath();for(let j=first;j<last;j++){const bx=x(row.offset+j*step),b=env.bins[j];if(j===first)c.moveTo(bx,mid-b[1]*scale);else c.lineTo(bx,mid-b[1]*scale);}for(let j=last-1;j>=first;j--){c.lineTo(x(row.offset+j*step),mid-env.bins[j][0]*scale);}c.closePath();c.fillStyle='#58cdbd88';c.fill();
 c.beginPath();for(let j=first;j<last;j++){const bx=x(row.offset+j*step),y=mid-env.bins[j][2]*scale;if(j===first)c.moveTo(bx,y);else c.lineTo(bx,y);}c.strokeStyle='#f7d38a';c.lineWidth=1.3;c.stroke();
 const marks=[{t:row.pickup,label:'Pickup',color:'#8fd4ff'},{t:row.cue,label:'Estimated entry',color:'#ffb984'}];for(const m of marks){if(m.t<start||m.t>start+span)continue;c.setLineDash([5,3]);c.strokeStyle=m.color;c.beginPath();c.moveTo(x(m.t),top);c.lineTo(x(m.t),bottom);c.stroke();c.setLineDash([]);c.fillStyle=m.color;c.font='11px system-ui';const text=m.label+' '+m.t.toFixed(2)+'s';const tw=c.measureText(text).width;c.fillText(text,Math.max(4,Math.min(w-tw-4,x(m.t)+4)),36);}
 const playTime=row.audio.currentTime+row.offset;if(!row.audio.paused&&playTime>=start&&playTime<=start+span){c.strokeStyle='#fff';c.lineWidth=2;c.beginPath();c.moveTo(x(playTime),top);c.lineTo(x(playTime),bottom);c.stroke();}
}
function draw(announce=true){bounds();rows.forEach(paint);if(announce)status.textContent='Showing '+start.toFixed(2)+'–'+(start+span).toFixed(2)+' seconds. Click a waveform to hear this position.';}
document.getElementById('left').onclick=()=>{start-=span/3;draw();};document.getElementById('right').onclick=()=>{start+=span/3;draw();};document.getElementById('zoomIn').onclick=()=>{const center=start+span/2;span/=2;start=center-span/2;draw();};document.getElementById('zoomOut').onclick=()=>{const center=start+span/2;span*=2;start=center-span/2;draw();};document.getElementById('junction').onclick=()=>{start=9;span=9;draw();};document.getElementById('overview').onclick=()=>{start=0;span=22;draw();};position.oninput=()=>{start=Number(position.value);draw();};
function seek(row,t){rows.forEach(other=>{if(other!==row)other.audio.pause();});row.audio.currentTime=Math.max(0,Math.min(Number.isFinite(row.audio.duration)?row.audio.duration:22,t-row.offset));row.audio.play().catch(()=>{});status.textContent=row.name+' at '+t.toFixed(2)+' seconds on the displayed timeline.';draw(false);}
rows.forEach(row=>{row.canvas.onclick=e=>{const box=row.canvas.getBoundingClientRect();seek(row,start+(e.clientX-box.left)*span/box.width);};row.canvas.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();seek(row,Math.max(row.offset,row.audio.currentTime+row.offset+(e.key==='ArrowRight'?.25:-.25)));}};row.audio.onplay=()=>{rows.forEach(other=>{if(other!==row)other.audio.pause();});};row.audio.ontimeupdate=()=>draw(false);});window.addEventListener('resize',()=>draw(false));draw();
</script></body></html>'''


def self_check(output: Path, data: dict) -> dict:
    """Check JavaScript logic against inert doubles, without launching a browser."""
    html = output.read_text(encoding="utf-8")
    javascript = re.findall(r"<script>(.*?)</script>", html, re.S)[0]
    syntax = subprocess.run(["node", "--check"], input=javascript, text=True, capture_output=True)
    if syntax.returncode:
        raise ValueError(syntax.stderr)
    for row in data["rows"]:
        if not (output.parent / unquote(row["audio_url"])).resolve().is_file():
            raise ValueError("Missing relative audio target")
    harness = r'''
const vm=require('vm'),assert=require('assert');let raw='';
process.stdin.setEncoding('utf8');process.stdin.on('data',chunk=>raw+=chunk);
process.stdin.on('end',()=>{const payload=JSON.parse(raw),elements={};
 const context=new Proxy({measureText:t=>({width:t.length*6})},{get:(o,k)=>k in o?o[k]:(()=>{}),set:(o,k,v)=>(o[k]=v,true)});
 for(const id of ['position','status','left','right','zoomIn','zoomOut','junction','overview'])elements[id]={value:9,textContent:''};
 elements['waveform-data']={textContent:JSON.stringify(payload.data)};
 payload.data.rows.forEach((row,i)=>{elements['wave'+i]={clientWidth:960,clientHeight:210,getContext:()=>context,getBoundingClientRect:()=>({left:0,width:960})};elements['audio'+i]={currentTime:0,duration:240,paused:true,pause(){this.paused=true},play(){this.paused=false;return Promise.resolve()}};});
 const sandbox={document:{getElementById:id=>elements[id]},window:{devicePixelRatio:1,addEventListener:()=>{}},console};vm.createContext(sandbox);vm.runInContext(payload.js,sandbox);
 assert(elements.status.textContent.includes('9.00–18.00'));
 elements.overview.onclick();assert.equal(vm.runInContext('span',sandbox),22);assert.equal(vm.runInContext('start',sandbox),0);
 elements.zoomIn.onclick();assert.equal(vm.runInContext('span',sandbox),11);assert.equal(vm.runInContext('start',sandbox),5.5);
 elements.zoomOut.onclick();assert.equal(vm.runInContext('span',sandbox),22);
 elements.junction.onclick();elements.left.onclick();assert.equal(vm.runInContext('start',sandbox),6);elements.right.onclick();assert.equal(vm.runInContext('start',sandbox),9);
 elements.position.value='4';elements.position.oninput();assert.equal(vm.runInContext('start',sandbox),4);
 elements.junction.onclick();elements.wave1.onclick({clientX:480});assert.equal(elements.audio1.currentTime,13.5);assert.equal(elements.audio1.paused,false);
 let prevented=false;elements.wave1.onkeydown({key:'ArrowRight',preventDefault(){prevented=true}});assert(prevented);assert.equal(elements.audio1.currentTime,13.75);
 elements.wave2.onclick({clientX:640});assert(Math.abs(elements.audio2.currentTime-(15-payload.data.rows[2].offset))<1e-9);assert.equal(elements.audio1.paused,true);
 console.log(JSON.stringify({interaction_logic:'passed',checks:['default_focus','overview','zoom_in','zoom_out','pan_left','pan_right','range','waveform_seek','keyboard_seek','source_offset','single_player_ownership'],rendered_browser:false}));});
'''
    result = subprocess.run(["node", "-e", harness], input=json.dumps({"data": data, "js": javascript}),
                            text=True, capture_output=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(result.stderr)
    report = json.loads(result.stdout)
    report.update({"javascript_syntax_exit": syntax.returncode, "relative_audio_links_verified": len(data["rows"]),
                   "waveform_rows": len(data["rows"]), "total_measured_bins": sum(len(r["envelope"]["bins"]) for r in data["rows"]),
                   "junction_mapping_checks": data["junction_mapping_checks"], "html_sha256": digest(output),
                   "browser_status": "Not rendered: CUA browser security policy rejects local file URLs; no workaround used."})
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--check", action="store_true", help="Run inert JavaScript control tests and local audio link checks")
    args = parser.parse_args()
    repo = args.repo.resolve()
    v6 = repo / "demo-output/right-now-cue-aligned-v6"
    v5 = repo / "demo-output/right-now-intro-original-v5"
    original = repo / ".runtime/right-now-intro-v6-20261013/opening/original-opening.wav"
    full6, mp36 = select_full(v6)
    full5, mp35 = select_full(v5)
    data = {"bar_seconds": 1.74, "intro_frames": INTRO_FRAMES, "cue_source_frame": CUE_SOURCE_FRAME,
            "original_start_output_frame": ORIGINAL_START_FRAME, "cue_output_frame": INTRO_FRAMES,
            "final_bar_start_frame": FINAL_BAR_START_FRAME,
            "final_bar_start": FINAL_BAR_START_FRAME / RATE, "cue_output": INTRO_FRAMES / RATE,
            "rows": []}
    data["junction_mapping_checks"] = verify_junction_mapping(full5, full6, original)
    items = [("Earlier v5 junction", full5, mp35, 0., INTRO_FRAMES / RATE, (INTRO_FRAMES + CUE_SOURCE_FRAME) / RATE,
              "Earlier placement: the song pickup begins after the eight-bar intro."),
             ("Corrected v6 junction", full6, mp36, 0., ORIGINAL_START_FRAME / RATE, INTRO_FRAMES / RATE,
              "Corrected placement: the pickup overlaps the final bar; the estimated song entry meets bar 9."),
             ("Original song opening", original, original, ORIGINAL_START_FRAME / RATE, ORIGINAL_START_FRAME / RATE, INTRO_FRAMES / RATE,
              "The original recording, aligned to the corrected timeline. No post-intro drum additions.")]
    rows_html = []
    for index, (name, wav, media, offset, pickup, cue, caption) in enumerate(items):
        source_url = quote(str(media.relative_to(repo)).replace("\\", "/"), safe="/")
        source_url = "../../" + source_url
        data["rows"].append({"name": name, "offset": offset, "pickup": pickup, "cue": cue,
                             "audio_url": source_url, "source_wav": str(wav), "envelope": envelope(wav)})
        rows_html.append(f'<section class="panel" aria-labelledby="title{index}"><h2 id="title{index}">{name}</h2>'
                         f'<p class="caption">{caption}</p><canvas id="wave{index}" tabindex="0" role="img" '
                         f'aria-label="{name} waveform. Click to seek, or press Left or Right to move playback."></canvas>'
                         f'<audio id="audio{index}" controls preload="metadata" aria-label="{name}"><source src="{source_url}"></audio></section>')
    encoded = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", "\\u003c")
    html = HTML.replace("__ROWS__", "\n".join(rows_html)).replace("__DATA__", encoded)
    output = v6 / "waveform.html"
    output.write_text(html, encoding="utf-8")
    (v6 / "WAVEFORM-DATA.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    (v6 / "WAVEFORM-README.md").write_text(
        "# Waveform and bar-grid inspection\n\n"
        "Right-click `waveform.html` in File Explorer and choose **Open with → Microsoft Edge**. "
        "Keep the HTML in this folder so its relative audio links continue to work. No server or internet connection is needed.\n\n"
        "Use **Focus junction** for bars 6–11, zoom and pan for detail, and click a waveform to seek its audio. "
        "Each row has normal audio controls. Left and Right keys move playback when a waveform is focused.\n\n"
        "The three rows compare the earlier v5 join, corrected v6 join and original recording opening on the corrected timeline. "
        "Peaks and RMS come from the actual saved WAV audio. The 1.74-second bar grid and song entry are **estimated**; "
        "they are not a certified beat/downbeat analysis. This is an inspection view, not a full DJ waveform editor.\n\n"
        "Automated local JavaScript logic checks do not prove browser rendering or listening quality. "
        "Browser rendering was not verified because the automation browser rejects local file URLs.\n", encoding="utf-8")
    if args.check:
        report = self_check(output, data)
        (v6 / "WAVEFORM-CHECKS.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report))
    print(json.dumps({"status": "complete", "output": str(output), "sha256": digest(output),
                      "rows": len(items), "total_envelope_bins": sum(len(r["envelope"]["bins"]) for r in data["rows"])}))


if __name__ == "__main__":
    main()
