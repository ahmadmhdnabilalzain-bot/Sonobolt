import { api } from "./api.js";
import { h, listen } from "./dom.js";
import { upload } from "./state.js";
import { renderNew } from "./screens/new.js";
import { renderConfirm } from "./screens/confirm.js";
import { renderMix, renderUploading } from "./screens/mix.js";
import { renderMixes, renderSignIn, renderNotFound } from "./screens/other.js";

const root = document.getElementById("screen");
const live = document.getElementById("live");
let cleanup = null;
let config = null;

const ctx = {
  api,
  go: (hash) => { if (location.hash === hash) route(); else location.hash = hash; },
  replace: (hash) => { history.replaceState(null, "", hash); route(); },
  announce: (text) => { live.textContent = text; },
  title: (text) => { document.title = text ? `${text} | Sonobolt` : "Sonobolt"; },
  // Settings and the exact legal wording come from the engine. Asked again until it answers.
  async config() {
    if (!config) config = await api.config();
    return config;
  },
  // Move focus to the new heading, so a screen reader hears where it is.
  focus() {
    const heading = root.querySelector("h1");
    if (heading) {
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
    }
  },
};

function route() {
  const path = location.hash.replace(/^#\/?/, "") || "new";
  const [name, id] = path.split("/");
  if (upload.active && name !== "uploading") {
    location.hash = "#/uploading";
    return;
  }
  document.body.toggleAttribute("data-busy", Boolean(upload.active));

  if (cleanup) cleanup();
  cleanup = null;
  root.replaceChildren();
  root.classList.remove("enter");
  void root.offsetWidth; // restart the entrance
  root.classList.add("enter");
  window.scrollTo(0, 0);
  for (const a of document.querySelectorAll("[data-nav]")) {
    if (a.dataset.nav === name) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }

  const screens = {
    new: renderNew,
    confirm: renderConfirm,
    uploading: renderUploading,
    mixes: renderMixes,
    signin: renderSignIn,
    mix: (el, c) => (api.validId(id || "") ? renderMix(el, c, id) : renderNotFound(el, c)),
  };
  cleanup = (screens[name] || renderNotFound)(root, ctx) || null;
  ctx.focus();
}

document.getElementById("legal").append(...["Terms", "Privacy", "Copyright"].map((label) =>
  h("a", { href: api.legalUrl(label.toLowerCase()), target: "_blank", rel: "noopener" }, label)));

listen(window, {
  hashchange: route,
  // A drop that misses the drop target must not navigate away from the order.
  dragover: (e) => e.preventDefault(),
  drop: (e) => e.preventDefault(),
  beforeunload: (e) => { if (upload.active) e.preventDefault(); },
});
route();
