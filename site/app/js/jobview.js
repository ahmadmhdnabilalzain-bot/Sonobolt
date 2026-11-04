// What a job from GET /api/jobs/{id} means for the customer. Pure: no DOM and no network, so a native
// app can port this file line for line and show the same states.

const CELL_CAP = 32;
const RENDER_END = 0.92; // jobs.py moves "rendering" to 0.92 when the engine's check starts

export const LANES = [
  { key: "upload", label: "Upload", perSong: true, what: "Your songs have reached our server." },
  { key: "stems", label: "Separating", perSong: true, what: "Splitting each song into vocals, drums, bass and the other parts." },
  { key: "analysis", label: "Analysing", perSong: true, what: "Finding the beats, key, energy and structure of each song." },
  { key: "planning", label: "Planning", what: "Setting the running order and where each song hands over to the next." },
  { key: "rendering", label: "Rendering", what: "Building the mix, one transition at a time." },
  { key: "check", label: "Checking", what: "The engine listens to the finished mix. This is software, not a person.", single: true },
];

function clamp01(x) {
  return Math.min(1, Math.max(0, Number(x) || 0));
}

// The engine reports its check inside the "rendering" stage. A future "check" stage is used as is.
function stageOf(job, key) {
  const stages = job.stages || {};
  const r = stages.rendering || {};
  const checking = !stages.check && r.detail === "checking the mix";
  if (key === "rendering") {
    if (checking) return { state: "done", progress: 1, detail: "" };
    return { state: r.state || "pending", progress: r.state === "done" ? 1 : clamp01((r.progress || 0) / RENDER_END), detail: r.detail || "" };
  }
  if (key === "check") {
    if (stages.check) return stages.check;
    if (job.status === "review") return { state: "held", progress: 1, detail: "" };
    if (checking) return { state: r.state === "failed" ? "failed" : "running", progress: 0, detail: "" };
    return { state: r.state === "done" ? "done" : "pending", progress: r.state === "done" ? 1 : 0, detail: "" };
  }
  return stages[key] || { state: "pending", progress: 0, detail: "" };
}

function capitalise(s) {
  return s ? s[0].toUpperCase() + s.slice(1) : "";
}

export function viewLanes(job) {
  const songs = (job.songs || []).length || 1;
  return LANES.map((def) => {
    const st = stageOf(job, def.key);
    const state = st.state || "pending";
    const progress = state === "done" ? 1 : clamp01(st.progress);
    const count = def.single ? 1 : Math.min(songs, CELL_CAP);
    const lit = state === "done" ? count : def.single ? 0 : Math.floor(progress * count + 1e-6);
    const doneSongs = Math.floor(progress * songs + 1e-6);
    let tally = "";
    if (state === "done") tally = "Done";
    else if (state === "failed") tally = "Stopped";
    else if (state === "held") tally = "Held";
    else if (state === "running") tally = def.perSong ? `${doneSongs} of ${songs}` : "Running";
    return { ...def, state, count, lit, tally, progress, detail: capitalise(st.detail || "") };
  });
}

export function viewJob(job) {
  if (job.expired) return { phase: "expired", headline: "This mix has been deleted" };
  const lanes = viewLanes(job);
  const active = lanes.find((l) => l.state === "running") || lanes.find((l) => l.state === "pending") || lanes[lanes.length - 1];
  const base = { lanes, active, canWithdraw: false, headline: "", sub: "" };
  switch (job.status) {
    case "done":
      return { ...base, phase: "done", headline: "Your mix is ready" };
    case "failed":
      return job.withdrawn_at
        ? { ...base, phase: "withdrawn", headline: "Order withdrawn" }
        : { ...base, phase: "failed", headline: "This mix could not be made" };
    case "review":
      return { ...base, phase: "review", headline: "Held for review", canWithdraw: true };
    case "queued": {
      const n = job.queue_position;
      const sub = n ? `${n} ${n === 1 ? "mix" : "mixes"} ahead of yours.` : "Your mix is next.";
      return { ...base, phase: "queued", headline: "In the queue", sub, canWithdraw: !job.stop };
    }
    default:
      if (job.stop) return { ...base, phase: "stopping", headline: "Stopping your order", sub: "The engine stops at the end of the current step." };
      return { ...base, phase: "running", headline: active.label, sub: active.detail || active.what, canWithdraw: true };
  }
}

// The sentence read out when the stage or the song count changes.
export function announcement(view) {
  const tally = view.active && view.active.state === "running" && view.active.perSong ? `${view.active.tally} songs` : "";
  return [view.headline, view.sub, tally].filter(Boolean).join(". ");
}

// A failure message is shown as it comes only when it is written for customers.
export function safeError(message) {
  const m = String(message || "").trim();
  if (!m || /^[A-Za-z_.]*(Error|Exception|Timeout\w*|Interrupt)\b\s*:?/.test(m) || /Traceback|File "/.test(m)) {
    return "Something went wrong on our side while making this mix.";
  }
  return m;
}

// Plain-language notes for the result screen, each said once. result.note repeats transition_notes
// and can add a line about the mix being short.
export function resultNotes(result) {
  const scrub = (s) => s.replace(/:\s*renderer:.*$/s, ": it could not be used.");
  const notes = (result.transition_notes || []).map(scrub);
  let rest = result.note || "";
  for (const n of result.transition_notes || []) rest = rest.replace(n, "");
  rest = rest.replace(/\s+/g, " ").trim();
  if (rest) notes.unshift(rest);
  for (const s of result.skipped || []) {
    if (!s.reason) notes.push(`“${s.title}” was not needed to reach this length.`);
  }
  return notes;
}

// The check is worth showing only when it tells the customer something: a moment to listen for,
// a person's approval, or that no check ran. A clean pass adds nothing.
export function qualityToShow(q) {
  if (!q) return null;
  return q.status !== "checked" || (q.notes && q.notes.length) ? q : null;
}

export function fmtClock(seconds) {
  const s = Math.max(0, Math.round(seconds || 0));
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = String(s % 60).padStart(2, "0");
  return hh ? `${hh}:${String(mm).padStart(2, "0")}:${ss}` : `${mm}:${ss}`;
}

export function fmtSpan(seconds) {
  const m = Math.floor(Math.max(0, seconds) / 60);
  if (m < 1) return "under a minute";
  const hh = Math.floor(m / 60);
  return hh ? `${hh} h ${m % 60} min` : `${m} min`;
}

export function fmtLength(minutes) {
  const m = Math.round(minutes);
  const hh = Math.floor(m / 60);
  if (!hh) return `${m} min`;
  return m % 60 ? `${hh} h ${m % 60} min` : `${hh} h`;
}

export function fmtSize(bytes) {
  if (bytes >= 1e9) return `${(bytes / 1e9).toFixed(2)} GB`;
  if (bytes >= 1e6) return `${(bytes / 1e6).toFixed(1)} MB`;
  return `${Math.max(1, Math.round(bytes / 1e3))} KB`;
}

export function titleOf(name) {
  return name.replace(/\.[^.]+$/, "").replace(/_/g, " ").replace(/^\s*\d{1,3}\s*[.\-)_:]\s*/, "").trim() || name;
}

export const validEmail = (s) => /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/.test(s);

export function fmtWhen(ts) {
  return new Date(ts * 1000).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}
