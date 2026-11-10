// Contact. No mail service exists yet: the thank-you page says nothing was sent.
// Contact: check each field inline (aria-invalid, the message under the field, focus on the first one wrong), then the
// thank-you page.
document.querySelectorAll('[data-form=contact]').forEach((form) => {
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
    location.assign(form.action);          // the thank-you page (contact/thanks), noindex
  });
});
