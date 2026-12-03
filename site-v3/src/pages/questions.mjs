import { MAX_HOURS, AED_PER_HOUR, aed } from '../limits.js';
import { stage, stageHead } from './_stage.mjs';
import { icon } from '../icons.mjs';
// Answers are HTML strings. Internal links carry the trailing slash.
const MAIL = '<a class="link" href="mailto:support@sonobolt.com">support@sonobolt.com</a>';
const T = '<a class="link" href="/terms/">Terms</a>';
const P = '<a class="link" href="/privacy/">Privacy Policy</a>';

export const GROUPS = [
  { id: 'the-mix', h: 'The mix', q: [
    ['What do I get?', 'One continuous audio file, however long the mix is, as an MP3. It is never split into parts. You also get a tracklist showing the BPM, key and energy of each song. Those three figures are our estimates.'],
    ['How long can a mix be?', `Up to ${MAX_HOURS} hours. The length follows from your songs: once you have added them we show the estimated length and its price, at AED 99 an hour, to the minute.`],
    ['How many songs do I need?', 'An hour of mix needs at least 30 songs, because every song plays for 2 minutes at most. Songs overlap where they hand over, so a few more are often needed. Add yours and we show the estimated length and price. The minimum is 2.'],
    ['Is a song played whole?', 'No. There is one kind of mix: each song is shortened to its best part, at most 2 minutes, and handed over to the next with a transition.'],
    ['Can I use a playlist from a streaming app?', "No. Sonobolt works from audio files you have the rights to use, and a streaming subscription doesn't give those rights. Your own recordings, and music you have licensed or commissioned, all work."],
    ['Can I skip ahead?', 'Yes. The mix is one audio file, so you move through it in your player like any long recording. The tracklist shows where each song starts.'],
    ['Can I set the order?', 'Sonobolt sets the running order. Choose how the mix moves: low to high, building the energy to end on a peak, or high to low, starting strong and ending calm. You can also add a request in your own words, such as the song to start or end with.'],
    ['Can I edit the mix afterwards?', 'No. You receive one finished file. Length, style, order and your request are all set before you start.'],
    ['Will all my songs be in the mix?', "Usually, but not always. A song that can't be used, or doesn't fit with the others, stays out, and your order page tells you which. If that makes the mix shorter than you ordered, you pay only for the length delivered."],
    ['How does it work?', `The method is ours. What happens to your files is no secret: it's all below, and in the ${T} and ${P}.`],
    ['Is it software or a person?', 'Software makes the mix. No person chooses the order or the edits. Every finished mix is checked before it reaches you. If something looks wrong, one of our team reviews the mix to decide whether it should go out, and only to judge its quality.'],
    ['How long does it take?', "It depends on how many songs you bring and how long the mix runs, and longer mixes take longer. You don't have to wait for it. Once your songs have uploaded you can close the page, and we'll email your link when your mix is ready."],
    // Omitted on purpose: "Does it work with any language or genre?" The copy marks it MUST BE TRUE: no answer ships until the owner has heard Arabic and mixed-language mixes.
  ] },
  { id: 'djs', h: 'DJs', q: [
    ['Does this replace DJs?', 'No. On stage, a DJ brings the energy and reads the crowd. Sonobolt was started by a DJ, for the hours with no DJ.'],
    ['How is this different from automix?', 'Automix runs live in an app, and someone has to keep it running. Sonobolt returns your songs joined into one continuous mix with transitions, in one file, checked by software before it reaches you.'],
    ["I'm a DJ. What's in it for me?", "Bring your own tracks and hear a running order you hadn't tried, at full length, with every transition done and each track's BPM, key and energy listed. Tools for producers and musicians are coming later."],
  ] },
  { id: 'price-and-payment', h: 'Price and payment', q: [
    ['How much does it cost?', `AED ${AED_PER_HOUR} per hour of mix, worked out by the minute. A three-hour mix is AED ${aed(180)}. There's no subscription, and nothing is added at checkout. <a class="link" href="/pricing/">See how pricing works</a>.`],
    ['What if the mix comes out shorter than I ordered?', 'You pay for the length delivered. The quote you saw at the start is the most you can pay.'],
    ['What if something is wrong with my mix?', `Tell us at ${MAIL}, ideally before the link closes. If a mix is faulty, we'll run it again at no cost or refund the order, whichever you prefer. A new run needs your songs uploaded again, because we deleted them when the mix was made. A difference in taste isn't a fault. Your consumer rights are always kept: see the ${T}.`],
    ["What if a mix can't be made?", 'You owe nothing, and anything already collected comes back to you.'],
  ] },
  { id: 'your-songs-and-your-mix', h: 'Your songs and your mix', q: [
    ['How long do you keep my songs?', `Your songs and everything made from them while mixing are deleted as soon as your mix is ready. We don't back them up. Your order, the confirmations you ticked and your invoice, none of which contain audio, are kept for the periods in the ${P}.`],
    ['How long is my mix kept?', 'For 24 hours from the moment we send your link. Then it\'s deleted. We keep no backup, so this link is the only copy. Please download it in time and keep your own copy.'],
    ['What if I miss the 24 hours?', "The mix can't be restored. Unless the fault is ours, we can't be responsible for a mix that wasn't downloaded in time. To have it again, you would upload your songs and pay for a new mix."],
    ['What if the link never arrives?', "Then the 24 hours don't start. We keep the mix and keep trying for up to 72 hours. If we still can't reach you, the mix is deleted and you owe nothing. If your link doesn't work because of a fault on our side, tell us and we'll send a new one at no charge."],
    ['Who can hear my music?', `Nobody, as a rule. There are no public pages, feeds or sharing, and your music is never used to train anything or to build a catalogue. Your mix sits behind a private link, so treat that link like a password: anyone holding it can open the mix. One of our team reviews a mix only if our check has flagged it, as above. The ${P} has the full detail.`],
    ['What do you keep after the music has gone?', `Your order, your invoice, the confirmations you ticked and a fingerprint of each uploaded file. None of it contains audio, and audio can't be rebuilt from it. The ${P} says for how long and why.`],
  ] },
  { id: 'rights', h: 'Rights', q: [
    ['Which songs can I use?', `Songs that are yours to use this way: your own recordings and compositions, and music you have licensed or commissioned for it. Buying or downloading a song doesn't by itself give you those rights, and neither does a streaming subscription. If you aren't sure, please check before you upload. You confirm your rights for each mix, and the ${T} have the detail.`],
    ['Do you supply music?', 'No. We have no catalogue, and we recommend, sell and license no songs. Everything in your mix comes from you, along with any transitions and sounds our software adds.'],
    ['Can I play my mix in public, or publish it?', `Only as far as your own rights allow. A mix comes with no licence from us for the songs in it. Playing music at a business or an event usually needs public-performance licences, and those are yours to arrange. In the UAE they come from bodies such as EMRA and Music Nation. The ${T} explain this.`],
  ] },
  { id: 'about-sonobolt', h: 'About Sonobolt', q: [
    ['Where is Sonobolt available?', "In the United Arab Emirates. We don't offer the service in other countries."],
    ['Who can order?', 'Anyone aged 18 or over, or the age of majority where you live if that is higher. We ask you to confirm this with each order.'],
    ['Who runs Sonobolt?', `quotesdone technologies, a sole establishment in Jumeirah Village Circle, Dubai, serving customers across the UAE. It was founded by Ahmad Al Zain, known on stage as DJ Zaino. <a class="link" href="/about/">Read his story</a>. You can reach us at ${MAIL} or <a class="link" href="tel:+971567918605">+971 56 791 8605</a>.`],
  ] },
];

// One question as a disclosure row, and its styles: also used by the home page's Questions place.
export const qaCss = `.qa-list{border-bottom:1px solid var(--line)}
.qa{border-top:1px solid var(--line);interpolate-size:allow-keywords}
.qa summary{list-style:none;display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:56px;padding:12px 0;font-size:18px;font-weight:500;line-height:1.3;cursor:pointer;-webkit-tap-highlight-color:transparent;transition:color 120ms;border-radius:4px}
.qa summary::-webkit-details-marker{display:none}
.qa summary::after{content:"";flex:none;width:8px;height:8px;margin-right:6px;border-right:1.5px solid var(--mute);border-bottom:1.5px solid var(--mute);transform:translateY(-2px) rotate(45deg);transition:transform 240ms var(--out),border-color 120ms}
.qa[open] summary::after{transform:translateY(2px) rotate(-135deg);border-color:var(--paper)}
.qa summary:hover::after{border-color:var(--paper)}
.qa-a{padding:0 0 22px;max-width:62ch;color:var(--soft);text-wrap:pretty}
.qa-a p{margin:0}
@supports (selector(::details-content)){
  .qa::details-content{height:0;overflow:clip;transition-property:height,content-visibility;transition-duration:240ms;transition-timing-function:var(--out);transition-behavior:allow-discrete}
  .qa[open]::details-content{height:auto}
}
@media (min-width:900px){.qa summary{font-size:20px;min-height:64px}.qa-a{font-size:18px}}`;
export const qaItem = (q, a, id = '') => `<details class="qa"${id ? ` id="${id}"` : ''}><summary>${q}</summary><div class="qa-a"><p>${a}</p></div></details>`;

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

const ICON = { 'the-mix': 'wave', djs: 'disc', 'price-and-payment': 'coin', 'your-songs-and-your-mix': 'shield', rights: 'file', 'about-sonobolt': 'people' };
const group = (g) => `<section class="sec qa-g" data-rv id="${g.id}" aria-labelledby="${g.id}-h">
<h2 class="h3 sec-h" id="${g.id}-h">${icon(ICON[g.id] || 'list')}${g.h}</h2>
<div class="qa-list">
${g.q.map(([q, a]) => qaItem(q, a, slug(q))).join('\n')}
</div>
</section>`;

export default {
  path: 'questions',
  faq: GROUPS.flatMap((g) => g.q),          // the FAQPage structured data (src/seo.mjs)
  // Title and description: src/seo.mjs.
  sticky: true,
  head: stageHead('console'),
  css: `
.qa-jump{display:flex;flex-wrap:wrap;gap:8px;margin-top:4px}
.qa-jump a{display:inline-flex;align-items:center;min-height:40px;padding:0 16px;border-radius:999px;color:var(--soft);text-decoration:none;font-size:15px;box-shadow:inset 0 0 0 1px #3A3A3D;background:rgba(11,11,12,.5);-webkit-backdrop-filter:blur(8px);backdrop-filter:blur(8px);transition:color 120ms,box-shadow 120ms}
.qa-jump a:hover{color:var(--paper);box-shadow:inset 0 0 0 1px var(--paper)}
.qa-g{scroll-margin-top:calc(var(--head) + 16px)}
${qaCss}
@media (min-width:900px){.qa-g .sec-h{padding-top:14px}}`,
  body: `${stage({
    id: 'console', motif: 'lock', pos: '40% 60%',
    h1: '<h1 class="h1"><span>Questions.</span></h1>',
    lede: '<p class="lede">The mix, the price, your songs and your rights, answered plainly.</p>',
    cta: `<nav class="qa-jump" aria-label="Question groups">${GROUPS.map((g) => `<a href="#${g.id}">${g.h}</a>`).join('')}</nav>`,
  })}
<div class="pg-b">
${GROUPS.map(group).join('\n')}
</div>`,
  // Opens the question a link points at, and again if the hash changes on the page.
  script: `<script>(()=>{const o=()=>{const e=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(e&&e.tagName==='DETAILS')e.open=true};o();addEventListener('hashchange',o)})()</script>`,
};
