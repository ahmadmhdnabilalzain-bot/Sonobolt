import { formCss } from './_md.mjs';

export default {
  path: 'sign-in',
  title: 'Sign in',
  description: 'Sign in to Sonobolt.',
  current: 'signin',
  css: `${formCss}
.auth{display:grid;gap:28px;justify-items:start}
.auth .form{width:100%}
.auth .stack{display:grid;gap:12px}`,
  script: '<script type="module" src="/js/forms.js"></script>',
  body: `<div class="page"><div class="auth">
<h1 class="h1"><span>Welcome</span> <span>back.</span></h1>
<p class="preview"><span><b>Preview.</b> Accounts aren't open yet. Nothing here signs you in.</span></p>
<form class="form" data-form="auth" novalidate>
<div class="stack">
<button class="btn" type="button" data-provider="Apple">Continue with Apple</button>
<button class="btn btn-line" type="button" data-provider="Google">Continue with Google</button>
</div>
</form>
<div class="result" data-result role="status" hidden>
<p>Accounts aren't open yet. Nothing was signed in.</p>
<a class="link" href="/my-mixes/">See My mixes with sample data</a>
</div>
<p class="alt"><a class="link" href="/sign-up/">Create an account</a></p>
</div></div>`,
};
