// Sign up, sign in and contact. No accounts and no mail exist yet, so every outcome here says so.
const $ = (s, r = document) => r.querySelector(s);
const show = (el) => { el.hidden = false; el.classList.remove('in'); void el.offsetWidth; el.classList.add('in'); };

// Sign up and sign in: Apple and Google buttons. Signing up needs the Terms ticked first.
document.querySelectorAll('[data-form=auth]').forEach((form) => {
  const tick = $('[data-terms]', form), err = $('[data-terms-err]', form), res = $('[data-result]', form.parentElement);
  if (tick) tick.addEventListener('change', () => { err.textContent = ''; tick.removeAttribute('aria-invalid'); });
  form.querySelectorAll('[data-provider]').forEach((b) => b.addEventListener('click', () => {
    if (tick && !tick.checked) {
      err.textContent = 'Please accept the Terms to continue.';
      tick.setAttribute('aria-invalid', 'true');
      tick.focus();
      return;
    }
    show(res);
  }));
});

// Contact: check on submit, say what to do, then a mock confirmation.
document.querySelectorAll('[data-form=contact]').forEach((form) => {
  const res = $('[data-result]', form.parentElement), text = $('[data-result-text]', res);
  const fields = [...form.querySelectorAll('[data-empty]')];
  const msg = (f) => {
    const v = f.value.trim();
    if (!v) return f.dataset.empty;
    if (f.type === 'email' && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) return f.dataset.bad;
    return '';
  };
  const mark = (f) => {
    const m = msg(f);
    document.getElementById(f.getAttribute('aria-describedby')).textContent = m;
    if (m) f.setAttribute('aria-invalid', 'true'); else f.removeAttribute('aria-invalid');
    return m;
  };
  fields.forEach((f) => {
    f.addEventListener('blur', () => { if (f.value.trim() || f.hasAttribute('aria-invalid')) mark(f); });
    f.addEventListener('input', () => { if (f.hasAttribute('aria-invalid')) mark(f); });
  });
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const bad = fields.filter((f) => mark(f));
    if (bad.length) { bad[0].focus(); return; }
    text.textContent = `Thanks, ${form.elements.name.value.trim()}. This is a preview, so nothing was sent. Email support@sonobolt.com and we'll answer.`;
    form.hidden = true;
    show(res);
  });
  $('[data-again]', res).addEventListener('click', () => {
    form.reset();
    res.hidden = true;
    form.hidden = false;
    form.elements.name.focus();
  });
});
