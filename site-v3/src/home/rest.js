// Below the film: the price control and the three-step demo. Loaded when the page is idle. No WebGL here.
import { Teeth, SmallZip, mockShape, reduced, STYLE } from '../ui/parts.js';

const st = document.createElement('style');
st.textContent = STYLE + `
.row{display:grid;grid-template-rows:0fr;transition:grid-template-rows 240ms var(--out)}
.row.in{grid-template-rows:1fr}
.row-in{overflow:hidden;min-height:0;padding:0}
.row-b{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 8px;align-items:center;padding:9px 0;border-bottom:1px solid var(--line)}
.row-t{font-size:14px;font-weight:500;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;transform:translateX(8px);opacity:0;transition:transform 240ms var(--out),opacity 240ms var(--out)}
.row.in .row-t{transform:none;opacity:1}
.row canvas{grid-column:1/-1;width:100%;height:18px;display:block}
.row-f{display:flex;gap:4px;min-height:18px;align-items:baseline;color:var(--soft);font-size:10.5px;white-space:nowrap}
.row-f span{opacity:0;transform:translateY(4px);transition:opacity 200ms linear,transform 200ms var(--out)}
.row-f.on span{opacity:1;transform:none}
.row-f.on span:nth-child(2){transition-delay:50ms}.row-f.on span:nth-child(3){transition-delay:100ms}.row-f.on span:nth-child(4){transition-delay:150ms}.row-f.on span:nth-child(5){transition-delay:200ms}
.demo-zip{height:44px;margin-top:14px;display:block;width:100%}
`;
document.head.append(st);

// Price: the zip is the control. A real range input, 1 to 8 hours.
document.querySelectorAll('[data-minizip]').forEach((box) => {
  const start = 3;
  box.innerHTML = `<div class="mz" style="margin-top:20px"><canvas aria-hidden="true"></canvas><input type="range" min="1" max="8" step="1" value="${start}" aria-label="Hours of mix"></div><p class="mz-out" aria-live="polite"></p>`;
  const input = box.querySelector('input'), out = box.querySelector('.mz-out');
  const zip = new SmallZip(box.querySelector('canvas'), { pad: 30, p: (start - 1) / 7 });
  const show = (dur) => {
    const h = +input.value;
    zip.to((h - 1) / 7, dur);
    out.textContent = `${h} ${h === 1 ? 'hour' : 'hours'}. AED ${h * 100}.`;
  };
  input.addEventListener('input', () => show(120));
  show(0);
});

// The demo runs once, when it comes into view. Sample songs, sample figures. Same parts as the real screen.
const demo = document.querySelector('[data-demo]');
if (demo) {
  const SAMPLES = [['Evening session 2', 124, '8A', 7], ['Rooftop take 4', 118, '11B', 6], ['Night drive edit', 126, '4A', 8]];
  const rowsEl = demo.querySelector('[data-demo-rows]'), h = demo.querySelector('[data-demo-h]'), zipBox = demo.querySelector('[data-demo-zip]'), end = demo.querySelector('[data-demo-end]');
  const wait = (ms) => new Promise((r) => setTimeout(r, reduced() ? 0 : ms));
  zipBox.innerHTML = '<canvas class="demo-zip" aria-hidden="true"></canvas>';
  const zip = new SmallZip(zipBox.querySelector('canvas'), { pad: 30, p: 0.02 });
  end.innerHTML = '<p>3 songs · about 11:20</p>';
  const label = async (t) => { h.style.opacity = 0; await wait(200); h.textContent = t; h.style.opacity = 1; };
  const finish = () => {
        end.innerHTML = `<p class="num" style="color:var(--paper);font-size:13px">mix.mp3 · 40:43</p><span class="btn" style="width:100%;pointer-events:none">Download your mix</span><p>Your link is open for 24 hours.</p>`;
  };
  const play = async () => {
    const rows = SAMPLES.map(([title, bpm, key, en]) => {
      const row = document.createElement('div');
      row.className = 'row';
      row.innerHTML = `<div class="row-in"><div class="row-b"><div class="row-t">${title}</div><div class="row-f num"><span>${bpm} BPM</span><span>·</span><span>${key}</span><span>·</span><span>Energy ${en}</span></div><canvas aria-hidden="true"></canvas></div></div>`;
      rowsEl.append(row);
      return { row, teeth: new Teeth(row.querySelector('canvas'), mockShape(title)), f: row.querySelector('.row-f') };
    });
    // Bring your songs.
    for (const r of rows) {
      await wait(50);
      r.row.classList.add('in');
      r.teeth.born();
    }
    await wait(500);
    for (const r of rows) { for (let p = 0; p <= 1.0001; p += 0.2) { r.teeth.bytes(p); await wait(40); } }
    // We take it from here.
    await label('We’ll take it from here.');
    for (const r of rows) { r.teeth.toShape(); await wait(260); r.f.classList.add('on'); await wait(240); }
    zip.to(0.7, 1800);
    await wait(1800);
    zip.to(1.02, 900);
    await wait(900);
    // Press play.
    rows.forEach((r) => { r.teeth.alpha = 0.6; r.teeth.paint(); });
    await label('Your mix is ready.');
    finish();
  };
  if (reduced() || document.documentElement.classList.contains('stills')) {
    play();
  } else {
    const io = new IntersectionObserver((es) => { if (es[0].isIntersecting) { io.disconnect(); play(); } }, { threshold: 0.35 });
    io.observe(demo);
  }
}
