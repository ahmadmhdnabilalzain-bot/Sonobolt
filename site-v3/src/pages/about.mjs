const list = (a) => `<ul class="ab-list">${a.map((t) => `<li>${t}</li>`).join('')}</ul>`;

export default {
  path: 'about',
  title: 'Started by a DJ.',
  description: 'Sonobolt was founded by Ahmad Al Zain, known on stage as DJ Zaino, a Dubai-based open-format DJ and music producer.',
  current: 'about',
  css: `
.ab-top{display:grid;gap:28px;justify-items:start}
.ab-top .lede{margin:0;max-width:30ch}
.ab-row{display:grid;gap:16px;padding-top:32px;border-top:1px solid var(--line);margin-top:48px}
.ab-row:first-of-type{margin-top:64px}
.ab-row p{margin:0}
.ab-row .body p+p{margin-top:14px}
.ab-list{display:grid;border-top:1px solid var(--line);margin:16px 0 0}
.ab-list li{padding:12px 0;border-bottom:1px solid var(--line)}
.ab-sub{margin-top:36px}
.ab-sub h3{font-size:18px;color:var(--soft)}
.ab-sub:first-child{margin-top:0}
.ab-sign{margin-top:18px;color:var(--soft)}
.ab-note{margin-top:24px}
.ab-end{margin-top:64px;display:grid;gap:24px;justify-items:start}
@media (min-width:900px){
  .ab-top{gap:36px}
  .ab-row{grid-template-columns:5fr 7fr;gap:48px;padding-top:40px;margin-top:64px}
  .ab-row:first-of-type{margin-top:96px}
  .ab-row>div{max-width:60ch}
  .ab-list li{padding:14px 0}
  .ab-end{margin-top:96px}
}`,
  body: `<div class="page">
<div class="ab-top">
<h1 class="h1"><span>Started</span> <span>by a DJ.</span></h1>
<p class="lede">Sonobolt was founded by Ahmad Al Zain, known on stage as DJ Zaino, a Dubai-based open-format DJ and music producer.</p>
</div>

<section class="ab-row" aria-labelledby="story">
<h2 class="h3" id="story">The story</h2>
<div class="body">
<p>On stage, a DJ brings the energy and reads the crowd. Ahmad knows that room, and it stays as it is.</p>
<p>Sonobolt is for the hours outside it. The private party, where nobody wants to look for a DJ, buy equipment or rent a mixer. The long drive, where nobody wants the whole song, so the phone gets passed around and the music keeps breaking.</p>
<p>You bring the songs. They come back as one continuous mix, in one file.</p>
</div>
</section>

<section class="ab-row" aria-labelledby="note">
<h2 class="h3" id="note">A note from the founder</h2>
<div class="body">
<p>I'm a DJ, so I know what people think when they hear what this does. A DJ on stage still brings the energy and still reads the crowd. Nothing here changes that.</p>
<p>I started Sonobolt for the hours when there's no DJ. The party at home, when nobody wants to go looking for a DJ, buy equipment or rent a mixer. The long drive, when nobody wants the whole song and the phone keeps going round.</p>
<p>You bring the songs. We'll play the set.</p>
<p class="ab-sign">Ahmad Al Zain, DJ Zaino</p>
</div>
</section>

<section class="ab-row" aria-labelledby="djz">
<h2 class="h3" id="djz">DJ Zaino</h2>
<div>
<p class="body">His work runs through festivals, concert stages, brand launches, nightlife and private events, with melody at the centre of his approach. He moves between eras and genres and shapes each set around the occasion.</p>
<div class="ab-sub">
<h3 class="h3">On stage</h3>
${list(['A closing set at Expo 2020 Dubai, 31 March 2022', 'MOTN Festival, Abu Dhabi', "Opening artist for Hamaki, New Year's Eve 2024 to 2025, Abu Dhabi", 'FIFA World Cup 2022 fan zone, Expo City Dubai', 'Arabian Bike Week'])}
</div>
<div class="ab-sub">
<h3 class="h3">On air</h3>
${list(['Music Coordinator, Audio and Music Department, MBC Group', 'Power Hour, daily on Panorama FM', 'Music Playlist Consultant, Alula FM'])}
</div>
<div class="ab-sub">
<h3 class="h3">In the studio</h3>
${list(['An oriental remix of the official PUBG theme', 'Catwalk music for Fashion Forward Dubai', 'Original releases and artist collaborations on Spotify, YouTube and Mixcloud'])}
</div>
<p class="small ab-note">These are his own credits as an artist. None of these organisations is connected with Sonobolt.</p>
</div>
</section>

<section class="ab-row" aria-labelledby="next">
<h2 class="h3" id="next">What comes next</h2>
<div class="body">
<p>DJ mixes are where Sonobolt starts. Tools for producers and musicians are coming later.</p>
</div>
</section>

<div class="ab-end"><a class="btn" href="/create/">Start a mix</a></div>
</div>`,
};
