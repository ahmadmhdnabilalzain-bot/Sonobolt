// About: the founder, his story and his credits as an artist (docs/brand/copy/v3/ABOUT.md, confirmed true, DJAI-162).
// Credits are type, never logos (DJAI-278), with the line that none of them is connected with Sonobolt directly below.
// His press photos (assets/press/zaino-portrait.webp, zaino-expo2020.webp) appear when their files are there; without them
// the page has no empty frame and reads as complete (src/photos.mjs press()).
import { stage, stageHead } from './_stage.mjs';
import { photo, press } from '../photos.mjs';
import { icon } from '../icons.mjs';
import { PRODUCTS } from '../chrome.mjs';

export const LEDE = 'Sonobolt was founded by Ahmad Al Zain, known on stage as DJ Zaino, a Dubai-based open-format DJ and music producer.';

// [name, what he did, year where the credit gives one]. The facts are ABOUT.md's, regrouped as name and detail.
export const CREDITS = [
  { id: 'stage', h: 'On stage', icon: 'people', items: [
    ['Expo 2020 Dubai', 'A closing set, 31 March 2022', '2022', 'expo'],
    ['MOTN Festival', 'Abu Dhabi', ''],
    ['Opening for Hamaki', "New Year's Eve 2024 to 2025, Abu Dhabi", '2024'],
    ['FIFA World Cup 2022', 'Fan zone, Expo City Dubai', '2022'],
    ['Arabian Bike Week', '', ''],
  ] },
  { id: 'air', h: 'On air', icon: 'mic', items: [
    ['MBC Group', 'Music Coordinator, Audio and Music Department', ''],
    ['Panorama FM', 'Power Hour, daily', ''],
    ['Alula FM', 'Music Playlist Consultant', ''],
  ] },
  { id: 'studio', h: 'In the studio', icon: 'disc', items: [
    ['PUBG', 'An oriental remix of the official theme', ''],
    ['Fashion Forward Dubai', 'Catwalk music', ''],
    ['Spotify, YouTube and Mixcloud', 'Original releases and artist collaborations', ''],
  ] },
];
export const NONE_CONNECTED = 'These are his own credits as an artist. None of these organisations is connected with Sonobolt.';

// The credits as an editorial list (DJAI-288): one group per kind of work, each name large on its own hairline, what he did
// beside it, the year in Martian Mono. No tiles, no icons. Each row lands as it comes into view. The Expo 2020 row carries
// his Expo photo when it exists.
export function credits({ dir } = {}) {
  const expo = press('zaino-expo2020', 'DJ Zaino on stage at Expo 2020 Dubai', { cls: 'cr-ph', ...(dir ? { dir } : {}) });
  const row = ([name, what, year, tag], k) => {
    const ph = tag === 'expo' ? expo : '';
    return `<li class="cr${ph ? ' cr-with' : ''}" data-rv style="--k:${k}"><p class="cr-n">${name}</p>${what ? `<p class="cr-w">${what}</p>` : ''}${year ? `<p class="cr-y num">${year}</p>` : ''}${ph}</li>`;
  };
  return `<div class="crs">
${CREDITS.map((g) => `<section class="cr-g" aria-labelledby="cr-${g.id}"><h3 class="cr-h num" id="cr-${g.id}">${g.h}</h3><ul class="cr-l">${g.items.map(row).join('')}</ul></section>`).join('\n')}
<p class="small cr-no">${NONE_CONNECTED}</p>
</div>`;
}

// Wide screens: every name once, in outline, drifting slowly across (decorative; the list below is what is read).
export function marquee() {
  const run = CREDITS.flatMap((g) => g.items.map(([n]) => `<span>${n}</span><i></i>`)).join('');
  return `<div class="mq" aria-hidden="true"><div class="mq-t">${run}${run}</div></div>`;
}

// The DJ Zaino section: his portrait beside the words when it exists, the words alone when it does not.
export function zaino({ dir } = {}) {
  const ph = press('zaino-portrait', 'Ahmad Al Zain, DJ Zaino', { cls: 'zn-ph', ...(dir ? { dir } : {}) });
  return `<div class="zn${ph ? ' zn-with' : ''}">${ph}<div class="zn-t">
<p class="zn-big">His work runs through festivals, concert stages, brand launches, nightlife and private events, with melody at the centre of his approach.</p>
<p class="body">He moves between eras and genres and shapes each set around the occasion.</p>
</div></div>`;
}

// The product line, as rows on hairlines: what it is, one line, whether it is here yet.
const products = PRODUCTS.en.map(([name, line, href], k) => `<li class="pd${href ? ' pd-on' : ''}" data-rv style="--k:${k}">
<p class="pd-n">${name}</p><p class="pd-l">${line}</p>${href ? `<p class="pd-s"><span class="num">Available</span><a class="link pd-a" href="${href}">Start a mix</a></p>` : '<p class="pd-s"><span class="num">Coming soon</span></p>'}
</li>`).join('');

export function body(opts = {}) {
  return `${stage({
    id: 'decks', motif: 'driver', pos: '38% 40%',
    h1: '<h1 class="h1"><span>Started</span> <span>by a DJ.</span></h1>',
    lede: `<p class="lede">${LEDE}</p>`,
    cta: '<div class="stg-cta"><a class="btn" href="/create/" data-own-cta>Start a mix</a></div>',
  })}
<div class="pg-b">
<section class="sec" data-rv aria-labelledby="story">
<h2 class="h3 sec-h" id="story">${icon('wave')}The story</h2>
<div class="body ab-story">
<p>On stage, a DJ brings the energy and reads the crowd. Ahmad knows that room, and it stays as it is.</p>
<p>Sonobolt is for the hours outside it, and for music that is yours to use: your own recordings and compositions, and tracks you have commissioned or licensed.</p>
<p>You bring the songs. They come back as one continuous mix, in one file.</p>
</div>
</section>

<section class="sec" data-rv aria-labelledby="note">
<h2 class="h3 sec-h" id="note">${icon('mic')}A note from the founder</h2>
<figure class="ab-q">
<blockquote>
<p class="ab-q1">I'm a DJ, so I know what people think when they hear what this does. A DJ on stage still brings the energy and still reads the crowd. Nothing here changes that.</p>
<p>I started Sonobolt for the hours when there's no DJ, and for people with music of their own: artists and producers, and anyone with tracks they made, commissioned or licensed. Sonobolt joins those songs into one continuous mix with transitions.</p>
<p class="ab-q2">You bring the songs. We'll play the set.</p>
</blockquote>
<figcaption>Ahmad Al Zain, DJ Zaino</figcaption>
</figure>
</section>

<section class="sec" data-rv aria-labelledby="djz">
<h2 class="h3 sec-h" id="djz">${icon('disc')}DJ Zaino</h2>
${zaino(opts)}
</section>
</div>

${photo('crowd') ? `<figure class="band">${photo('crowd', { sizes: '100vw' })}</figure>` : ''}
${marquee()}

<div class="pg-b">
<section class="sec sec-full" data-rv aria-labelledby="credits">
<h2 class="h3 sec-h" id="credits">${icon('people')}His credits</h2>
<div class="wide">${credits(opts)}</div>
</section>

<section class="sec sec-full" data-rv aria-labelledby="next">
<h2 class="h3 sec-h" id="next">${icon('arrow')}What comes next</h2>
<div class="wide">
<p class="body">DJ mixes are where Sonobolt starts. Tools for producers and musicians are coming later.</p>
<ul class="pds">${products}</ul>
</div>
</section>

<div class="end" data-rv><p class="h2">Bring the songs.</p><a class="btn" href="/create/" data-own-cta>Start a mix</a></div>
</div>`;
}

export const css = `
.ab-story{font-size:19px;line-height:1.5}
.ab-q{margin:0}
.ab-q blockquote{margin:0;display:grid;gap:16px;color:var(--soft)}
.ab-q .ab-q1{font-size:clamp(22px,5.6vw,34px);line-height:1.22;letter-spacing:-.012em;color:var(--paper);font-weight:500;text-wrap:balance}
.ab-q .ab-q2{font-size:clamp(20px,4.8vw,28px);color:var(--paper);font-weight:500}
.ab-q figcaption{margin-top:20px;font-size:15px;color:var(--mute);display:flex;align-items:center;gap:12px}
.ab-q figcaption::before{content:"";width:28px;height:1px;background:var(--mute)}
.zn{display:grid;gap:24px}
.zn-ph{border-radius:20px;overflow:hidden;aspect-ratio:4/5}
.zn-ph img{width:100%;height:100%;object-fit:cover}
.zn-big{font-size:clamp(21px,5.2vw,30px);line-height:1.25;letter-spacing:-.01em;font-weight:500;text-wrap:balance}
.zn-t{display:grid;gap:16px;align-content:start}
.pg-b:has(+.band){padding-bottom:0}
.band{margin:72px 0 0;position:relative;height:clamp(240px,52vw,620px);overflow:hidden}
.band .ph{position:absolute;inset:0;background-color:var(--ink)}
.band img{width:100%;height:100%;object-fit:cover;object-position:50% 40%}
.band::after{content:"";position:absolute;inset:0;background:linear-gradient(var(--ink),rgba(11,11,12,0) 30%,rgba(11,11,12,0) 70%,var(--ink))}
.crs{display:grid;gap:44px}
.cr-g{display:grid;gap:10px}
.cr-h{color:var(--mute);font-weight:400}
.cr-l{border-bottom:1px solid var(--line)}
.cr{position:relative;display:grid;grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"n y" "w w" "p p";column-gap:16px;padding:18px 0 20px}
.cr::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:var(--line);transform-origin:0 50%}
[dir=rtl] .cr::before{transform-origin:100% 50%}
.cr-n{grid-area:n;font-size:clamp(28px,7.4vw,40px);line-height:1.02;letter-spacing:-.03em;font-weight:500;text-wrap:balance}
.cr-w{grid-area:w;margin-top:8px;font-size:15px;color:var(--mute);text-wrap:pretty}
.cr-y{grid-area:y;align-self:start;padding-top:8px;color:var(--mute)}
.cr-ph{grid-area:p;margin-top:16px;max-width:520px;border-radius:12px;overflow:hidden;aspect-ratio:16/9;background-color:var(--ink)}
.cr-ph img{width:100%;height:100%;object-fit:cover}
[data-rv].in.cr::before,[data-rv].in.cr>*{transition-delay:calc(var(--k) * 60ms)}
[data-rv].in.cr>*{transition-delay:calc(var(--k) * 60ms + 120ms)}
.cr-no{padding-top:4px}
.mq{display:none}
.pds{margin-top:28px;border-bottom:1px solid var(--line)}
.pd{position:relative;display:grid;gap:6px;padding:20px 0 22px}
.pd::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:var(--line);transform-origin:0 50%}
.pd-n{font-size:clamp(24px,6vw,32px);font-weight:500;letter-spacing:-.022em;line-height:1.1}
.pd:not(.pd-on) .pd-n{color:var(--soft)}
.pd-l{color:var(--mute);font-size:16px}
.pd-s{display:flex;align-items:center;gap:20px;color:var(--mute);margin-top:4px}
.pd-on .pd-s .num{color:var(--paper)}
.pd-a{display:inline-flex;align-items:center;min-height:44px}
[data-rv].in.pd>*{transition-delay:calc(var(--k) * 60ms + 120ms)}
.end{position:relative;display:grid;gap:24px;justify-items:start;margin-top:96px;padding-top:40px}
.end::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:var(--line);transform-origin:0 50%}
@media (prefers-reduced-motion:reduce){.mq-t{animation:none}}
@media (min-width:900px){
  .ab-story{font-size:22px}
  .zn-with{grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:40px;align-items:end}
  .band{margin-top:104px}
  .sec-full{grid-template-columns:minmax(0,1fr);gap:36px}
  .crs{gap:64px}
  .cr{grid-template-columns:minmax(0,1fr) minmax(0,22rem) 5rem;grid-template-areas:"n w y" "p p p";column-gap:32px;align-items:baseline;padding:26px 0 28px}
  .cr-n{font-size:clamp(40px,4.4vw,68px)}
  .cr-w{margin:0;font-size:16px}
  .cr-y{padding:0;text-align:end;align-self:baseline}
  .cr-ph{margin-top:22px}
  .mq{display:block;overflow:hidden;margin-top:-1px;padding:34px 0;border-block:1px solid var(--line)}
  .mq-t{display:flex;align-items:center;width:max-content;animation:mq 90s linear infinite}
  .mq-t>*{margin-inline-end:48px}
  .mq span{font-size:clamp(56px,6vw,104px);font-weight:500;letter-spacing:-.035em;line-height:1;white-space:nowrap;color:transparent;-webkit-text-stroke:1px rgba(244,244,242,.32)}
  .mq i{flex:none;width:1px;height:56px;background:rgba(244,244,242,.22)}
  .mq:hover .mq-t{animation-play-state:paused}
  [dir=rtl] .mq-t{animation-direction:reverse}
  @keyframes mq{to{transform:translateX(-50%)}}
  .pd{grid-template-columns:minmax(0,5fr) minmax(0,5fr) minmax(0,3fr);align-items:baseline;gap:32px;padding:28px 0 30px}
  .pd-s{justify-content:flex-end;margin:0}
  .end{margin-top:140px;padding-top:56px}
}`;

export default {
  path: 'about',
  // Title and description: src/seo.mjs.
  sticky: true,
  current: 'about',
  head: stageHead('decks'),
  css,
  body: body(),
};
