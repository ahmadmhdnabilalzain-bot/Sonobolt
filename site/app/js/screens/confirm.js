// Confirm: the summary, the invoice details and the three ticks that Terms 1.2 and 6.1 require.
import { h } from "../dom.js";
import { draft } from "../state.js";
import { fmtSize, validEmail } from "../jobview.js";
import { currentUser, checkoutEnabled } from "../account.js";
import { button, messageScreen } from "./parts.js";
import { startUpload } from "./mix.js";

// Terms 1.2 wording, until /api/config serves it next to the other two statements.
const TERMS_FALLBACK = "I accept the Terms of Service (version 2026-11-04) and have read the Privacy Policy.";

export function renderConfirm(root, ctx) {
  const { api } = ctx;
  let alive = true;
  ctx.title("Confirm your order");

  if (draft.songs.length < 2 || !draft.quote) {
    ctx.replace("#/new");
    return null;
  }
  const user = currentUser();
  if (user) Object.assign(draft, { name: draft.name || user.name, email: draft.email || user.email });

  async function boot() {
    let cfg;
    try {
      cfg = await ctx.config();
    } catch (e) {
      if (alive) root.replaceChildren(messageScreen("Confirm your order", e.message, [button("Try again", boot)]));
      return;
    }
    if (!alive) return;
    root.replaceChildren(build(cfg));
    ctx.focus();
  }

  function legalLink(label, doc) {
    return h("a", { href: api.legalUrl(doc), target: "_blank", rel: "noopener" }, label);
  }

  // The engine's own sentence, with its two document names turned into links.
  function termsSentence(text) {
    return text.split(/(Terms of Service|Privacy Policy)/).map((part) =>
      part === "Terms of Service" ? legalLink(part, "terms") : part === "Privacy Policy" ? legalLink(part, "privacy") : part);
  }

  function tick(key, content, missing) {
    const err = h("span.error.tick-error", { id: `${key}-err` });
    const box = h("input", {
      type: "checkbox",
      id: key,
      checked: draft[key],
      "aria-describedby": `${key}-err`,
      onchange: () => { draft[key] = box.checked; if (box.checked) err.textContent = ""; },
    });
    return { row: h("label.tick", { htmlFor: key }, box, h("span.tick-body", null, h("span", null, content), err)), box, err, missing, key };
  }

  function field(id, label, attrs, key, hint) {
    const err = h("p.error", { id: `${id}-err` });
    const input = h("input.field", {
      id, ...attrs, value: draft[key],
      "aria-describedby": `${id}-hint ${id}-err`,
      oninput: () => { draft[key] = input.value; err.textContent = ""; },
    });
    return { node: h("div.form-field", null, h("label", { htmlFor: id }, label), input, h("p.small", { id: `${id}-hint` }, hint), err), input, err };
  }

  function build(cfg) {
    const q = draft.quote.quote;
    const total = draft.songs.reduce((a, s) => a + s.file.size, 0);
    const name = field("name", "Name", { autocomplete: "name", maxlength: 120 }, "name", "Goes on your invoice and your order record.");
    const email = field("email", "Email", { type: "email", autocomplete: "email", inputmode: "email", maxlength: 254 }, "email", "Kept with your order record, as the Privacy Policy explains.");
    const ticks = [
      tick("rights", cfg.rights_statement, "Tick this box to confirm your rights in these songs."),
      tick("age", cfg.age_statement, "Tick this box to confirm your age."),
      tick("terms", termsSentence(cfg.terms_statement || TERMS_FALLBACK), "Tick this box to accept the Terms."),
    ];
    const error = h("p.error", { role: "alert" });

    function submit() {
      let first = null;
      const fail = (input) => { first = first || input; };
      if (!draft.name.trim()) { name.err.textContent = "Enter your name."; fail(name.input); }
      if (!validEmail(draft.email.trim())) { email.err.textContent = "Enter a valid email address."; fail(email.input); }
      for (const t of ticks) {
        if (!draft[t.key]) { t.err.textContent = t.missing; fail(t.box); }
      }
      if (first) {
        error.textContent = "Some details are missing.";
        first.focus();
        return;
      }
      error.textContent = "";
      startUpload(ctx);
    }

    const summary = h("section.part.part-summary", { "aria-label": "Order summary" },
      h("dl.facts", null,
        h("dt", null, "Songs"), h("dd.num", null, `${draft.songs.length}, ${fmtSize(total)}`),
        h("dt", null, "Style"), h("dd", null, q.preset_label),
        h("dt", null, "Length"), h("dd.num", null, q.length),
        h("dt", null, "Order"), h("dd", null, draft.keepOrder ? "As you listed them" : "Chosen by Sonobolt")),
      h("p.total", null, h("span.price-lg.num", null, q.total), h("span.small", null, "the most you pay")),
      h("p.small", null, "The final price follows the length delivered, at the same rate per minute. You pay nothing for a mix we do not deliver."),
      checkoutEnabled ? null : h("p.small", null, "Online checkout is not on yet, so nothing is charged today and your invoice shows as unpaid. We will tell you before any invoice becomes payable."));

    return h("div.screen-confirm", null,
      h("p", null, h("a.back", { href: "#/new" }, "Back to your songs")),
      h("h1.title", null, "Confirm your order"),
      h("div.columns", null,
        h("div.col-main.contents",
          h("section.part.part-details", { "aria-labelledby": "h-details" },
            h("h2.sub", { id: "h-details" }, "Your details"),
            name.node,
            email.node),
          h("section.part.part-ticks", { "aria-labelledby": "h-ticks" },
            h("h2.sub", { id: "h-ticks" }, "For this mix, please confirm"),
            ticks.map((t) => t.row))),
        h("div.col-side.contents",
          summary,
          h("div.actionbar.part-action", null,
            h("div.action-price", null, h("span.price.num", null, q.total), h("span.small", null, "the most you pay")),
            button("Create mix", submit, "primary next"),
            error))));
  }

  boot();
  return () => { alive = false; };
}
