"""Bounded local intro audit, MP3 export and self-contained waveform page.

This pilot utility imports existing local analysis; it installs nothing and
does not upload audio, modify source media or navigate a browser.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))

import numpy as np
import soundfile as sf

from djai.audio import executable, _hidden
from djai.intro_preparation import audit_intro_handoff
from djai.quality import loudness

MAX_JSON = 16 * 1024**2
BLOCK = 16384
PEAK_CEILING = -1.1
MP3_NAME = 'El Haraka de - smooth eight bar intro.mp3'


def digest(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        while chunk := stream.read(1024 * 1024):
            value.update(chunk)
    return value.hexdigest()


def read_json(path):
    with Path(path).open('rb') as stream:
        payload = stream.read(MAX_JSON + 1)
    if len(payload) > MAX_JSON:
        raise ValueError('Input receipt exceeds its bounded JSON allowance.')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key.')
            result[key] = value
        return result
    def invalid(value):
        raise ValueError('Nonfinite JSON value.')
    result = json.loads(payload.decode('utf-8'), object_pairs_hook=unique,
                        parse_constant=invalid)
    if not isinstance(result, dict):
        raise ValueError('A JSON object is required.')
    return result


def write_json(path, value):
    payload = json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    if len(payload.encode('utf-8')) > MAX_JSON:
        raise ValueError('Output receipt exceeds its bounded JSON allowance.')
    with Path(path).open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(payload)


def verify_inputs(bindings):
    for path, expected in bindings.items():
        if digest(path) != expected:
            raise ValueError('Bound source or evidence changed during delivery: ' + path.name)


def local_path(value):
    if not isinstance(value, str) or not value:
        raise ValueError('An explicit rebound local file path is required.')
    path = Path(value).resolve(strict=True)
    if not path.is_file():
        raise ValueError('Bound input is not a file.')
    return path


def independent_audit(result, separation):
    audit_path = ROOT / 'development' / 'intro-independent-review-20261013' / 'audit.py'
    spec = importlib.util.spec_from_file_location('djai_delivery_independent_audit', audit_path)
    if spec is None or spec.loader is None:
        raise ValueError('Existing independent intro auditor is unavailable.')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    full = local_path(result['audio']['full'])
    intro = local_path(result['audio']['intro'])
    canonical = local_path(separation['canonical_path'])
    construction = result['construction']
    report = module.audit_intro(full, intro, canonical, result['cue_source_frame'],
                               construction['phrase_frames'], construction['final_bar_start_frame'])
    return report, full, intro, canonical


def waveform(path):
    """Read only the first 45 seconds, with bounded per-bin PCM reads."""
    with sf.SoundFile(path) as reader:
        rate = reader.samplerate
        count = min(reader.frames, 45 * rate)
        if count < 1 or reader.channels != 2:
            raise ValueError('Waveform requires nonempty stereo PCM.')
        bins = min(1800, count)
        edges = np.linspace(0, count, bins + 1, dtype=np.int64)
        values = []
        for first, last in zip(edges, edges[1:]):
            remaining = int(last - first)
            lo, hi = math.inf, -math.inf
            while remaining:
                size = min(BLOCK, remaining)
                pcm = reader.read(size, dtype='float32', always_2d=True)
                if len(pcm) != size or not np.isfinite(pcm).all():
                    raise ValueError('Invalid saved waveform PCM.')
                lo = min(lo, float(pcm.min()))
                hi = max(hi, float(pcm.max()))
                remaining -= size
            values.append([round(lo, 7), round(hi, 7)])
        return {'seconds': count / rate, 'bins': values, 'sample_rate_hz': rate,
                'method': 'actual_saved_stereo_PCM_min_max_bins_first_45_seconds'}


def link(path, folder):
    return quote(Path(os.path.relpath(Path(path), folder)).as_posix(), safe='/')


def render_page(folder, full, mp3, result, handoff, mp3_meter):
    header = sf.info(full)
    construction = result['construction']
    rate = header.samplerate
    phrase = construction['phrase_frames']
    offsets = construction['source_bar_offsets_frames']
    bar_frames = offsets[:-1] + [phrase + offset for offset in offsets]
    view = waveform(full)
    rows = [row for row in handoff['meter']['frames'] if row['time_seconds'] <= view['seconds']]
    data = {'waveform': view, 'levels': rows, 'bars': [x / rate for x in bar_frames],
            'cue': result['cue_output_frame'] / rate,
            'finalBar': construction['final_bar_start_frame'] / rate,
            'sourceCue': result['cue_source_frame'] / rate,
            'duration': header.duration}
    payload = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(',', ':')).replace('<', '\\u003c')
    def escape_link(path):
        return html.escape(link(path, folder), quote=True)
    matching = construction['level_matching']
    values = {
        'intro_lufs': matching['matched_intro']['integrated_lufs'],
        'reference_lufs': matching['source_reference']['integrated_lufs'],
        'gain_db': matching['applied_gain_db'],
        'm_delta': handoff['momentary_delta_lu'],
        's_delta': handoff['short_term_delta_lu'],
        'wav_peak': handoff['meter']['summary']['true_peak_dbfs'],
        'mp3_peak': mp3_meter['true_peak_dbfs'],
    }
    for value in values.values():
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError('Presentation requires finite actual measured levels.')
    measurements = ''.join('<tr><th scope="row">' + html.escape(label) + '</th><td>' + value + '</td></tr>'
                           for label, value in [
                               ('Matched intro / vocal reference', f"{values['intro_lufs']:.1f} / {values['reference_lufs']:.1f} LUFS"),
                               ('Intro gain', f"{values['gain_db']:+.1f} dB"),
                               ('Handoff momentary / short-term change', f"{values['m_delta']:+.1f} / {values['s_delta']:+.1f} LU"),
                               ('Whole WAV / encoded MP3 true peak', f"{values['wav_peak']:.1f} / {values['mp3_peak']:.1f} dBTP"),
                               ('Estimated source vocal-bar cue', f"{data['sourceCue']:.3f} seconds"),
                               ('Output song cue', f"{data['cue']:.3f} seconds"),
                           ])
    document = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>El Haraka de - DJAI intro check</title><style>
body{font:16px system-ui,sans-serif;background:#111827;color:#e5e7eb;max-width:1080px;margin:28px auto;padding:20px;line-height:1.55}h1{font-size:28px}a{color:#7dd3fc}p{color:#cbd5e1}.status{color:#fde68a}audio{width:100%;margin:12px 0}svg{width:100%;height:auto;background:#182236;border-radius:8px}button{font:inherit;color:#fff;background:#334155;border:1px solid #94a3b8;padding:9px 13px;margin:6px 8px 10px 0;border-radius:5px;cursor:pointer}button:focus-visible,a:focus-visible{outline:3px solid #facc15;outline-offset:3px}table{width:100%;border-collapse:collapse;margin:16px 0}th,td{text-align:left;padding:9px;border-bottom:1px solid #334155}th{width:53%}.small{font-size:14px}#position{font-variant-numeric:tabular-nums} @media(max-width:600px){body{margin:0;padding:14px}h1{font-size:24px}th{width:48%}th,td{padding:7px;font-size:14px}}
</style></head><body><h1>El Haraka de - eight-bar instrumental intro</h1>
<p class="status">Experimental audio. Independent technical checks passed; professional musical quality remains unqualified.</p>
<p>The same source four-bar drum and bass groove repeats twice. Broad accompaniment fades in before the estimated first vocal-bar cue. A restrained source-drum lift and fill stay in the final intro bar. The original decoded song body after the cue remains unchanged; the vocal pickup keeps its source timing.</p>
<audio id="audio" controls preload="metadata" src="@MP3@">Your browser does not support audio playback. Use the download link.</audio>
<div><button id="start" type="button">Intro start</button><button id="handoff" type="button">Final bar and handoff</button><span id="position">0.00 seconds</span></div>
<h2>Actual saved WAV: first 45 seconds</h2><svg id="wave" viewBox="0 0 1080 300" role="img" aria-label="Actual waveform with estimated intro bar and song cue markers"></svg>
<p class="small">Cyan: estimated bar boundaries. Orange: final intro bar. Green: incoming song cue. The waveform is a view of saved PCM, not a certified musical grid. Use playback controls to seek.</p>
<h2>Measured levels and handoff</h2><table><tbody>@ROWS@</tbody></table>
<svg id="levels" viewBox="0 0 1080 300" role="img" aria-label="Continuous momentary and short-term loudness observations around the handoff"></svg>
<p class="small">Yellow: 400 ms momentary loudness. Green: 3 s short-term loudness. Readings come from continuous FFmpeg EBU measurements of the saved WAV. Initial incomplete windows and scanner floor values are omitted. The 3 LU step and −1.1 dBTP ceilings are project engineering policies.</p>
<h2>Files and evidence</h2><ul><li><a href="@MP3@" download>320 kbps MP3</a></li><li><a href="@WAV@">Lossless FLOAT32 WAV</a></li><li><a href="independent-audit.json">Independent saved-audio audit</a></li><li><a href="mp3-export-receipt.json">Encoded delivery measurements</a></li><li><a href="delivery-evidence.json">Construction, handoff and delivery evidence</a></li></ul>
<p class="small">Broad OTHER is estimated accompaniment, not exact isolated melody. Stem voice leakage, cue semantics, effect taste and professional acceptance remain unverified. This page uses local files and no external services.</p>
<script>const d=@DATA@;
const ns='http://www.w3.org/2000/svg';function el(name,attrs={},text){const n=document.createElementNS(ns,name);for(const [k,v]of Object.entries(attrs))n.setAttribute(k,v);if(text!==undefined)n.textContent=text;return n}
const w=document.getElementById('wave'),l=document.getElementById('levels'),a=document.getElementById('audio');const left=75,right=1055,top=20,bottom=255;const x=t=>left+(right-left)*t/d.waveform.seconds;
function line(svg,x1,y1,x2,y2,color,width=1){svg.append(el('line',{x1,y1,x2,y2,stroke:color,'stroke-width':width}))}function label(svg,text,x,y,color='#cbd5e1'){svg.append(el('text',{x,y,fill:color,'font-size':14},text))}
for(let t=0;t<=d.waveform.seconds;t+=5){line(w,x(t),top,x(t),bottom,'#334155');label(w,t+'s',x(t),280);line(l,x(t),top,x(t),bottom,'#334155');label(l,t+'s',x(t),280)}
line(w,left,137,right,137,'#64748b');label(w,'+1',12,30);label(w,'0',12,142);label(w,'−1',12,250);
for(let i=0;i<d.waveform.bins.length;i++){const v=d.waveform.bins[i],xx=left+(i+.5)/d.waveform.bins.length*(right-left);line(w,xx,137-v[0]*112,xx,137-v[1]*112,'#60a5fa',1)}
for(let i=0;i<d.bars.length;i++){const t=d.bars[i];if(t>d.waveform.seconds)continue;line(w,x(t),top,x(t),bottom,'#22d3ee');label(w,'B'+(i+1),x(t)+2,18,'#22d3ee')}
for(const [t,color,text]of [[d.finalBar,'#fb923c','Final bar'],[d.cue,'#86efac','Song cue']]){if(t<=d.waveform.seconds){line(w,x(t),top,x(t),bottom,color,3);label(w,text,x(t)+4,40,color)}}
const finite=d.levels.flatMap(r=>[r.momentary_lufs,r.short_term_lufs]).filter(Number.isFinite);let low=finite.length?Math.floor(Math.min(...finite)/5)*5-5:-50,high=finite.length?Math.ceil(Math.max(...finite)/5)*5+5:-5;if(high-low<10)high=low+10;const y=v=>bottom-(v-low)/(high-low)*(bottom-top);
for(let v=low;v<=high;v+=5){line(l,left,y(v),right,y(v),'#334155');label(l,v+' LUFS',4,y(v)+5)}
for(const [key,color]of [['momentary_lufs','#facc15'],['short_term_lufs','#86efac']]){let path='',pen=false;for(const r of d.levels){if(!Number.isFinite(r[key])){pen=false;continue}path+=(pen?' L':' M')+x(r.time_seconds)+' '+y(r[key]);pen=true}l.append(el('path',{d:path,fill:'none',stroke:color,'stroke-width':2}))}
if(d.cue<=d.waveform.seconds){line(l,x(d.cue),top,x(d.cue),bottom,'#fff',2);label(l,'Song cue',x(d.cue)+4,18,'#fff')}
const playhead=el('line',{x1:x(0),y1:top,x2:x(0),y2:bottom,stroke:'#fff','stroke-width':2});w.append(playhead);a.addEventListener('timeupdate',()=>{document.getElementById('position').textContent=a.currentTime.toFixed(2)+' seconds';playhead.setAttribute('x1',x(Math.min(a.currentTime,d.waveform.seconds)));playhead.setAttribute('x2',x(Math.min(a.currentTime,d.waveform.seconds)))});document.getElementById('start').onclick=()=>{a.currentTime=0};document.getElementById('handoff').onclick=()=>{a.currentTime=Math.max(0,d.finalBar-.5)};
</script></body></html>
'''
    return (document.replace('@MP3@', escape_link(mp3)).replace('@WAV@', escape_link(full))
            .replace('@ROWS@', measurements).replace('@DATA@', payload))


def deliver(result_path, separation_path, output_folder):
    result_path, separation_path = Path(result_path).resolve(strict=True), Path(separation_path).resolve(strict=True)
    receipt_identities = {path: digest(path) for path in (result_path, separation_path)}
    result, separation = read_json(result_path), read_json(separation_path)
    if (result.get('status') != 'complete' or result.get('preparation_status') != 'prepared_experimental'
            or result.get('professional_qualified') is not False
            or separation.get('status') != 'complete'
            or result.get('source_sha256') != separation.get('source_sha256')):
        raise ValueError('A complete, source-bound experimental preparation is required.')
    source = local_path(separation['source'])
    if digest(source) != result['source_sha256']:
        raise ValueError('Original recording differs from the prepared source.')
    audit, full, intro, canonical = independent_audit(result, separation)
    bindings = {path: digest(path) for path in (result_path, separation_path, source, full, intro, canonical)}
    if (bindings[source] != result['source_sha256']
            or any(bindings[path] != expected for path, expected in receipt_identities.items())):
        raise ValueError('Original source or input receipts changed while preparing the independent audit.')
    if bindings[canonical] != separation['canonical_sha256']:
        raise ValueError('Canonical decode differs from separation evidence.')
    for path in (full, intro):
        if bindings[path] != result['output_sha256'][path.name]:
            raise ValueError('Saved WAV differs from preparation evidence.')
    if audit.get('technical_contract_passed') is not True:
        raise ValueError('Independent intro audit failed: ' + ', '.join(audit.get('reasons', [])))
    if audit['evidence']['file_sha256'] != {'full': bindings[full], 'intro': bindings[intro], 'canonical': bindings[canonical]}:
        raise ValueError('Independent audit does not bind the current saved WAVs.')
    handoff = audit_intro_handoff(full, result['cue_output_frame'])
    if handoff.get('status') != 'passed_engineering_policy':
        raise ValueError('Fresh saved-WAV handoff measurements failed.')
    wav_peak = handoff['meter']['summary'].get('true_peak_dbfs')
    if type(wav_peak) not in (int, float) or not math.isfinite(wav_peak) or wav_peak > PEAK_CEILING:
        raise ValueError('Saved WAV lacks the required measured true-peak headroom.')
    if handoff['meter']['source_sha256'] != bindings[full]:
        raise ValueError('Handoff meter is not bound to the saved WAV.')
    folder = Path(output_folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    names = [MP3_NAME, 'independent-audit.json', 'mp3-export-receipt.json', 'delivery-evidence.json', 'waveform.html']
    if any((folder / name).exists() for name in names):
        raise FileExistsError('Delivery refuses to overwrite an existing export, receipt or page.')
    verify_inputs(bindings)
    write_json(folder / 'independent-audit.json', audit)
    mp3 = folder / MP3_NAME
    command = [executable('ffmpeg'), '-nostdin', '-hide_banner', '-v', 'error', '-xerror', '-n',
               '-protocol_whitelist', 'file,pipe', '-i', str(full), '-map', '0:a:0', '-vn',
               '-map_metadata', '-1', '-c:a', 'libmp3lame', '-b:a', '320k', str(mp3)]
    exported = subprocess.run(command, capture_output=True, text=True, encoding='utf-8',
                              errors='replace', timeout=180, **_hidden())
    if exported.returncode:
        raise ValueError('Bounded MP3 export failed: ' + exported.stderr[-600:])
    mp3_info = sf.info(mp3)
    mp3_meter = loudness(mp3, mp3_info.duration)
    mp3_hash = digest(mp3)
    peak = mp3_meter.get('true_peak_dbfs')
    passed = type(peak) in (int, float) and math.isfinite(peak) and peak <= PEAK_CEILING
    export = {'status': 'passed_engineering_policy' if passed else 'failed',
              'path': str(mp3), 'sha256': mp3_hash, 'source_wav_sha256': bindings[full],
              'codec': 'libmp3lame', 'requested_bitrate_kbps': 320,
              'measured_encoded_file': mp3_meter, 'true_peak_ceiling_dbtp': PEAK_CEILING,
              'professional_qualified': False,
              'limitations': ['Lossy MP3 samples are not identical to the lossless WAV.',
                              'Encoded true peak is measured; no compression or normalization is applied.']}
    write_json(folder / 'mp3-export-receipt.json', export)
    verify_inputs(bindings)
    if not passed:
        raise ValueError('Encoded MP3 exceeds measured true-peak policy; failed receipt retained.')
    page = render_page(folder, full, mp3, result, handoff, mp3_meter)
    verify_inputs(bindings)
    if digest(mp3) != mp3_hash:
        raise ValueError('Encoded delivery changed during publication.')
    evidence = {'status': 'complete', 'professional_qualified': False, 'voice_absence_established': False,
                'source_sha256': bindings[source], 'input_bindings_sha256': {str(p): h for p, h in bindings.items()},
                'preparation': result, 'independent_audit': audit, 'fresh_handoff': handoff,
                'encoded_delivery': export,
                'artifacts': {'mp3': str(mp3), 'wav': str(full), 'waveform': str(folder / 'waveform.html')},
                'limitations': ['Technical contracts and level policies do not establish professional musical judgment.',
                                'Broad OTHER and drum stems can contain leakage and artifacts.',
                                'Vocal-bar identity and musical suitability remain estimated.']}
    write_json(folder / 'delivery-evidence.json', evidence)
    with (folder / 'waveform.html').open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(page)
    return {'status': 'complete', 'professional_qualified': False,
            'mp3': str(mp3), 'wav': str(full), 'waveform': str(folder / 'waveform.html'),
            'independent_audit': str(folder / 'independent-audit.json'),
            'export_receipt': str(folder / 'mp3-export-receipt.json'),
            'evidence': str(folder / 'delivery-evidence.json'),
            'encoded_true_peak_dbtp': peak}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result_json', help='Preparation result with rebound local audio paths')
    parser.add_argument('separation_json', help='Separation receipt with rebound source/canonical paths')
    parser.add_argument('output_folder', help='Local delivery folder; existing named artifacts are never overwritten')
    args = parser.parse_args()
    try:
        result = deliver(args.result_json, args.separation_json, args.output_folder)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, subprocess.SubprocessError) as error:
        print(json.dumps({'status': 'failed', 'type': type(error).__name__, 'error': str(error),
                          'professional_qualified': False}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
