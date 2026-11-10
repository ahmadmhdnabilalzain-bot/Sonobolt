// Contact: the email address and phone number, both clickable, and the company's address. No web form: the app has no
// endpoint that takes a message, and a form that does not send must never be live.
import { stage, stageHead } from './_stage.mjs';
import { icon } from '../icons.mjs';

export default {
  path: 'contact',
  // Title and description: src/seo.mjs.
  head: stageHead('speakers'),
  css: `
.ct{display:grid;gap:12px}
.ct .card{display:grid;gap:6px;align-content:start}
.ct dt .ic{display:block;width:24px;height:24px;color:var(--mute);margin-bottom:14px}
.ct dt{font-size:15px;color:var(--mute)}
.ct dd{margin:0}
.ct-big{display:inline-flex;align-items:center;min-height:44px;font-size:clamp(21px,6vw,30px);font-weight:500;letter-spacing:-.012em;line-height:1.2;overflow-wrap:anywhere}
.ct-big.num{font-size:clamp(20px,5.6vw,28px);font-weight:400;letter-spacing:0;font-variant-numeric:tabular-nums}
.ct-co{grid-column:1/-1}
.ct p{margin:0}
.ct-note{margin-top:20px}
@media (min-width:900px){
  .ct{grid-template-columns:1fr 1fr;gap:14px}
  .ct-big{font-size:30px}
  .ct-big.num{font-size:28px}
}`,
  body: `${stage({
    id: 'speakers', motif: 'meter', pos: '70% 50%',
    h1: '<h1 class="h1"><span>Write</span> <span>to us.</span></h1>',
    lede: "<p class=\"lede\">Email us and we'll answer. We aim to reply within 14 days.</p>",
  })}
<div class="pg-b">
<section class="sec" data-rv aria-labelledby="reach">
<h2 class="h3 sec-h" id="reach">${icon('mail')}Reach us</h2>
<div class="wide">
<dl class="ct">
<div class="card"><dt>${icon('mail')}Email</dt><dd><a class="ct-big link" href="mailto:support@sonobolt.com">support@sonobolt.com</a></dd></div>
<div class="card"><dt>${icon('phone')}Phone</dt><dd><a class="ct-big num link" href="tel:+971567918605">+971 56 791 8605</a></dd></div>
<div class="card ct-co"><dt>${icon('pin')}Company</dt><dd><p class="body">quotesdone technologies<br>Botanica, Jumeirah Village Circle (JVC)<br>Dubai, United Arab Emirates</p></dd></div>
</dl>
<p class="small ct-note">If a mix is faulty, tell us before its link closes. You won't pay twice.</p>
</div>
</section>
</div>`,
};
