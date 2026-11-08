import { formCss } from './_md.mjs';

export default {
  path: 'contact',
  title: 'Contact',
  description: 'support@sonobolt.com or +971 56 791 8605. quotesdone technologies, Jumeirah Village Circle, Dubai, UAE.',
  css: `${formCss}
.ct{display:grid;gap:56px;margin-top:48px}
.ct-form .form{max-width:none}
.ct-info{display:grid;gap:32px;align-content:start}
.ct-info dl{display:grid;gap:28px;margin:0}
.ct-info dt{font-size:15px;color:var(--mute);margin-bottom:2px}
.ct-info dd{margin:0}
.ct-big{display:inline-flex;align-items:center;min-height:44px;font-size:clamp(22px,6.4vw,30px);font-weight:500;letter-spacing:-.01em;line-height:1.2;overflow-wrap:anywhere}
.ct-big.num{font-size:clamp(20px,5.6vw,28px);font-weight:400;letter-spacing:0}
.ct-info p{margin:0}
.ct-form{display:grid;gap:20px;align-content:start;max-width:440px}
.ct-form .h3{margin:0}
.ct-form .preview{max-width:none}
.again{margin-top:4px}
@media (min-width:900px){
  .ct{grid-template-columns:5fr 6fr;gap:96px;margin-top:96px}
  .ct-big{font-size:34px}
  .ct-big.num{font-size:30px}
}`,
  script: '<script type="module" src="/js/forms.js"></script>',
  body: `<div class="page">
<h1 class="h1"><span>Write</span> <span>to us.</span></h1>
<div class="ct">
<div class="ct-info">
<dl>
<div><dt>Email</dt><dd><a class="ct-big link" href="mailto:support@sonobolt.com">support@sonobolt.com</a></dd></div>
<div><dt>Phone</dt><dd><a class="ct-big num link" href="tel:+971567918605">+971 56 791 8605</a></dd></div>
<div><dt>Company</dt><dd><p class="body">quotesdone technologies<br>Botanica, Jumeirah Village Circle (JVC)<br>Dubai, United Arab Emirates</p></dd></div>
</dl>
<p class="small">If a mix is faulty, tell us before its link closes. You won't pay twice.</p>
</div>
<div class="ct-form">
<h2 class="h3" id="send">Send a message</h2>
<p class="preview"><span><b>Preview.</b> This form doesn't send yet. Email us and we'll answer.</span></p>
<form class="form" data-form="contact" novalidate aria-labelledby="send">
<div class="field">
<label for="c-name">Name</label>
<input class="input" id="c-name" name="name" type="text" autocomplete="name" aria-describedby="c-name-e" data-empty="Please enter your name.">
<p class="err" id="c-name-e" aria-live="polite"></p>
</div>
<div class="field">
<label for="c-email">Email</label>
<input class="input" id="c-email" name="email" type="email" autocomplete="email" spellcheck="false" aria-describedby="c-email-e" data-empty="Please enter your email address, so we can reply." data-bad="Please check your email address. We reply to it.">
<p class="err" id="c-email-e" aria-live="polite"></p>
</div>
<div class="field">
<label for="c-msg">Message</label>
<textarea class="area" id="c-msg" name="message" rows="5" aria-describedby="c-msg-e" data-empty="Please write your message."></textarea>
<p class="err" id="c-msg-e" aria-live="polite"></p>
</div>
<button class="btn" type="submit">Send message</button>
</form>
<div class="result" data-result role="status" hidden>
<p data-result-text></p>
<button class="btn btn-line again" type="button" data-again>Write another</button>
</div>
</div>
</div>
</div>`,
};
