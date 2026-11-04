// Screenshots of every state in fake mode, at 390 and 1440 px, with checks that nothing overflows,
// tap targets are large enough and the console stays clean.
// Serve site/ on 127.0.0.1:5173, then: NODE_PATH=<folder holding playwright> node site/app/test/screens.mjs <out-dir> [only]
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const require = createRequire(process.cwd() + "/");
const { chromium } = require("playwright");
const out = process.argv[2] || "shots";
const only = process.argv[3];
mkdirSync(out, { recursive: true });
const BASE = "http://127.0.0.1:5173/app/index.html?fake";

function wav(seconds, tag) {
  const rate = 3000;
  const n = rate * seconds;
  const buf = Buffer.alloc(44 + n, 128);
  buf.write("RIFF", 0); buf.writeUInt32LE(36 + n, 4); buf.write("WAVEfmt ", 8);
  buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(rate, 24); buf.writeUInt32LE(rate, 28); buf.writeUInt16LE(1, 32); buf.writeUInt16LE(8, 34);
  buf.write("data", 36); buf.writeUInt32LE(n, 40);
  buf[44] = tag;
  return buf;
}
const FILES = [["Demo 01 (warm-up).wav", 198], ["Studio take 12.wav", 241], ["Rehearsal room mix.wav", 305], ["Home session 3.wav", 187], ["Practice loop B.wav", 222], ["Demo 04 (vocal).wav", 263]]
  .map(([name, s], i) => ({ name, mimeType: "audio/wav", buffer: wav(s, i) }));

const STATES = ["queued", "running", "analysis", "rendering", "check", "review", "stopping", "failed", "badcheck", "withdrawn", "done", "clean", "soon", "expired", "missing", "offline"];

async function audit(page, name, width, problems) {
  const r = await page.evaluate(() => {
    const out = { overflow: document.documentElement.scrollWidth - innerWidth, small: [], clipped: [] };
    const vis = (e) => { const b = e.getBoundingClientRect(); return b.width > 1 && b.height > 1 && getComputedStyle(e).visibility !== "hidden"; };
    for (const e of document.querySelectorAll("a, button, input, textarea, label.choice, label.tick")) {
      if (!vis(e) || e.closest(".vh") || e.classList.contains("vh") || e.classList.contains("skip")) continue;
      if (e.matches('input[type="radio"], input[type="checkbox"]')) continue; // inside a larger label
      if (e.matches("p a, span a, .small a, .tick a")) continue; // links in running text
      const b = e.getBoundingClientRect();
      if (b.height < 44 || b.width < 44) out.small.push(`${e.tagName} "${(e.textContent || e.getAttribute("aria-label") || "").trim().slice(0, 30)}" ${Math.round(b.width)}x${Math.round(b.height)}`);
    }
    return out;
  });
  if (r.overflow > 0) problems.push(`${name}@${width}: overflows by ${r.overflow}px`);
  for (const s of r.small) problems.push(`${name}@${width}: small target ${s}`);
}

const browser = await chromium.launch({ executablePath: process.env.PW_CHROME || undefined });
const problems = [];
const budget = [];
for (const [width, height, label, dsf] of [[390, 844, "phone", 2], [1440, 900, "desk", 1]]) {
  const context = await browser.newContext({ viewport: { width, height }, deviceScaleFactor: dsf, isMobile: width < 500, hasTouch: width < 500 });
  const page = await context.newPage();
  page.on("console", (m) => { if (m.type() === "error" && !/404|Failed to load resource/.test(m.text())) problems.push(`console: ${m.text()}`); });
  page.on("pageerror", (e) => problems.push(`pageerror: ${e.message}`));

  const shoot = async (name, full = true) => {
    if (only && !name.includes(only)) return;
    await page.waitForTimeout(350);
    if (full) await page.evaluate(() => window.scrollTo(0, 0));
    await audit(page, name, width, problems);
    await page.screenshot({ path: `${out}/${label}-${name}.png`, fullPage: full });
  };

  await page.goto(`${BASE}#/new`);
  await page.waitForSelector("#add-songs");
  await page.evaluate(() => document.fonts.ready);
  await shoot("new-empty");

  await page.setInputFiles('input[type="file"]', FILES);
  await page.waitForFunction(() => document.querySelectorAll(".song").length === 6);
  await page.waitForTimeout(400);
  await page.fill("#request", "Start high energy, end calm");
  await page.waitForTimeout(400);
  await shoot("new-songs");

  // keyboard reorder flips the running order to "keep my order"
  await page.focus(".song:nth-child(2) .grip");
  await page.keyboard.press("ArrowUp");
  const first = await page.textContent(".song:first-child .song-title");
  if (first !== "Studio take 12") problems.push(`reorder: first song is ${first}`);
  if (!(await page.isChecked('input[value="keep"]'))) problems.push("reorder did not select Keep my order");
  // press without a drag opens Up and Down
  await page.click(".song:nth-child(3) .grip");
  if (!(await page.isVisible(".song:nth-child(3) .move-bar"))) problems.push("move bar did not open");
  await shoot("new-reorder", false);
  await page.click(".song:nth-child(3) .move-bar button:nth-child(3)");

  // a real drag on the grip moves the row across its neighbours
  const dragGrip = await page.locator(".song:nth-child(1) .grip").boundingBox();
  const dropRow = await page.locator(".song:nth-child(3)").boundingBox();
  const moving = await page.textContent(".song:nth-child(1) .song-title");
  await page.mouse.move(dragGrip.x + 24, dragGrip.y + 24);
  await page.mouse.down();
  await page.mouse.move(dragGrip.x + 24, dragGrip.y + 40, { steps: 3 });
  await page.mouse.move(dragGrip.x + 24, dropRow.y + dropRow.height - 4, { steps: 12 });
  await page.mouse.up();
  if ((await page.textContent(".song:nth-child(3) .song-title")) !== moving) problems.push(`drag: ${moving} did not reach row 3`);
  // a file the engine would refuse is stopped here, with its name
  await page.setInputFiles('input[type="file"]', [{ name: "notes.txt", mimeType: "text/plain", buffer: Buffer.from("x") }]);
  if (!(await page.textContent(".part-songs > div.error")).includes("notes.txt")) problems.push("wrong file type not reported");

  await page.click(".next");
  await page.waitForSelector("#rights");
  await shoot("confirm");

  // Create mix with nothing ticked: errors, focus on the first gap
  await page.click(".next");
  const focused = await page.evaluate(() => document.activeElement.id);
  if (focused !== "name") problems.push(`first error focus is ${focused}`);
  await shoot("confirm-errors");
  await page.fill("#name", "Test Customer");
  await page.fill("#email", "customer@example.com");
  await page.check("#rights");
  await page.check("#age");
  await page.check("#terms");

  if (!only || only === "flow") {
    await page.click(".next");
    await page.waitForSelector(".lanes");
    await page.waitForTimeout(900);
    await shoot("uploading");
    await page.waitForFunction(() => location.hash.startsWith("#/mix/flow"), null, { timeout: 8000 });
    await page.waitForTimeout(3000);
    await page.waitForFunction(() => document.querySelector("h1")?.textContent === "Your mix is ready", null, { timeout: 40000 });
    await page.click(".play");
    await page.waitForTimeout(600);
    const paused = await page.evaluate(() => document.querySelector("audio").paused);
    if (paused) problems.push("player did not start");
    await page.click(".tracks tbody tr:nth-child(4) .track-btn");
    await page.waitForTimeout(400);
    const t = await page.evaluate(() => document.querySelector("audio").currentTime);
    if (Math.abs(t - 1200) > 5) problems.push(`track jump went to ${t}`);
    if (!(await page.isVisible(".tracks tbody tr:nth-child(4).is-now"))) problems.push("current song not marked");
    await page.evaluate(() => document.querySelector("audio").pause());
    await shoot("result-playing");
    await page.goto(`${BASE}#/mixes`);
    await page.waitForSelector(".mix-row");
    await page.waitForTimeout(300);
    await shoot("mixes");
  }

  for (const s of STATES) {
    if (only && !s.includes(only)) continue;
    await page.goto("about:blank");
    await page.goto(`${BASE}#/mix/${s}`);
    await page.waitForSelector("h1");
    await page.evaluate(() => document.fonts.ready);
    await shoot(`state-${s}`);
  }

  // withdraw: two steps
  if (!only) {
    await page.goto("about:blank");
    await page.goto(`${BASE}#/mix/running`);
    await page.waitForSelector(".textbtn");
    await page.click(".textbtn");
    if ((await page.textContent(".textbtn")) !== "Confirm withdrawal") problems.push("withdraw needs two steps");
    await page.click(".textbtn");
    await page.waitForFunction(() => document.querySelector("h1").textContent === "Order withdrawn");
  }

  await page.evaluate(() => localStorage.clear());
  await page.goto("about:blank");
  await page.goto(`${BASE}#/mixes`);
  await page.waitForSelector("h1");
  await shoot("mixes-empty");
  await page.goto("about:blank");
  await page.goto(`${BASE}#/signin`);
  await page.waitForSelector(".signin");
  await page.click(".signin button");
  await shoot("signin");
  await page.goto("about:blank");
  await page.goto(`${BASE}=down#/new`);
  await page.waitForSelector("h1");
  await shoot("new-offline");

  if (width === 390 && !only) {
    const sizes = await page.evaluate(() => performance.getEntriesByType("resource").filter((e) => /\.js$/.test(e.name)).map((e) => e.decodedBodySize));
    budget.push(sizes.reduce((a, b) => a + b, 0));
  }
  await context.close();
}
// The phone previews for docs/brand/site-preview: PREVIEW_DIR=<dir>.
if (process.env.PREVIEW_DIR) {
  const dir = process.env.PREVIEW_DIR;
  mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  const snap = async (name, full = false) => {
    await page.waitForTimeout(400);
    await page.screenshot({ path: `${dir}/app-${name}.png`, fullPage: full });
  };
  await page.goto(`${BASE}#/new`);
  await page.waitForSelector("#add-songs");
  await page.evaluate(() => document.fonts.ready);
  await snap("1-new-empty");
  await page.setInputFiles('input[type="file"]', FILES);
  await page.waitForFunction(() => document.querySelectorAll(".song").length === 6);
  await snap("2-new-songs");
  await page.click(".next");
  await page.waitForSelector("#rights");
  await page.fill("#name", "Test Customer");
  await page.fill("#email", "customer@example.com");
  await page.check("#rights");
  await page.check("#age");
  await page.evaluate(() => document.querySelector("#rights").scrollIntoView({ block: "start" }));
  await page.evaluate(() => window.scrollBy(0, -90));
  await snap("3-confirm");
  await page.check("#terms");
  await page.click(".next");
  await page.waitForTimeout(1100);
  await snap("4-uploading");
  for (const [name, state, full] of [["5-progress", "running", true], ["6-result", "done", false], ["8-held", "review", true], ["9-failed", "failed", true], ["10-queued", "queued", false]]) {
    await page.goto("about:blank");
    await page.goto(`${BASE}#/mix/${state}`);
    await page.waitForSelector("h1");
    await page.evaluate(() => document.fonts.ready);
    await snap(name, full);
    if (state === "done") {
      await page.evaluate(() => document.querySelector("#h-tracks").scrollIntoView({ block: "start" }));
      await page.evaluate(() => window.scrollBy(0, -20));
      await snap("7-result-tracklist");
    }
  }
  for (const [name, route] of [["11-empty", "mixes"], ["12-sign-in", "signin"]]) {
    await page.evaluate(() => localStorage.clear());
    await page.goto("about:blank");
    await page.goto(`${BASE}#/${route}`);
    await page.waitForSelector("h1");
    await snap(name);
  }
  await context.close();
}
await browser.close();
console.log(problems.length ? `PROBLEMS\n${[...new Set(problems)].join("\n")}` : "no problems");
if (budget.length) console.log("js bytes on phone:", budget[0]);
