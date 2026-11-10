// What Cloudflare Pages serves, with status 404, for any address it does not have (dist/404.html). Both languages, and the
// three places most visitors were looking for. Title and description: src/seo.mjs (noindex).
export default {
  path: '404',
  css: `.nf{display:grid;gap:36px;justify-items:start;padding-top:24px}
.nf .lede{margin:0}
.nf-go{display:flex;flex-wrap:wrap;align-items:center;gap:8px 24px}
.nf-go .link{display:inline-flex;align-items:center;min-height:44px}
.nf-ar{display:grid;gap:8px;padding-top:24px;border-top:1px solid var(--line);width:100%;max-width:640px}
.nf-ar p{margin:0}
@media (min-width:900px){.nf{padding-top:48px}}`,
  body: `<div class="page"><div class="nf">
<h1 class="h1"><span>This page</span> <span>isn't in</span> <span>the set.</span></h1>
<p class="lede">The address may be old, or mistyped. Everything else is where you left it.</p>
<div class="nf-go"><a class="btn" href="/">Back to the start</a><a class="link" href="/pricing/">Pricing</a><a class="link" href="/questions/">Questions</a><a class="link" href="/contact/">Contact</a></div>
<div class="nf-ar" lang="ar" dir="rtl"><p class="h3">هذه الصفحة غير موجودة.</p><p class="small">ربما تغيّر العنوان أو كُتب بشكل خاطئ. <a class="link" href="/">العودة إلى الصفحة الرئيسية</a></p></div>
</div></div>`,
};
