// Follows the audio element's clock: the state of the mix (state.js) to the waveforms, the decks, the mixer and the list.
import { stateAt } from './state.js';
import { songList } from './list.js';
import { lanes, strip } from './waves.js';
import { decks, mixer } from './panels.js';

const $ = (id) => document.getElementById(id);
const audio = $('mix'), seek = $('seek'), button = $('play');
const data = await (await fetch('data.json')).json();
const end = data.beats[Math.ceil(data.bars * 4)] ?? data.beats.at(-1);
seek.max = end;
// the whole file in memory, so that seeking works from any plain file server (no byte ranges needed)
audio.src = URL.createObjectURL(await (await fetch(data.audio || 'mix.wav')).blob());

await document.fonts.ready;
const wave = $('lanes');
const showDecks = decks(data, $('left'), $('right'));
const showMixer = mixer(data, $('mixer'));
const library = songList(data, $('songs'), $('words'), $('search'), (no, w, h) => (data.songs[no] ? strip(data, no, w, h, false) : null));

function draw() {
  const t = audio.currentTime, s = stateAt(data, t);
  lanes(wave, data, s, t);
  showDecks(s);
  showMixer(s);
  library(s);
  $('clock').textContent = `bar ${Math.floor(s.bar)}.${s.beat}  ${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
  $('bpm').textContent = `${s.bpm.toFixed(1)} BPM`;
  seek.value = t;
  button.textContent = audio.paused ? 'Play' : 'Pause';
  document.body.dataset.bar = s.bar.toFixed(3);
  requestAnimationFrame(draw);
}

button.addEventListener('click', () => (audio.paused ? audio.play() : audio.pause()));
seek.addEventListener('input', () => { audio.currentTime = Number(seek.value); });
draw();
