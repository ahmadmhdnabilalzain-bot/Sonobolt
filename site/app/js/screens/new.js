// New mix: songs, style, length, optional request, live quote.
import { h, icon, ICONS, listen, cells } from "../dom.js";
import { draft, loadMixes, requestText } from "../state.js";
import { fmtClock, fmtLength, fmtSize, titleOf, viewJob } from "../jobview.js";
import { button, messageScreen } from "./parts.js";

const STEP_MIN = 15;
const COVERAGE_CELLS = 48;
const LARGE_UPLOAD = 300e6;
const CHIPS = ["Build up the energy", "Start high energy, end calm", "End with a peak", "Warm up, peak, then cool down"];

let songKey = 0;
let durationQueue = Promise.resolve();

export function renderNew(root, ctx) {
  const { api } = ctx;
  let cfg = null;
  let alive = true;
  let quoteSeq = 0;
  let quoteTimer = null;
  let parseTimer = null;
  let stopWindow = null;
  ctx.title("New mix");

  // ------------------------------------------------------------ nodes that change
  const fileInput = h("input.vh", { type: "file", multiple: true, tabIndex: -1, "aria-hidden": "true", onchange: () => { addFiles(fileInput.files); fileInput.value = ""; } });
  const strip = h("div");
  const coverage = h("div.cells.coverage", { "aria-hidden": "true" });
  const coverageText = h("p.coverage-text", { role: "status" });
  const songList = h("ol.songs");
  const addBtn = button("Choose songs", () => fileInput.click(), "primary", { id: "add-songs" });
  const fileError = h("div.error", { role: "alert" });
  const sizeNote = h("p.small");
  const orderBox = h("fieldset.choice-group.order");
  const readback = h("div.readback", { role: "status" });
  const lengthRead = h("output.length-read.num");
  const range = h("input.ruler", { type: "range", id: "length" });
  const lessBtn = h("button.stepper", { type: "button", "aria-label": "Shorter by 15 minutes", onclick: () => setLength(draft.minutes - STEP_MIN) }, "−");
  const moreBtn = h("button.stepper", { type: "button", "aria-label": "Longer by 15 minutes", onclick: () => setLength(draft.minutes + STEP_MIN) }, "+");
  const price = h("span.price.num");
  const priceNote = h("span.small");
  const error = h("p.error", { role: "alert" });
  const textarea = h("textarea.field", {
    id: "request", rows: 3, maxlength: 1000, value: draft.request,
    placeholder: "Start calm and end with a peak",
    oninput: () => { draft.request = textarea.value; scheduleParse(); },
  });

  // ------------------------------------------------------------ boot
  async function boot() {
    root.replaceChildren();
    try {
      cfg = await ctx.config();
    } catch (e) {
      if (!alive) return;
      root.append(messageScreen("New mix", e.message, [button("Try again", boot)]));
      ctx.focus();
      return;
    }
    if (!alive) return;
    build();
    ctx.focus();
    renderSongs();
    renderLength();
    scheduleQuote(0);
    scheduleParse(0);
    showRunningMix();
  }

  function build() {
    fileInput.accept = [...cfg.allowed_extensions, "audio/*"].join(",");
    range.min = 0;
    range.max = cfg.max_minutes;
    range.step = STEP_MIN;
    range.style.setProperty("--hours", cfg.max_minutes / 60);
    range.setAttribute("aria-label", "Mix length");
    range.addEventListener("input", () => setLength(+range.value));

    const exts = cfg.allowed_extensions.map((e) => e.slice(1).toUpperCase());
    const left = h("div.col-main.contents",
      h("section.part.part-songs", { "aria-labelledby": "h-songs" },
        h("h2.vh", { id: "h-songs" }, "Songs"),
        coverage,
        coverageText,
        songList,
        fileInput,
        h("div.add-row", null, addBtn, h("span.small.drop-hint", null, "or drop them anywhere on this page")),
        h("p", null, "Upload only music you have rights to. Buying or downloading a song does not by itself give you those rights. ",
          h("a", { href: api.legalUrl("terms"), target: "_blank", rel: "noopener" }, "Read the Terms"), "."),
        h("p.small", null, `${exts.slice(0, -1).join(", ")} or ${exts[exts.length - 1]}. Up to ${cfg.max_file_mb} MB each and ${cfg.max_total_mb.toLocaleString()} MB in total.`),
        sizeNote,
        fileError,
        orderBox),
      h("section.part.part-request", { "aria-labelledby": "h-request" },
        h("h2.sub", { id: "h-request" }, h("label", { htmlFor: "request" }, "Request"), h("span.optional", null, "optional")),
        textarea,
        h("div.chips", null, CHIPS.map((c) => button(c, () => addChip(c), "chip"))),
        readback));

    const right = h("div.col-side.contents",
      h("fieldset.part.part-style.choice-group", null,
        h("legend.sub", null, "Style"),
        cfg.presets.map((p) => choice("preset", p.id, p.label, p.description, draft.preset === p.id, () => {
          draft.preset = p.id;
          scheduleQuote(0);
        }))),
      h("section.part.part-length", { "aria-labelledby": "h-length" },
        h("h2.sub", { id: "h-length" }, "Length"),
        lengthRead,
        h("div.length-controls", null, lessBtn, range, moreBtn),
        h("div.ruler-marks.num", { "aria-hidden": "true" }, Array.from({ length: cfg.max_minutes / 60 + 1 }, (_, i) => h("span", null, i))),
        h("p.small", null, `US$${cfg.pricing.mix_usd_per_hour.replace(/\.00$/, "")} an hour, charged per minute of the finished mix.`)),
      h("div.actionbar.part-action", null,
        h("div.action-price", null, price, priceNote),
        h("button.btn.next", { type: "button", onclick: next }, "Continue"),
        error));

    root.append(h("div.screen-new", null, h("h1.title", null, "New mix"), strip, h("div.columns", null, left, right)));
    stopWindow = listen(window, {
      dragenter: (e) => { if (hasFiles(e)) document.body.setAttribute("data-drag", ""); },
      dragleave: (e) => { if (!e.relatedTarget) document.body.removeAttribute("data-drag"); },
      drop: (e) => {
        document.body.removeAttribute("data-drag");
        if (e.dataTransfer && e.dataTransfer.files.length) addFiles(e.dataTransfer.files);
      },
    });
  }

  const hasFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");

  function choice(name, value, label, text, checked, onchange) {
    return h("label.choice", null,
      h("input", { type: "radio", name, value, checked, onchange }),
      h("span.choice-body", null, h("span.choice-label", null, label), text ? h("span.small", null, text) : null));
  }

  // ------------------------------------------------------------ a mix already running
  async function showRunningMix() {
    for (const mix of loadMixes().slice(0, 3)) {
      try {
        const job = await api.job(mix.id);
        const view = viewJob(job);
        if (alive && ["queued", "running", "review", "stopping"].includes(view.phase)) {
          strip.replaceChildren(h("a.running-strip", { href: `#/mix/${mix.id}` },
            h("span", null, "A mix is still being made"),
            h("span.small", null, view.headline)));
          return;
        }
      } catch {
        // a gone or unreachable mix needs no strip
      }
    }
  }

  // ------------------------------------------------------------ songs
  function addFiles(list) {
    const problems = [];
    let total = draft.songs.reduce((a, s) => a + s.file.size, 0);
    for (const file of list) {
      const dot = file.name.lastIndexOf(".");
      const ext = dot < 0 ? "" : file.name.slice(dot).toLowerCase();
      if (!cfg.allowed_extensions.includes(ext)) problems.push(`${file.name}: this file type is not accepted.`);
      else if (file.size > cfg.max_file_mb * 1048576) problems.push(`${file.name}: larger than ${cfg.max_file_mb} MB.`);
      else if (draft.songs.some((s) => s.file.name === file.name && s.file.size === file.size)) continue;
      else if (draft.songs.length >= cfg.max_files) { problems.push(`A mix can have up to ${cfg.max_files} songs.`); break; }
      else if (total + file.size > cfg.max_total_mb * 1048576) { problems.push(`${file.name}: this would pass the ${cfg.max_total_mb.toLocaleString()} MB limit for one mix.`); continue; }
      else {
        total += file.size;
        const song = { key: ++songKey, file, title: titleOf(file.name), minutes: null };
        draft.songs.push(song);
        readDuration(song);
      }
    }
    fileError.replaceChildren(...problems.map((p) => h("p", null, p)));
    renderSongs();
    scheduleQuote(0);
    scheduleParse(0);
    if (list.length) ctx.announce(`${draft.songs.length} ${draft.songs.length === 1 ? "song" : "songs"} added.`);
  }

  // The browser reads each file's length from its header, one at a time. It only improves the
  // estimate: a file it cannot read still uploads, and the engine has the last word.
  function readDuration(song) {
    durationQueue = durationQueue.then(() => new Promise((resolve) => {
      const audio = new Audio();
      const url = URL.createObjectURL(song.file);
      const done = () => { URL.revokeObjectURL(url); resolve(); };
      audio.preload = "metadata";
      audio.onloadedmetadata = () => {
        if (Number.isFinite(audio.duration) && audio.duration > 0) {
          song.minutes = audio.duration / 60;
          if (alive) updateRowMeta(song);
          if (alive) scheduleQuote();
        }
        done();
      };
      audio.onerror = done;
      setTimeout(done, 8000);
      audio.src = url;
    }));
  }

  function metaText(song) {
    const length = song.minutes ? `${fmtClock(song.minutes * 60)}  ` : "";
    return `${length}${fmtSize(song.file.size)}`;
  }

  function updateRowMeta(song) {
    const row = songList.querySelector(`[data-key="${song.key}"]`);
    if (!row) return;
    row.querySelector(".song-meta").textContent = metaText(song);
    if (song.minutes > cfg.max_song_minutes) row.querySelector(".song-warn").textContent = `Longer than ${cfg.max_song_minutes} minutes, so the engine will leave it out.`;
  }

  function renumber() {
    [...songList.children].forEach((row, i) => { row.querySelector(".pos").textContent = String(i + 1).padStart(2, "0"); });
  }

  function syncOrder() {
    const byKey = new Map(draft.songs.map((s) => [String(s.key), s]));
    draft.songs = [...songList.children].map((row) => byKey.get(row.dataset.key));
    renumber();
    scheduleParse();
  }

  function setKeepOrder() {
    if (draft.keepOrder) return;
    draft.keepOrder = true;
    renderOrderBox();
    scheduleParse(0);
  }

  function moveRow(row, delta) {
    const sibling = delta < 0 ? row.previousElementSibling : row.nextElementSibling;
    if (!sibling) return false;
    if (delta < 0) songList.insertBefore(row, sibling);
    else songList.insertBefore(sibling, row);
    syncOrder();
    setKeepOrder();
    const pos = [...songList.children].indexOf(row) + 1;
    ctx.announce(`Moved to position ${pos} of ${songList.children.length}.`);
    return true;
  }

  // A press on the grip with no movement opens Up and Down buttons, so reordering never needs a drag.
  function songRow(song) {
    const moveBar = h("div.move-bar", { hidden: true },
      button("Move up", () => moveRow(row, -1), "secondary small-btn"),
      button("Move down", () => moveRow(row, 1), "secondary small-btn"),
      button("Done", () => toggleMove(false), "secondary small-btn"));
    let dragged = false;
    const toggleMove = (open) => {
      moveBar.hidden = !open;
      grip.setAttribute("aria-expanded", String(open));
      row.classList.toggle("lifted", open);
      if (!open) grip.focus();
    };
    const grip = h("button.icon-btn.grip", {
      type: "button",
      "aria-label": `Reorder ${song.title}`,
      "aria-expanded": "false",
      onclick: () => { if (!dragged) toggleMove(moveBar.hidden); dragged = false; },
      onkeydown: (e) => {
        if (e.key === "ArrowUp" || e.key === "ArrowDown") {
          e.preventDefault();
          moveRow(row, e.key === "ArrowUp" ? -1 : 1);
          grip.focus();
        }
      },
      onpointerdown: (e) => {
        if (e.button) return;
        grip.setPointerCapture(e.pointerId);
        const startY = e.clientY;
        const move = (ev) => {
          if (!dragged && Math.abs(ev.clientY - startY) < 8) return;
          dragged = true;
          row.classList.add("lifted");
          const next = row.nextElementSibling;
          const prev = row.previousElementSibling;
          if (next && ev.clientY > next.getBoundingClientRect().top + next.offsetHeight / 2) moveRow(row, 1);
          else if (prev && ev.clientY < prev.getBoundingClientRect().bottom - prev.offsetHeight / 2) moveRow(row, -1);
          if (ev.clientY < 72) window.scrollBy(0, -12);
          if (ev.clientY > innerHeight - 140) window.scrollBy(0, 12);
        };
        const end = () => {
          grip.removeEventListener("pointermove", move);
          grip.removeEventListener("pointerup", end);
          grip.removeEventListener("pointercancel", end);
          if (dragged) row.classList.remove("lifted");
        };
        grip.addEventListener("pointermove", move);
        grip.addEventListener("pointerup", end);
        grip.addEventListener("pointercancel", end);
      },
    }, icon(ICONS.grip));
    const row = h("li.song", { "data-key": song.key },
      h("div.song-row", null,
        h("span.pos.num", { "aria-hidden": "true" }),
        h("div.song-main", null,
          h("span.song-title", { dir: "auto", title: song.file.name }, song.title),
          h("span.song-meta.num", null, metaText(song)),
          h("span.song-warn.error")),
        grip,
        h("button.icon-btn", { type: "button", "aria-label": `Remove ${song.title}`, onclick: () => removeSong(song, row) }, icon(ICONS.close))),
      moveBar);
    return row;
  }

  function removeSong(song, row) {
    const next = row.nextElementSibling || row.previousElementSibling;
    draft.songs = draft.songs.filter((s) => s !== song);
    renderSongs();
    scheduleQuote(0);
    scheduleParse(0);
    ctx.announce(`${song.title} removed.`);
    const target = next && songList.querySelector(`[data-key="${next.dataset.key}"] .icon-btn:last-child`);
    (target || addBtn).focus();
  }

  function renderSongs() {
    songList.replaceChildren(...draft.songs.map(songRow));
    draft.songs.forEach(updateRowMeta);
    renumber();
    const n = draft.songs.length;
    const ready = n >= cfg.min_files;
    addBtn.textContent = n ? "Add more songs" : "Choose songs";
    addBtn.className = `btn ${ready ? "secondary" : "primary"}`;
    root.querySelector(".next").className = `btn next ${ready ? "primary" : "secondary"}`;
    const total = draft.songs.reduce((a, s) => a + s.file.size, 0);
    sizeNote.textContent = total > LARGE_UPLOAD ? `This upload is ${fmtSize(total)}. Use Wi-Fi if you can, and keep the page open until it finishes.` : "";
    renderOrderBox();
    renderCoverage();
  }

  function renderOrderBox() {
    if (draft.songs.length < 2) {
      orderBox.hidden = true;
      return;
    }
    orderBox.hidden = false;
    orderBox.replaceChildren(
      h("legend.sub", null, "Running order"),
      choice("order", "auto", "Sonobolt chooses", "Songs are ordered by energy and tempo.", !draft.keepOrder, () => { draft.keepOrder = false; scheduleParse(0); }),
      choice("order", "keep", "Keep my order", "Songs play in the order listed above.", draft.keepOrder, () => { draft.keepOrder = true; scheduleParse(0); }));
  }

  // One segment per song the length needs; filled for each song added.
  function renderCoverage() {
    const n = draft.songs.length;
    const est = draft.quote && draft.quote.estimate;
    const needed = est ? est.needed : Math.max(cfg.min_files, Math.ceil(draft.minutes / (draft.preset === "dj" ? cfg.song_estimate.dj_avg_minutes : cfg.song_estimate.full_avg_minutes)));
    const count = Math.min(Math.max(needed, n), COVERAGE_CELLS);
    const lit = Math.max(needed, n) > COVERAGE_CELLS ? Math.floor((n / Math.max(needed, n)) * COVERAGE_CELLS) : n;
    coverage.replaceChildren(...cells(count, lit));
    const length = fmtLength(draft.minutes);
    const songs = (k) => `${k} ${k === 1 ? "song" : "songs"}`;
    let text;
    if (!n) text = `A ${length} mix needs about ${songs(needed)}.`;
    else if (est && est.enough) text = `${songs(n)} added. That is enough for ${length}.`;
    else if (est) text = `${songs(n)} added. A ${length} mix needs about ${songs(needed)}. Add about ${est.more} more, or the mix will run shorter and cost less.`;
    else text = `${songs(n)} added.`;
    if (needed > cfg.max_files) text += ` One mix can hold ${cfg.max_files} songs at most, so it may run short.`;
    coverageText.textContent = text;
  }

  // ------------------------------------------------------------ length and quote
  function setLength(minutes) {
    draft.minutes = Math.min(cfg.max_minutes, Math.max(STEP_MIN, minutes));
    renderLength();
    scheduleQuote();
  }

  function renderLength() {
    range.value = draft.minutes;
    range.setAttribute("aria-valuetext", fmtLength(draft.minutes));
    lengthRead.textContent = fmtLength(draft.minutes);
    lessBtn.disabled = draft.minutes <= STEP_MIN;
    moreBtn.disabled = draft.minutes >= cfg.max_minutes;
    renderCoverage();
  }

  function scheduleQuote(delay = 150) {
    clearTimeout(quoteTimer);
    quoteTimer = setTimeout(fetchQuote, delay);
  }

  async function fetchQuote() {
    const seq = ++quoteSeq;
    const known = draft.songs.map((s) => s.minutes).filter(Boolean).map((m) => +m.toFixed(2));
    try {
      const q = await api.quote({
        preset: draft.preset,
        hours: (draft.minutes / 60).toFixed(4),
        clean: false,
        uploaded: draft.songs.length,
        song_minutes: draft.preset === "full" ? known : [],
      });
      if (!alive || seq !== quoteSeq) return;
      draft.quote = q;
      price.textContent = q.quote.total;
      priceNote.textContent = "the most you pay";
      error.textContent = "";
    } catch (e) {
      if (!alive || seq !== quoteSeq) return;
      draft.quote = null;
      price.textContent = "";
      priceNote.textContent = "";
      error.textContent = e.message;
    }
    renderCoverage();
  }

  // ------------------------------------------------------------ request
  function addChip(text) {
    const current = textarea.value.trim();
    textarea.value = current ? `${current.replace(/[.,;]?$/, "")}, ${text.toLowerCase()}` : text;
    draft.request = textarea.value;
    scheduleParse(0);
  }

  function scheduleParse(delay = 300) {
    clearTimeout(parseTimer);
    parseTimer = setTimeout(fetchParse, delay);
  }

  async function fetchParse() {
    try {
      const parsed = await api.parse({ text: requestText(), titles: draft.songs.map((s) => s.file.name) });
      if (!alive) return;
      readback.replaceChildren(
        ...(parsed.understood || []).map((u) => h("p.small", null, u)),
        ...(parsed.warnings || []).map((w) => h("p.error", null, w)));
    } catch {
      if (alive) readback.replaceChildren();
    }
  }

  function next() {
    if (draft.songs.length < cfg.min_files) {
      error.textContent = `Add at least ${cfg.min_files} songs. A mix blends songs together.`;
      addBtn.focus();
      return;
    }
    if (!draft.quote) {
      error.textContent = "The price is not available yet. Check your connection and try again.";
      fetchQuote();
      return;
    }
    ctx.go("#/confirm");
  }

  boot();
  return () => {
    alive = false;
    clearTimeout(quoteTimer);
    clearTimeout(parseTimer);
    if (stopWindow) stopWindow();
    document.body.removeAttribute("data-drag");
  };
}
