// The finished mix: player, download, expiry, notes, tracklist, invoice.
import { h, icon, ICONS, cells } from "../dom.js";
import { fmtClock, fmtSpan, qualityToShow, resultNotes } from "../jobview.js";
import { invoiceBlock, leaveBlock, linkButton, whenText } from "./parts.js";

const SOON_S = 2 * 3600;

export function renderResult(root, job, ctx, refresh) {
  const { api } = ctx;
  const r = job.result;
  const tracks = r.tracklist || [];
  const duration = r.duration_s || 0;
  // A song's span runs to the start of the next one, so the segments cover the whole mix.
  const starts = tracks.map((t) => t.start_s || 0);
  const spans = tracks.map((t, i) => Math.max(1, (i + 1 < tracks.length ? starts[i + 1] : duration) - starts[i]));
  const songAt = (time) => {
    let k = 0;
    while (k + 1 < starts.length && starts[k + 1] <= time + 0.01) k += 1;
    return k;
  };

  // ------------------------------------------------------------ player
  const audio = h("audio", { preload: "metadata", src: api.mixUrl(r) });
  const playIcon = h("span.play-icon", null, icon(ICONS.play, 28));
  const playBtn = h("button.play", { type: "button", "aria-label": "Play", onclick: () => toggle() }, playIcon);
  const nowTitle = h("p.now-title", { dir: "auto" }, tracks[0] ? tracks[0].title : "");
  const timeRead = h("p.time-read.num", null, `0:00 / ${fmtClock(duration)}`);
  const segs = h("div.cells.seek-cells", { "aria-hidden": "true" }, cells(spans.length, 0, { flex: spans }));
  const seek = h("input.seek", {
    type: "range", min: 0, max: Math.max(1, Math.round(duration)), step: 1, value: 0, "aria-label": "Position in the mix",
    oninput: () => { audio.currentTime = +seek.value; paintTime(+seek.value); },
  });
  const playError = h("p.error", { role: "alert" });

  const toggle = () => {
    if (audio.paused) audio.play().catch(() => { playError.textContent = "This browser could not start playback. The download still works."; });
    else audio.pause();
  };
  const jump = (k) => {
    audio.currentTime = starts[Math.max(0, Math.min(k, starts.length - 1))] || 0;
    paintTime(audio.currentTime);
    if (audio.paused) toggle();
  };

  let lastSong = -1;
  function paintTime(now) {
    const k = songAt(now);
    timeRead.textContent = `${fmtClock(now)} / ${fmtClock(duration)}`;
    seek.value = Math.round(now);
    const cellNodes = segs.children;
    for (let i = 0; i < cellNodes.length; i += 1) {
      const c = cellNodes[i];
      c.className = i < k ? "cell on" : i === k ? "cell partial" : "cell";
    }
    if (cellNodes[k]) cellNodes[k].style.setProperty("--p", `${Math.min(100, ((now - starts[k]) / spans[k]) * 100)}%`);
    if (k !== lastSong) {
      lastSong = k;
      if (tracks[k]) {
        nowTitle.textContent = tracks[k].title;
        seek.setAttribute("aria-valuetext", `${fmtClock(now)}, song ${k + 1} of ${tracks.length}: ${tracks[k].title}`);
        if ("mediaSession" in navigator) navigator.mediaSession.metadata = new MediaMetadata({ title: tracks[k].title, artist: "Sonobolt mix" });
      }
      for (const row of table.querySelectorAll("tbody tr")) {
        const on = +row.dataset.k === k;
        row.classList.toggle("is-now", on);
        if (on) row.setAttribute("aria-current", "true");
        else row.removeAttribute("aria-current");
      }
    }
  }

  audio.addEventListener("timeupdate", () => paintTime(audio.currentTime));
  audio.addEventListener("play", () => {
    playIcon.replaceChildren(icon(ICONS.pause, 28));
    playBtn.setAttribute("aria-label", "Pause");
    playError.textContent = "";
  });
  audio.addEventListener("pause", () => {
    playIcon.replaceChildren(icon(ICONS.play, 28));
    playBtn.setAttribute("aria-label", "Play");
  });
  audio.addEventListener("error", () => {
    playError.textContent = "The mix could not be loaded for playback. Check your connection, or try the download.";
  });
  if ("mediaSession" in navigator) {
    navigator.mediaSession.setActionHandler("previoustrack", () => jump(lastSong - 1));
    navigator.mediaSession.setActionHandler("nexttrack", () => jump(lastSong + 1));
  }

  // ------------------------------------------------------------ tracklist
  const table = h("table.tracks", null,
    h("caption.vh", null, "Tracklist. Choose a song to play from its start."),
    h("thead", null, h("tr", null,
      h("th", { scope: "col", class: "col-pos" }, h("span.vh", null, "Position")),
      h("th", { scope: "col" }, "Song"),
      h("th.num", { scope: "col", class: "col-tag" }, "BPM"),
      h("th.num", { scope: "col", class: "col-tag" }, "Key"))),
    h("tbody", null, tracks.map((t, i) => h("tr", { "data-k": i },
      h("td.pos.num", { class: "col-pos" }, h("span", null, String(t.position).padStart(2, "0"))),
      h("td", null,
        h("button.track-btn", { type: "button", onclick: () => jump(i), "aria-label": `Play ${t.title}, from ${t.start}` },
          h("span.track-title", { dir: "auto" }, t.title),
          h("span.track-meta.num", null, t.start))),
      h("td.num", { class: "col-tag" }, t.bpm != null ? String(Math.round(t.bpm)) : "–"),
      h("td.num", { class: "col-tag" }, t.key || "–")))));

  // ------------------------------------------------------------ expiry
  const expiry = h("p.expiry-read.num");
  const paintExpiry = () => {
    const left = (job.expires_at || 0) - Date.now() / 1000;
    if (left <= 0) {
      refresh();
      return;
    }
    expiry.textContent = fmtSpan(left);
    expiry.classList.toggle("soon", left < SOON_S);
  };
  paintExpiry();
  const expiryTimer = setInterval(paintExpiry, 30000);

  // ------------------------------------------------------------ notes and the engine's check
  const notes = resultNotes(r);
  const q = qualityToShow(job.quality);
  const notesBlock = notes.length || q ? h("section.block.o3", { "aria-label": "About this mix" },
    h("h2.sub", null, "About this mix"),
    notes.length ? h("ul.notes", null, notes.map((n) => h("li", { dir: "auto" }, n))) : null,
    q ? [
      h("p", null, q.summary),
      q.notes && q.notes.length ? h("ul.notes", null, q.notes.map((n) => h("li", null, n))) : null,
      q.method ? h("p.small", null, q.method) : null,
    ] : null) : null;

  root.append(h("div.screen-result", null,
    h("h1.title", null, "Your mix is ready"),
    h("p.lede", null, h("span.num", null, r.duration), `, ${tracks.length} ${tracks.length === 1 ? "song" : "songs"}, ${job.preset_label || "DJ mix"}.`),
    h("div.columns", null,
      h("div.col-main.contents",
        h("section.player.o1", { "aria-label": "Player" },
          audio,
          h("div.player-read", null, nowTitle, timeRead),
          h("div.seek-wrap", null, segs, seek),
          h("div.player-controls", null,
            h("button.icon-btn", { type: "button", "aria-label": "Previous song", onclick: () => jump(lastSong - 1) }, icon(ICONS.prev)),
            playBtn,
            h("button.icon-btn", { type: "button", "aria-label": "Next song", onclick: () => jump(lastSong + 1) }, icon(ICONS.next))),
          playError),
        h("section.block.get.o2", { "aria-label": "Download" },
          linkButton("Download MP3", api.downloadUrl(r), "primary", { download: "" }),
          h("div.expiry", null,
            h("span.small", null, "Deleted in"),
            expiry,
            h("span.small", null, `on ${whenText(job.expires_at)}. Download it in time: we keep no other copy and cannot restore it.`))),
        h("section.block.o4", { "aria-labelledby": "h-tracks" },
          h("h2.sub", { id: "h-tracks" }, "Tracklist"),
          table,
          h("p.small", null, "BPM and key are the engine’s estimates and can be off, most of all for live or free-tempo recordings. Key uses Camelot notation."))),
      h("div.col-side.contents",
        notesBlock,
        invoiceBlock(job.invoice, api),
        leaveBlock(job.id, ctx, { heading: "Your private link", text: "Open this mix again on any device until it is deleted." }),
        h("div.actions.o7", null, linkButton("Make another mix", "#/new", "secondary"))))));
  paintTime(0);

  return () => {
    clearInterval(expiryTimer);
    audio.pause();
    audio.removeAttribute("src");
    audio.load();
    if ("mediaSession" in navigator) {
      navigator.mediaSession.setActionHandler("previoustrack", null);
      navigator.mediaSession.setActionHandler("nexttrack", null);
    }
  };
}
