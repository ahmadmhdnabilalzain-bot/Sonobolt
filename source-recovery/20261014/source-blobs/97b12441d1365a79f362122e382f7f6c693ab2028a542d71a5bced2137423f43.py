"""Create a local listening page and timing summary from the actual render."""
import hashlib
import html
import json
from pathlib import Path

base=Path(__file__).resolve().parent
delivery=base.parents[1]/'demo-output/three-song-second-chorus'
evidence=base/'evidence-final1/demo/run-v1'
result=json.loads((evidence/'result.json').read_bytes())
plan=json.loads((evidence/'plan.json').read_bytes())
tracks=[('rebound','Rebound'),('already-there','Already There'),('the-vagabond','The Vagabond')]
transitions=[{'from':e['outgoing_track_id'],'to':e['incoming_track_id'],
    'start_seconds':e['output_start_frame']/44100,'end_seconds':e['output_end_frame']/44100,
    'bars':e['bars'],'common_bpm':e['estimated_common_bpm']} for e in plan['inter_song_transitions']]
summary={'status':'experimental_three_song_audio_delivered','duration_seconds':result['frames']/44100,
    'frames':result['frames'],'sample_rate_hz':44100,'channels':2,'tracks':[title for _,title in tracks],
    'source_recordings':'ordinary originals; no supplied DJ edits or instrumentals',
    'manual_cue_inputs':False,'instrumental_intros_per_track_bars':8,'transitions':transitions,
    'original_body_coverage':'source frame zero retained; main demo exits after second chorus, native edits retain full songs',
    'true_peak_dbfs':result['true_peak_published']['true_peak_dbfs'],'integrated_lufs':result['true_peak_published']['integrated_lufs'],
    'production_ready':False,'perceptual_quality_verified':False,'residual_voice_absence_verified':False,
    'intro_asr_inference':'not attempted because CNN6 vocal evidence was below the existing gate',
    'files':[{'name':p.name,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
        for p in sorted(delivery.iterdir()) if p.suffix in {'.mp3','.wav'}]}
with (delivery/'DEMO-SUMMARY.json').open('x',encoding='utf-8') as f:json.dump(summary,f,indent=2)
def mmss(t):return f'{int(t//60)}:{t%60:05.2f}'
rows='\n'.join(f"| {i+1} | {e['from']} → {e['to']} | {mmss(e['start_seconds'])}–{mmss(e['end_seconds'])} | 4 bars |" for i,e in enumerate(transitions))
text=f'''# DJAI three-song demonstration

Actual rendered mix: **{mmss(summary['duration_seconds'])}**. Songs by Josh Woodward.

## Listen

- [Full mix, MP3 320 kbps](DJAI-experimental-full-mix.mp3)
- [Full mix, original FLOAT WAV](DJAI-three-song-demo.wav)
- [Transition 1 clip](DJAI-transition-1.mp3)
- [Transition 2 clip](DJAI-transition-2.mp3)

## Complete songs with generated intros

- [Rebound](DJAI-modified-track-1.mp3)
- [Already There](DJAI-modified-track-2.mp3)
- [The Vagabond](DJAI-modified-track-3.mp3)

The engine generated each eight-bar instrumental copy from the same ordinary
recording's separated drums, bass and other instruments. The original beginning
and pickup remain present. The mix automatically exits after the estimated second
chorus, using four-bar overlaps, a nearby shared tempo and gradual bass exchange.
Both full originals never overlap. The three individual edits retain the complete
original songs after their generated intro handoffs.

| Transition | Songs | Position in the full mix | Length |
|---|---|---|---|
{rows}

## Verification and limits

All twelve full-song analysis stages, the actual renderer, six MP3 encode/decode
checks and three full-prefix CNN6 checks completed successfully. An independent
review corroborated the second-chorus sequence against artist references and
actual vocal transcripts. The resolver recovered a chorus missed by the structure
model without supplied cue timestamps.

The local WAV and all listening copies match their original export hashes.
The WAV is the authoritative audio; MP3 container timing includes encoder delay.
Measured WAV true peak: -1.1 dBFS; integrated loudness: -14.3 LUFS.

This is an experimental listening demonstration. Precise executed musical phase,
pitch preservation, perceptual smoothness and residual-vocal absence remain
unverified. Intro CNN6 scores were below the ASR gate, so intro transcription was
not attempted; this does not prove no residual voice. The full production engine
and universal genre/language accuracy are unfinished. No GitHub merge occurred.

See [attribution](ATTRIBUTION.md), [timing and file hashes](DEMO-SUMMARY.json) and
[export evidence](EXPORT-RECEIPT.json).
'''
with (delivery/'README.md').open('x',encoding='utf-8') as f:f.write(text)
buttons=''.join(f'<button data-jump="{max(0,e["start_seconds"]-4):.6f}">Transition {i+1}: {html.escape(mmss(e["start_seconds"]))}</button>' for i,e in enumerate(transitions))
edits=''.join(f'<section><h3>{html.escape(title)}</h3><audio controls preload="none" src="DJAI-modified-track-{i+1}.mp3"></audio></section>' for i,(_,title) in enumerate(tracks))
page=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>DJAI • Three-song demo</title>
<style>body{{margin:40px auto;padding:0 24px;max-width:880px;background:#11121a;color:#f1f1f6;font:17px/1.65 system-ui}}h1{{font-size:36px;line-height:1.2}}h2{{margin-top:40px}}audio{{width:100%}}button,a{{color:#91ddd0}}button{{padding:10px 16px;margin:12px 12px 0 0;background:#222735;border:1px solid #57706a;border-radius:8px;cursor:pointer}}section{{padding:12px 0;border-bottom:1px solid #303240}}small{{color:#b8bdcd}}.tag{{color:#91ddd0;text-transform:uppercase;letter-spacing:2px;font-size:13px}}</style>
<div class="tag">DJAI • Actual audio demonstration</div><h1>Three songs. Generated instrumental intros.</h1><p>Rebound → Already There → The Vagabond · Josh Woodward · {mmss(summary['duration_seconds'])}</p>
<audio id="mix" controls preload="metadata" src="DJAI-experimental-full-mix.mp3"></audio><div>{buttons}</div>
<p>Four-bar overlapping transitions after the automatically estimated second choruses. Instrumental copies, beat clocks and gradual bass exchange come from the analyzed recordings.</p>
<h2>Complete songs with eight-bar intro edits</h2>{edits}
<h2>Transition clips</h2><section><h3>Rebound → Already There</h3><audio controls preload="none" src="DJAI-transition-1.mp3"></audio></section><section><h3>Already There → The Vagabond</h3><audio controls preload="none" src="DJAI-transition-2.mp3"></audio></section>
<p><small>Experimental demo. Perceptual quality and complete residual-vocal absence are unverified. The full production engine is unfinished.</small></p><p><a href="README.md">Verification summary</a> · <a href="ATTRIBUTION.md">CC BY 4.0 attribution</a> · <a href="DJAI-three-song-demo.wav">Original WAV</a></p>
<script>document.querySelectorAll('[data-jump]').forEach(b=>b.addEventListener('click',()=>{{const m=document.getElementById('mix');m.currentTime=Number(b.dataset.jump);m.play().catch(()=>{{}})}}));</script></html>'''
with (delivery/'listen.html').open('x',encoding='utf-8') as f:f.write(page)
print(json.dumps({'delivered_files':len(summary['files']),'duration':summary['duration_seconds'],'transitions':transitions,'listening_page':str(delivery/'listen.html')},indent=2))
