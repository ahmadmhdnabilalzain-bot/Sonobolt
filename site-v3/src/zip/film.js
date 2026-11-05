// The film: maps page scroll to the zip's state. Position is the scroll position read that frame,
// with no smoothing. Words are in normal flow. No scroll and no animation for 300 ms, and rAF stops.
import { createZip } from './engine.js';
import { LENGTH_S } from '../zip-data.js';

const FOV = (30 * Math.PI) / 180;
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (t) => t * t * t * (t * (6 * t - 15) + 10);
const outExpo = (t) => (t >= 1 ? 1 : 1 - 2 ** (-10 * t));
const lerp = (a, b, t) => a + (b - a) * t;

// Key frames are in screens of scroll. Camera numbers are authored as pixels-per-tooth (ppu), so the
// object keeps its physical size on every phone.
function table(phone) {
  const r = phone ? -0.31 : 0.31; // the 18 degree tilt. Desktop leans the other way, so the open sides fall away from the words
  return [
    { s: 0, ppu: phone ? 17 : 19, yaw: 0, pitch: -0.27, roll: r, ax: phone ? 0.6 : 0.69, ay: phone ? 0.27 : 0.34, ty: 0, flare: phone ? 0.72 : 0.6 },
    { s: 0.45, ppu: phone ? 21 : 23, yaw: 0, pitch: -0.42, roll: r, ax: phone ? 0.58 : 0.69, ay: phone ? 0.22 : 0.28, ty: 0, flare: phone ? 0.62 : 0.56 },
    { s: 1.2, ppu: phone ? 34 : 38, yaw: 0.42, pitch: -0.62, roll: r * 0.5, ax: phone ? 0.56 : 0.745, ay: phone ? 0.2 : 0.24, ty: 0, flare: 0.42 },
    { s: 2.05, ppu: phone ? 38 : 42, yaw: 0.46, pitch: -0.66, roll: r * 0.45, ax: phone ? 0.56 : 0.745, ay: phone ? 0.22 : 0.26, ty: 0, flare: 0.42 },
    { s: 2.45, ppu: 40, yaw: 0.34, pitch: -0.5, roll: r * 0.3, ax: phone ? 0.56 : 0.72, ay: 0.36, ty: 9, flare: 0.42 },
    { s: 3.1, ppu: phone ? 34 : 36, yaw: 0.3, pitch: -0.48, roll: r * 0.25, ax: phone ? 0.56 : 0.72, ay: 0.44, ty: 24, flare: 0.42 },
    { s: 3.4, ppu: phone ? 26 : 30, yaw: 0.2, pitch: -0.34, roll: r * 0.15, ax: phone ? 0.54 : 0.68, ay: 0.46, ty: 18, flare: 0.42 },
    { s: 4.0, vhTeeth: 172, yaw: 0, pitch: 0, roll: 0, ax: 0.5, ay: 0.5, ty: 0, flare: 0.42 },
  ];
}

export function startFilm(canvas, opts = {}) {
  const zip = createZip(canvas, opts);
  if (!zip) return null;
  const q = (s) => document.querySelector(s);
  const el = { readout: q('[data-readout]'), lockWord: q('[data-lockword]'), lockBtn: q('[data-lockbtn]'), hero: q('[data-hero-words]') };
  const st = {
    fov: FOV, dist: 100, yaw: 0, pitch: 0, roll: 0, tx: 0, ty: 0, shx: 0, shy: 0, feed: 0, slider: 0, apart: 0, lean: 0,
    liftIn: 0, glow: 0, mScale: 1, fade: 1, fadeY: 2, fadeH: 0.2, sweep: -999, touch: [0, 3, 0], chatter: 0, tabUp: 0, tabX: 0, tabOn: 1, slOn: 1, flare: 0.72, cut: 1e4, amp: 1,
  };
  let vw = 1, vh = 1, phone = true, keys = table(true), dpr = 1, dprCap = 2;
  const anchors = { solid: 5.2, closeAt: 1e9 };
  let heroFade = [0.42, 0.18];

  function measure() {
    vw = innerWidth;
    vh = canvas.clientHeight || innerHeight; // 100lvh, so toolbar movement does not resize the picture
    phone = vw < 900;
    keys = table(phone);
    const full = phone ? 1.6e6 : 2.6e6;
    dpr = Math.min(devicePixelRatio || 1, dprCap);
    dpr = Math.min(dpr, Math.sqrt(full / (vw * vh)));
    zip.resize(vw, vh, dpr);
    const y = (n) => { const e = q(n); return e ? (e.getBoundingClientRect().top + scrollY) / vh : null; };
    anchors.solid = y('[data-solid]') ?? 5.2;
    anchors.closeAt = y('[data-scene=close]') ?? 1e9;
    if (el.hero) {
      const top = el.hero.getBoundingClientRect().top + scrollY;
      heroFade = phone ? [Math.max(0.34, top / vh - 0.2), 0.17] : [0.8, 0.24];
    } else heroFade = [2, 0.1];
  }

  function camera(s) {
    let i = 0;
    while (i < keys.length - 2 && s > keys[i + 1].s) i++;
    const a = keys[i], b = keys[i + 1], t = ease(clamp((s - a.s) / (b.s - a.s)));
    const px = (k) => (k.vhTeeth ? vh / k.vhTeeth : k.ppu * Math.min(1, vh / 860));
    // Interpolate scale in log space, so a long pull-back moves evenly.
    const ppu = Math.exp(lerp(Math.log(px(a)), Math.log(px(b)), t));
    st.dist = vh / (2 * Math.tan(FOV / 2)) / ppu;
    st.yaw = lerp(a.yaw, b.yaw, t);
    st.pitch = lerp(a.pitch, b.pitch, t);
    st.roll = lerp(a.roll, b.roll, t);
    st.shx = 2 * (lerp(a.ax, b.ax, t) - 0.5);
    st.shy = 2 * (0.5 - lerp(a.ay, b.ay, t));
    st.ty = lerp(a.ty, b.ty, t);
    st.flare = lerp(a.flare, b.flare, t);
    camFlare = st.flare;
    st.tx = 0;
  }

  // Teeth per screen of scroll. Teeth run at 0.9 of scroll speed so they never line up with words.
  function feedAt(s) {
    const r1 = 0.9 * vh / 26, r2 = 0.35 * 0.9 * vh / 50, r3 = 0.9 * vh / 32;
    let f = r1 * Math.min(s, 1.2);
    if (s > 1.2) f += r2 * (Math.min(s, 2.05) - 1.2);
    if (s > 2.05) f += r3 * (s - 2.05);
    return f;
  }

  let camFlare = 0.5;
  // Time-driven parts.
  let arrival = opts.skipArrival || scrollY > 8 ? 2 : 0; // seconds elapsed; 2 means done
  let arrivalT0 = 0, lastT = 0, lastY = -1, restAt = 0, running = false, raf = 0, velocity = 0;
  let locked = false, apart = 0, apartFrom = 0, apartAt = -1e9, apartTo = 0, runOnAt = -1e9, touched = false;
  let idleAt = performance.now() + 6000, idleFrom = -1e9;
  let touchAt = -1e9, touchY = 0, touchR = 3, hoverLift = 0, hoverTarget = 0, hoverY = 0;
  let px = 0, pxT = 0, py = 0, pyT = 0;
  let covered = false, frames = 0;
  const onFrame = opts.onFrame;

  function state(now) {
    const y = scrollY, s = y / vh;
    camera(s);
    let busy = false;

    // Arrival: sides lift in, the slider comes down and the teeth close behind it, the tab settles, light runs once.
    let slideY = 0, lift = 0, sweep = -999, tabOver = 0;
    if (arrival < 1.4) {
      if (!arrivalT0) arrivalT0 = now;
      arrival = (now - arrivalT0) / 1000;
      const a = arrival * 1000;
      lift = 2.6 * (1 - outExpo(clamp(a / 500)));
      slideY = 54 * (1 - outExpo(clamp((a - 300) / 750)));
      if (a > 1050) {
        const k = (a - 1050) / 240;
        const ppu = vh / (2 * Math.tan(FOV / 2)) / st.dist;
        tabOver = k < 1 ? -(6 / ppu) * Math.exp(-3 * k) * Math.sin(k * Math.PI) : 0;
      }
      if (a > 1100 && a < 1500) sweep = lerp(-46, 46, (a - 1100) / 400);
      busy = true;
    }
    st.liftIn = lift;
    st.sweep = sweep;

    // Scene 4: out of step until it locks. Reopens when you scroll back.
    const inLock = s > 1.05 && s < 2.05;
    if (s < 1.02 && locked) setLocked(false, now);
    if (s >= 2.04 && !locked) setLocked(true, now);
    const wantApart = inLock && !locked ? 1 : 0;
    if (wantApart !== apartTo) { apartFrom = apart; apartTo = wantApart; apartAt = now; }
    const ak = clamp((now - apartAt) / (apartTo ? 260 : 140));
    apart = lerp(apartFrom, apartTo, outExpo(ak));
    if (ak < 1) busy = true;
    st.apart = apart;
    st.flare = camFlare + apart * 0.34;
    const lockK = clamp((now - runOnAt) / 460);
    if (locked && lockK < 1 && s < 2.2) { st.sweep = lerp(-34, 34, lockK); busy = true; }

    // Feed.
    let feed = feedAt(s);
    const rk = clamp((now - runOnAt) / 420);
    if (locked) feed += 7 * outExpo(rk);
    if (rk < 1) busy = true;
    if (!touched && s < 0.05 && now > idleAt && arrival >= 1.4) { idleFrom = now; idleAt = now + 6000; }
    const ik = clamp((now - idleFrom) / 500);
    if (ik < 1) { feed += Math.sin(ik * Math.PI) ** 2; busy = true; }
    st.feed = feed;

    // Chatter, 1.5 px at the tooth rate, driven by the teeth themselves.
    const ppuNow = vh / (2 * Math.tan(FOV / 2)) / st.dist;
    st.chatter = apart * (1.5 / ppuNow) * Math.sin(feed * Math.PI * 2);

    // Tab: slides off the top. It never turns.
    const tabOut = ease(clamp((s - 0.42) / 0.5));
    st.tabUp = tabOver + tabOut * 34;
    st.tabOn = tabOut >= 1 ? 0 : 1;
    st.tabX = 0;

    // The slider leaves once the camera has run past it; the column is all closed.
    const closing = s >= anchors.closeAt - 1.02;
    st.slider = slideY;
    st.slOn = 1;
    st.cut = 1e4;
    if (!closing && s > 2.95) { st.slider = -105; st.slOn = 0; }
    st.mScale = s < 3.4 ? 1 : lerp(1, 3, clamp((s - 3.4) / 0.5));
    st.amp = lerp(1, phone ? 5 : 8, ease(clamp((s - 3.4) / 0.55)));
    let fade = 1; // The solid section wipes over the column. Nothing fades to an empty screen.
    st.glow = 0.34 * ease(clamp((s - 3.4) / 0.5));
    // Hero light pool: words on black, the object rising out of the dark above them.
    st.fadeY = lerp(heroFade[0], 1.4, ease(clamp(s / 0.5)));
    st.fadeH = heroFade[1];

    // Scene 8: the zip fully closed, all white, one tab at rest.
    if (closing) {
      st.glow = 0; st.mScale = 1; st.amp = 1; st.cut = 4.6; st.slider = -4; st.slOn = 1; st.tabOn = 1; st.tabUp = 0; st.apart = 0; st.chatter = 0;
      const k = phone ? { ppu: 22 * Math.min(1, vh / 860), ax: 0.56, ay: 0.24 } : { ppu: 30, ax: 0.7, ay: 0.3 };
      st.dist = vh / (2 * Math.tan(FOV / 2)) / k.ppu;
      st.yaw = 0; st.pitch = -0.22; st.roll = phone ? -0.31 : 0.31;
      st.ty = st.slider; st.shx = 2 * (k.ax - 0.5);
      // Attached to the close section: the picture travels with the page, so words and object keep their distance.
      st.shy = 2 * (0.5 - k.ay) + 2 * (s - anchors.closeAt);
      st.feed = 0.25;
      st.fadeY = 1.4;
    }
    st.fade = fade;

    // Lean with scroll speed, 2 degrees at most, trailing 80 ms. Decoration.
    const dt = Math.max(1, now - lastT);
    const v = lastY < 0 ? 0 : (y - lastY) / dt;
    velocity += (v - velocity) * (1 - Math.exp(-dt / 80));
    st.lean = closing ? 0 : clamp(velocity * 0.75, -1, 1);
    if (Math.abs(velocity) > 0.01) busy = true;

    // Touch ripple and hover.
    const tk = (now - touchAt) / 420;
    let tl = 0;
    if (tk < 1) { tl = Math.sin(clamp(tk * 3.2) * Math.PI / 2) * (1 - clamp((tk - 0.3) / 0.7)); busy = true; }
    hoverLift += (hoverTarget - hoverLift) * (1 - Math.exp(-dt / 90));
    if (Math.abs(hoverTarget - hoverLift) > 0.002) busy = true;
    const liftU = 2 / ppuNow * 1.6;
    st.touch[0] = tk < 1 ? touchY : hoverY;
    st.touch[1] = tk < 1 ? touchR * (1 + tk) : 120 / ppuNow;
    st.touch[2] = (tk < 1 ? tl : hoverLift) * liftU;

    // Pointer parallax on desktop: translate only, at most 8 px, trailing 90 ms.
    px += (pxT - px) * (1 - Math.exp(-dt / 90));
    py += (pyT - py) * (1 - Math.exp(-dt / 90));
    if (Math.abs(pxT - px) + Math.abs(pyT - py) > 0.02) busy = true;
    st.shx += (px * 2) / vw;
    st.shy -= (py * 2) / vh;

    // Readout: 00:00 of 40:43 follows scroll through scene 5. A real length.
    if (el.readout) {
      const sec = Math.floor(clamp((s - 2.5) / 1.5) * LENGTH_S);
      const txt = String(Math.floor(sec / 60)).padStart(2, '0') + ':' + String(sec % 60).padStart(2, '0');
      if (el.readout.textContent !== txt) el.readout.textContent = txt;
    }
    return busy;
  }

  function setLocked(v, now) {
    if (v === locked) return;
    locked = v;
    if (v) { runOnAt = now; apartFrom = apart; apartTo = 0; apartAt = now; }
    if (el.lockWord) el.lockWord.textContent = v ? 'Locked' : 'Apart';
    if (el.lockBtn) el.lockBtn.classList.toggle('is-done', v);
  }

  function tick(now) {
    raf = 0;
    if (document.hidden) { running = false; return; }
    const t0 = performance.now();
    const s = scrollY / vh;
    // Fully behind the solid sections: stop drawing, hide the layer.
    const inCover = s >= anchors.solid && s + 1 <= anchors.closeAt;
    if (inCover !== covered) { covered = inCover; canvas.style.visibility = covered ? 'hidden' : ''; }
    const moved = scrollY !== lastY;
    let busy = false;
    if (!covered) {
      busy = state(now);
      zip.render(st);
      frames++;
      if (frames === 1 && opts.onFirstDraw) opts.onFirstDraw();
    }
    lastT = now; lastY = scrollY;
    if (moved || busy) restAt = now;
    if (onFrame) onFrame(now, performance.now() - t0, zip.info);
    if (now - restAt < 300 || opts.alwaysOn) raf = requestAnimationFrame(tick);
    else running = false;
  }
  function kick() {
    if (!running) { running = true; lastT = performance.now(); restAt = lastT; }
    if (!raf) raf = requestAnimationFrame(tick);
  }

  addEventListener('scroll', () => {
    if (arrival < 1.4 && scrollY > 8) arrival = 2; // the arrival never holds the thumb
    kick();
  }, { passive: true });
  let sizeTimer = 0;
  addEventListener('resize', () => {
    // Toolbars change innerHeight; lvh does not. Only a real change reallocates, and only at rest.
    clearTimeout(sizeTimer);
    sizeTimer = setTimeout(() => { measure(); kick(); }, 180);
  }, { passive: true });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) { idleAt = performance.now() + 6000; kick(); } });
  canvas.addEventListener('webglcontextlost', (e) => { e.preventDefault(); if (opts.onLost) opts.onLost(); }, { once: true });

  // Touch. The canvas sits behind the words, so listen on the document and leave controls alone.
  const pointHit = (e) => zip.pick((e.clientX / vw) * 2 - 1, 1 - (e.clientY / vh) * 2, st);
  addEventListener('pointerdown', (e) => {
    if (covered || e.target.closest('a,button,input,label,summary,[data-menu]')) return;
    touched = true;
    const [x, y] = pointHit(e);
    if (scrollY / vh > 1.05 && scrollY / vh < 2.05 && !locked) { lockNow(); return; }
    if (Math.abs(x) < 9) { touchY = y; touchR = 2.6; touchAt = performance.now(); kick(); }
  }, { passive: true });
  function lockNow() {
    setLocked(true, performance.now());
    if (navigator.vibrate) { try { navigator.vibrate(10); } catch { /* not allowed before a gesture */ } }
    kick();
  }
  if (el.lockBtn) el.lockBtn.addEventListener('click', lockNow);
  if (matchMedia('(hover:hover) and (pointer:fine)').matches) {
    addEventListener('pointermove', (e) => {
      if (covered || vw < 900) return;
      pxT = (e.clientX / vw - 0.5) * -16;
      pyT = (e.clientY / vh - 0.5) * -16;
      const [x, y] = pointHit(e);
      hoverTarget = Math.abs(x) < 7 ? 1 : 0;
      hoverY = y;
      touched = true;
      kick();
    }, { passive: true });
  }

  if ('ResizeObserver' in window) { const solid = q('[data-solid]'); if (solid) new ResizeObserver(() => measure()).observe(solid); }
  measure();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { measure(); kick(); });
  kick();
  // Idle invitation: a timer, not a loop. rAF stays stopped between beats.
  setInterval(() => { if (!touched && scrollY / vh < 0.05 && !document.hidden && performance.now() > idleAt - 20) kick(); }, 1000);

  return { zip, st, kick, measure, setDprCap(c) { dprCap = c; measure(); kick(); }, get dpr() { return dpr; }, finishArrival() { arrival = 2; }, lockNow, setScrollOverride(fn) { void fn; } };
}
