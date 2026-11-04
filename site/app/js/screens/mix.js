// The upload, then everything a job link can show: queue, stages, review, failure, result, expiry.
import { POLL_MS, REVIEW_POLL_MS } from "../config.js";
import { h } from "../dom.js";
import { draft, upload, rememberMix, resetOrder, requestText } from "../state.js";
import { announcement, fmtLength, fmtSize, fmtSpan, safeError, viewJob } from "../jobview.js";
import { checkout } from "../account.js";
import { button, invoiceBlock, lanesEl, leaveBlock, linkButton, messageScreen, whenText, withdrawBlock } from "./parts.js";
import { renderResult } from "./result.js";

const STALL_S = 20 * 60;

// ------------------------------------------------------------------ upload

function buildForm() {
  const form = new FormData();
  for (const s of draft.songs) form.append("files", s.file, s.file.name);
  form.append("preset", draft.preset);
  form.append("hours", (draft.minutes / 60).toFixed(4));
  form.append("rights", "1");
  form.append("age", "1");
  form.append("terms", "1");
  form.append("name", draft.name.trim());
  form.append("email", draft.email.trim());
  form.append("request", requestText());
  form.append("song_minutes", draft.songs.map((s) => s.minutes).filter(Boolean).map((m) => m.toFixed(2)).join(","));
  return form;
}

export function startUpload(ctx) {
  const total = draft.songs.reduce((a, s) => a + s.file.size, 0);
  const state = { loaded: 0, total, startedAt: Date.now(), error: null, notify: null, lock: null };
  upload.active = state;
  // Keep the phone awake: a sleeping screen can stop a long upload.
  if (navigator.wakeLock) navigator.wakeLock.request("screen").then((l) => { state.lock = l; }).catch(() => {});
  const { done, abort } = ctx.api.createJob(buildForm(), (loaded, sent) => {
    state.loaded = loaded;
    state.total = sent;
    if (state.notify) state.notify();
  });
  state.abort = abort;
  const release = () => { if (state.lock) state.lock.release().catch(() => {}); };
  done.then((body) => {
    release();
    upload.active = null;
    document.body.removeAttribute("data-busy");
    rememberMix(body.id, draft.songs.length, fmtLength(draft.minutes));
    checkout(body.job || body);
    resetOrder();
    ctx.replace(`#/mix/${body.id}`);
  }).catch((err) => {
    release();
    if (err.status === -1) {
      upload.active = null;
      document.body.removeAttribute("data-busy");
      ctx.replace("#/confirm");
      return;
    }
    state.error = err;
    if (state.notify) state.notify();
  });
  ctx.go("#/uploading");
}

export function renderUploading(root, ctx) {
  const state = upload.active;
  if (!state) {
    ctx.replace("#/new");
    return null;
  }
  ctx.title("Uploading");
  const headline = h("h1.title", null, "Uploading");
  const sub = h("p.lede.num-mix", { role: "status" });
  const lanesHost = h("div");
  const stay = h("p.notice", null, "Stay on this page until the upload finishes. After that you can leave, and your mix keeps going.");
  const actions = h("div.actions");
  root.append(h("div.screen-run", null, h("div.columns", null,
    h("div.col-main", null, headline, sub, lanesHost, stay, actions))));

  const leftText = () => {
    const secs = (Date.now() - state.startedAt) / 1000;
    if (state.loaded < 1e6 || secs < 3) return "";
    const left = (state.total - state.loaded) / (state.loaded / secs);
    return left < 60 ? " Less than a minute left." : ` About ${fmtSpan(left)} left.`;
  };

  function paint() {
    const share = state.total ? state.loaded / state.total : 0;
    const job = { status: "running", songs: draft.songs, stages: { upload: { state: state.error ? "failed" : "running", progress: share } } };
    const lanes = viewJob(job).lanes;
    lanes[0].tally = state.error ? "Stopped" : `${Math.floor(share * 100)}%`;
    lanes[0].what = "Sending your songs to our server.";
    lanesHost.replaceChildren(lanesEl(lanes));
    if (state.error) {
      headline.textContent = "The upload stopped";
      sub.textContent = state.error.message;
      stay.textContent = "No mix was started and nothing is owed. Your songs are still selected on this page.";
      actions.replaceChildren(
        button("Try again", () => { upload.active = null; startUpload(ctx); }),
        button("Back to your order", () => { upload.active = null; document.body.removeAttribute("data-busy"); ctx.go("#/confirm"); }, "secondary"));
    } else {
      sub.textContent = share >= 1
        ? "Finishing the upload. This can take a moment for large files."
        : `${fmtSize(state.loaded)} of ${fmtSize(state.total)}.${leftText()}`;
      if (!actions.firstChild) actions.append(button("Cancel upload", () => state.abort(), "secondary"));
    }
  }
  state.notify = paint;
  paint();
  return () => { state.notify = null; };
}

// ------------------------------------------------------------------ job link

export function renderMix(root, ctx, id) {
  const { api } = ctx;
  let alive = true;
  let timer = null;
  let tickTimer = null;
  let phase = null;
  let fails = 0;
  let lastJob = null;
  let lastAnnounced = "";
  let lastLanes = "";
  let screenCleanup = null;

  const headline = h("h1.title");
  const sub = h("p.lede");
  const lanesHost = h("div");
  const clock = h("p.small.clock");
  const pulse = h("i.pulse", { "aria-hidden": "true" });
  const net = h("p.small.net", { role: "status" });

  function schedule(ms) {
    clearTimeout(timer);
    timer = setTimeout(poll, ms);
  }

  async function poll() {
    clearTimeout(timer);
    let job;
    try {
      job = await api.job(id);
    } catch (e) {
      if (!alive) return;
      if (e.status === 404) return showNotFound();
      fails += 1;
      if (!lastJob) showOffline(e);
      else net.textContent = "Can’t reach Sonobolt right now. Your mix keeps going on our servers. Trying again.";
      schedule(Math.min(30000, 3000 * 2 ** fails));
      return;
    }
    if (!alive) return;
    fails = 0;
    lastJob = job;
    net.textContent = "";
    pulse.classList.toggle("on");
    show(job);
    const view = viewJob(job);
    if (["queued", "running", "stopping"].includes(view.phase)) schedule(POLL_MS);
    else if (view.phase === "review") schedule(REVIEW_POLL_MS);
  }

  function setScreen(node) {
    if (screenCleanup) screenCleanup();
    screenCleanup = null;
    root.replaceChildren(node);
    ctx.focus();
  }

  function showNotFound() {
    ctx.title("Mix not found");
    setScreen(messageScreen("No mix at this link", "Check that the link is complete. A mix can only be reached through the exact link it was given.", [linkButton("Make a new mix", "#/new")]));
  }

  function showOffline(e) {
    ctx.title("Can’t reach Sonobolt");
    setScreen(messageScreen("Can’t reach Sonobolt", [e.message, "If your mix was being made, it keeps going on our servers. This page tries again by itself."], [button("Try again now", poll)]));
  }

  function show(job) {
    const view = viewJob(job);
    if (view.phase !== phase) {
      phase = view.phase;
      buildPhase(job, view);
    }
    if (["queued", "running", "stopping", "review"].includes(view.phase)) paintRun(job, view);
    const say = announcement(view);
    if (say !== lastAnnounced) {
      lastAnnounced = say;
      ctx.announce(say);
    }
  }

  function buildPhase(job, view) {
    ctx.title(view.headline);
    clearInterval(tickTimer);
    if (view.phase === "done") {
      const holder = h("div");
      setScreen(holder);
      screenCleanup = renderResult(holder, job, ctx, poll);
      ctx.focus();
      return;
    }
    if (view.phase === "expired") {
      const when = whenText(job.expires_at);
      setScreen(messageScreen(view.headline,
        `${when ? `It was deleted on ${when}, ` : "It has been deleted, "}along with your uploaded songs. We cannot restore it. Your invoice stays available.`,
        [job.invoice ? linkButton("Open the invoice", api.invoiceUrl(job.invoice), "secondary", { target: "_blank", rel: "noopener" }) : null, linkButton("Make a new mix", "#/new")].filter(Boolean)));
      return;
    }
    if (view.phase === "failed" || view.phase === "withdrawn") {
      setScreen(buildStopped(job, view));
      return;
    }
    setScreen(buildRunning(job, view));
  }

  function buildRunning(job, view) {
    const left = [headline, sub, lanesHost, h("div.liveline", null, pulse, clock), net];
    if (view.phase === "review") {
      const hours = job.retention_hours || 48;
      left.splice(2, 0, h("p", null, (job.quality && job.quality.summary) || "A member of our team is reviewing this mix before it is delivered."),
        h("p.small", null, `They hear it only to judge quality. If nobody decides within ${hours} hours, we decline and delete the mix, and you owe nothing.`));
    }
    return h("div.screen-run", null, h("div.columns", null,
      h("div.col-main", null, left),
      h("div.col-side", null,
        leaveBlock(id, ctx, {
          heading: "You can close this page",
          text: view.phase === "review" ? "Come back with this link to see the decision." : "Your mix keeps going on our servers. Come back any time with this link.",
        }),
        view.phase === "review" ? null : h("p.small", null, "Expect several minutes per song, and longer for long mixes. We show what has finished, so there is no countdown here."),
        view.canWithdraw ? withdrawBlock(id, ctx, (next) => { lastJob = next; show(next); poll(); }) : null)));
  }

  function buildStopped(job, view) {
    const withdrawn = view.phase === "withdrawn";
    const refused = (job.songs || []).filter((s) => s.status === "refused" && s.error);
    const deleted = whenText(job.expires_at);
    return h("div.screen-run", null, h("div.columns", null,
      h("div.col-main", null,
        h("h1.title", null, view.headline),
        h("p.lede", null, withdrawn ? "You withdrew this order. Nothing is owed for it." : safeError(job.error)),
        withdrawn ? null : h("p", null, "You pay nothing for a mix we do not deliver."),
        refused.length ? h("section.block", { "aria-label": "Songs that could not be used" },
          h("h2.sub", null, "Songs that could not be used"),
          h("ul.notes", null, refused.map((s) => h("li", null, h("span", { dir: "auto" }, s.title), `: ${s.error.replace(/^renderer:.*$/s, "it could not be used")}.`)))) : null,
        lanesEl(view.lanes),
        h("div.actions", null, linkButton("Make a new mix", "#/new"))),
      h("div.col-side", null,
        invoiceBlock(job.invoice, api),
        deleted ? h("p.small", null, `Your uploaded songs are deleted on ${deleted}.`) : null)));
  }

  function paintRun(job, view) {
    headline.textContent = view.headline;
    sub.textContent = view.sub;
    sub.hidden = !view.sub;
    sub.dir = "auto";
    const key = JSON.stringify(view.lanes.map((l) => [l.state, l.lit, l.tally]));
    if (key !== lastLanes) {
      lastLanes = key;
      lanesHost.replaceChildren(lanesEl(view.lanes));
    }
    paintClock(job, view);
    clearInterval(tickTimer);
    tickTimer = setInterval(() => paintClock(job, view), 30000);
  }

  function paintClock(job, view) {
    const now = Date.now() / 1000;
    if (view.phase === "queued") clock.textContent = `Waiting for ${fmtSpan(now - job.created_at)}.`;
    else if (view.phase === "review") clock.textContent = `Held for ${fmtSpan(now - (job.review_requested_at || job.updated_at))}.`;
    else {
      const stalled = now - (job.updated_at || now) > STALL_S;
      clock.textContent = `Running for ${fmtSpan(now - (job.started_at || job.created_at))}.${stalled ? ` No new progress for ${fmtSpan(now - job.updated_at)}. Long songs can take a while.` : ""}`;
    }
  }

  // Back on the tab or phone: refresh at once, as timers sleep in the background.
  const onVisible = () => { if (!document.hidden && lastJob && phase !== "done") poll(); };
  document.addEventListener("visibilitychange", onVisible);

  poll();
  return () => {
    alive = false;
    clearTimeout(timer);
    clearInterval(tickTimer);
    document.removeEventListener("visibilitychange", onVisible);
    if (screenCleanup) screenCleanup();
  };
}
