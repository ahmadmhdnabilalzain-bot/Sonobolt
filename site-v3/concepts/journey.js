// The home page's entry. The hub (hub.js) shows one place at a time. Live: the four scenes (live.js). Still: reduced motion,
// Save-Data, no WebGL2, or ?still, where three.js is never fetched and each place shows one designed still instead.
import { q, root, stillMode } from './lib/page.js';
import hub from './hub.js';

hub();
function hasGL2() { try { return !!document.createElement('canvas').getContext('webgl2'); } catch { return false; } }
const wantStill = q.has('still') || matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData === true || !hasGL2();
if (wantStill) stillMode();
else {
  // Under the intro, three.js is fetched at once but the desk is built only after the logo reveal and the Enter button have
  // arrived (1 s): building it takes the main thread, and the reveal's letters and the button need it to appear on time.
  const mod = import('./live.js');
  const start = () => mod.then((m) => m.default()).catch((e) => { console.error(e); stillMode(); });
  if (root.classList.contains('ix')) setTimeout(start, 1000); else start();
}
