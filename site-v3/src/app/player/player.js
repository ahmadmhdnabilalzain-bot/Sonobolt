// The stream-safe player core: one <audio> element for the sound, the analysis record for the picture.
// - duration comes from the record until the element knows it (a stream can report NaN or Infinity);
// - a generation counter makes the newest request win: a pause that arrives while a play is pending, or a track switch
//   whose data arrives after a newer switch, changes nothing;
// - one frame loop (rAF, with `timeupdate` while the tab is hidden), Media Session, and a stall detector.
import { parseWaveform } from './waveform-data.js';
import { createLoop } from './loop.js';
import { createStallDetector } from './health.js';
import { audibleTime, toAnalysisTime } from './clock.js';

const finitePos = (v) => Number.isFinite(v) && v > 0;

export function createPlayer({ audio, doc = typeof document !== 'undefined' ? document : undefined, win = typeof window !== 'undefined' ? window : {}, nav = typeof navigator !== 'undefined' ? navigator : {}, latency = () => 0, setTimer, clearTimer, raf, caf }) {
  const handlers = {};
  const emit = (type, detail) => { for (const f of handlers[type] || []) { try { f(detail); } catch (_) { /* a listener must not stop the player */ } } };
  const on = (type, fn) => { (handlers[type] ||= new Set()).add(fn); return () => handlers[type].delete(fn); };

  let generation = 0, track = null, playing = false, startPos = 0, lastPosState = 0;

  const loop = createLoop({ doc, raf, caf, onFrame: () => emitTime() });
  const stall = createStallDetector({ threshold: 10, setTimer, clearTimer, onUnderrun: (d) => { emit('underrun', d); } });

  const duration = () => (finitePos(audio.duration) ? audio.duration : track && track.record ? track.record.durationS : 0);
  const position = () => Number.isFinite(audio.currentTime) ? audio.currentTime : 0;
  function emitTime() {
    const t = position();
    const audible = audibleTime({ t, playing, startPos, outputLatency: latency() });
    // `analysis`: the same moment on the timeline the grid, sections and waveform were measured on.
    emit('time', { t, audible, analysis: toAnalysisTime(audible, track && track.record ? track.record.leadS : 0), duration: duration() });
    syncPosition();
  }

  // ----- Media Session: lock-screen and notification controls, and "now playing" -----
  const ms = nav && nav.mediaSession;
  function setAction(name, fn) { try { ms.setActionHandler(name, fn); } catch (_) { /* this browser does not know the action */ } }
  function syncPosition(force) {
    if (!ms || !ms.setPositionState) return;
    const now = Date.now();
    if (!force && now - lastPosState < 900) return;
    lastPosState = now;
    const d = duration();
    if (!finitePos(d)) return;
    try { ms.setPositionState({ duration: d, playbackRate: audio.playbackRate || 1, position: Math.min(d, Math.max(0, position())) }); } catch (_) { /* inconsistent state: skip once */ }
  }
  function setMetadata(meta) {
    if (!ms) return;
    try { const MM = win.MediaMetadata || (typeof MediaMetadata !== 'undefined' ? MediaMetadata : null); if (MM && meta) ms.metadata = new MM(meta); } catch (_) { /* no metadata support */ }
  }
  if (ms) {
    setAction('play', () => { player.play(); });
    setAction('pause', () => player.pause());
    setAction('stop', () => player.pause());
    setAction('seekto', (d) => { if (d && Number.isFinite(d.seekTime)) player.seek(d.seekTime); });
    setAction('seekbackward', (d) => player.seek(position() - ((d && d.seekOffset) || 10)));
    setAction('seekforward', (d) => player.seek(position() + ((d && d.seekOffset) || 10)));
    setAction('previoustrack', () => emit('previous'));
    setAction('nexttrack', () => emit('next'));
  }

  // ----- the element's events -----
  const listen = (type, fn) => audio.addEventListener(type, fn);
  listen('playing', () => { playing = true; startPos = position(); loop.start(); stall.start(); if (ms) ms.playbackState = 'playing'; syncPosition(true); emit('state', { playing: true }); });
  listen('pause', () => { playing = false; loop.stop(); stall.stop(); if (ms) ms.playbackState = 'paused'; loop.settle(position(), () => emitTime()); syncPosition(true); emit('state', { playing: false }); });
  listen('timeupdate', () => { loop.timeupdate(); if (!loop.isRunning() || (doc && doc.hidden)) syncPosition(); });
  listen('waiting', () => stall.hit());
  listen('stalled', () => stall.hit());
  listen('seeked', () => { emitTime(); syncPosition(true); });
  listen('durationchange', () => { emit('duration', { duration: duration() }); syncPosition(true); });
  listen('loadedmetadata', () => emit('duration', { duration: duration() }));
  listen('error', () => emit('error', { code: audio.error && audio.error.code }));
  listen('ended', () => { playing = false; loop.stop(); stall.stop(); if (ms) ms.playbackState = 'paused'; emit('state', { playing: false }); emit('ended', { t: position() }); emit('next'); });

  const player = {
    on,
    get duration() { return duration(); },
    get playing() { return playing; },
    get track() { return track; },
    get generation() { return generation; },

    /** Start playing. A later pause/stop/load makes this a no-op even if the browser is slow to answer. */
    async play() {
      const mine = ++generation;
      if (finitePos(audio.duration) && audio.ended) audio.currentTime = 0;          // at the end: from the start
      let result;
      try { result = audio.play(); if (result && typeof result.then === 'function') await result; }
      catch (err) {
        if (mine !== generation) return false;                                       // overtaken: not a failure
        if (err && err.name === 'AbortError') return false;
        if (err && err.name === 'NotAllowedError') { emit('playrejected', { reason: 'gesture' }); return false; }
        emit('error', { error: err }); return false;
      }
      if (mine !== generation) { try { audio.pause(); } catch (_) { /* already stopped */ } return false; }          // a pause arrived while we waited
      return true;
    },
    pause() { generation++; audio.pause(); },
    seek(t) {
      const d = duration(), v = Math.max(0, Math.min(Number.isFinite(t) ? t : 0, d || Infinity));
      audio.currentTime = v;
      return v;
    },
    toggle() { return playing ? (player.pause(), Promise.resolve(false)) : player.play(); },

    /**
     * Switch to another track. `spec` = { src, record | loadRecord: () => Promise<record>, metadata }. If the record is
     * still loading when another load() comes in, the old one is dropped when it arrives. Resolves true when applied.
     */
    async load(spec) {
      const mine = ++generation;
      audio.pause();
      let record = spec.record;
      if (!record && spec.loadRecord) {
        try { record = await spec.loadRecord(); } catch (err) { if (mine === generation) emit('error', { error: err }); return false; }
        if (mine !== generation) return false;
      }
      track = { src: spec.src, metadata: spec.metadata, record: record ? parseWaveform(record) : null };
      audio.src = spec.src;
      if (typeof audio.load === 'function') audio.load();
      setMetadata(spec.metadata);
      startPos = 0;
      emit('track', { track });
      emit('duration', { duration: duration() });
      syncPosition(true);
      return true;
    },
    underrunDetector: stall,
    destroy() { loop.destroy(); stall.stop(); generation++; },
  };
  return player;
}
