// Contact: the email address and phone number, both clickable, and the company's address. No web form: the app has no
// endpoint that takes a message, and a form that does not send must never be live.
import { stage, stageHead } from './_stage.mjs';
import { icon } from '../icons.mjs';

export default {
  path: 'contact',
  // Title and description: src/seo.mjs.
  head: stageHead('speakers'),
  css: `
.ct{border-bottom:1px solid var(--line)}
.ct>div{position:relative;display:grid;gap:6px;padding:22px 0 24px}
.ct>div::before{content:"";position:absolute;inset:0 0 auto 0;height:1px;background:var(--line);transform-origin:0 50%}
.ct dt{color:var(--mute)}
.ct dd{margin:0}
.ct-big{display:inline-flex;align-items:center;min-height:44px;font-size:clamp(24px,7vw,44px);font-weight:500;letter-spacing:-.025em;line-height:1.1;overflow-wrap:anywhere;text-decoration:none}
.ct-big:hover{text-decoration:underline;text-decoration-color:var(--mute)}
.ct-big.tel{font-family:var(--mono);font-size:clamp(20px,5.6vw,34px);font-weight:400;letter-spacing:0;font-variant-numeric:tabular-nums}
.ct-co{font-size:clamp(19px,4.6vw,24px);line-height:1.4;color:var(--soft)}
.ct-note{margin-top:20px}
@media (min-width:900px){
  .ct>div{grid-template-columns:minmax(0,3fr) minmax(0,9fr);align-items:baseline;gap:32px;padding:30px 0 32px}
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
<div data-rv style="--k:0"><dt class="num">Email</dt><dd><a class="ct-big" href="mailto:support@sonobolt.com">support@sonobolt.com</a></dd></div>
<div data-rv style="--k:1"><dt class="num">Phone</dt><dd><a class="ct-big tel" href="tel:+971567918605">+971 56 791 8605</a></dd></div>
<div data-rv style="--k:2"><dt class="num">Company</dt><dd><p class="ct-co">quotesdone technologies<br>Botanica, Jumeirah Village Circle (JVC)<br>Dubai, United Arab Emirates</p></dd></div>
</dl>
<p class="small ct-note">If a mix is faulty, tell us before its link closes. You won't pay twice.</p>
</div>
</section>
</div>`,
};
