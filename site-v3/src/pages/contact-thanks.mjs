// Where the contact form lands once its fields are filled in (noindex, not in the sitemap). Title and description: src/seo.mjs.
// No mail service sends the form yet (src/pages-js/forms.js), so this page says so; drop the preview line once it sends.
export default {
  path: 'contact/thanks',
  css: `.ty{display:grid;gap:28px;justify-items:start}
.ty .lede,.ty p{margin:0}
.ty-go{display:flex;flex-wrap:wrap;align-items:center;gap:8px 24px}
.ty-go .link{display:inline-flex;align-items:center;min-height:44px}`,
  body: `<div class="page"><div class="ty">
<h1 class="h1"><span>Thanks</span> <span>for writing.</span></h1>
<p class="preview"><span><b>Preview.</b> This form doesn't send yet, so nothing reached us. Email <a class="link" href="mailto:support@sonobolt.com">support@sonobolt.com</a> and we'll answer.</span></p>
<p class="lede">We aim to reply within 14 days. If a mix is faulty, tell us before its link closes.</p>
<div class="ty-go"><a class="btn" href="/create/">Start a mix</a><a class="link" href="/questions/">Questions</a><a class="link" href="/contact/">Write again</a></div>
</div></div>`,
};
