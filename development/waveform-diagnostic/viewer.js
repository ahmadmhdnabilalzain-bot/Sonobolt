'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const data = JSON.parse($('waveform-data').textContent);
  const rate = data.source.sample_rate_hz, player = $('player');
  let clock = 'output', start = 0, span = data.output.frames / rate;
  const decoded = new WeakMap();
  function values(encoded) {
    if (!decoded.has(encoded)) {
      const bytes = Uint8Array.from(atob(encoded.base64), c => c.charCodeAt(0));
      decoded.set(encoded, encoded.dtype === '|u1' ? bytes : new Float32Array(bytes.buffer));
    }
    return decoded.get(encoded);
  }
  function text(tag, parent, value) {
    const node = document.createElement(tag); node.textContent = value; parent.appendChild(node); return node;
  }
  function geometry(canvas) {
    const width = Math.max(320, canvas.clientWidth), height = canvas.classList.contains('spectrum') ? 220 : 130;
    canvas.width = Math.round(width * devicePixelRatio); canvas.height = Math.round(height * devicePixelRatio);
    const context = canvas.getContext('2d'); context.scale(devicePixelRatio, devicePixelRatio);
    canvas.dataset.startFrame = String(Math.round(start * rate));
    canvas.dataset.endFrame = String(Math.round((start + span) * rate));
    return {context, width, height, x: frame => (frame / rate - start) / span * width};
  }
  function timelineMarkers(context, x, height) {
    const map = data.body_map;
    for (const marker of data.markers) {
      let frame = marker.frame;
      if (marker.clock !== clock) {
        if (clock !== 'output' || marker.clock !== 'source' || frame < map.source_start_frame || frame >= map.source_start_frame + map.frames) continue;
        frame += map.output_start_frame - map.source_start_frame;
      }
      if (frame / rate < start || frame / rate > start + span) continue;
      const detailed = marker.kind !== 'estimated_beat';
      if (!detailed && span > 20) continue;
      context.strokeStyle = marker.kind.includes('cue') || marker.kind.includes('onset') ? '#ffcf81' : marker.estimated ? '#7089b0' : '#c8a5ff';
      context.setLineDash(marker.estimated ? [3, 3] : []);
      context.beginPath(); context.moveTo(x(frame), 0); context.lineTo(x(frame), height); context.stroke();
    }
    context.setLineDash([]);
    const position = player.currentTime * rate;
    const sourcePosition = position - map.output_start_frame + map.source_start_frame;
    const canShow = clock === 'output' || (position >= map.output_start_frame && position < map.output_start_frame + map.frames);
    if (canShow) {context.strokeStyle = '#fff'; context.beginPath(); context.moveTo(x(clock === 'output' ? position : sourcePosition), 0); context.lineTo(x(clock === 'output' ? position : sourcePosition), height); context.stroke();}
  }
  function amplitude(canvas, track, activity) {
    const {context: c, width, height, x} = geometry(canvas);
    const framesPerPixel = span * rate / width;
    let level = track.levels[0];
    for (const candidate of track.levels) if (candidate.bin_frames <= Math.max(256, framesPerPixel)) level = candidate;
    canvas.dataset.binFrames = String(level.bin_frames);
    const a = values(level.values), count = level.values.shape[0];
    const first = Math.max(0, Math.floor(start * rate / level.bin_frames));
    const last = Math.min(count, Math.ceil((start + span) * rate / level.bin_frames));
    const spectrum = track.spectrum, band = spectrum && values(spectrum.band_mean_square);
    for (let i = first; i < last; i++) {
      const left = x(i * level.bin_frames), right = x(Math.min(track.frames, (i + 1) * level.bin_frames));
      const lo = Math.min(a[i*6], a[i*6+1]), hi = Math.max(a[i*6+2], a[i*6+3]);
      let color = '#7ad6c8';
      if (band) {
        const j = Math.min(spectrum.band_mean_square.shape[0]-1, Math.max(0, Math.round((i*level.bin_frames-spectrum.first_center_frame)/spectrum.hop_frames)));
        const total = band[j*3] + band[j*3+1] + band[j*3+2];
        color = total > 0 ? `rgb(${[0,1,2].map(k => Math.round(45+210*Math.sqrt(band[j*3+k]/total))).join(',')})` : '#445363';
      }
      c.fillStyle = color;
      if (activity) {
        const rms = Math.sqrt((a[i*6+4]**2 + a[i*6+5]**2)/2);
        const fraction = Math.max(0, Math.min(1, (20*Math.log10(Math.max(rms,1e-6))+80)/80));
        c.fillRect(left, height*(1-fraction), Math.max(1,right-left), height*fraction);
        const peak=Math.max(Math.abs(lo),Math.abs(hi)), peakHeight=Math.max(0,Math.min(1,(20*Math.log10(Math.max(peak,1e-6))+80)/80));
        c.fillStyle='#fff2ad';c.fillRect(left,height*(1-peakHeight),Math.max(1,right-left),1);
      } else c.fillRect(left, height*(.5-Math.min(1,hi)*.44), Math.max(1,right-left), Math.max(1,(Math.min(1,hi)-Math.max(-1,lo))*height*.44));
    }
    if (!activity) {
      c.strokeStyle = '#fff2ad'; c.beginPath();
      for (let i=first; i<last; i++) {const rms = Math.sqrt((a[i*6+4]**2+a[i*6+5]**2)/2), y=height*(.5-Math.min(1,rms)*.44); if(i===first)c.moveTo(x(i*level.bin_frames),y);else c.lineTo(x(i*level.bin_frames),y);}c.stroke();
    }
    timelineMarkers(c, x, height);
  }
  function spectrum(canvas, track) {
    const {context:c, width, height, x} = geometry(canvas), s = track.spectrum;
    let offset = 0;
    for (const tile of s.raster_tiles) {
      const tileStart = offset, tileEnd = offset + tile.shape[0]; offset = tileEnd;
      const first = Math.max(tileStart, Math.floor((start*rate-s.first_center_frame)/s.hop_frames));
      const last = Math.min(tileEnd, Math.ceil(((start+span)*rate-s.first_center_frame)/s.hop_frames)+1);
      if(last<=first)continue;
      const a = values(tile);
      const stride=Math.max(1,Math.floor(span*rate/s.hop_frames/width));
      for(let i=first;i<last;i+=stride) {
        const end=Math.min(last,i+stride),left=x(s.first_center_frame+(i-.5)*s.hop_frames), right=x(s.first_center_frame+(end-.5)*s.hop_frames);
        for(let row=0;row<128;row++) {let peak=0;for(let j=i;j<end;j++)peak=Math.max(peak,a[(j-tileStart)*128+row]);const v=peak/255;c.fillStyle=`rgb(${Math.round(255*Math.min(1,v*1.6))},${Math.round(225*Math.max(0,v-.25)/.75)},${Math.round(160*Math.max(0,1-Math.abs(v-.25)*3))})`;c.fillRect(left,(127-row)*height/128,Math.max(1,right-left),height/128+1);}
      }
    }
    c.fillStyle='#fff';c.font='12px system-ui';c.fillText('22 kHz',4,13);c.fillText('20 Hz',4,height-5);
    canvas.dataset.hopFrames=String(s.hop_frames); timelineMarkers(c,x,height);
  }
  function seek(canvas, event) {
    const rect=canvas.getBoundingClientRect(), seconds=start+(event.clientX-rect.left)/rect.width*span, map=data.body_map;
    let target=seconds;
    if(clock==='source') {
      const frame=Math.round(seconds*rate);
      if(frame<map.source_start_frame||frame>=map.source_start_frame+map.frames){$('window').textContent='SOURCE display-only here: no proved output playback map.';return;}
      target=(frame-map.source_start_frame+map.output_start_frame)/rate;
    }
    player.currentTime=Math.max(0,Math.min(data.output.frames/rate,target));
  }
  const tracks=[];
  function lane(name, track, laneClock, kind, role) {
    const section=document.createElement('section');$('plots').appendChild(section);text('h2',section,name);
    const canvas=document.createElement('canvas');section.appendChild(canvas);
    canvas.id=role+'-'+kind;canvas.dataset.clock=laneClock;canvas.dataset.kind=kind;canvas.dataset.role=role;
    canvas.setAttribute('role','img');canvas.setAttribute('aria-label',name);canvas.tabIndex=0;
    if(kind==='spectrum')canvas.classList.add('spectrum');
    canvas.onclick=e=>seek(canvas,e);
    canvas.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){e.preventDefault();start+=(e.key==='ArrowLeft'?-1:1)*span/4;draw();}};
    tracks.push({section,canvas,track,clock:laneClock,kind});
  }
  lane('OUTPUT — saved final mix amplitude + RMS / frequency energy',data.output,'output','amplitude','output');
  lane('OUTPUT — measured log-frequency spectrogram',data.output,'output','spectrum','output');
  lane('SOURCE — normalized original amplitude + RMS / frequency energy',data.source,'source','amplitude','source');
  lane('SOURCE — measured log-frequency spectrogram',data.source,'source','spectrum','source');
  for(const [role,track] of Object.entries(data.source_roles))lane('SOURCE '+role+' — estimated separated-stem activity (−80 to 0 dBFS)',track,'source','activity',role);
  function draw() {
    const duration=data[clock].frames/rate;span=Math.max(Math.min(.1,duration),Math.min(duration,span));start=Math.max(0,Math.min(duration-span,start));
    $('position').max=String(Math.max(0,duration-span));$('position').value=String(start);
    $('window').textContent=`${clock.toUpperCase()} clock · ${start.toFixed(3)}–${(start+span).toFixed(3)} s · ${Math.round(start*rate)}–${Math.round((start+span)*rate)} frames`;
    for(const row of tracks){row.section.hidden=row.clock!==clock;if(!row.section.hidden){if(row.kind==='spectrum')spectrum(row.canvas,row.track);else amplitude(row.canvas,row.track,row.kind==='activity');}}
  }
  function switchClock(value){clock=value;$('clock').value=value;start=0;span=data[value].frames/rate;$('source-tab').setAttribute('aria-pressed',String(value==='source'));$('output-tab').setAttribute('aria-pressed',String(value==='output'));draw();}
  $('output-tab').onclick=()=>switchClock('output');$('source-tab').onclick=()=>switchClock('source');$('clock').onchange=e=>switchClock(e.target.value);
  $('zoom-in').onclick=()=>{const center=start+span/2;span/=2;start=center-span/2;draw();};$('zoom-out').onclick=()=>{const center=start+span/2;span*=2;start=center-span/2;draw();};
  $('overview').onclick=()=>{start=0;span=data[clock].frames/rate;draw();};$('earlier').onclick=()=>{start-=span/3;draw();};$('later').onclick=()=>{start+=span/3;draw();};$('position').oninput=e=>{start=Number(e.target.value);draw();};
  $('summary').textContent=`SOURCE ${data.source.frames} frames; OUTPUT ${data.output.frames} frames; ${rate} Hz. Grid: ${data.availability.grid}. Key / sections / words: unavailable in this diagnostic. White line = playback; pale yellow = RMS (stem lanes: peak). Amplitude display ±1; audio unchanged. Spectrogram overview retains peak pixel energy; zoom reveals measured windows.`;
  $('uncertainty').textContent=data.uncertainty.join(' ');
  player.ontimeupdate=()=>requestAnimationFrame(draw);window.addEventListener('resize',draw);switchClock('output');
})();
