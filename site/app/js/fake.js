// Fake engine for ?fake on localhost: the same functions as api.js, with the shapes of the real API.
// Open #/mix/<scenario> for any state: running analysis queued check review stopping failed badcheck
// withdrawn done clean soon expired missing offline. ?fake=slow slows the upload; ?fake=down breaks everything.
const NOW = () => Date.now() / 1000;
const TITLES = ["Demo 01 (warm-up)", "Studio take 12", "Rehearsal room mix", "Home session 3", "Practice loop B", "Demo 04 (vocal)",
  "تسجيل المنزل ٣", "Garage take 7", "Demo 09 (piano)", "Evening session 2", "Practice loop D", "Demo 12 (closer)"];
const BPMS = [118, 120, 122, 122, 124, 92, 96, 124, 126, 126, 128, 128];
const KEYS = ["8A", "8A", "9A", "9B", "10A", "4A", "5A", "10A", "11A", "11B", "12A", "1A"];

function err(message, status) {
  return Object.assign(new Error(message), { status });
}

function songs(n = 12) {
  return TITLES.slice(0, n).map((title, i) => ({ id: String(i + 1).padStart(2, "0"), title, status: "in_mix" }));
}

const pending = { state: "pending", progress: 0, detail: "" };
const done = { state: "done", progress: 1, detail: "" };

function job(status, stages, extra = {}) {
  const now = NOW();
  return {
    id: extra.id || "fake", status, songs: songs(), created_at: now - 1500, started_at: now - 1320, updated_at: now - 12,
    preset: "dj", preset_label: "DJ mix", queue_position: null, retention_hours: 48,
    stages: { upload: { state: "done", progress: 1, detail: "12 song(s) received" }, stems: pending, analysis: pending, planning: pending, rendering: pending, ...stages },
    invoice: invoice({}),
    ...extra,
  };
}

function invoice(extra) {
  return { number: "SB-2026-000123", issued_at: NOW(), total_usd: "75.00", quoted_total_usd: "75.00", billing: "quoted", requested_length: "1 h 30 min", delivered_length: null, currency: "USD", status: "unpaid", status_note: "Unpaid: online payment is not on yet", html_url: "#", ...extra };
}

function result(extra = {}) {
  let start = 0;
  const tracklist = TITLES.map((title, i) => {
    const row = { position: i + 1, id: String(i + 1).padStart(2, "0"), title, start_s: start, start: clock(start), solo_from_s: start, bpm: BPMS[i], key: KEYS[i] };
    start += 340 + (i % 4) * 60;
    return row;
  });
  return { duration_s: 5283, duration: clock(5283), tracklist, transitions: [], download_url: "/mix.mp3", transition_notes: [], skipped: [], ...extra };
}

function clock(s) {
  const hh = Math.floor(s / 3600);
  const mm = Math.floor((s % 3600) / 60);
  const ss = String(Math.floor(s % 60)).padStart(2, "0");
  return hh ? `${hh}:${String(mm).padStart(2, "0")}:${ss}` : `${mm}:${ss}`;
}

const TEMPO_NOTE = "“Practice loop B” and “Demo 04 (vocal)” are too far apart in tempo to blend (124 -> 92 BPM), so at 34:20 the first song echoes out and the next one drops in cleanly on the beat: a tempo change, the way DJs switch tempo.";
const BRIDGE_NOTE = "“Home session 3” hands over to “Practice loop B” through a short generated instrumental bridge at 28:40.";
const SHORT_NOTE = "The mix is 1:28:03 long, shorter than the requested 90 minutes: every usable song is in it. Upload ≈1 more songs for a longer mix.";

const SCENARIOS = {
  queued: () => job("queued", {}, { queue_position: 2, created_at: NOW() - 200, started_at: null }),
  running: () => job("running", { stems: { state: "running", progress: 5 / 12, detail: "song 6 of 12: Demo 04 (vocal)" } }),
  analysis: () => job("running", { stems: done, analysis: { state: "running", progress: 7 / 12, detail: "song 8 of 12: Garage take 7" } }),
  rendering: () => job("running", { stems: done, analysis: done, planning: { ...done, detail: "12 songs, ≈90 min" }, rendering: { state: "running", progress: 0.6, detail: "prepared 8 of 12 songs" } }),
  check: () => job("running", { stems: done, analysis: done, planning: done, rendering: { state: "running", progress: 0.92, detail: "checking the mix" } }),
  review: () => job("review", { stems: done, analysis: done, planning: done, rendering: done }, {
    review_requested_at: NOW() - 3000,
    quality: { status: "in_review", headline: "Quality review", summary: "Our automatic listening check flagged parts of this mix, so a member of our team is reviewing it before it is delivered. This page updates when it is ready.", notes: [] },
  }),
  stopping: () => job("running", { stems: { state: "running", progress: 0.5, detail: "song 7 of 12: تسجيل المنزل ٣" } }, { stop: { message: "x" }, withdrawn_at: NOW() }),
  failed: () => job("failed", { stems: done, analysis: { state: "failed", progress: 0.25, detail: "song 4 of 12: Home session 3" } }, {
    error: "Too few usable songs after checking the files: a mix needs at least 2.",
    expires_at: NOW() + 47 * 3600,
    songs: songs().map((s, i) => (i > 1 ? s : { ...s, status: "refused", error: i ? "the song has no chorus we can find" : "could not read the audio" })),
    invoice: invoice({ status: "void", status_note: "Void: the mix could not be made" }),
  }),
  badcheck: () => job("failed", { stems: done, analysis: done, planning: done, rendering: { state: "failed", progress: 0.92, detail: "checking the mix" } }, {
    error: "RuntimeError: engine exited unexpectedly",
    expires_at: NOW() + 47 * 3600,
    invoice: invoice({ status: "void", status_note: "Void: the mix could not be made" }),
  }),
  withdrawn: () => job("failed", { stems: { state: "failed", progress: 0.5, detail: "" } }, {
    withdrawn_at: NOW() - 30, error: "You withdrew this order. Nothing is owed for it.", expires_at: NOW() + 47 * 3600,
    invoice: invoice({ status: "void", status_note: "Void: the order was withdrawn" }),
  }),
  done: (extra) => job("done", { stems: done, analysis: done, planning: done, rendering: done }, {
    finished_at: NOW() - 900,
    expires_at: NOW() + 47 * 3600 + 12 * 60,
    invoice: invoice({ billing: "final", total_usd: "73.33", delivered_length: "1 h 28 min", status_note: "Unpaid: online payment is not on yet" }),
    quality: {
      status: "checked", headline: "Good", rating: 7.6, out_of: 10,
      summary: "Our automatic listening check passed this mix and noted a few moments a careful listener may hear.",
      notes: ["Around 41:12: two songs' vocals or basslines overlap for a moment."],
      method: "Checked automatically by our listening software; the rating is an estimate, not a human listening test.",
    },
    result: result({ transition_notes: [TEMPO_NOTE, BRIDGE_NOTE], note: `${SHORT_NOTE} ${TEMPO_NOTE} ${BRIDGE_NOTE}` }),
    ...extra,
  }),
  clean: () => SCENARIOS.done({ quality: { status: "checked", headline: "Excellent", rating: 9.4, out_of: 10, summary: "Our automatic listening check found no noticeable problems in the blends.", notes: [], method: "" }, result: result() }),
  soon: () => SCENARIOS.done({ expires_at: NOW() + 94 * 60 }),
  expired: () => ({ id: "expired", status: "done", created_at: NOW() - 300000, finished_at: NOW() - 200000, expires_at: NOW() - 3000, expired: true, audio_deleted: true, retention_hours: 48, invoice: invoice({ billing: "final", total_usd: "73.33", delivered_length: "1 h 28 min" }) }),
};

const CONFIG = {
  allowed_extensions: [".mp3", ".wav", ".m4a", ".flac"], max_file_mb: 100, max_total_mb: 4000, max_files: 150, min_files: 2, min_minutes: 1, max_minutes: 360, max_song_minutes: 15,
  presets: [
    { id: "dj", label: "DJ mix", description: "Trimmed songs: each song hands over to the next after its 2nd chorus." },
    { id: "full", label: "Full songs", description: "Every song plays in full, joined through generated 8-bar intros and outros." },
  ],
  clean_available: false,
  pricing: { currency: "USD", mix_usd_per_hour: "50.00" },
  song_estimate: { dj_avg_minutes: 2.2, full_avg_minutes: 3.5 },
  retention_hours: 48,
  rights_statement: "For every file in this job, I own or hold licences for all rights needed for it to be copied, separated, altered and combined on my instructions by this service, and for my planned use of the mix, in both the recording and the composition. Buying or downloading a song does not by itself give me these rights.",
  age_statement: "I confirm that I am 18 or older, or the age of majority where I live if that is higher.",
};

function lengthText(m) {
  const hh = Math.floor(m / 60);
  return hh ? (m % 60 ? `${hh} h ${m % 60} min` : `${hh} h`) : `${m} min`;
}

export function fake(query) {
  const mode = query.get("fake");
  const down = mode === "down";
  const fail = () => { if (down) throw err("Can’t reach Sonobolt. Check your connection and try again.", 0); };
  const flows = new Map();
  const withdrawn = new Set();
  let silence = null;

  // A created job walks through every stage in about 25 seconds.
  function flowJob(id) {
    const t = (Date.now() - flows.get(id)) / 1000;
    const stage = (start, length) => (t < start ? pending : t >= start + length ? done : { state: "running", progress: (t - start) / length, detail: `song ${Math.min(12, Math.floor((t - start) / length * 12) + 1)} of 12: ${TITLES[Math.min(11, Math.floor((t - start) / length * 12))]}` });
    if (t > 26) return { ...SCENARIOS.done(), id };
    const rendering = t < 18 ? pending : t >= 23 ? { state: "running", progress: 0.92, detail: "checking the mix" } : { state: "running", progress: (t - 18) / 5 * 0.9, detail: `prepared ${Math.floor((t - 18) / 5 * 12)} of 12 songs` };
    return job("running", { stems: stage(1, 8), analysis: stage(9, 7), planning: stage(16, 2), rendering }, { id, created_at: flows.get(id) / 1000, started_at: flows.get(id) / 1000 });
  }

  return {
    validId: (id) => /^[\w-]+$/.test(id),
    async config() { fail(); return CONFIG; },
    async quote({ preset, hours, uploaded }) {
      fail();
      const minutes = Math.round(hours * 60);
      const per = preset === "dj" ? 2.2 : 3.5;
      const needed = Math.max(2, Math.ceil(minutes / per));
      const covered = per * uploaded;
      const more = Math.max(Math.ceil(Math.max(0, minutes - covered) / per), uploaded < 2 ? 2 - uploaded : 0);
      const total = ((minutes * 50) / 60).toFixed(2);
      return {
        quote: { preset, preset_label: preset === "dj" ? "DJ mix" : "Full songs", minutes, hours: minutes / 60, length: lengthText(minutes), total_usd: total, total: `US$${total}`, lines: [] },
        estimate: { needed, uploaded, more, enough: more === 0, per_song_minutes: per, method: "" },
      };
    },
    async parse({ text }) {
      fail();
      const t = text.toLowerCase();
      const understood = [];
      if (t.includes("keep my order")) understood.push("Energy shape: keep the upload order.");
      if (t.includes("peak")) understood.push("Energy shape: energy builds to a peak near the end, then one song to come down.");
      if (t.includes("calm")) understood.push("Energy shape: open with a high-energy song, build up to a peak, then bring it down to a calm ending.");
      if (!understood.length) understood.push(text ? "Default: energy builds up (calm start, strongest songs last)." : "Default: energy builds up (calm start, strongest songs last).");
      return { understood, warnings: [] };
    },
    async job(id) {
      fail();
      if (id === "offline") throw err("Can’t reach Sonobolt. Check your connection and try again.", 0);
      if (withdrawn.has(id)) return { ...SCENARIOS.withdrawn(), id };
      if (flows.has(id)) return flowJob(id);
      if (!SCENARIOS[id]) throw err("No such mix.", 404);
      return { ...SCENARIOS[id](), id };
    },
    async withdraw(id) {
      withdrawn.add(id);
      return { ...SCENARIOS.withdrawn(), id };
    },
    createJob(form, onProgress) {
      let abort = () => {};
      const total = form.getAll("files").reduce((a, f) => a + f.size, 0) || 1;
      const ms = mode === "slow" ? 60000 : 2500;
      const done_ = new Promise((resolve, reject) => {
        const started = Date.now();
        const timer = setInterval(() => {
          const share = Math.min(1, (Date.now() - started) / ms);
          onProgress(total * share, total);
          if (share >= 1) {
            clearInterval(timer);
            const id = `flow-${started}`;
            flows.set(id, Date.now());
            resolve({ id, job: { id } });
          }
        }, 150);
        abort = () => { clearInterval(timer); reject(err("Upload cancelled.", -1)); };
      });
      return { done: done_, abort: () => abort() };
    },
    // Silence the length of the fake mix, so the player can be tried out.
    mixUrl(res) {
      if (!silence) {
        const rate = 3000;
        const n = Math.round(res.duration_s * rate);
        const head = new DataView(new ArrayBuffer(44));
        const text = (at, s) => [...s].forEach((c, i) => head.setUint8(at + i, c.charCodeAt(0)));
        text(0, "RIFF"); head.setUint32(4, 36 + n, true); text(8, "WAVEfmt ");
        head.setUint32(16, 16, true); head.setUint16(20, 1, true); head.setUint16(22, 1, true);
        head.setUint32(24, rate, true); head.setUint32(28, rate, true); head.setUint16(32, 1, true); head.setUint16(34, 8, true);
        text(36, "data"); head.setUint32(40, n, true);
        silence = URL.createObjectURL(new Blob([head.buffer, new Uint8Array(n).fill(128)], { type: "audio/wav" }));
      }
      return silence;
    },
    downloadUrl: () => "#",
    invoiceUrl: () => "about:blank",
    legalUrl: () => "about:blank",
  };
}
