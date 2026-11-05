import { formCss } from './_md.mjs';

export default {
  path: 'sign-up',
  title: 'Sign up',
  description: 'Create your account to start a mix.',
  css: `${formCss}
.auth{display:grid;gap:28px;justify-items:start}
.auth .lede{margin:0}
.auth .form{width:100%}
.auth .stack{display:grid;gap:12px}`,
  script: '<script type="module" src="/js/forms.js"></script>',
  body: `<div class="page"><div class="auth">
<h1 class="h1"><span>Bring the</span> <span>songs.</span></h1>
<p class="lede">Create your account to start a mix.</p>
<p class="preview"><span><b>Preview.</b> Accounts aren't open yet. Nothing here signs you in.</span></p>
<form class="form" data-form="auth" novalidate>
<div class="tick-wrap">
<label class="tick"><input type="checkbox" name="terms" data-terms aria-describedby="terms-err"><span>I accept the <a class="link" href="/terms/">Terms</a> and have read the <a class="link" href="/privacy/">Privacy Policy</a>.</span></label>
<p class="err" id="terms-err" data-terms-err aria-live="polite"></p>
</div>
<div class="stack">
<button class="btn" type="button" data-provider="Apple">Continue with Apple</button>
<button class="btn btn-line" type="button" data-provider="Google">Continue with Google</button>
</div>
</form>
<div class="result" data-result role="status" hidden>
<p>Accounts aren't open yet. Nothing was signed in.</p>
<a class="link" href="/my-mixes/">See My mixes with sample data</a>
</div>
<p class="alt"><a class="link" href="/sign-in/">Sign in instead</a></p>
</div></div>`,
};
