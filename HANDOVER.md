# Sonobolt (code name DJAI): handover

**1 January 2027: start with "Latest results" below, then `docs/PRODUCER-MISSING.md` (the board of the producer), `docs/SONG-CHECK.md` (the intros) and the builders' notes `docs/handover/20270101-*.md`. PR #518 of 29 December is settled: its repairs reached `main` with #521.**

> **Latest: read [`docs/handover/2026-12-29.md`](docs/handover/2026-12-29.md) first: the owner moved to another account that day, and it holds the state, every song and the next commands. Then [`docs/handover/2026-12-28.md`](docs/handover/2026-12-28.md), [`docs/handover/2026-12-27.md`](docs/handover/2026-12-27.md), [`docs/handover/2026-12-22.md`](docs/handover/2026-12-22.md)**, **then the conversation in [`docs/handover/CHAT-20261221.md`](docs/handover/CHAT-20261221.md)**. Sections 3 to 6 and 9 below date from November; where they differ, the new file is right. Older: `docs/handover/2026-12-04-intros.md`, `2026-11-16.md`, `2026-11-10-evening.md`.


Written 5 November 2026. This file is the entry point and the source of truth for where the work stands (DJAI-187). It replaces `CLAUDE_HANDOVER_20261016.md` and `CLAUDE_HANDOVER_20261104.md`, now in `docs/archive/`. A cloud session, a local session or a new developer should be able to carry on from here. Facts below were checked against `main` and GitHub on 5 November; anything not checked says so.

## 1. What the product is

Sonobolt is a service that turns a customer's songs into one DJ-style mix. The customer uploads songs (files or a zip), picks the length, and gets a single audio file by an emailed link that works for 24 hours. Price AED 100 an hour, 8 hours at most, one file (DJAI-137, 138). Launch is in the United Arab Emirates first (DJAI-176). Founder and DJ: Ahmad Al Zain, on stage DJ Zaino. Operator: quotesdone technologies, Dubai. Customer songs and stems are deleted when the mix is ready (DJAI-157). The code name is DJAI; the product name Sonobolt was chosen on 4 Nov 2026 and is final (DJAI-121).

The engine (`src/djai/lean/`) reads each song (beats, key, structure, words, stems), plans the order and each join with written reasons, renders once, and a critic checks the result. The web app (`src/djai/lean/web/`) runs the jobs. The website is static (`site-v3/`).

## 2. Read first, in this order

1. `AGENTS.md`: the project rules (PRs only, green CI, independent review, no audio in Git).
2. `docs/OWNER-WORKING-RULES.md`: how the owner wants to work. His ear outranks every score.
3. `docs/CHECKLIST.md`: every owner instruction and its state. `docs/USER-REQUIREMENTS-LEDGER.md`: his words, by DJAI number.
4. `docs/ENGINE-PLAN.md`: the six layers and the build order. `docs/PROGRESS.md`: dated evidence (long; read the 5 November sections at the end).
5. `docs/SETUP.md`: new machine, from zero, and every address of a file that is not in Git.
6. `docs/GPU-TEST.md`: the RunPod measurements. `docs/legal/`: terms, privacy, copyright, checklist of blanks.
7. `docs/brand/SITE-V3-CONCEPTS.md` and `docs/brand/SITE-V3-BRIEF.md`: the website.

## 3. Current state by area

"Verified" means a test or a measurement was run. Nobody has listened to a mix made by the current engine; the critic score is a machine's opinion (DJAI-089, 152).

| Area | State | Verified | Not verified |
|---|---|---|---|
| Mix engine (`mix/`, `chooser`, `rules`, `predict`, `setplan`) | Engine plan integrated into one path: song object, rulebook, set reasoning, dry-run prediction, harmony and word links, one render per mix (`docs/PROGRESS.md`, "Engine plan integrated"). | Lean suite 1,874 tests passed at b204ebe (locally); CI `test` required on every merge. Scenario tests prove decisions, not sound. | Sound. The 9-join render `integrated2_new10` scored 4.2, verdict revise (worst joins 33 to 38 and 35 to 33, still rubbing). The second chooser round is unmerged (section 6). |
| Critic and ears | Built; holds a mix for review on any blocking finding. | 10-song set once scored 9.4 with 0 blocking (older engine). | The owner called a 9.4-pass join horrible: the score is not quality. Chorus finding right on 19 of 28 unseen-song runs. Hook found on 15 of 20. |
| Stems | Our own splitter only: Mega53 (`splitter.py`, `splitter_service/`), for the command line and the web app. The other separators' code is gone (28 Dec 2026; last commit with it `cdbf8e9b`). | 28 Dec 2026, four full songs on one 24 GB card: see "Latest results". | Listening not accepted yet. CPU time of Mega53 alone not measured. Weights' licence risk accepted by the owner, notice kept in `third_party/bs-roformer`. |
| Own stem separator (`stems_own/`, #196) | Reference code, never default (`DJAI_STEMS_BACKEND=own`). No weights, no training, no spend. | 72 tests on synthetic signals and a CPU proof. | Superseded in direction by DJAI-185. |
| Web app / jobs (`web/`) | Job path built: upload, analysis, render, critic hold, 24 h link, deletion at ready, resume after kill. | `tools/qa/e2e_job.py`: 49 of 49 checks on the real engine, 3 songs, CPU, Windows (21.5 min). | Docker image never built. Linux, GPU, real Cloudflare CORS, a live server: untested. No accounts, no email sending, no Stripe. |
| Website (`site-v3/`) | Index page, four concept prototypes (Desk, Lock, Driver, Range) and working pages on sample data. Combined build not started. | Built with `node build.mjs`; live URL checked with curl. | 60 fps on an iPhone, how the prototypes look on a phone. |
| Lyric video (`lean/lyric_video/`, #195) | Code only, off by default; creative work paused (DJAI-184). | 51 tests including a real ffmpeg encode. | Full run with real stems and Whisper; emotion and story. |
| Legal (`docs/legal/`) | UAE-only terms, privacy and copyright with AED pricing, 8 h, 24 h, delete at ready; DMCA filing prepared (#186). | Compliance tests pass. | No lawyer has read it (DJAI-105). Four placeholders remain in Privacy section 3. Invoices in code still print US$ (`web/jobs.py`); `deploy/README.md` still says 48 h and US$50. |
| Brand | Final kit in `docs/brand/kit/` (Sonobolt name, Slit symbol, Splice wordmark, Martian Mono and Host Grotesk). | Kit on main. | No trademark search; wordmark tuning needs his eye. |
| Hosting | Nothing hosted except the preview site. Cloudflare Pages `sonobolt-preview`. | Preview deploy run succeeded. | Server location, domain routing, backups. |

## 4. Decisions the owner has made

| Decision | Ledger |
|---|---|
| Stems: use existing trained models and build our upgrades on top ("we're upgrading"). No paid training without a guaranteed result. Combine pretrained models with our own filtering; Claude's note on record: not risk-free. | DJAI-182, 185, 189 (replaces 177, 178). **Paused until next week, when he explains the method (DJAI-195)** |
| Launch in the UAE first, other countries later; block countries that cause issues; no marketing in Europe at launch. | DJAI-176, 172, 171 |
| Payments and Stripe later, at the website stage. No VAT yet. | DJAI-173, 175 |
| Price AED 100 an hour, 8 hours at most, one file, 24-hour link. | DJAI-137, 138, 134 |
| Songs and stems deleted when the mix is ready. | DJAI-157 |
| Website: Zip rejected. Combine all four concepts in one journey: Desk is the hero (the mixer moves itself), the camera follows a lit channel into Lock (two waveforms locking is the mix moment), then Driver (the sound leaves through a speaker), then Range (the whole set seen as a landscape), then a close. Background alive on every screen, professional and neat; headline on two lines; hero visibly moving; 60 fps on iPhone 13 and up (Samsung S22 and up); only one scene's weight loaded at a time. The combined build has not started. First website task next week. | DJAI-186, 181, 183, 179 |
| Website always reachable on Cloudflare with a small "Under development" mark. Test on https://sonobolt-preview.pages.dev/. | DJAI-194 |
| Lyric video paused. His notes: the first video's timing was fine, the second was not; it felt like PowerPoint, with no emotion or story like big artists' videos. 9:16, 60 fps, lyrics must move with the audio exactly. Priorities: stems, website, code arrangement. Lyrics are checked by browsing; lyric terms and copyright go on the legal list. | DJAI-180, 181, 184, 191 |
| Learning over time must be in the structure (to build). Customer audio is excluded because it is deleted at ready. | DJAI-190 |
| Licence activity: AED 200 at most; his to check. WHOIS may be quotesdone. Address "UAE, Dubai only"; phone +971 56 791 8605. | DJAI-174, 170, 192 |
| No MC shouts, ever. BPM bridges are dropped from the product (DJAI-304; code removed in the 16 Nov clean-up, `docs/CLEANUP-20261116.md`); big tempo gaps use a transition effect. | DJAI-155, 144 |
| Handover on GitHub is the source of truth; audio by address. No open PR left for next week. | DJAI-187, 188 |
| Rejected work is cleaned out at once and kept only in `archive/` tags. | DJAI-193 |
| Work method: every instruction in the ledger and checklist; cheapest capable model at high effort; reasoning, not trial and error; his ear outranks critics; parallel agents; phone updates short. | `docs/OWNER-WORKING-RULES.md` (DJAI-131, 153, 181) |

## 5. What's next, in order

> State of November 2026. For what is open now see "Latest results" below.

1. **Stems (top item; paused until the owner explains how it works, DJAI-195):** his method is to collect data from every model, put it all side by side, understand each one's methodology and how it reached its score, and learn how to raise the score. His words: "$2,000-$3,000 worth of data, if not more". Target, in his words: "not a single genre for us should be below 8, and on average we should be above 8.5 or 9". Where it stands: 6 models tested; EDM 6.7, Metal 7.0, World 7.0; mean of 7 windows 8.34; Arabic out for now; models excluded by Claude's licence filter were not tested; per-genre routing and frequency-band mixing are not done. The collected data is in `docs/STEM-MODELS-RESEARCH.md` (branch `claude/stem-models-research-20261105`, PR #204). Do not start stem work before he has explained it.
2. **Website:** the combined journey (DJAI-186) is built (PR #207, 8 Nov 2026). Next: the owner checks it on a real iPhone via the preview URL; mobile load blocks the main thread about 1 s (three.js program setup at the Desk build). Wire the create-mix screen to the engine API; the only browser client for it was written for the rejected v1 and lives in the tag `archive/website-v1-20261105` (`site/app/js/api.js`, `jobview.js`, `test/jobview.test.mjs`).
3. **Engine:** land the second chooser round (branch in section 6) after a decision; render the 10-song set once; the owner listens and his notes become rules. Weak joins are listed in `docs/PROGRESS.md`.
4. **Learning over time** in the song object (DJAI-190), using derived numbers only.
5. **Launch blockers** (`docs/CHECKLIST.md`, top): accounts and sign-in, Stripe (later), email sending, 8-hour render never run, server choice and `.com`/`.ae` routing, legal blanks, invoice currency.
6. **Lyric video** after stems and website (DJAI-184).

## 6. Open pull requests and branches

> State of November 2026. For what is open now see "Latest results" below.

The owner kept #186, #195, #196 and #204 open into next week (DJAI-188 stays the goal: zero open pull requests once he has decided). Because `main` requires the `test` check on a branch that is up to date, each merge restarts the next PR's CI (about 20 minutes): merge them one at a time, `gh pr update-branch <n>`, wait for green, merge. A failure with "Disk quota exceeded" is a runner fault: `gh run rerun <id> --failed`.

| Item | State |
|---|---|
| #193 ledger DJAI-177 to 185 | merged |
| #201 setup docs, local tools, stem lab record, owner rules | merged |
| #202 website: index, four concepts, working pages, Cloudflare preview workflow | merged; preview verified live |
| #200 rejected work removed (naming and logo concepts, MC shouts) | this week: lands with the handover |
| This handover PR (#205) | this week |
| **#186** legal pack (UAE only, DMCA) | **Open into next week by the owner's choice; auto-merge off.** Independently reviewed: merge-ok after one fix (stale service-area line in `docs/legal/CHECKLIST.md`, done). Needs: `gh pr update-branch 186`, green CI, merge. After it merges, copy `docs/legal/{TERMS,PRIVACY,COPYRIGHT}.md` into `site-v3/src/legal/` (the served Privacy copy still says HTDemucs where the document says BS-Roformer). Left for him: US$100 liability cap and worldwide rights wording (Terms 17.3, Copyright), invoices in code print US$. |
| **#195** lyric video (off by default) | **Open into next week; auto-merge off.** Reviewed: merge-ok, no blockers (51 tests, real ffmpeg encode; off by default; deleted with the mix). Its remote branch now conflicts with `main`, because `web/app.py` and `web/jobs.py` were split into `routes/` and `pipeline`, `views`, `engine`. The resolved merge exists only on this PC: worktree `C:\Users\Opera\Projects\DJAI-lean\lyricvid`, commit `03d111a7` (407 web and lyric tests passed locally), **not pushed**. Needs: push it or redo it, green CI, merge. Creative work stays paused (DJAI-184); the video is rendered before delivery, estimated about 5.7 hours on an 8-hour mix, with no warning in the page. |
| **#196** own stem separator (reference code) | **Open into next week; auto-merge off.** Reviewed after a line-ending fix (pushed). Never a default (`DJAI_STEMS_BACKEND=own`), no weights, no spend, 72 tests. Superseded in direction by DJAI-185 (notes added to the plan). The latest merges of `main` into it (conflicts in `docs/PROGRESS.md`, which every PR appends to) are committed only on this PC: worktree `DJAI-lean\ownstems`, **not pushed**. Needs: update, green CI, merge, or close if the owner drops it (then tag `archive/` first). Its weights check rejects pretrained weights. |
| **#204** stem research; vocals from Mega53 alone | Other agent (stem research); open into next week. Holds `docs/STEM-MODELS-RESEARCH.md`. Stems are paused until the owner explains the method (DJAI-195). |
| #199 tidy: split `create_app` by route group | other agent (tidy); in progress |
| `claude/tidy-jobs-pipeline-20261105` (4 commits, no PR), `claude/tidy-architecture-20261105` (local only) | other agent (tidy); in progress |
| `claude/stem-models-research-20261105` (worktree `DJAI-lean/stemres`, untracked `docs/STEM-MODELS-RESEARCH.md`) | other agent; in progress |
| `claude/chooser-round2-20261105` | **4 commits ahead of main, no PR**: order hears harmony, incoming bass waits, big gaps land level, donor rule, golden sound lock refreshed on purpose (`docs/PROGRESS.md`, "Chooser, second round"). Real work, not published to main. Needs review and the golden refresh checked before merge. |
| `claude/gpu-test-20261105`, `claude/ledger-20261105e` | superseded by merged #194 and the ledger; safe to delete |
| `codex/*` branches (106 remote branches, about 40 with commits not on main) | Codex-era work of October; `archive/codex-era-20261105` marks main before its removal. Not reviewed branch by branch. Owner decides on deletion |

**Local only, not published (legacy, by instruction):** the old checkout `C:\Users\Opera\Projects\DJAI` (branch `codex/generated-intro-paired-verification`, 16 modified files and 231 untracked items under `development/` and elsewhere) and `C:\Users\Opera\Projects\DJAI-prepared-production-review` (branch `codex/prepared-entry-production-integration`, 8 modified files, untracked `src/djai/prepared_set/` and `tests/test_canonical_prepared_refusal.py`). Nothing was published or deleted. `CLAUDE_HANDOVER_20261016.md` (an untracked copy) still sits in the old checkout.

**Merged and clean local worktrees under `DJAI-lean`** (safe for the owner to remove; Claude did not delete anything): brand, chooser, engine, gputest, integ2, plan, reason1 to reason5, retain, scratch, stemsl. Five more (bridge, fix-djedit, fix-fx, fix-intro, fxvariety) hold only a three-line `gc.collect()` edit that is already on main. Their branches are merged. Command he can run: `git -C C:/Users/Opera/Projects/DJAI worktree remove --force C:/Users/Opera/Projects/DJAI-lean/<name>`.

### Rejected work lives only in archive tags

| Tag | What it holds |
|---|---|
| `archive/website-rejected-20261105` | site-v2 concepts, site-v3 with the Zip scene, critic write-ups and stills |
| `archive/website-v1-20261105` | website v1 (`site/`) and its customer screens, including the engine API client |
| `archive/website-preview-20261105` | the old Zip preview deployment branch |
| `archive/brand-rejected-20261105` | main before rejected names and logos were removed |
| `archive/naming-round3-a-20261105`, `archive/naming-round3-b-20261105` | naming round 3 lists and the availability check |
| `archive/codex-era-20261105` | main before Codex-era files were removed (DJAI-163) |

Recover a file with `git show <tag>:<path>`.

## 7. Accounts and where secrets live (names only; no values here)

| Item | Where | Status |
|---|---|---|
| GitHub repository | `ahmadmhdnabilalzain-bot/djai-engine`, private. Auto-merge on, delete-branch-on-merge on, `test` check required, branch must be up to date. | Working |
| GitHub Actions secrets | `AUDIOSHAKE_PILOT_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`, `MVSEP_API_KEY`, `MVSEP_ELHARAKA_INPUTS_JSON`, `MVSEP_ELHARAKA_OUTRO_INPUTS_JSON`, `ROEX_PILOT_API_KEY`, `ROEX_PILOT_RECIPIENT_PUBLIC_PEM`, `RUNPOD_API_KEY` | He means to delete five old secrets (DJAI-151; the ledger does not say which) |
| Cloudflare | Pages project `sonobolt-preview` (account id and token in the two secrets above). Workflow `.github/workflows/site-preview.yml`: deploys `site-v3/` on every push to main touching it, and by hand. No custom domain. `noindex, nofollow` header, robots.txt disallow all. | Preview live. Moving the domains to Cloudflare was in progress (DJAI-168) and is not confirmed |
| Tasjeel (tasjeel.ae) | Registrar for `sonobolt.com` and `sonobolt.ae`. Owner logs in. | `.com` registrant verification pending; domains did not resolve; both auto-renew on (DJAI-168) |
| RunPod | `RUNPOD_API_KEY` secret. Tested 5 Nov (DJAI-169): US$0.16 spent, balance US$14.84, no pods left. Workflow `runpod-run.yml` is manual and its paid step needs an explicit input. | Results in `docs/GPU-TEST.md`. Not used in production |
| Stripe | Owner has an account for quotesdone.com; none connected here (DJAI-173) | Deferred |
| Email | `info@` and `support@sonobolt.com` named in legal drafts (DJAI-158) | No sending built |

## 8. Asset addresses (things that are not in Git)

Full detail, sizes and commands: `docs/SETUP.md`, sections 5 to 7. Draft releases are private; use `gh auth login` as an account with access to the repository.

| Asset | Address | Contents |
|---|---|---|
| Test songs 01 to 30 | Draft release `djai-private-playlist24-inputs-20261015`, assets `NN-<hash>.mp3` and `playlist24-inputs.json` | 32 assets, about 153 MB |
| Reference stems of another splitter | Draft release `djai-private-mvsep-stems-20261104`; no code reads it now | 25 assets, about 1.44 GB |
| Old handover and recovery bundle | Draft release `djai-claude-handover-20261016` (`djai-source-recovery.zip`, audit files, run summaries) | 36 assets |
| Stem splitter weights | Downloaded by `python -m djai.lean.stems_local --fetch` (about 1.4 GB) | Mega53; see `third_party/` for the notice |
| Test songs 31 to 40 | **Only on the owner's PC**: `C:\Users\Opera\Projects\DJAI-lean\work\inputs\` | In no release. Openly licensed songs can be re-fetched with `tools/local/fetch_cc.py` |
| Per-song analysis | PC only: `DJAI-lean\work\tracks` (16 GB) | Regenerate with `tools/local/analyze_song.sh NN` |
| Rendered mixes and reports | PC only: `DJAI-lean\work\out` (14 GB), including the owner's render `integrated2_new10` | `tools/local/render_set.sh`; old mixes are not exactly reproducible |
| Sound library | PC only: `DJAI-lean\work\sounds\lib` (519 MB) | `python -m djai.lean.sounds fetch / synth / build` |
| Fonts | PC only: `DJAI-lean\work\fonts`; brand fonts are in `site-v3/assets/fonts` and `docs/brand/kit` | Google Fonts commit named in `work/fonts/GOOGLE_FONTS_COMMIT.txt` |
| Model cache | PC only: `DJAI-lean\hf-cache` (3.6 GB) | Re-downloaded on first use |
| Stem lab weights | PC only: `DJAI-lean\stemlab\weights` (3.9 GB) | Numbers and scripts are in `docs/stems-lab/` |
| Owner's cover art and sample song | PC only, deliberately kept out of Git | |
| Live preview site | https://sonobolt-preview.pages.dev/ | Deployed from `site-v3/` on main |
| DJ Zaino's press photos | Not received yet (the owner is re-sending the press kit). Drop `zaino-portrait.webp` and `zaino-expo2020.webp` into `site-v3/assets/press/` and rebuild; the About page shows them, and shows no slot while they are missing | `docs/brand/SITE-10.md` section 5 |
| Full-size site photographs | The five Unsplash originals (addresses in `site-v3/assets/photos/photos.json`); the committed copies come from 2440 px page renders | `python3 site-v3/tools/photos.py <folder>`; credits in `site-v3/assets/photos/CREDITS.md` |

## 9. The owner's open items

- `sonobolt.com` registrant verification notice from Tasjeel: click the email (DJAI-168).
- The `.ae` organisation error at Tasjeel.
- Dependabot: GitHub reports 4 vulnerabilities on the default branch (1 high, 1 moderate, 2 low). Not looked at.
- Billing check on GitHub, and deleting the 5 old pilot secrets (DJAI-151).
- Licence activity for the e-trader licence: check, AED 200 at most (DJAI-174, 192).
- A lawyer's view on UAE copyright for a service that mixes customers' songs. No lawyer has read the legal drafts (DJAI-105).
- Fill the legal placeholders: four in Privacy section 3, and the DMCA filing's street address and phone (it needs a street address, so the US stays closed until he gives one).
- Hear a mix from the current engine, and the second chooser round if it is merged.
- Songs 31 to 40 exist only on his PC; decide whether they should go to a private release.
- Delete local leftovers (section 6) and the Codex-era branches, if he wants.
- Marketing and venue approaches are held until he decides (DJAI-140, 171).

## 10. Known risks

- Stem weights carry licence risk the owner has accepted (DJAI-182, 185); notices stay. "Combine and filter" is not proven by ear (DJAI-189).
- Nobody has listened to the current engine. A good critic score has already been wrong once.
- 8-hour mixes have never been rendered. Estimated 17 to 27 hours of work on one A5000 (`docs/GPU-TEST.md`, extrapolated, not measured).
- Two of three renders on 5 Nov read "reject" in the critic, so the first customers need a person on call for held mixes.
- Windows-only development so far: Linux, Docker and a GPU server are untested for the web app.
- Legal text is Claude's draft, UAE-focused, not reviewed by a lawyer.
- The 40 test songs are commercial recordings: they stay private and out of Git.
- Preview URL is public to anyone with the link (noindex only).
- Nothing is backed up on the server side, because there is no server.

## Latest results

**2 Jan 2027, 08:32 UTC.** Store numbers. Night shift (DJAI-718): work goes on without a stop, this note is renewed every hour and replaces the night's earlier ones (00:25 to 07:32; see the file's history). Newest notes lie on `claude/confident-hypatia-lckt61` only, so that no note takes a place in the test queue.

*On `main`*
- **The producer's fourth part is merged** at 08:32 ([#535](https://github.com/ahmadmhdnabilalzain-bot/Sonobolt/pull/535), all eight test parts and the site test green; `main` is `db9a57ac`). Its long suite on `main` (run 53272702662) waits behind the one of `735fb391` (run 53267745172: 2 done, 8 running, 3 waiting, nothing red). Finished only when that is green.
- **Finished** (green on `main`, long suite included): the producer's second part (#530), its **third part (#533, run 53250537085, all 14 jobs green at 08:15)**, the kick check (#531), #526.
- GitHub gives us about four test machines at a time tonight, so every branch is pushed as rarely as possible.

*Intro repairs: one joined head, #528 (draft, still the old `04443626` on GitHub; the next push is the last)*
- **The final tree stands since 08:10: `825c4f45`** (local at gate A's; joined a second time here by me, same code). Nothing more goes into it. The whole suite runs on it alone and ends about 09:30; 71 is being built on it. It is pushed once, when the suite is clean.
- **Corrected from the last note: switching the repairs for songs of several tempos off did NOT bring 71 back to what `main` gives.** It came out worse (6 faults against 5; one tempo 160 ms out, which `main` has right). Cause: the engine builds up to three beat maps for a hard song and, when it chose, a check that could not be read counted for more than a true fault, so it kept the worst map. **New rule** (`map_retry.better`, `89a3ca5a`): two maps are compared only on the lines both could read; an unread line weighs as much as a line exactly at its limit; the answer does not depend on which map came first (3000 random pairs, and every stored list in every order). Of all songs built so far only 71 changes its map by it.
- **A mistake of the joining itself** was found by the suite: after two branches met, two lines used the wrong list, so the places of our own made kicks were not written into the sheet and a build could stop. Two words, cured, with a test that failed before.
- **The suite on the tree before** (`4c9aba62`): 12632 passed, 6 failed: that mistake; one package missing on the test machine; four that pass alone (memory is the likely cause, not proven: they must pass in the full run now going).
- **Spreading a timing step** is now held before rendering: no beat on which a low or middle drum is struck may move by more than 2.5 % of a beat (11.5 ms at 130 BPM); else the step stays in one beat (`4de0a993`).
- **Passed by the rule set before** (no new or worse fault line, a faulted value lower by at least a fifth, same check before and after): **69 and 123** (the approved bytes), **80, 105, 124, 88, 90, 120**. **99:** 0 faults, 9 unsure, 4 not measured.
- **103, a named exception:** every old fault is smaller (one bar off by 144 ms before, 30.5 now; 13 doubled or weakened kicks, 1 now; 68 wrong low notes, 17 now; the broken groove loop gone), but one line is new as a fault: the singing starts on our beat at 38 % of 16 places before, 25 % of 20 now. By the rule set before that is not a pass. I let it through by name, not by changing the check: chords (68 % on our beat against 6 half a beat beside), bass (54 to 34) and low drum (64 to 24) of the whole song hold the count; the sung lines themselves (15 to 57) point the other way.
- **114 does not pass in either version.** Joined file: 5 faults, three of them new. Its version with the step left in one beat (81 minutes to build): 6 faults (grid 35 ms out in bars 4 to 8, one tempo 27 ms, switch 21 ms). So my guess that the spreading causes it was wrong: the spreading helps. The cause is either the one-run stretcher or the joining of the two; being separated now. As long as 114 gets new fault lines the head does not go in unless the cause is understood.
- **Still building:** 71 (final tree), 68, 72; 69 once more on the final tree, because the last changes came after the byte check (**123 is done there and gives exactly the approved bytes**); then 74 and 96.
- **110, 86 and 145, first looks outside the table.** 110: 0 faults, 5 unsure, drift 2.0 ms. 86: 2 faults just after the intro: the map moves three bar lines by up to 0.19 s and comes back, the song's own drums do not say so, and no check of the grid sees it. 145: 6 faults, three general mistakes (map choice, now cured; silent bars of the recording played inside the intro, cured for the next head; a click in the laid beat, in work).
- **Held back:** four more timing repairs for the next head were tried together on 88 and made it worse (2 faults against 0): they stay out until the harmful one is found.
- **Found for the next head:** a passage of a few bars may leave the line and come back only if the struck beats say so; the sheet passes a bar as "not judged" even where our own map moved struck kicks (made song, up to 120 ms): a line comparing the finished file's evenness with the recording's (0 false faults on 8 good songs; a move under about 12 ms is never seen, one under 30 ms can be missed where the playing is loose); a reading of slips by half a beat (44 of 48 made slips found, no false alarm on 14 true songs); silent opening bars never in the intro; a second witness for the count; 73's loose last 45 seconds played as recorded; repairs for songs of several tempos switched on again.
- **Drift reading, two things the owner should know** (`8b09f7d0`). (1) Where a steady kick can be read, the limit is now **9.1 ms instead of 4.5**: the 4.5 was the reading's own noise on songs without a fault, no measure of what an ear notices. 9.1 is 11.5 ms (the displacement of a single beat people just notice at 130 BPM, 2.5 % of the beat, Friberg and Sundberg 1995) less 2.45 ms of reading noise. No study on two kicks laid over each other was found, and nobody has listened. (2) Only what our render adds is a fault; the recording's own movement is a remark up to 15 ms and a fault above it. The same change is stricter elsewhere: 105 (17.2 ms) and 114 (5.0 ms) before the repair stay faults.
- **Scan of all 99 songs without building them:** the tool runs (`f1732c8c`, 8 to 10 minutes a song). It read only the first beat map, so its faults were not to be believed; since 08:13 it walks the other maps as the build does (`a591c8d2`, being checked on 80 and 105). New machines for it were refused a start, because the account lets 30 sessions run at once; build machine C scans after its song instead. **That limit also counts for the ten machines of the final run:** the producer's helpers that are finished have to be closed before.
- **73 takes hours** (before file: 244 minutes). The machines of the final run must all be opened in the environment "Sonobolt" (listening key, DJAI-682, at most US$0.05 a song).

*Producer (everything measured, nobody has listened)*
- **Part five is joined for the first time** and pushed without a pull request: `claude/producer-train5-20270102`, `c0418800`, quick tests 3563 and 226 passed, 0 failed. 66 is running through it from start to finish as proof that the parts work together. More is being added until 09:00; then it is frozen, gets the long suite once, and 66 and 99 are measured on it. Its pull request opens when part four is on `main`.
- **First whole chain of 66 (club) on the fast draft** (older code `9eb493b2`): 32 minutes (draft 367 s, engineer 1140 s, render 378 s, checks 11 s), at most 8.2 GB. Not clean: bass too thin in 9 of 34 blocks (limit a quarter); one build falls 27 dB inside and the third build is empty (the draft gave an 8-bar build to a 12-bar place and never asked for the third: being cured); the beat reads 0.47 (old hats); the loudest eight bars -10.8 LUFS. And the singer is buried in the drops by our own added chord part, seen on 100 too: that part must now lie at least 4 dB under the singer. The instrument helper's first try at it was too weak (the part still took the singer's clarity from 0.80 to 0.59); the stronger one (`0ae570c9`) holds in the first drop measured, 66's chopped drop: clarity 0.80 to 0.78, tone 38.5 to 28.4 (limit 35, fault gone); two more drops are running.
- **Whole chain of another test song (store 41, house), no step by hand, on older code:** 41 minutes, 8.5 GB, -9.3 LUFS, 88.5 % of the lyrics. One fault in the finished file (tone 39 dB, limit 35, was 55) and five in the checks (a lead under the drums in the third drop, holes in the tone, builds, 18 sharp esses, the song's order); four of the five have a cure that came after that tree.
- **The steady beat is cured in the drum maker** (drums alone, before and after, lowest and highest of 66, 41 and 99): club 0.29 to 0.61 before, 0.67 to 0.73 now; house 0.34 to 0.63, now 0.79 to 0.86; Afro house 0.18 to 0.42, now 0.83 to 0.86, with a pattern of one bar as in its release; future rave 0.87 as before (`92a70004`). Seven released remixes read 0.68 to 0.88. The check is built: under 0.50 a fault, 0.50 to 0.60 a remark.
- **Kick: my rule of the last note was wrong and is withdrawn.** I had asked for body at 200 ms; two released club kicks read on the finished files are full for 100 to 150 ms and then stop (-25 and -57 dB at 200 ms). Club and house now use the short kick (`bdbf2a9d`: -3 to -5 dB at 100 ms, -31 to -38 at 200). The check reads at 100 ms and only remarks, in styles with a kick on every beat.
- **Engineer on 66** (new draft): loudest eight bars -8.9 LUFS, peak over average 9.0 to 9.5 dB, attack 6.9 to 7.1, the lead 6.8 to 8.2 dB over the drums in every drop (4.0 to 8.7 before), singer's clarity 0.77 to 0.83. Still weak: a drop only 1.9 dB over its build (3 wanted). 45 minutes with a second song beside it. **On 100:** fault weight 22.1 to 12.4, -10.4 LUFS, one drop's lead still under the drums; running again with two cures.
- **Afro house on 99, second whole run, is worse than the first:** -11.2 LUFS (was -8.9), two faults in the finished file (was none), three in the checks. Most of it is the empty third build named above; the loudness and a lead only 2.3 dB over the drums in the third drop are being traced.
- **Two kinds of hook:** the most sung line and the strongest melody passage are the same in 66 and 123 and differ in 41, 99 and 100. Rule: what is chopped in a drop comes from the sung line, what an instrument plays from the melody; the producer may choose otherwise with a reason.
- **Lead sound:** in twelve drops of six songs 4.3 to 6.8 dB over the drums as first rendered. Released remixes (split by our own splitter): +1 to +11 dB in club, +4 to +8 in Afro house, about +20 in the one future rave. In five of the twelve the singer's clarity was under 0.50 (0.42 to 0.49): now the lead steps back while the singer sings, and all twelve read 0.52 to 0.58; tone at most 25 (limit 35), mono loss at most 0.8 dB (limit 1).
- **Singer's loops:** a chop may now also end where a vowel dies away. Clean places of one bar: 66 6 to 21, 99 3 to 25, 100 0 to 7, 41 2 to 7, 95 0 to 14, 123 3 to 24. Found: the second sung drop of 66 and 99 repeated a bar that is not from the hook; what is chopped in a drop has to come from the hook line (being built).
- **Draft time:** 66 363 s (was 2544), 99 416 s in club (was 2824) and 662 s in Afro house (was over 45 minutes). Aim: 66 under 300.
- **`producer ready`**, a check before a paid run (about a cent): run here on 66, everything in place, both models answer, memory "not known" for a song longer than 66.
- **Time and memory, corrected:** on the newest code one more render of 66 takes 45 s and the first one 207 s, of which 158 s go into building the tracks; the mastering (26 s) is no longer the brake. Next: building tracks side by side, and keeping them between the engineer's rounds. Aim for the whole chain 45 minutes and 6 GB.
- **Order from here:** part four, part five, 66 and 99 by the tools alone without an open fault, then the first real run of the producer on 66, then the next remix for the owner.

*Costs so far:* listening about US$5.3, the producer's own thinking US$0.04. Nothing rented or bought.
*For the owner in the morning:* no decision is open. Please read the two points on the drift limit above. And one thing to listen to later: on 100 the house version is made darker ("deep"), because the song is calm and sits near the line between the two kinds; that is my judgement, and it is made both ways so that the owner can compare.

**1 Jan 2027, 23:00 UTC.** Store numbers. `main` is `68a84110` (#525, notes only, on `444bceb1`).
- **Intro engine:** `d699662c`'s whole run on `main` is green, the long suite included. The run of `68a84110`, which also holds the producer's first part, was still going when this was written: see Actions before calling that part finished.
- **One joined pull request, #530,** holds #526 (tests for singing that leaks into an intro; the held-chord exception was taken out again because it cleared a sung bar), #527 (the final run: a build that crashed is "not built" and tried again, never packed), #529 (the producer's second part) and the DJ's plan, the remix map and this note. Joined because `main` wants every branch tested again after each merge. Open beside it: #528 (songs with several tempos and sliding grids; waits for the sheets of 71, 103, 105, 120).
- **Tempo of all 127 songs in the parts release read with `two_tempo.runs` (#528's head):** only 71 (122.5, 95.2, 122.4, 142.9) and 73 (110.0, 127.5) hold more than one. First reading only, no builds. Corrected 2 Jan, 07:24 UTC: the tempo parts go into #528 switched off (71 got a new fault line with them); they come on again in the next head.
- **Producer, rehearsed:** the agent ran 66 from start to delivery with a stand-in for the thinking and passed its delivery checks. No real run yet, and nothing of it was listened to.
- **A sheet counts only when its build log ends with a status line.** `gate.py` used to say "done" for a build the system had killed for memory. Never run a test suite beside a build: one build takes about 7 GB.
- **Order of work (DJAI-713):** the board first, joined, green, on `main`; then a run of 66 and 99 from nothing by the tools alone; only without an open fault the first real run of the producer; then the next remix for the owner.
- **Measured on seven released remixes, `devices_room` (on the devices branch):** the 100 ms before a kick are as full as the drop itself (all bands -1.8 to +1.0 dB against the drop's average; 120 to 2000 Hz 0 to +2.8 over it; under 120 Hz +1.7 to -6.5). Our drops of 66 and 99 show 14 to 17 dB from the 10 ms before a kick to the kick, released ones 3 to 10. The cause is being looked for; nothing was listened to.
- **The public repository stays as it is** until the owner brings it up (DJAI-717).

**1 Jan 2027, 21:00 UTC.** Store numbers. On `main` (`444bceb1`): the intro engine (#521) and the first part of the producer, the agent that remixes a whole song (#524). Board of what is missing: `docs/PRODUCER-MISSING.md`.
- **Intro engine, measured:** 123 and 69 come out byte for byte as the owner approved them, on `main`'s engine plus the held-chord rule (`claude/gate-b-20270101` @ e41e9d64, next pull request). Open: sliding and two-tempo songs, then all 99 from zero.
- **Producer, implemented:** score, renderer, sounds, styles, checks, agent, delivery. No remix made by it has been accepted by the owner; his five points on the hand-made one of 66 are the board.
- **The listening model is no judge (five tests, rules written before each run).** Absolute questions: 0 of 7 released remixes passed. Whole drops in pairs: the owner's refused versions beat released ones 11 of 14 each. Drum kits: the second clip chosen 86 of 96; in the other format our first bad kits did as well as the new ones. Builds: second clip 73 of 92. It now only describes a song before the build, and an answer counts when a measurement or a second passage agrees.
- **So:** measured rules (ranges from 243 released recordings) and the owner's own rules decide whether a remix may go out. **Nothing we have judges taste**; every delivery says "taste: not judged". That is the largest open point for customers without a person in between.
- **Next:** part two of the producer (`claude/producer-train2-20270101`), a remix of 66 by the tools alone without a fault, then the first real run and the next remix for the owner.

**29 Dec 2026, 07:10 UTC.** Song numbers here are store numbers. The owner's order now: LIWA 1 intros only (DJAI-669, 672); no mix, key, lyric or chorus line holds an intro back (`--intro-only`).
- **Listening accepted by the owner (VirtualDJ, 29 Dec):** 123 (sha256 867a439f..) and 69 (3f30cf75..), DJAI-673, 675. Both must come out byte for byte the same after every change; both do on this code.
- **Also approved by the DJ with 0 faults, not yet heard by the owner:** 97, 111.
- **Implemented:** the song check compares by likeness, so false faults of about 20 ms are gone; the build moves a count that bass and chords place elsewhere; borrowed drums keep out of the song's own; one command for the final run (`tools/ops/final_run.py`, docs/SONG-CHECK.md); 34 corrected knowledge notes.
- **Measured so far on the 56 songs never built before:** more than half checked, most with one or two faults. Causes: the grid slides (most often), our beat over the song's own drums, beat 1 on another beat, intro too loud or too quiet, loud hits flattened by the limiter, leftover voice. Repairs are general rules on their own branches, not in this change.
- **Next:** those repairs proven and joined, all 99 built again from zero with nobody stepping in, the DJ checks each, one zip (DJAI-662).

**28 Dec 2026, 22:25 UTC.** Song numbers here are store numbers.
- **Implemented:** the DJ checks each finished song himself in rounds (`python -m djai.lean.song_check.round`, DJAI-660): sheet, his orders, rebuild, sheet, at most three questions. Intro checks that find the intro's chords in the finished file; the way out moves off a sung sound; the zip builder `intros pack` (DJAI-662).
- **Measured on LIWA 1:** all 99 files split (about US$4.55 of 5). Own tempo reading of the 98 different recordings: 93 hold one tempo to the end, five do not (71, 73, 88, 103, 114).
- **The DJ's real rounds: 0 approved.** 97 usable (beats wander 20 ms from bar 81), 102 (38 doubled low hits), 69 (bars 62-66 stretched unevenly), 109 (our made kick alone inside the song's own break). He finds the intros good in all four; three of four refusals point to the grid map. Repairs in work: straight line plus a slow curve (`claude/engine-proof-20261227`), made beat (`claude/made-beat-20261228`). No new rounds before the grid's new head.
- **Booth against hardware (DJAI-663):** 928 controls of four AlphaTheta devices, `docs/BOOTH-VS-HARDWARE.md`: 447 same, 6 better, 22 weaker, 1 missing, 452 not needed; made-up sounds only. A drill of 152 controls is on `claude/dj-drill-20261228`; first 12 tasks right, the rest not run.
- **Lyrics:** the DJ naming sections of Arabic songs brings nothing (7 songs, 62.7 % against 63.0 %) and stays off. The reader needs about 4 GB instead of 6.5 with the same results.

**28 Dec 2026, 17:00 UTC.** Implemented: no song is left out of a groove mix because its made intro is held or cannot be built (DJAI-658); it enters with its own opening (`own_opening.py`). Only a file without audio is left out. Synthetic tests only, not heard. The customer path (`web/pipeline.py`) follows the same rule: a song that cannot be separated, analysed or built plays plainly; refused only when it cannot be decoded, holds no audio or passes a limit told before paying. A failed decode is tried three times, and a known-good clip decides whether the file or our machine is at fault (`decode_check.py`); a fault of ours refuses no song. An order still fails when separation fails for every song.
- **Intros of LIWA 1 (99 songs, DJAI-651, 662): none finished, none approved** (17:00). The listener failed its trap test (DJAI-657), paid listening is closed. The engine's own checks named 4 of 10 made faults on two real songs, 2 of 4 clean clips wrongly flagged: not passed.
- **Grid: every earlier "proven" is withdrawn.** The bar check hardly sees a long slip of half a beat, and does not see beat one moving by a beat. Approved song 33 has beat one a beat out from bar 70 to the end (measured twice, independently); its 8-bar intro is right. Repair and a second check with a trap are in work on `claude/engine-proof-20261227`; build only from c901a574 or later (bars were counted before the half-beat repair; song 33 from bar 70).
- **Tempo (cause of most Gulf faults):** the beat tracker took a wrong tempo on 3 of 8 LIWA 1 songs checked (90 for 82, 138 for 80, 160 for 106.5). 50 of 54 split songs hold one tempo in every fifth. The branch now takes the tempo from the audio's own repeat and lays one straight line: all three rebuilt, 0 bars off, beat one not proven.
- **Free trap for the intro checks, five approved songs, 28 Dec:** 23 of 25 full faults and 16 of 20 half faults named, alarms on 4 of 5 untouched songs. NOT PASSED: no intro is approved by it.
- **The DJ's blind reading of whole songs, 28 Dec** (`claude/dj-brain-20261227`; six older builds, sheets only, nobody listened): not ready on all six. He named song 33's half-beat fault from bar 69 from the sheet alone. On the intros he agrees with the owner on 33, 36, 42, 50 and 34, not on 44. His sheets had holes (beat 1, way out, key), so he cannot approve yet.
- **Next, in the owner's order (DJAI-659, 660):** intros finished, the DJ checks each whole song, the owner checks the final ones, then mixing. Later no person checks anything.

**28 Dec 2026, end of the night (PR #501 to #504).** Implemented: every song brought to one tuning, better beat grid, the new lyrics reader running by itself for DJ songs, [full handover](docs/handover/2026-12-28.md). Measured: 30 songs split and rebuilt, 23 with a confirmed grid. Listening accepted: nothing new; the first 30-second sample was rejected. No mixing tests until the owner says so (DJAI-647).

**28 Dec 2026, one splitter.** Implemented: the command line and the web app run our splitter alone; every other separator's code, tools and switches are removed (restore: `git checkout cdbf8e9b -- <path>`). Unit tests only; no song has been split through the changed path.

**28 Dec 2026, 03:10 UTC, three files per song (DJAI-626 to 632).** Implemented: the splitter gives the DJ the full song, the instrumental (song less voice) and beat and bass; the parts under `measuring/` are for readings only, never mixed.
- **Listening accepted (owner, 28 Dec):** the vocals, beat and bass, and the melody recipe B, on short clips; not yet a full song, nor this instrumental and beat file as delivered.
- **Approved, not run yet:** the 30 prepared songs in full, once, up to US$1.50 (DJAI-627). Free rehearsal of the splitter's branch passed (run 52213244454, 8 s of one song). He gets songs 48 and 36 before the DJ uses any.
- **Decided:** our splitter is the only one (DJAI-628); the others are removed on `claude/one-splitter-20261228`, not merged. The DJ says himself what the booth lacks (DJAI-631).
- **Lyrics, measured on 32 held-back songs** (EN, FR, DE, ES): 93.6 % of lines found (mark 95, not met); "sure" lines right 99.9 to 100 %; in the engine and in the customer path.
- **Lyrics on 8 Arabic songs, 28 Dec** (four of them used while building; DJ naming off), scored again after each answer sheet was moved by the offset found from matched words (0.02 to 11.85 s): words found 98.0 %, words within 0.3 s 83 %, section names right 65 %, borders within a bar 72 %, sure sections wrong 0 %. Before the correction: names 61.4, borders 56.7, sure wrong 14.3 %. Names on Arabic are the open point. Settings once chosen on research songs are listed in `docs/lyrics/PIPELINE.md`, to be chosen again before launch.
- **Booth:** quarter-tone songs told apart (2 of 30, "probably"), crossfader and hand curves for scratches, the set at a glance. The DJ has not signed his three sets.

**28 Dec 2026, 02:05 UTC, our own splitter (DJAI-609 to 617).** Implemented on main (PR #493): Mega53 as a service on our own server, `src/djai/lean/splitter_service/`, `docs/stems/SPLITTER-SERVICE.md`.
- **Measured on four full songs** (RunPod run 52204205625, one 24 GB card): 61 to 85 s a song, 32 to 34 s for two 25 s windows, 5.04 GB of card memory, 1.4 to 1.9 US cents a song and under 1 cent for the windows (split time only; start-up about 90 s a batch is extra). The parts add up to the song at -115 dB or better. The whole run was estimated at US$0.20.
- **Listening accepted:** not yet. The parts are with the owner; the re-split of the 30 prepared songs waits for his yes.
- **The DJ's own wish list** (`docs/research/DJ-WISH-LIST.md`): 27 points from three planned sets, 16 of them needed; none of the three sets could be signed. Confirmation (2) of DJAI-562 stays open until he can sign them.

**27 Dec 2026, 22:26 UTC, the DJ, his booth and the gate before paid listening (DJAI-554 to 585).** The owner's three confirmations (DJAI-562): (1) knowledge: met, on main and green; (2) tools and engine: open, the list is `docs/SONOBOLT-VS-PRO.md` on `claude/platform-mixxx-20261227` (260 functions: 1 better, 144 equal, 54 worse, 49 missing, 12 left out); (3) our own program with Mixxx removed: open. No mix is written before (2).
- **Implemented on main (PRs #481 to #485):** the booth (`src/djai/lean/booth/`), the DJ loop with the whole knowledge pool (`python -m djai.lean.cli dj`), rehearsal of joins before writing, shots with key and echo, ducking, nudge.
- **Key, measured on 63 songs:** our finder 90.5 % exact, Essentia 79.4 %. The 61.9 % below is the engine before the upgrade.
- **Stem separation:** the present models' licences don't allow a paid product; a hosted service is being tried (`docs/stems/AIODE-TRIAL.md`). Since replaced by our own splitter (above); no hosted service is used.

**22 Dec 2026, 23:08 UTC, mixes from the command line (DJAI-501, 496, 499).** Implemented: `mix --style groove` builds the new intro files and joins them with the regular transition; `--varied-joins` lets the chooser pick; a loop roll and a word loop exist as further transitions; `set --style groove` orders and mixes. Measured: run end to end on two songs; six songs with varied transitions, every hand-over on the exact frame, no overlapping voices; a mix stays at -14 LUFS without a compressor. Six sample transitions sent to the owner, none heard yet. The app still uses the older intros.

**22 Dec 2026, 22:40 UTC, first mixes from the new intro files (DJAI-501).** Implemented: a finished groove file becomes a deck of the mixer (`groove_deck.py`) and the owner's regular transition (`mix.deck.REGULAR`: bass switch over the 8-bar intro, low-pass, small echo, riser). Measured on two transitions between accepted songs: drums within 1 to 3 ms, no overlapping voices, chorus end and verse 1 on the same frame. Not heard by the owner yet.

**22 Dec 2026, 20:20 UTC, the listening check (DJAI-510).** Implemented: a file fails the listening stage only for what the model heard. Measured on files the owner judged: every earlier "fail" there came from our own code and was no better than a coin; a "describe each bar first" question cannot judge a file alone either (5 of 10 rejected and 4 of 10 accepted refused), but between two versions of a song it was right twice, undecided three times, never wrong. Details: `docs/research/AI-EAR.md`. The Google credit has run out.

**22 Dec 2026, groove intros built end to end; analysis upgrade started (DJAI-472 to 492).** On branch `claude/upbeat-mayer-hrymhz` (draft PR #479), not on main.
- **Implemented:** the whole song is remade to one exact tempo (`one_tempo.py`); eight bars of the song's own music lead into verse 1 (`groove_loop.py`, `groove_finish.py`); the start is found from the lyric lines fitted to the file and the voice (`song_map.py`, `groove_build.py`): talk or a film scene over missing music is passed over, verse 1 never is; a beat is laid under openings without one (`beat_layer.py`); the intro is levelled against the verse it runs into; silence after the last sound is cut to one second. The finished MP3 is checked by `file_check.py` and `grid_view.py`, with the song itself as reference. In mixes every song keeps its own order, verse 1 through chorus 2 (DJAI-482).
- **Measured on the owner's test songs:** 50 of 52 remade to an exact whole-number tempo (two really change tempo and stay marked as unsure). Three full songs hold the grid within 1.1 to 1.4 ms from start to end, and two independent beat trackers agree they are steady.
- **One loudness, implemented and measured (`standard_level.py`, DJAI-496):** every finished intro edit leaves at -14 LUFS (ITU-R BS.1770-5) with true peak at or under -1 dBTP; quiet songs up, loud ones down, at most 3 dB of limiting. Measured on the 52 finished MP3s with ffmpeg: 51 at -14.0 and one at -14.1 (22 Dec rebuild with every rule); one peak at -0.9 dBTP before the export's own trim. Song 50 was at -17.7 until the sharp hits of its drum intro were tamed first. Before the MP3 step 25 of the 50 rebuilt songs pass every check; the rest fail one or more, none on loudness. Level is never put to the owner as a listening question (DJAI-499). The meter passes five EBU Tech 3341 tones. The owner's reference intros are louder (about -9).
- **Listening-accepted by the owner, on a phone speaker (DJAI-495):** four intros and twenty-seven complete songs (02, 03, 10, 12, 32 and 43 since 22 Dec), thirteen of them before the loudness step. His approval does not cover loudness, grid or comparison with his references; those are measured. Against his 40 references those thirteen were within range on intro length, evenness and intro-to-song level, and steadier on the beat; loudness was about 5 LU lower.
- **Intro repairs** (a raised bar, a filled gap, a handed-over opening) are kept only when the finished file's checks gain by them; what was left out is in the report (`repairs_dropped`).
- **Uneven bars and thin intro bass, implemented and measured (22 Dec):** a bar just out of level is turned by at most 1 dB (`level_bars`; songs 02, 03, 20, 38, 43 now pass) and bass the level step took off the kick is given back (`keep_bass`; 12, 37). Song 28 (opening fades over four bars) and the bass of 34, 36, 46 are the songs' own shape and are left. Singing is timed from the voice at the entry, not a late lyric line.
- **Room in a full melody (`melody_room.py`, DJAI-505):** implemented, tested and used in every build: 13 third-octave bands on the melody layer only, down to what nine in ten of his 40 references hold. 27 of the 50 rebuilt intros are over that line. He chose the lighter strength by ear (song 23, DJAI-506); the other songs it changes are being rebuilt. Where the full strength costs a level, evenness or bass check (a quiet intro, song 02), half of it or none is used (`LESS_ROOM`).
- **Openings entered a bar early (DJAI-507):** he rejected songs 37 and 38, which had passed every file check. The voice came in over the last bar of the opening's phrase, that bar was cut off and another put in front. Implemented: the bar now stays in the intro (`groove_loop._phrase_line`; applies to 12, 15, 37, 38), and a repeated short opening may give way to a loop when the checks gain (`song_loop`). The owner finds the new 37 and 38 better (DJAI-508) and accepted the new 12 and 15 (DJAI-509). **Limit: no file check catches a phrase that is a bar out of step.**
- **Knowledge pool (`src/djai/lean/knowledge/`, DJAI-513/514):** implemented, not yet read by any agent. 266 entries in 11 topics (intros, phrasing, vocals, groove, levels, transitions, harmony, effects, scratching, genres, listening), each with when it holds, when not, how it is known and its source; `look_up` gives those that bear on a fault, and genre advice only for a named genre. 228 of the 260 researched entries were checked against their source and about 50 corrected; Arabic and Khaleeji entries are thin and mostly our own judgement.
- **Does the listening model hear like the owner? Not shown yet (DJAI-510):** on 33 files he judged it agreed on 19 (passing everything would agree on 24) and on 7 pairs in both orders on 3: no better than chance. It may point at places to check; it may not pass or veto a file. Ranked tests: `docs/research/AI-EAR.md`; the exam: `tools/qa/verdict_exam.py`.
- **A dead stop is never copied into the intro (song 03):** the song's bar before the verse no longer leads in when a beat of it falls silent; the groove plays on (`groove_finish.LEAD_STOP_DB`). Implemented and tested; the owner accepted the new 03 (DJAI-515), whose passage was still picked by hand.
- **Listening check (`ear_audit.py`):** implemented; off in production until the privacy policy and terms name the listening service (`docs/legal/LISTENING-CHECK-WORDING.md`).
- **Analysis, implemented and measured on held-out public data (DJAI-491), before → after:** beats within 20 ms F 0.637 → 0.730, median grid offset 16.0 → 9.6 ms, beat 1 unchanged (143 → 142 of 181) but now with a verdict: of the answers called certain 8 % were wrong; key exact 42 → 59 % (mean of three sets), 89 % right when it says high certainty; phrase boundaries F at 0.5 s 0.33 → 0.79 on synthetic songs, names not measured on real songs. Methods and limits: `docs/analysis/measurements/`.
- **Single song record, implemented (`docs/analysis/measurements/record.md`):** vocals, hot and memory cues, loops, mix in and out, autogain and a track view in one `analysis_record.json`; `analyze --v2` writes it. Vocal activity from the vocal stem F1 0.95 on 11 openly licensed songs; from the mix alone it is marked uncertain.
- **Accuracy scoreboard, first full score (`docs/analysis/SCOREBOARD.md`, one command to repeat):** 88 openly licensed and synthetic songs, engine from before the upgrades above. Beats within 70 ms F 0.908, within 20 ms 0.745; beat 1 right 87.5 %; key exact 61.9 % (Essentia 79 % on the same songs); tempo within 0.05 BPM 52 %, half or double 12 %; phrase boundaries within 0.5 s F 0.459. Weakest: key (minor read as major), 6/8 tempo, phrases. **The upgraded engine is being scored next.** No real Arabic, pop, EDM or hip-hop is in the set. There is no output of commercial DJ software to compare with, so results are reported against open labelled data only.

**21 Dec 2026, intros restart as V3, the groove intro (DJAI-464 to 471).** The owner tried the V2 files in rekordbox: they drift off the beat, change BPM and have quiet intros; none were usable. Cause: V2 joins a steady drum loop to the untouched song. The owner's 40 reference edits were measured: whole-number tempo in 38, the song's own full groove for 8 bars, intro about 2 dB under the song. Target and pipeline: `docs/products/INTROS-V3.md`. **Being built; not measured end to end, not listening-accepted.** Mixing work waits until the intros are right.

**21 Dec 2026, full code audit and plan (DJAI-461 to 463).** Every line was read: 432 findings, 5 of them to fix before the first order. The plan is `docs/AUDIT-20261221.md` (35 packages, seven decisions for the owner); **nothing in it is implemented yet**. Correction to the 5 Dec entry below: seven of the verdict checks behind those counts also fail clean audio or measure something else, so the counts are not fault counts. Repair the checks (C2, C3) before more intro sound work. Gemini can act as the listener, but no model is qualified yet, and it hears in mono.

**5 Dec 2026, owner is not satisfied with the intro renders (DJAI-451).** All 52 songs now get an intro from `main` 07232667 (25 `ok`, 27 `ok_with_issues` on QA; none refused), but the stricter verdict fails nearly all of them on real intro problems: bass entrance not gradual 52, double downbeat 51, sub-bass rumble 45, last-bar tail 43, clipping 39, last-bar shape 35, lead-in 30, clicks at the switch 26, intro length 21. **The owner is not satisfied at all** and will share examples of what the engine should produce: his own earlier tracks, with and without intros. Those examples become the reference; until they arrive nothing is accepted and nobody has listened. Delivered: `all52.zip` (tagged MP3 at 192 kbps, review pictures, README with exact reasons; DJAI-460). Newly recorded and not started: rekordbox-style beat grid on the review waveform (452), Sonnet API reviewer that adapts and intervenes in the render (453), website media player (454), commercial accounts in January (455), offline tracks in the app (456), an effects library of 20 to 30 variations (457), a lyrics agent that browses the web to confirm structure and metadata (458). Still open from this session: -1 dBTP limiter on the intro, exact-reason text in the QA output, MP3-only delivery and scratch rule off in the code (DJAI-436, 438).

**4 Dec 2026 (evening), green-PR train #466 merged.** Forty open PRs whose `test` check was green were merged as one branch (one CI run instead of about 40 sequential up-to-date merges): #381, #385, #434, #419, #401, #399, #388, #386, #384, #383, #380, #378, #369, #367, #365, #364, #363, #361, #360, #359, #358, #357, #356, #355, #354, #353, #350, #349, #335, #333, #332, #331, #330, #329, #328, #325, #324, #320, #319, #284 (all shown as merged). Three conflicts were resolved by keeping both sides (`analyze.py` in #385, `.gitignore` in #399, the three docs in #284). Status words: **implemented** (on main, `test` green) for all of it; nothing here is measured on the owner's songs or listening-accepted. Still open: #463 (intro last bar; 3 intro tests fail on its head and it is behind main, so it needs its own session), #195 (lyric video; conflicts with main, resolved copy exists only on the owner's PC), #196 (own stem separator; stale, its last run was cancelled).

**4 Dec 2026, merge train #404 on main, and ledger PR #346 merged up to main.** Source of this summary: the coordinator's merge report. Three words are kept apart throughout: **implemented** (code on main), **measured** (a number from real songs), **accepted** (the owner has listened and said yes). Most of what follows is implemented with synthetic tests only. Nothing below is measured on the owner's songs or accepted by his ear unless it says so.

- **Merged on 4 Dec (35 PRs, shown as merged):** #334, #340, #341, #343, #344, #345, #347, #348, #351, #352, #362, #366, #368, #370 to #377, #379, #382, #387, #389 to #392, #394 to #396, #398, #400 and #402, plus #407 (fixes the notices-test race). The train itself is #404.
- **Analysis record blocks are on main (implemented):** key, waveform, lyrics, beat grid, BPM window, sections, genre and clean-edit.
- **Mix (implemented):** single mode at 120 s per track, with the vocal clash guard (DJAI-360) and the customer player. Not measured on real songs.
- **Beat-grid timing (implemented):** packages A1 to A4, B, B2 and B3.
- **Stretch D (implemented):** keyframe stretch dropped.
- **RunPod runner fix (#377, implemented).**
- **Intros:** PR #311 is archived (not merged). INTROS-V2 is planned in PR #406, not merged. Nothing in intros is accepted.
- **Ledger:** PR #346 holds DJAI-327 to DJAI-381 (owner instructions of 3 and 4 Dec, plus the coordinator's calls, each labelled). Planned items are not implemented.
- **Not accepted or measured by the owner's ear:** every item above. Acceptance is automated where DJAI-352 says so; the owner's ear is not a gate for new work.

Earlier results (5 and 10 Nov) follow, unchanged; they predate this merge train.

**10 Nov 2026, cloud session (newest first; the table below is 5 Nov).** Detail: `docs/handover/2026-11-10.md` (branch `claude/handover-20261110`).
- **Blocker for every merge: GitHub Actions billing.** Since 10:30 UTC every job is refused ("recent account payments have failed or your spending limit needs to be increased"; the repo is private). Nothing merges without green CI on the exact head, so #248, #252, #256, #246, #239 and the rest wait. Owner: GitHub > Settings > Billing and plans.
- Merged: #247 (green at its exact head). #248 was updated with main and then hit the billing refusal.
- #246: tempo line only touched by its own view; app pages rebuilt. 159 web and two-shapes tests pass locally.
- #239: the e2e failure was the WebGL world drawn on the CPU (no GPU on CI) starving the page; the world is now one still frame on a software renderer. e2e: 1 core fail -> pass; 2 cores 162 s -> 53-61 s, 3 of 3 pass. Merges after #246.
- #257: publish is manual on main only and needs green lean and site CI for the commit; push paths restored.
- #254: review fixes and the OIDC deploy workflow (`azure-deploy.yml`, `infra/setup-github-oidc.sh`); template moved to resource-group scope. Offline checks only.
- #258: Stripe webhook setup and allow-listed RunPod runs (US$24 total, US$6 a run). Unit tests only; nothing has run against Stripe, Azure or RunPod.
- Scratching (DJAI-243): the owner's 15 YouTube lessons could not be fetched from the cloud (YouTube's bot check); the owner fetches them on his PC into a private draft release.

Measured on 5 November 2026. Nobody has listened to any of these unless it says so; the owner's ear outranks every score.

| Area | Latest result | Where |
|---|---|---|
| Engine mix | 10-song render from the reasoning engine: critic 4.2/10 (last before: 3.3). 35->33 loudness jump 7.8 -> 3.6 LU. Weak: two joins rub, kick gaps 56% (pros 17-31%), song 38 enters mid-chorus. After that render: word-cut rule fixed for every technique (31->34 now a tempo cut) and any blocking finding holds the mix; not re-rendered | `work/out/integrated2_new10/` on the owner's PC (mix, reasons.md, critique.md); engine merged in #192 |
| Product question | A mix rated 4.2 with no blocking finding still ships to a customer. The owner hasn't decided the bar | `src/djai/lean/web/jobs.py` hold rule |
| Stems | Pretrained models plus our pipeline (#198, #204 open). Judge on 60 s windows: R&B 9.6, Rap 9.6, Reggaeton 9.4, Ballad 9.1, World 7.0, Metal 7.0, EDM 6.7; Arabic out of scope. Target next week: no genre under 8, mean 8.5-9 | `docs/STEM-MODELS-RESEARCH.md` (#204) |
| Stems speed | CPU 20 min per audio minute on a full song. RunPod RTX A5000 US$0.27/h: 0.37 min per audio minute, about US$0.10 per audio hour (third-party models) | `docs/GPU-TEST.md` |
| Own separator | Code, study and plan, untrained. About US$120 to train with about a 3% chance of 8 on public data. Owner declined paid training without a guarantee | #196, `docs/OWN-STEMS-PLAN.md` |
| Lyric video | 9:16, true 60 fps. Owner's sample: language en 0.95, word error rate 7.8% from audio alone. Sync: median 40 ms, p95 266 ms against human marks (target p95 60 ms). Owner: first video's timing fine, second not; looks like PowerPoint, needs emotion and story. Paused | #195 |
| Website | Live at https://sonobolt-preview.pages.dev/ (noindex, "Under development"): four concept prototypes and real pages. Owner chose to combine all four into one journey (Desk, Lock, Driver, Range); not built. Phone speed check: owner says fine. Background must feel alive throughout | `site-v3/`, `docs/brand/SITE-V3-CONCEPTS.md` |
| Site search and phones (10 Nov) | Titles, descriptions, canonical, hreflang across sonobolt.com (English) and sonobolt.ae (Arabic), one canonical per page (DJAI-247), JSON-LD, sitemap.xml, robots Sitemap line, share card, icons, bilingual 404, contact page without its non-sending form, phone bottom CTA; app pages: skeletons, view transitions, undo toast, swipe-down sheet, inline errors. Inner pages Lighthouse 100; 104 phone checks pass (emulated, no real phone). Open: `app.sonobolt.com` does not resolve, so every Start-a-mix link is dead until the app is live; Search Console verification is the owner's | `docs/SEO-AUDIT.md`, `docs/SEO-OWNER.md`, `site-v3/src/seo.mjs` |
| Website: intro and places (10 Nov) | Home page rebuilt as places (DJAI-266): first-visit intro (logo reveal over the measured waveform, Enter dives into the desk), then Start a mix and five places over the four scenes instead of the long scroll. Checked on emulated iPhone 14/15, Pixel 7, 360 px Android and 1440 px: no horizontal overflow, keyboard, back button and deep links work. Frame rate on a phone not measured (no GPU here); waiting for the owner's look | `docs/brand/SITE-INTRO-HUB.md`, branch `claude/site-intro-hub-20261110` |
| Website: 5 to 10 (10 Nov) | After the owner's "5 out of 10" (DJAI-276 to 280): Enter is a beat-locked camera dive through the brand's world landing on the desk; the desk plays a written 16-bar routine on one 124 BPM clock with two turntables, two speakers and the analyser wall, and the hub camera cycles five shots on bar lines; inner pages get a graded photo stage with a live instrument each, light, grain, icons and sections that land; About shows his credits as type (no logos) and slots for his two press photos; Products is a product line (Sonobolt Mix, Studio and Visuals coming soon); no "legal" label. Inner pages Lighthouse mobile 100/100/100/100, LCP 1.1 to 1.5 s, CLS 0. Emulated phones only; frame rate on a phone not measured; press photos pending. Not merged, not deployed | `docs/brand/SITE-10.md`, branch `claude/site-10-20261110`, clips in `/home/user/research/site-10/` (session workspace) |
| Code | Largest function 474 -> 230 lines; functions over 100 lines 28 -> 25; sound hash unchanged. Left: djedit, setplan, duplicates, imports, 11 legacy modules genre.py reaches | `docs/ARCHITECTURE.md`, `docs/PROGRESS.md` |
| Domains | sonobolt.com and sonobolt.ae on Cloudflare (Free), mail records live, owner's test email in and out worked. sonobolt.com verification notice was still showing; .ae company name save failed at Tasjeel | Tasjeel and Cloudflare dashboards |
| Owner's PC | Clean-up: about 65 GB cleared; the remaining 50.5 GB needs `tools/local/clean_sonobolt.py --go` run by the owner | `tools/local/` |

Not on GitHub: songs, stems, renders and song analysis (`work/`), model weights, the 3.28 GB of study audio in the owner's Recycle Bin. Songs 31 to 40 are in no release.
