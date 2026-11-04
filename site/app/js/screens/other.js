// Your mixes, the sign-in placeholder, and a link that leads nowhere.
import { cells, h, icon, ICONS } from "../dom.js";
import { forgetMix, loadMixes } from "../state.js";
import { viewJob } from "../jobview.js";
import { providers, signIn } from "../account.js";
import { button, linkButton, messageScreen } from "./parts.js";

const PHASE_TEXT = { queued: "In the queue", running: "Being made", stopping: "Stopping", review: "Held for review", done: "Ready", failed: "Could not be made", withdrawn: "Withdrawn", expired: "Deleted" };

export function renderMixes(root, ctx) {
  ctx.title("Your mixes");
  let alive = true;

  function paint() {
    const mixes = loadMixes();
    if (!mixes.length) {
      root.replaceChildren(messageScreen("Your mixes", [h("div.cells.ghost", { "aria-hidden": "true" }, cells(12, 0)), "No mixes on this device yet. Each mix you make here is listed so you can come back to it."], [linkButton("Make a new mix", "#/new")]));
      return;
    }
    root.replaceChildren(h("div.screen-mixes", null,
      h("h1.title", null, "Your mixes"),
      h("p", null, "Listed on this device only, as there are no accounts yet. A mix also opens from its private link on any device."),
      h("ul.mix-list", null, mixes.map(row))));
  }

  function row(mix) {
    const status = h("span.small", null, "Checking…");
    const when = new Date(mix.at).toLocaleDateString(undefined, { day: "numeric", month: "short" });
    ctx.api.job(mix.id).then((job) => {
      if (alive) status.textContent = PHASE_TEXT[viewJob(job).phase] || "";
    }).catch((e) => {
      if (alive) status.textContent = e.status === 404 ? "Not found" : "Can’t check right now";
    });
    return h("li.mix-row", null,
      h("a.mix-link", { href: `#/mix/${mix.id}` },
        h("span.mix-title", null, `${mix.songs} songs, ${mix.length}`),
        h("span.mix-meta", null, h("span.small", null, when), status)),
      h("button.icon-btn", { type: "button", "aria-label": `Remove the mix from ${when} from this list`, onclick: () => { forgetMix(mix.id); paint(); ctx.focus(); } }, icon(ICONS.close)));
  }

  paint();
  return () => { alive = false; };
}

export function renderSignIn(root, ctx) {
  ctx.title("Sign in");
  const note = h("p.small", { role: "status" });
  root.append(h("div.message", null,
    h("h1.title", null, "Sign in"),
    h("p.lede", null, "Accounts are on the way. You don’t need one to make a mix: each mix has its own private link."),
    h("div.signin", null, providers.map((p) => button(p.label, async () => {
      await signIn(p.id);
      note.textContent = "Sign-in is not available yet.";
    }, "secondary", { "aria-describedby": "signin-note" }))),
    h("div", { id: "signin-note" }, note),
    h("div.actions", null, linkButton("Make a new mix", "#/new"))));
}

export function renderNotFound(root, ctx) {
  ctx.title("Not found");
  root.append(messageScreen("Nothing at this address", "The link may be incomplete.", [linkButton("Make a new mix", "#/new")]));
}

