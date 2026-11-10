// Contact: the email address and phone number, both clickable, and the company's address. No web form: the app has no
// endpoint that takes a message, and a form that does not send must never be live.
export default {
  path: 'contact',
  // Title and description: src/seo.mjs.
  css: `
.ct{display:grid;gap:32px;margin-top:48px;max-width:760px}
.ct .lede{margin:0}
.ct dl{display:grid;gap:28px;margin:0}
.ct dt{font-size:15px;color:var(--mute);margin-bottom:2px}
.ct dd{margin:0}
.ct-big{display:inline-flex;align-items:center;min-height:44px;font-size:clamp(22px,6.4vw,30px);font-weight:500;letter-spacing:-.01em;line-height:1.2;overflow-wrap:anywhere}
.ct-big.num{font-size:clamp(20px,5.6vw,28px);font-weight:400;letter-spacing:0;font-variant-numeric:tabular-nums}
.ct p{margin:0}
@media (min-width:900px){
  .ct{gap:40px;margin-top:72px}
  .ct-big{font-size:34px}
  .ct-big.num{font-size:30px}
}`,
  body: `<div class="page">
<h1 class="h1"><span>Write</span> <span>to us.</span></h1>
<div class="ct">
<p class="lede">Email us and we'll answer. We aim to reply within 14 days.</p>
<dl>
<div><dt>Email</dt><dd><a class="ct-big link" href="mailto:support@sonobolt.com">support@sonobolt.com</a></dd></div>
<div><dt>Phone</dt><dd><a class="ct-big num link" href="tel:+971567918605">+971 56 791 8605</a></dd></div>
<div><dt>Company</dt><dd><p class="body">quotesdone technologies<br>Botanica, Jumeirah Village Circle (JVC)<br>Dubai, United Arab Emirates</p></dd></div>
</dl>
<p class="small">If a mix is faulty, tell us before its link closes. You won't pay twice.</p>
</div>
</div>`,
};
