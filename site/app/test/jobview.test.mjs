// Run from site/app: node --test test/
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { qualityToShow, resultNotes, safeError, viewJob, viewLanes } from "../js/jobview.js";

const base = { songs: [{}, {}, {}, {}], stages: { upload: { state: "done", progress: 1 }, stems: { state: "done", progress: 1 }, analysis: { state: "done", progress: 1 }, planning: { state: "done", progress: 1 } } };
const lane = (lanes, key) => lanes.find((l) => l.key === key);

test("rendering stays its own lane until the engine's check starts", () => {
  const job = { ...base, status: "running", stages: { ...base.stages, rendering: { state: "running", progress: 0.46, detail: "prepared 2 of 4 songs" } } };
  const lanes = viewLanes(job);
  assert.equal(lane(lanes, "rendering").state, "running");
  assert.equal(lane(lanes, "rendering").lit, 2);
  assert.equal(lane(lanes, "check").state, "pending");
  assert.equal(viewJob(job).headline, "Rendering");
});

test("the check is shown as its own stage, with no invented progress", () => {
  const job = { ...base, status: "running", stages: { ...base.stages, rendering: { state: "running", progress: 0.92, detail: "checking the mix" } } };
  const lanes = viewLanes(job);
  assert.equal(lane(lanes, "rendering").state, "done");
  assert.equal(lane(lanes, "check").state, "running");
  assert.equal(lane(lanes, "check").lit, 0);
  assert.equal(viewJob(job).headline, "Checking");
});

test("a failure during the check lands on the check lane", () => {
  const job = { ...base, status: "failed", stages: { ...base.stages, rendering: { state: "failed", progress: 0.92, detail: "checking the mix" } } };
  assert.equal(lane(viewLanes(job), "check").state, "failed");
  assert.equal(viewJob(job).phase, "failed");
});

test("a held mix can still be withdrawn, a delivered one cannot", () => {
  const stages = { ...base.stages, rendering: { state: "done", progress: 1 } };
  const held = viewJob({ ...base, status: "review", stages });
  assert.equal(held.phase, "review");
  assert.equal(held.canWithdraw, true);
  assert.equal(lane(held.lanes, "check").state, "held");
  assert.equal(viewJob({ ...base, status: "done", stages }).canWithdraw, false);
});

test("expired links show only the expired state", () => {
  assert.equal(viewJob({ status: "done", expired: true }).phase, "expired");
});

test("withdrawn is told apart from failed", () => {
  assert.equal(viewJob({ ...base, status: "failed", withdrawn_at: 1 }).phase, "withdrawn");
});

test("a long job does not draw more than 32 cells, and keeps the true count in words", () => {
  const job = { songs: new Array(150).fill({}), status: "running", stages: { upload: { state: "done", progress: 1 }, stems: { state: "running", progress: 0.5 } } };
  const stems = lane(viewLanes(job), "stems");
  assert.equal(stems.count, 32);
  assert.equal(stems.lit, 16);
  assert.equal(stems.tally, "75 of 150");
});

test("internal errors never reach the customer", () => {
  assert.match(safeError("RuntimeError: engine exited"), /on our side/);
  assert.match(safeError("subprocess.TimeoutExpired: ffmpeg"), /on our side/);
  assert.equal(safeError("Add at least 2 songs."), "Add at least 2 songs.");
});

test("notes appear once, internal renderer text is scrubbed", () => {
  const tempo = "\"A\" and \"B\" are too far apart in tempo to blend.";
  const left = "\"C\" is not in the mix: renderer: 03→04 bad grid at frame 88.";
  const notes = resultNotes({ note: `The mix is short. ${tempo} ${left}`, transition_notes: [tempo, left], skipped: [{ title: "D", reason: null }, { title: "C", reason: "renderer: x" }] });
  assert.deepEqual(notes, ["The mix is short.", tempo, "\"C\" is not in the mix: it could not be used.", "“D” was not needed to reach this length."]);
});

test("a clean pass from the check is not shown", () => {
  assert.equal(qualityToShow({ status: "checked", notes: [] }), null);
  assert.ok(qualityToShow({ status: "checked", notes: ["Around 1:00: x."] }));
  assert.ok(qualityToShow({ status: "not_checked", notes: [] }));
  assert.ok(qualityToShow({ status: "approved", notes: [] }));
});

test("tokens.css still matches the brand kit", () => {
  const vars = (s) => s.replace(/@font-face[^}]*}/g, "").replace(/\/\*.*?\*\//gs, "").trim();
  const kit = readFileSync(new URL("../../../docs/brand/kit/tokens.css", import.meta.url), "utf8");
  const ours = readFileSync(new URL("../tokens.css", import.meta.url), "utf8");
  assert.equal(vars(ours), vars(kit));
});

test("all JavaScript together stays under 100 KB", () => {
  const dir = new URL("../js", import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1");
  const size = (d) => readdirSync(d).reduce((a, f) => {
    const p = join(d, f);
    return a + (statSync(p).isDirectory() ? size(p) : statSync(p).size);
  }, 0);
  assert.ok(size(dir) < 100 * 1024, `${size(dir)} bytes`);
});
