# Sonobolt checklist

Where the work stands, for every instruction in `docs/USER-REQUIREMENTS-LEDGER.md` (DJAI-131). Checked 5 Nov 2026 against the code on `main` (96a22b7, tests green on CI), open PRs and branches. Where old ledger text disagreed with the code, this file follows the code.

**Counts (reconciled 10 Nov 2026 against main, merged PRs and HANDOVER.md):** 94 done, 140 open or partly done (including DJAI-293), 57 superseded. Before this pass: 183 open. Count the marks below for the current figure.

**Marks**

- `[x]` done and verified
- `[~]` partly done or in progress
- `[ ]` not started
- `[-]` superseded (says what replaced it)

**Words**

- **Built:** the code exists and has tests.
- **Measured:** numbers from our test songs or the critic.
- **Listened:** you heard it. On the new engine you have heard one draft (DJAI-089). Nothing since has been heard.

A sound rule that can be measured (a bar count, a peak level) can be `[x]` without listening. A question of how good it sounds stays `[~]` until you hear it.

"10-song set" is our 10 test songs. The latest mix scored 9.4/10 from the critic with 0 blocking problems. That is the machine's opinion, not a listener's.

## What's blocking launch (target 16 or 17 Nov, DJAI-293; the list below is the 5 Nov one, see `docs/LAUNCH-PLAN.md` for the current one)

- **Accounts:** no sign-up or sign-in exists; Apple and Google are stubs (097, 133).
- **Payment:** Stripe is not connected and the price is still US$50. You need to open Stripe and tell it what the service does (097, 137).
- **Clean, cleared stems:** customers would get HTDemucs, whose weights are not cleared. Best local candidate is 7.4, 8.9, 7.4 out of 10 on 3 songs (107, 126).
- **Create-mix and My mixes:** no zip upload, track lines or mix list (133, 134).
- **24-hour rule and email link:** code and Terms still say 48 hours, and nothing sends email (134).
- **8-hour mixes:** code stops at 6 hours, and 8 hours has never been rendered (138).
- **Website:** v1 rejected, v2 not finished, no audio graphics, no About page (130, 132, 139).
- **Server:** none chosen, no `.com`/`.ae` routing; needs your go-ahead (060, 136).
- **Unmerged work and legal blanks:** real-job proof is in PR #167 and takedown in PR #152. Terms, Privacy and Copyright still have blanks for company and address (096, 102).
- **Your ears:** no current mix has been heard, and chorus finding is right on 19 of 28 unseen-song runs (055, 077).

## Mixing engine

- [~] DJAI-144: fix what you heard on the latest mix (5 joins, bridge horrible); critic must catch them. In progress.

- [~] DJAI-002 Live-DJ overlaps, not fade-out automix. Built, measured. One draft listened: good, not perfect.
- [-] DJAI-003 Switch in last 4-8 bars of chorus 2. Replaced by 054 and 069.
- [x] DJAI-004 Never two vocals together. Built, measured: critic check, 0 blocking on 10-song set. Not listened.
- [-] DJAI-005 Nearby tempos only. Replaced by 053.
- [x] DJAI-011 Intro is 8 bars by real tempo. Built, measured by critic. Not listened.
- [~] DJAI-012 Real 8 bars first, else 4 bars twice. Built as 4 bars twice; real-8-first not found in `intro.py`.
- [~] DJAI-013 Intro bed: own drums, no vocals, quiet melody. Built. Only as clean as the stems (107).
- [~] DJAI-014 Keep the song's own kick and rhythm. Built from own stems. Not listened on new engine.
- [x] DJAI-015 No gap at bar 8 to 9. Built, measured: joins within one sample. Not listened.
- [x] DJAI-020 Keep song body; no forced extra kicks. Built. Not listened.
- [-] DJAI-022 Outro after chorus 3. Replaced by 069 (DJ mix) and 074 (full songs).
- [-] DJAI-023 Sweep inside outro bar 8. Replaced by 058.
- [-] DJAI-024 Cut after chorus 3 with proof files. Replaced by 069 and 049.
- [~] DJAI-025 Smooth fades, effects fit the bar. Built, measured. Not listened.
- [-] DJAI-026 One gain to -3 dB, no limiting. Replaced by 068.
- [x] DJAI-032 Show 3 or more real songs in a row. Built, measured: 10-song set. One draft listened.
- [-] DJAI-050 First 3-song mix. Rendered, you rejected it by ear; replaced by 052 to 058 and 069.
- [-] DJAI-052 Bass moves over 8 bars, A gone after bar 8. Bass timing replaced by 055.
- [x] DJAI-053 Meet at midpoint, 10 BPM limit, return slowly. Built, tested, measured by critic. Not listened.
- [x] DJAI-054 16-bar chorus uses second half; vocals right after intro. Built, measured. Not listened.
- [~] DJAI-055 Main overlap: B up, B bass low, bass cross by bar 7. Built, measured. Waiting for your ears.
- [x] DJAI-057 Echo and riser in last bar. Built, measured. Loudness part replaced by 068. Not listened.
- [x] DJAI-058 Effects end exactly on the bar line. Built, tested, critic check. Not listened.
- [~] DJAI-063 DAW-strength engine, free sounds. `daw/` built but the live mixer does not use it; sound library optional.
- [-] DJAI-066 Gentle per-song limiter. Replaced by 068; limiter still used for quiet songs (086).
- [~] DJAI-068 Songs peak at -3 dB, hard limit on mix. Superseded by DJAI-347. Built, measured. Waiting for your yes (086).
- [x] DJAI-069 DJ-edit format: intro, chorus, verse 1, mix chorus. Built, measured. Not listened. Ledger text is stale.
- [x] DJAI-073 Half and double-time blends. Built, tested. Not listened.
- [~] DJAI-074 Full-songs preset. Built. Only score: 3.9/10 on 3 songs (early). Needs a re-render.
- [x] DJAI-075 No song over 2 minutes. Built, measured: Zina 150 to 120 s.
- [x] DJAI-076 Half-time transition ends with the chorus. Built, measured: 0.000 ms on 2 joins.
- [~] DJAI-085 Fills audible, even on a phone. Built, critic check. You have not re-heard them.
- [~] DJAI-086 Your decision: keep songs within 1 LU? Built and on. Next: your yes or no.
- [x] DJAI-090 Vary effects, no same sweep. Built: picks per join, critic flags repeats. Not listened.
- [~] DJAI-091 Generated transition when no neighbour fits. Built. MC vocals need recordings we lack. Not listened.
- [~] DJAI-092 Scratches as a transition. Built as tempo-locked emulation. Not listened.
- [x] DJAI-113 Tame strong melodies in overlaps. Built, in golden test. Not listened.

## Stems

- [-] DJAI-027 Clean vocals, melody, rhythm. Replaced by 112.
- [~] DJAI-028 Keep snare, clap and hi-hat detail. No blanket filter. The judge cannot fully measure this.
- [-] DJAI-029 Separation under US$0.10 a song. Replaced by 107 and 114: no paid service.
- [-] DJAI-103 Local stems at MVSEP quality? Replaced by 107 and 112.
- [-] DJAI-107 Build our own stems. Bench and candidates exist. None cleared and good enough yet. Superseded by DJAI-182 and DJAI-185 (pretrained models plus our upgrades), then DJAI-241.
- [x] DJAI-110 Customers' songs never go to MVSEP. Off by default, tested. Self-built stems tracked in 107.
- [-] DJAI-112 Internal only, three clean stems, local. Not served by the API. "Clean" not reached. Superseded by DJAI-241 (four stems: Vocals, Drums, Bass, Melody).
- [-] DJAI-126 Reach 9/10 with no training. Best candidate 7.4, 8.9, 7.4. Local-stems branch has no new commits yet. Superseded by DJAI-195/198 targets and DJAI-241.
- [-] DJAI-141 Reconfirmed: internal, three clean, local. Same state as 112 and 126. Superseded by DJAI-241 (four stems).

## Critic and ears

- [~] DJAI-147: study 2 example DJ sets, keep only aggregate numbers, delete the audio.
- [~] DJAI-148 Study how music shifts between songs: scratches, wordplay, 3Style style; not timestamps. Study written. Nothing in the engine, not listened.

- [~] DJAI-146: raise critic standards to producer level; judge each transition; strict scoring. Waiting on your DJ sets as a reference. Update 10 Nov: critic standards #173 and study rules #176 merged; reference sets still wanted.

- [~] DJAI-008 Engine judges without your corrections. Critic and revise loop built. Not proven by ear.
- [~] DJAI-010 Reject harmonic, vocal and energy clashes. Built on key; real chord clash in PR #168, not wired in.
- [~] DJAI-031 Test 10 songs per genre. 40 songs run, not 10 per genre.
- [-] DJAI-034 Old mixes you accepted. Old engine only; history.
- [-] DJAI-078 10 more test songs from you. Replaced by 081.
- [x] DJAI-079 Prove the work: all 10 play, no blocking. Measured: 9.4/10, 0 blocking. Not listened.
- [x] DJAI-081 Test data: 30 private songs, 10 open songs. In use.
- [~] DJAI-083 Ears of a senior producer. Critic, revise loop, hold-for-review built. Not comparable to one yet.
- [x] DJAI-089 Your note on first draft: good, not perfect. Recorded; that draft only.
- [x] DJAI-109 10-song set is enough to judge. Applied.
- [~] DJAI-114 Avoid outside services; judgement beyond your ears. Critic is not there. LRCLIB and ReccoBeats remain. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-116 Producer checks as a build list. 16 built, 14 open in `docs/PRODUCER-CHECKLIST.md`.

## Set planning

- [-] DJAI-056 Later: scratches, energy flow. Replaced by 092, 071 and 072.
- [x] DJAI-059 Order by BPM, energy, key; client requests; effect bank. Built, measured. Date replaced by 128, hosting by 060.
- [x] DJAI-071 Understand energy; no calm after peak. Built, measured: 0.80 against published values. Not listened.
- [x] DJAI-072 Energy trend rises through the set. Built, measured: 0.79 on 28 songs. Not listened.

## Structure

Includes track analysis.

- [~] DJAI-006 Analyse beats, key, sections, energy, lyrics, instruments. Mostly built. Key weak; instruments not done.
- [~] DJAI-007 All languages, including Arabic. Arabic family 6/8 in-sample. Arabic rhythm and structure unproven.
- [~] DJAI-016 Enter on first main vocal. Built, measured. Some songs still flagged.
- [-] DJAI-017 Vocal level as a hint. Replaced by 070 and vocal-stem onsets.
- [-] DJAI-018 Match reference words to the real file. Replaced by 070.
- [-] DJAI-019 Old lyric design. Replaced by 070.
- [~] DJAI-021 Coloured waveform and grid. Data built. Not shown on any page.
- [-] DJAI-043 Lyric specialist. Replaced by 070 and 115.
- [~] DJAI-044 Waveform beyond Rekordbox. Data only; no viewer.
- [~] DJAI-046 Analyse every track first, one record. Built. Key weak; real-job proof in PR #167.
- [-] DJAI-047 Genius-labelled sections. Replaced by 070 and 115. Optional imported labels remain.
- [~] DJAI-062 Beat Rekordbox and Serato. Grid close by drum agreement, no human labels. Beat 1 and key behind.
- [x] DJAI-070 Section cues from online lyrics. Built, measured: found on 30/30. Accuracy is 077.
- [~] DJAI-077 Find the chorus exactly. Measured: start 91% on 16 songs; 19 of 28 unseen runs.
- [~] DJAI-088 Recovered rules. Verse rule built. "Any track" unproven; per-song files not built. Needs your confirmation.
- [x] DJAI-115 Online lyrics allowed. LRCLIB only, no Genius code, kept in job folders.

## Web app and accounts

- [x] DJAI-001 Upload, pick length, optional request, get a mix. Built. Real-job proof 49/49 in PR #167, unmerged. Done: Built; real-job proof 49 of 49 on the real engine (PR #167); length now comes from the quote (DJAI-222, #236). Not yet live.
- [ ] DJAI-097 Sign up with Apple, Google; pay by Stripe, Apple Pay, Google Pay. Stubs only, on an unmerged branch. Update 10 Nov: email-code sign-up #224 and Stripe Checkout test mode #230 merged; Apple and Google sign-in not built.
- [x] DJAI-133 Create-mix flow: sign up, files or zip, track lines. Not built. Next: after accounts. Done: Built and tested: accounts #224, zip or individual files #217, site flow #235. Not yet deployed.
- [ ] DJAI-134 My mixes, 24 hours, email link. Delivery part superseded by DJAI-334. Not built. Code says 48 h. Branch opened, no commits of its own. Update 10 Nov: My mixes #235 and 24 h limit #243 merged; emailed link proven only with dry-run mail.

## Payments and pricing

- [-] DJAI-064 Priced per hour, two presets, keep invoice. Built. Price replaced by 137, 48 h by 134. Superseded by DJAI-137, then DJAI-208 and DJAI-222.
- [x] DJAI-067 Bill real length, no VAT line, hide clean. Built, tested.
- [-] DJAI-137 AED 100 an hour flat, Stripe fees absorbed. Not built. Code charges US$50. Superseded by DJAI-208 (AED 99 an hour) and DJAI-222 (quote from the songs). Price superseded by DJAI-333 (AED 99, 3 Dec 2026).
- [ ] DJAI-138 Max 8 hours, one file, never segments. Customer-chosen length part superseded by DJAI-344 and DJAI-343. One file today. Cap is 6 h; 8 h never rendered.
- [~] DJAI-142 No VAT on price or invoices. No VAT line today. Next: your accountant checks the registration rule.

## Legal

- [~] DJAI-096 Protective terms for an international app. Drafted. Blanks remain; the risk stays with you.
- [ ] DJAI-102 Add this activity to your UAE licence. Next: you ask the licence provider and Stripe.
- [-] DJAI-104 How long may we keep songs? Replaced by 134. Open: delete songs and stems at render?
- [x] DJAI-105 No lawyer; Claude drafts. Done in `docs/legal`. Not legal advice.
- [~] DJAI-106 Responsibility stays on uploaders. Tick and evidence built. Takedown and strikes in PR #152; no accounts. Update 10 Nov: takedown in PR #152 merged; accounts now exist (#224).
- [x] DJAI-135 Age: 18+ or local majority, self-declared. Tick box and record built, tested.

## Brand

- [x] DJAI-093 Brand before web design. Done: 129.
- [-] DJAI-101 Name rule, 5 clean names. Replaced by 121.
- [-] DJAI-108 Arabic roots in names? Settled by 111: none.
- [x] DJAI-111 Catchy, futuristic, wider than mixing. Name done. Site copy is tracked in 130.
- [x] DJAI-118 A really pro logo. Done: brand kit.
- [x] DJAI-121 Final name Sonobolt. Your choice with the Sonos risk known. No trademark filed; handles are yours to register.
- [x] DJAI-123 Fonts: Martian Mono, Host Grotesk. In the kit.
- [x] DJAI-124 Splice wordmark, black and white. In the kit. Kit notes the wordmark tuning still needs your eye.
- [-] DJAI-125 Symbol B, slanted step. Replaced by Slit symbol (129).
- [x] DJAI-129 Slit symbol, brand final. Kit on `main`. No professional trademark search.

## Website

- [-] DJAI-094 Futuristic, pro, smooth, fast. v1 rejected; v2 running. Superseded by DJAI-179 and DJAI-186; site accepted DJAI-292.
- [-] DJAI-130 Premium rebuild, no legal text on homepage, wider audience. v2 not delivered. PR #169 auto-merge is off. Superseded by DJAI-179 and DJAI-186; site accepted DJAI-292.
- [ ] DJAI-132 Graphics from real audio analysis. Not started. Update 10 Nov: app pages draw the mix's own landscape (#239).
- [ ] DJAI-139 Founder story, About page, story across the site. No page yet. Press kit in 143.
- [~] DJAI-140 Hold venue marketing until you approach them. No campaign runs. To fix: "for stores" wording in `pricing.py`.
- [~] DJAI-143 Press kit used for About; no client logos or implied endorsement. Kit received, page not built, kit not in repo.

## Mobile and stores

- [ ] DJAI-095 App Store, Google Play, then social pages. After the web app. Icons ready in the kit.
- [~] DJAI-119 Web and mobile look the same. Shared tokens; screens in PR #169. No native app.

## Hosting and operations

- [~] DJAI-145 Your delivery checks: domains bought, Cloudflare and RunPod keys on GitHub secrets. Hero line and logo-free client credits await your OK.
- [-] DJAI-035 Work on Ubicloud. Replaced by 051 and 099. GitHub stays the source of truth.
- [~] DJAI-038 Delete useless local copies safely. Done 16 Oct. About 40 worktrees now on your PC.
- [-] DJAI-040 No Ubicloud spending limits. Account suspended; replaced by 099.
- [-] DJAI-042 Five-day target. Replaced by 128.
- [x] DJAI-048 Handover on 16 Oct. Done: `docs/archive/CLAUDE_HANDOVER_20261016.md`; replaced by `HANDOVER.md` (DJAI-187).
- [-] DJAI-051 Cloud workspace only. Replaced by 099.
- [x] DJAI-060 No hosting until the app is right. In force: nothing hosted.
- [-] DJAI-098 Launch 8 Nov. Replaced by 128.
- [x] DJAI-099 Work runs on your PC. In `AGENTS.md`.
- [-] DJAI-117 Sonobolt domain; Vercel or Cloudflare site, engine elsewhere. Domain bought by you. Hosts not chosen. Superseded by DJAI-213, 216 and 219 (pay per use, Azure UAE, sonobolt.com).
- [~] DJAI-120 Reliability over small costs. Retry, restart and health in PR #167. No live server or backups. Update 10 Nov: retry, restart and health merged (#167); backup job #267 merged but no live server or key yet.
- [-] DJAI-136 `.com` main, UAE goes to `.ae`, low delay, server location. Not built. Next: pick a server near the UAE. Superseded by DJAI-247 (both domains served with hreflang, no IP redirect) and DJAI-261/262 (GeoIP).

## Code quality

- [~] DJAI-149 Overnight, carry on; major progress expected. PRs landing; your ears have not judged the result.
- [x] DJAI-150 Use Edge for browser checks. Extension not connected; checked with `gh`. Done: Browser work done in Edge in the local session, 9 to 10 Nov (DJAI-220, DJAI-258).
- [~] DJAI-151 Fix wrong GitHub settings. Repo settings done. Yours: billing check, Dependabot alerts, delete 5 old secrets.
- [x] DJAI-152 He can't listen for now, and no cloud session for now. Work continues; independent review clears merges.
- [~] DJAI-153 Engine upgrades by knowledge, reasoning and logic, not trial and error, with a clear plan. Plan: `docs/ENGINE-PLAN.md`. Building; not listened.
- [~] DJAI-154 All engine plan targets finish today; no invented dates. Building in parallel.
- [~] DJAI-155 No MC shouts, ever. MC shouts code removed (#200). Scratches: real study and build from the song. Started; not listened.
- [~] DJAI-156 Launch worldwide; company decided later. EU and UK representatives and consumer build still needed.
- [x] DJAI-157 Delete songs and stems when the mix is ready. Being built. Done: Songs and stems deleted when the mix is ready (#189, deletion proof #222).
- [~] DJAI-158 Entity quotesdone technologies; emails info@ and support@sonobolt.com. Being applied. Address and phone open.
- [~] DJAI-159 DMCA agent. Filing being prepared; account and fee are yours.
- [x] DJAI-160 Cloudflare and Tasjeel setup in Edge. Blocked until the extension is connected to Edge. Done: sonobolt.com and sonobolt.ae zones active on Cloudflare (HANDOVER.md, docs/OWNER-LATER.md, 10 Nov).
- [x] DJAI-161 RunPod test. Waiting for your go on the justification. Done: RunPod test run 5 Nov, US$0.16 (PR #194, docs/GPU-TEST.md).
- [~] DJAI-162 New hero line needed. Name and credits confirmed.
- [~] DJAI-163 Remove old files behind a tag; delete MVSEP stems after the comparison. Started. Update 10 Nov: files removed (#182, tag archive/codex-era-20261105); MVSEP stems deletion open.
- [x] DJAI-164 Hero line chosen: Bring the songs. We'll play the set.
- [x] DJAI-165 RunPod test, when the build is nearly ready. Done: RunPod test run (PR #194, docs/GPU-TEST.md).
- [~] DJAI-166 Social profile pictures and covers. Built, PR #183; not uploaded.
- [x] DJAI-167 Skills checked for stems: none for separation; PyTorch and benchmark skills used.
- [~] DJAI-168 Tasjeel settings check. Yours: click the `.com` verification email. Cloudflare move in progress.
- [x] DJAI-169 RunPod test, US$10 cap. Running. Done: Run finished: US$0.16 spent, results in docs/GPU-TEST.md (PR #194).
- [~] DJAI-170 WHOIS company quotesdone. In progress. Licence activity: you, later.
- [x] DJAI-171 No marketing in Europe at launch; open worldwide. Representatives only before marketing there or if European users grow.
- [~] DJAI-172 Country block and UAE to .ae redirect. Set at launch; your choice of countries pending. Update 10 Nov: country source is DB-IP GeoIP in the image (#262); .ae handled by DJAI-247, no IP redirect.
- [-] DJAI-173 Stripe and payments, later on the website stage. Superseded by DJAI-205 (Stripe first); test-mode Checkout is PR #230.
- [x] DJAI-174 Phone and Dubai-only address given; applied to legal drafts. Licence activity: you check, AED 200 at most.
- [x] DJAI-175 No VAT yet, below threshold. Watch AED 375,000 across the business; accountant to confirm once.
- [~] DJAI-176 Launch in the UAE first; others after about a month. Terms set; country gate to build.
- [-] DJAI-177 Stem separator built and trained by us from scratch. Replaced by 182 and 185: pretrained models plus our upgrades, no paid training.
- [-] DJAI-178 Stems: no third party, deep study, strong code, gate at 8, Arabic later. Replaced by 182 and 185.
- [~] DJAI-179 Website v3 from a new brief: 60 fps, real 3D, standard tabs and dropdown, upload motion, unique, top-tier copy. Zip rejected (181); concepts combined (186); combined build not started. Update 10 Nov: owner accepted the site (DJAI-292); site 8/10 upgrade is PR #272 (open).
- [~] DJAI-180 Lyric video at launch. Code in PR #195 (off by default); creative work paused (184).
- [~] DJAI-182 Pretrained local stems, no paid training. Landing; researching better models. Update 10 Nov: local stems on main (#198).
- [~] DJAI-183 Website background alive throughout. Prototypes exist; combined build (186) not started.
- [ ] DJAI-184 Lyric video needs real emotion and story. Paused; stems, website and code arrangement first.
- [~] DJAI-185 Stems: existing trained models with our upgrades on top. On main; upgrades in progress. Update 10 Nov: local stems on main (#198); scoreboard code in #275.
- [x] DJAI-009 Keep researching better tools. Standing; reports in `docs`.
- [-] DJAI-030 Solve stems, cue, intro, then mixing. Replaced by 127.
- [-] DJAI-036 Exact-head proof before merge. Replaced by 049 and 122.
- [x] DJAI-037 No audio, weights or credentials in Git. No audio or weight files tracked. Credentials not scanned here.
- [x] DJAI-039 Keep working without routine questions. Standing.
- [x] DJAI-041 Keep notes, be candid. Standing: ledger and this file.
- [x] DJAI-049 Lean rebuild: one branch, plain tests. Done.
- [x] DJAI-080 Parallel agents, PRs, no audio in Git. Standing: `scripts/ship.sh`.
- [x] DJAI-082 Install helpful tools. Done as needs came up.
- [~] DJAI-084 Foundation first. Analysis v2 and DAW core built. Mixer not moved onto it.
- [x] DJAI-087 Use many agents. Standing, in use.
- [x] DJAI-100 Claude does all the work; nothing depends on Canva. Standing. Brand kit is files in the repo.
- [~] DJAI-122 Merge on green, organised code. `test` check required. `mix.py` not split on `main`; 71 dead workflows remain.
- [~] DJAI-127 Raise the standard, then build the brain. Golden test and structure split merged. Mix split on a branch.
- [-] DJAI-128 Launch 15 Nov, milestone by 8 Nov. Brand kit done. Stems on 8 genres not done; mix split and real-job proof not merged. Superseded by DJAI-293 (launch Mon 16 or Tue 17 Nov).
- [x] DJAI-131 Every instruction in ledger and checklist. This file; rule in `AGENTS.md`.
- [x] DJAI-186 Website: combine all four concepts into one journey (Desk, Lock, Driver, Range). Built as the home page of `site-v3` on branch `claude/site-journey-20261108` (PR pending review); separate concept pages removed, tag `archive/site-v3-concepts-20261108`. Not run on a real phone; 60 fps on iPhone 13 / S22 not established. Done: Built and merged (PR #207); site accepted by the owner 10 Nov (DJAI-292).
- [~] DJAI-187 Handover on GitHub as the source of truth; audio by address. `HANDOVER.md` and `docs/SETUP.md`; songs 31 to 40 are in no release.
- [~] DJAI-188 No open PR left for next week. Changed: four PRs (#186, #195, #196, #204) stay open into next week at his choice; listed in `HANDOVER.md`. Update 10 Nov: #195 and #196 still open.
- [~] DJAI-189 Stems: combine pretrained models with our own filtering; not risk-free. Local stems on main; best-set research running.
- [ ] DJAI-190 Learning over time in the structure; customer audio excluded. Not built.
- [ ] DJAI-191 Lyrics checked by browsing; lyric terms and copyright on the legal list. Not built.
- [ ] DJAI-192 Licence activity, AED 200 at most. Yours to check.
- [x] DJAI-193 Rejected work is cleaned out at once, kept only in `archive/` tags. Applied; rule in `AGENTS.md`.
- [x] DJAI-194 Website always on Cloudflare with an "Under development" mark: https://sonobolt-preview.pages.dev/ (verified with curl).

## Later features

- [ ] DJAI-033 Clean versions, explicit words silenced. Not built; hidden in pricing.
- [ ] DJAI-045 SuperSimpleDrum as a reference. Research hint; not used.
- [ ] DJAI-061 Genre remixes. Research only: `docs/REMIX-RESEARCH.md`.
- [ ] DJAI-065 Wordplay and advanced techniques. Not started. Scratches are in 092.
- [-] DJAI-195 Stems paused until next week, when he explains how it works. Method: all models' data side by side, each one's method and score, how to raise it. Target: no genre below 8, average 8.5 to 9. Now: EDM 6.7, Metal 7.0, World 7.0; data in `docs/STEM-MODELS-RESEARCH.md`. Superseded by DJAI-198 (stems restarted in parallel).
- [x] DJAI-196 Merges are Claude's technical decision (independent review + green CI on the exact head); never ask the owner. Applied.
- [x] DJAI-197 Stem method is already in the ledger (DJAI-195); finish code arrangement first, then stems. Applied.
- [~] DJAI-198 Stems started in parallel with the code-arrangement review. Step 1 (public data and methods): `docs/stems/MODEL-LANDSCAPE.md`. Local measurement in progress.
- [x] DJAI-199 Legal pack finalized by plan + red-team, UAE and international. Merged (PR #186, #215); launch code fixes in progress (PR #212, #214). Done: Legal pack merged (#186, #212, #214, #215, #218); lawyer review is a separate owner item (DJAI-105).
- [x] DJAI-200 No lawyer (agent studies UAE law itself); trade-licence activity dropped; music responsibility on the customer is the legal agent's core task. Applied.
- [x] DJAI-201 Ponytail, browser tools and Agent Reach in all work. Applied; Agent Reach installed by the owner 8 Nov.
- [~] DJAI-202 PostHog: EU project set up 9 Nov (client IP discarded, no session replay, 1 year retention, DPA signed); key in repo variables for the production build only. Consent banner already in the site. Update 10 Nov: ledger says the DPA is signed (9 Nov); production site build gates analytics on it (#264).
- [~] DJAI-203 Account sign-up: name, phone, email, date of birth, email code, IP and approximate location; Terms accepted at sign-up; rights confirmed per upload; no copies kept. Documents done (PR #215); code A1 to A10, D1 to D11 open. Update 10 Nov: sign-up with email code, Terms acceptance, account deletion merged (#224).
- [x] DJAI-204 E-trader licence (software house and portal) covers the platform; no LLC. Applied in the legal pack.
- [ ] DJAI-205 Payments: Stripe first, alternatives if refused; Claude drafts, owner approves any message to Stripe; mobile app with in-app purchase. Not started. Update 10 Nov: plan #213, Checkout authorise-then-capture test mode #230; live test payment and refund open; mobile in-app purchase not started.
- [x] DJAI-206 Whole UAE, not Dubai-only; address Botanica, JVC, Dubai. Legal documents on `claude/legal-followup-20261108`. Done: UAE-wide, Botanica JVC address in the legal documents (#216, #218).
- [x] DJAI-207 No VAT until registered. Terms 10.3; invoices without VAT (B2).
- [~] DJAI-208 AED 99 per hour, website and app. Legal documents on `claude/legal-followup-20261108`; code and site copy open. Update 10 Nov: pricing.py is AED 99 and terms updated; site copy to verify.
- [x] DJAI-209 Claude checks the Arabic and legal texts; no human reviewer. Applied (`docs/legal/AR-CHECK.md`).
- [x] DJAI-210 Address without unit number: Botanica, JVC, Dubai. Applied.
- [~] DJAI-211 Production checklist audited (`docs/PRODUCTION-READINESS.md`, PR #223); launch items in progress. Update 10 Nov: audit merged (#223); caps, Caddyfile, Docker, accounts, payment merged (#224, #225, #230); rows remain in docs/PRODUCTION-READINESS.md.
- [~] DJAI-212 Technical, legal, data and merge decisions are Claude's; owner gives direction only. MUSDB dropped; licence-safe stems test set in progress.
- [~] DJAI-213 Pay per use only, no monthly server; GPU per use. Supersedes DJAI-117 hosting. Design being revised to UAE-only GPU (first draft picked RunPod); not merged. Update 10 Nov: design #231, Azure Bicep #238, first-deploy runbook #254, image #257 merged; deploy blocked (OWNER-LATER).
- [x] DJAI-214 Stripe on his existing QuotesDone account (no separate account); statements read QUOTESDONE* SONOBOLT. Merged in PR #230.
- [x] DJAI-215 Supabase offered; not needed (decision recorded).
- [~] DJAI-216 GPU: RunPod for build/test (test audio only); production order superseded by DJAI-345 (no Azure). Was: production Azure UAE, else AWS UAE, else RunPod. Plan in PR #231. Update 10 Nov: plan #231, infra #238, #254 merged; GPU quota request 2611100050003148 open.
- [x] DJAI-217 Zip or individual uploads (done); ClamAV malware scan of every file (in progress). Done: Zip or single files (#217 path) and ClamAV scan, fail closed (PR #234). Live scanning needs the deployed sidecar.
- [x] DJAI-218 Arabic term مكس / مكسات / مكساتي everywhere (in progress). Done: Arabic term applied (PR #232, #218 documents).
- [~] DJAI-219 sonobolt.com primary, sonobolt.ae redirect at go-live; app email via notify.sonobolt.com (domain verified). Update 10 Nov: GeoIP #262, site production #263, .ae #269 merged; app DNS waits for the deploy.
- [x] DJAI-220 Browser setup done by Claude on his laptop; account creation and blocked saves were his clicks.
- [x] DJAI-221 All customer pages in the site design; old plain pages removed or redirected (site wiring PR). Done: Customer pages rebuilt in the site design (#235, #239, #268).
- [~] DJAI-222 Quote the mix from the uploaded songs (estimate, band, hold at the top, bill the exact delivered minutes) instead of customer-chosen hours. Server done in PR claude/length-estimate-20261109; Create page and Terms 10.1/10.2 wording pending. Update 10 Nov: server merged (#236).
- [x] DJAI-223 Whole web app in the four-concept world (Desk, Lock, Driver, Range). Prototype in draft PR #239; round 2 in progress. Done: App pages in the four-concept world (#239), polish #268.
- [~] DJAI-224 All motion at 60 fps or better, measured per page; long frames being removed.
- [x] DJAI-225 Card hold = estimate + 10%, charge the exact delivered minutes, never above the hold. Merged in PR #236.
- [~] DJAI-226 Launch gate: own stems numbers, 10-genre stems test, judged trial mix the owner hears, soft launch, then scratches. Owner-listening gate superseded in part by DJAI-352.
- [x] DJAI-227 Mix made in about its own length; 24 h hard limit; email alerts to the owner; legal texts at 24 h (PR #241). Done: 24 h job limit and alert emails (#243), legal texts (#241).
- [~] DJAI-228 DJ mixes: delete originals once their edited excerpts are made (with part C).
- [~] DJAI-229 DJ listener + automatic join repair; local models only, no customer audio to any cloud; rating page for the owner. Update 10 Nov: listener, rating page and opt-in repair merged, uncalibrated (#249). Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-230 Owner's end-to-end workflow: gaps found; peak gain ride, two shapes, receipts/downloads/reminders, no-post-chorus test in progress; WhatsApp after soft launch; no BCC copies. Update 10 Nov: no-post-chorus test #247 and gain ride #248 merged.
- [~] DJAI-231 Lyrics/song ID safe version: no outside lyrics, no song-ID service at launch (monthly fees); licensed lyrics only for the lyric video.
- [~] DJAI-232 Social media: Instagram + LinkedIn, then Facebook, then TikTok/Snapchat (owner creates accounts). LinkedIn page created 14 Nov (DJAI-319).
- [~] DJAI-233 Clean code: proper software engineering, no messy code (audit done, cleanup in progress). Update 10 Nov: code-health cleanup merged (#252).
- [~] DJAI-234 Customer has no say in tempo; only the energy direction is theirs (two-shapes review). Update 10 Nov: two shapes merged (#246).
- [~] DJAI-235 BPM-gap bridge: key-matched instrumental beat, 16 bars (8 tempo ramp with scratches, 8 blending the next intro), next vocal on bar 17; licence-safe sources (prototype, owner listens to demos).
- [-] DJAI-236 Scratches rejected ("you didnt study what scratches are"): #242 closed and archived; restart from a real study and reference recordings, his ear first. Superseded by DJAI-289, 290 and 291 (rebuild against real references). Owner-listening gate superseded in part by DJAI-352.
- [-] DJAI-237 Bridge and scratches parked: the last work before launch, after a proper study (supersedes the DJAI-226 order; which launch is confirmed on reopening). Bridge half superseded by DJAI-285; scratch half by DJAI-243 and DJAI-289 to 291; launch order by DJAI-238.
- [~] DJAI-238 Launch = sonobolt.com live for the owner (social later); trial mix with 10 nearby-BPM songs, no bridge.
- [~] DJAI-239 Caps: Azure US$50/month (80% alert); fine-tune US$24 total, US$6 per run.
- [~] DJAI-240 Research data allowed while building; MUSDB evaluation-only on RunPod; heavy tests on RunPod with minimal uploads.
- [~] DJAI-241 Final stems table (exactly four stems): Sonobolt Vocals/Drums/Bass/Melody vs every public model; named ours only if fine-tuned and better. Update 10 Nov: scoreboard harness merged (#275); the final table and owner listening (DJAI-275) are open.
- [~] DJAI-242 Order of work: merges on green CI at the exact head (blocked by GitHub Actions billing since 10 Nov 10:30 UTC); #246, #239; secret-free workflows (#254 Azure OIDC, #258 Stripe and RunPod); #254/#257 then deploy; fine-tune to the four-stem scoreboard. No secrets in chat.
- [~] DJAI-243 Scratching: study the owner's 15 YouTube lessons (fetched 10 Nov into the private draft release djai-private-scratch-lessons-20261110), report what was learned, then build it in our code with demo clips for his ear. Bridge stays parked. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-244 More parallel agents; Sonnet or Haiku for simple tasks.
- [x] DJAI-245 Browser and laptop items kept as points in docs/OWNER-LATER.md; a local session does them in Edge, the owner only for passwords and payments. Done: docs/OWNER-LATER.md exists and is the working list.
- [x] DJAI-246 No RunPod top-up now: runs spend inside the about US$13 balance (floor 0), refill after; US$24 total holds. Done: Settled 10 Nov: runner floor keeps spend inside the balance (docs/OWNER-LATER.md).
- [ ] DJAI-247 UAE visitors on sonobolt.ae (SEO), others on sonobolt.com: both domains serve the site with hreflang, no IP redirect (proposal awaiting his OK); .ae name servers at Tasjeel first. Update 10 Nov: both domains built and attached (#268, #269); .ae name servers on Cloudflare; still to go live.
- [x] DJAI-248 One Stripe account (QuotesDone); statement QUOTESDONE* SONOBOLT; invoices "Sonobolt, a service of Quotesdone Technologies" (already in code).
- [x] DJAI-249 Sonobolt letterhead invoice and Sonobolt-branded Stripe payment page, distinct from QuotesDone documents. Done: Sonobolt letterhead invoice and branded Stripe Checkout (PR #260).
- [~] DJAI-250 Scratch prototype: play-position curve + fader gate on the beat grid; demo clips for his ear first. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-251 Scratch sounds: licence check of the owner's sources; blend chain (timing, EQ pocket, shared reverb, ducking, saturation, crackle) in the prototype.
- [~] DJAI-252 Scratch polish: Haas widening (no mono check, owner), delay throw on the last scratch, parallel compression, end limiter.
- [~] DJAI-253 Scratch transitions: power-in, hard cut + bridge (demo only; bridge parked), pitch-ramp outro, delay-throw cross-fade; scratch ends just before B's beat 1.
- [~] DJAI-254 Backspin slam (16th of silence, impact on B's beat 1) and the rules: contrast, energy matching, volume pocket +1-2 dB.
- [x] DJAI-255 Sonobolt receipts are our own emails (built); Stripe's account-wide receipt emails off: checked 10 Nov, already off in live, and QuotesDone requires them off.
- [ ] DJAI-256 Cleared scratch sounds (Freesound CC0, Citizen DJ public domain) fetched in the local session into a private release.
- [-] DJAI-257 Scratch demos v1 not accepted (too loud, white noise, popping, not smooth, not blended); v2 to fix each, judged by his ear. Superseded by DJAI-281 to 287, then DJAI-289.
- [~] DJAI-258 OWNER-LATER items done in the local session on 10 Nov (OIDC, environments and keys, Stripe emails, cleanup, lessons, Freesound clips, country source decided); open: Citizen DJ clips; after the deploy: app DNS and Pages domains (cloud), SMTP username and delete lock (local). A10 quota requested (support request 2611100050003148); Cloudflare token has DNS Edit on the two zones. Update 10 Nov: OIDC subject fix PR #274 open.
- [x] DJAI-259 GPU: RunPod for all work before launch; Azure always for the public service (A10 quota request needed before launch). Azure part superseded by DJAI-345; RunPod part refined by DJAI-342.
- [x] DJAI-260 Sessions share state only through GitHub: nothing settled is asked twice; local output goes to a private release at once; OWNER-LATER marks each point Local or Cloud.
- [~] DJAI-262 sonobolt.com live: #246, #239, #263 site + domains, #262/#257/#254, image, Azure deploy, app.sonobolt.com DNS; backup key one local step. Update 10 Nov: #246, #239, #263, #262, #257, #254 merged; Azure deploy blocked on the OIDC subject command.
- [-] DJAI-263 Scratch v3: level from his lessons, scratches composed into the groove; competition routines to study (local fetch). Superseded by DJAI-289 to 291.
- [~] DJAI-264 Scratch rulebook + judge + gate, calibrated on his rejections and his lessons; demos only after the judge passes.
- [~] DJAI-265 Stems in parallel: #251 second grid and held-out clip; #255 runnable; scoreboard harness; RunPod runs after #258.
- [-] DJAI-266 Site intro (logo reveal, Enter, dive) and category hub: prototype on the preview, his approval before production. Superseded by DJAI-267 (intro and hub straight to production); built in PR #266.
- [~] DJAI-267 Intro and hub straight to production; SEO + UI lists (corrections noted); Search Console/backlinks owner steps. Update 10 Nov: intro and hub #266, SEO #268 merged; Search Console is the owner's step.
- [~] DJAI-268 Gate 0 amended: drums pilot must cut melody-in-drums leak by 3 dB on the 13 EDM windows.
- [~] DJAI-269 Site checklist (scroll, meta, favicon, titles, images, mailto/tel, links, mobile menu, placeholders, devices, empty/error states) to an "outstanding, high-tech" bar. Update 10 Nov: SEO and phone polish merged (#268, #271).
- [~] DJAI-270 Security review against the owner's CWE list, fixes with tests. Update 10 Nov: CWE fixes in PR #265 (open).
- [~] DJAI-271 Site checklist: CTA above the fold, titles, descriptions, share image, sitemap, robots, alt text, sticky mobile CTA, form errors, thank-you page, cookie banner, privacy page, analytics (consent-gated), real contacts. Update 10 Nov: SEO and phone polish merged (#268, #271).
- [x] DJAI-272 Method protection: no technical detail public (site, app, API, files, metadata), terms clause, AI crawlers refused. Done: Method kept private on site, app, API and files (PR #270).
- [x] DJAI-273 Correction: IP protection application, not a patent (notes in METHOD-EXPOSURE.md).
- [~] DJAI-274 No lawyer: self-filing pack for the UAE copyright registration; no lawyer references.
- [ ] DJAI-275 Owner listens to our best stems on 3 songs before any stem use in mixes. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-276 Site to 10/10: cinematic dive, musical varied DJ motion, richer inner pages, About with photos and credit logos; keep the press kit in a private release.
- [~] DJAI-277 Products line: DJ mix active; production and lyric videos coming soon; no duplicate Pricing.
- [~] DJAI-278 No logos; licensed music photos, well compressed; loading animations everywhere.
- [~] DJAI-279 No "legal" in site labels: "Contact"; footer "Policies".
- [~] DJAI-280 Site work led as a top studio would: own creative direction beyond the owner's notes.
- [-] DJAI-281 Scratch level: blind ladder between too loud (v1/v2) and inaudible (v4); owner picks. Demos rejected (DJAI-289); rebuild per DJAI-290 and 291.
- [-] DJAI-282 Scratch the incoming song's isolated kick; no vocal samples. Superseded by DJAI-289 to 291. Owner-listening gate superseded in part by DJAI-352.
- [-] DJAI-283 Scratches audible and scratch-like: judge audibility rule, louder ladder, real stroke motion. Superseded by DJAI-289 to 291.
- [-] DJAI-284 Scratch v6: louder than the pair-2 anchor, space on the scratch, sweep and echo-out kept. Superseded by DJAI-289 to 291 (v7 rejected).
- [~] DJAI-285 Scratches over blends; big-BPM bridge with an instrumental beat and scratches on top. Owner-listening gate superseded in part by DJAI-352.
- [-] DJAI-286 Human scratch dynamics: build-up arc, per-stroke variation, on B's grid; judge rejects robotic strokes. Dynamics become measured targets in DJAI-290 and 291.
- [-] DJAI-287 Scratch v7: last ~2 s only, clean kick tuned to B's key, level of pair 1 C. v7 rejected (DJAI-289).
- [~] DJAI-288 Site 8/10: replace blurred crowd photo; credits without AI-style boxes.
- [ ] DJAI-289 Scratch demos paused until ours measure close to real battle scratches (needs the competition routines).
- [~] DJAI-290 Analyse the owner's scratch reference; rebuild by matching its measured motion, fader and levels.
- [~] DJAI-291 Measure the scratch transitions in the owner's second reference; make them the target.
- [x] DJAI-292 Website accepted by the owner (10 Nov).
- [~] DJAI-293 Launch the web app Mon 16 or Tue 17 Nov 2026, then start the mobile app. Plan and go/no-go list: `docs/LAUNCH-PLAN.md`. Supersedes DJAI-128. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-294 Scratch v8: B's mid-range hit, reference-matched motion and placement, learned scratch classifier; one pair after the gate.
- [~] DJAI-295 Bridge accepted; fix the loudness drop; spectrum analyser in the judge; hype vocals later.
- [x] DJAI-296 Wrap-up and handover for Sunday 15 Nov: docs/handover/2026-11-10-evening.md.
- [~] DJAI-297 Stems to 100% (own measured numbers, tuned parameters, final table) and bridge to 100%; then scratch with his files; then trial mix with his files. Owner-listening gate superseded in part by DJAI-352.
- [ ] DJAI-298 Our own listening module for the agent (lessons from earshot, no copied code): describe, timeline, compare, real vs synthetic, text search; function + CLI now, authenticated API later; local, commercial-safe weights. Owner-listening gate superseded in part by DJAI-352.
- [ ] DJAI-299 Lessons from cog-musicgen-remixer, MuLaCover, subwave, audiocraft: study notes, our own builds of the useful functions, commercial-safe only. Owner-listening gate superseded in part by DJAI-352.
- [x] DJAI-300 Standing rule: coordinator on Opus; helper agents on the smallest fitting model (Haiku, Sonnet, Opus only when needed), set on every launch. In AGENTS.md.
- [ ] DJAI-301 Watermark carries the invoice number; strength chosen by his ear before it is switched on. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-302 Our own music generator: stage 1 symbolic composer (CPU); stage 2 own neural model on licence-clean data, budget and data list to him first. Stage 2 on hold (DJAI-303).
- [ ] DJAI-303 Genre reproduction ("turn this pop song into Afro house"): feasibility rules per song and genre, vocal re-timed to the new grid, new instrumental from our composer with a drop, mix; after stems, bridge and scratch. Owner-listening gate superseded in part by DJAI-352.
- [ ] DJAI-304 Bridges dropped; big tempo gaps crossed with a transition effect (impact + riser, scratch, echo-out); v2 cleaned out.
- [ ] DJAI-305 Listener that judges like him: learned perception + taste model trained on his verdicts + audio-language model later; accuracy against his verdicts reported; gates every clip before he hears it. Owner-listening gate superseded in part by DJAI-352.
- [x] DJAI-306 Steps that need his PC or browser collected in OWNER-LATER "Next local session" (in order); not asked in cloud sessions.
- [ ] DJAI-307 Local-session queue kept in the ledger (8 items, Claude does them on his PC); stems confirmed only after scoreboard + listener judgement + his ear. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-308 RunPod price limit US$0.80/h (total cap US$24 unchanged).
- [ ] DJAI-309 After the ear: study his references (3 audio mixes, 15 lesson videos, competition routines; YouTube in local session), write the DJs' techniques, apply them to test tracks, compare with references before he listens; our past renders are below average. Owner-listening gate superseded in part by DJAI-352.
- [ ] DJAI-310 Audio-language model ear test (<= US$3): blind protocol fixed first; passes only if bridge v2 and v7 scratches rank below Blakey joins.
- [ ] DJAI-311 earshot parity first: function-by-function table, CLAP-based describe/match/rank/find/typicality/timeline tags/realness in our code, parity gate against earshot's published held-out figures; taste layers after. Owner-listening gate superseded in part by DJAI-352.
- [ ] DJAI-312 Ear-test clip upload and dispatch in the local session. Owner-listening gate superseded in part by DJAI-352.
- [~] DJAI-313 Ear upgrade beyond earshot in the local session; now: finish running work, merge green PRs, clean out superseded logic with evidence, handover + copy-paste prompt. Owner-listening gate superseded in part by DJAI-352.
- [x] DJAI-314 Instagram launch Reel (Remotion, `marketing/launch-reel/`): sent; the owner likes it (14 Nov).
- [x] DJAI-315 Reel delivered at 30 fps only.
- [~] DJAI-316 Two more Reel versions, totally different, same identity: B "Timeline" and C "Record" sent to the owner (14 Nov); owner picked version A to go out first (DJAI-317).
- [x] DJAI-317 Version A is the launch post; B and C kept for later posts.
- [~] DJAI-318 Version A: quick frames held about a second longer on a re-edited bed; masked word reveal replaces typing.
- [~] DJAI-319 Sonobolt LinkedIn page created (linkedin.com/company/sonobolt), cover uploaded by the owner; not yet in Blotato.
- [x] DJAI-320 Founder, Sonobolt (Nov 2026 to present) added to the owner's LinkedIn profile; headline and QuotesDone role unchanged; no share post.
- [x] DJAI-327 Coordinator (Opus) plans, reviews, audits and merges only; every task runs in a separate sub session on Haiku 5.5 or Sonnet 5.5 by task. Refines DJAI-300. In force.
- [x] DJAI-328 Use multiple sub sessions in parallel for independent work, each with clear file ownership. In force.
- [~] DJAI-329 Sonobolt's own stem splitter inspired by Mega53: rhythm (kick, snare, hi-hat, percussion, bass guitar or 808), vocals, melody. Design in PR #320; data licences in PR #319. On hold (DJAI-382).
- [ ] DJAI-330 Light fine-tune of Mega53 with teachers from other published models; named "Sonobolt audio splitter" only after it beats the current setup on held-out songs (docs/stems/SCOREBOARD.md). Budget approved by owner on 3 Dec ("i am fine with the budget"): paid runs stay within the US$12 RunPod balance, each only after its gate and dispatched by the coordinator; anything beyond US$12 needs an owner top-up. On hold (DJAI-382).
- [ ] DJAI-331 After the Sonobolt model passes DJAI-330, remove Mega53 and other third-party checkpoints from code (archive tag per DJAI-193); whether a notice stays in third_party/ is the owner's call (DJAI-332). Blocked on DJAI-330. On hold (DJAI-382).
- [x] DJAI-332 Owner decision: starting from Mega53 weights only saves training time; the fine-tuned model is Sonobolt's own; licence settled by the owner on his lawyer's advice (his words; DJAI-336 applies to new legal texts only); no permission request to authors. In force.
- [ ] DJAI-333 Fourth product: Sonobolt Intros; per track AED 5; minimum 3 songs, no maximum; hourly price AED 99 (applies to Mix); MP3 320 kbps; failed tracks not charged, reason shown to customer, no re-order of the same track; riser over bars 7 and 8 on every intro; launches with Mix (owner, 3 Dec). Intros engine, PR #311. Per-track length 1 to 10 minutes (owner, 3 Dec). Spec in progress: docs/products/INTROS-PRODUCT.md, coming PR.
- [ ] DJAI-334 Stream-only: no download by default (licensed exception: DJAI-335); in-app simple player, no DRM; playback continues when minimised or phone locked; retention part superseded by DJAI-341 (30 days from ready). Spec in progress: docs/products/STREAM-ONLY.md. Supersedes the delivery part of DJAI-134.
- [x] DJAI-336 Legal texts (Terms, Copyright, Privacy) are not lawyer-reviewed; checked by documented research against primary UAE law in docs/legal/LEGAL-RESEARCH-2026-12-03.md (separate PR). Owner, 3 Dec. In force.
- [ ] DJAI-337 Handle at least 20 concurrent orders of 4-hour mixes: queue, scaling, admission control. Turnaround at most 2 times the requested audio length (superseded in part by DJAI-346: 24 h). 20-concurrent requirement stands. Capacity plan: docs/CAPACITY-PLAN.md (separate PR in progress). Owner, 3 Dec.
- [ ] DJAI-335 Stream-only applies to all products incl. Intros; download only with copyright authorisation from the record label or rights holder, verified and approved by Sonobolt; Terms state this in proper legal language (docs/legal/TERMS.md, COPYRIGHT.md, separate PR in progress).
- [ ] DJAI-338 Required `test` check finishes in 10 minutes or less (fast tier, slow tests marked by measured duration); `test-full` runs the whole suite on push to main and nightly, red on failure. Owner, 4 Dec. In progress (PR).
- [ ] DJAI-339 Splitter outputs four stems: drums, bass (808 or bass guitar), vocals, melody; three-stem rhythm = drums plus bass. Refines DJAI-329. Planned.
- [ ] DJAI-340 Band-pass per stem studied (docs/stems/BANDPASS-STUDY.md), then measured on held-out tracks. Gentle slopes; bass no content above about 3 kHz; melody high-pass 100 Hz (low end to bass); vocals high-pass 80 Hz (low end discarded, coordinator decision). Hard rule. In progress.
- [ ] DJAI-341 Outputs kept 30 days from ready, shown at order time before payment; dormant accounts deleted after 12 months without sign-in (30-day email notice); individuals only. Supersedes DJAI-334 retention. In force.
- [ ] DJAI-342 RunPod until launch (test and internal audio only); 3 days before launch move to a UAE-based server; customer audio stays in UAE from launch. Refines DJAI-259 and DJAI-216. In force.
- [ ] DJAI-343 Mix is single mode with no customer options; each track at most 2 minutes (needs ceil(minutes/2) tracks). Branch claude/mix-single-mode-20261203. In force.
- [ ] DJAI-344 Mix price is a rate (AED 99 per hour) times estimated length from uploaded songs; shown before payment; never more than shown; about 30 songs per hour. Supersedes customer-chooses-hours parts of DJAI-138 and DJAI-222. In force.
- [ ] DJAI-345 No Azure for app hosting or GPU; UAE launch hosting chosen from docs/HOSTING-OPTIONS-UAE.md (separate PR), within DJAI-213. Azure deploy and OIDC entries superseded, not deleted. In force.
- [ ] DJAI-346 Every mix ready within 24 h of payment, any length, including the 20-order peak; refused at quote with no charge if it cannot be met. Coordinator: also covers Intros and Stems. Supersedes the 2x part of DJAI-337. In force.
- [ ] DJAI-347 Mastering ceiling -6 dBTP; PLR 6 to 8 dB for EDM, 8 to 12 dB for live genres; no clipping, no aggressive limiting. Supersedes DJAI-068. In force.
- [ ] DJAI-348 Analysis: BPM and beat grid (static or dynamic); key in Camelot and traditional names; high-res waveform; phrases with lyrics; genre; metadata; High Precision and BPM range (engine-internal); clean or explicit lyrics. Stable tempo; BPM ranges for half-time-prone genres. In force.
- [ ] DJAI-349 Clean versions on all products, chosen before generation (the one option in Mix); words cut, no song refused for themes; religious expletives trimmed only as fixed phrases; "sex" words not trimmed; Arabic songs always clean; UAE radio standards (PR #342). In force.
- [ ] DJAI-350 Accuracy test data: no owner labels, no purchases, no emails to dataset authors; permissively licensed labelled data plus synthetic songs with exact labels. In force.
- [ ] DJAI-351 Study vynulldev/vynull, ckosmic/SliceDetails, TheMarco/claude-music-video, pgotta/Stemmy, djpinousa/Aural-Beat-Studio; copy code only where licence allows. In progress.
- [ ] DJAI-352 No step depends on the owner listening, labelling, reviewing or approving quality; acceptance from our own measurements and automated checks, including model-based listening judges. Owner's business decisions excluded. In force.
- [ ] DJAI-353 Study 16 DJ, rekordbox, VirtualDJ, DAW and waveform repositories (list in the ledger) as data; build our own features; copy code only where licence allows; no licence-bypass tools. In progress.
- [ ] DJAI-354 Deep-dive extension (see DJAI-355): nine audio-analyser repositories (listed in the ledger); read code, own implementations, automated acceptance only; copy code only where licence allows (licence question open with coordinator). Deliverables docs/research/deep/{web-spectrum,analysers,dsp-misc}.md. In progress.
- [ ] DJAI-355 Owner sources recorded: (a) licence gate relaxed for STUDYING code; (b) deep-dive: each repo gets its own deep study with file:line findings, build proposals and automated tests; target 30 or more build items across the set; (c) coordinator's rule: read any code, write our own implementations, copy no code verbatim. Ready for the coordinator when the study is done. In progress.
- [ ] DJAI-356 Full deep dive of clm2609/VirtualDJ and its music-tempo BPM library (extends DJAI-354; replaces the one-line first pass). Deliverable docs/research/deep/virtualdj.md. In progress.
- [x] DJAI-357 Owner: no rekordbox format export and no DJ-software export of the analysis. Closes #359 F12, #359 F22, #360 F20, and the compare-harness idea needing an owner export (#359 F23). In force.
- [x] DJAI-358 Owner: no matching mix; no reference-match mastering option. Closes #358 (7) and #347 (8.7). In force.
- [ ] DJAI-359 Owner: keep the mashup built in. Rule-based mashup scorer (our ClubCraft M14 idea) with a hook for a learned re-ranker (COCOLA). No COCOLA weights downloaded or committed until used; Mix may use the transition-clash check. Package J, branch claude/build-j-mashup-20261203. In progress.
- [ ] DJAI-360 Owner: vocal clash is very important. Package K vocal clash guard: one active vocal per overlap (handover at a vocal gap, else duck on word boundaries, else shorten); post-render gate, more than 0.25 s two-vocal overlap forces one re-render then a hold, never delivery. Harmonic check from package J. Automated acceptance. In progress.
- [ ] DJAI-361 Deep dives of seven lyrics repositories (NTag/lyrics.ovh, better-lyrics, DynamicLyrics, Lyrics-King-React-Native, sptlrx, Instant-Lyrics, Synology-LrcPlugin); docs/research/deep/lyrics-sync.md and lyrics-sources.md. Lyric-copyright decision for the coordinator open. In progress.
- [ ] DJAI-362 Deep dives of six BPM detector repositories (docs/research/deep/bpm-detectors-1.md (PR #383) and bpm-detectors-2.md (PR #384)); extension of DJAI-354/355. In progress.
- [ ] DJAI-363 Deep dives of ten genre and similarity repositories (docs/research/deep/genre-classifiers.md (PR #388), tagging-similarity.md (PR #386)); purpose: genre accuracy (PR-7 weak) and track similarity for Mix ordering. In progress.
- [~] DJAI-364 Coordinator's calls: genre PLR bands (EDM 6 to 8; live/organic 8 to 12; pop, latin, unknown 8) and delivery gates (-6 dBTP, 0 clipped samples, transient check; PLR a reported target). Lyrics call (c) superseded by DJAI-365.
- [ ] DJAI-365 Owner: lyric text never shown to customers. Reference lyrics (LRCLIB; customer .lrc) fetched in production for INTERNAL section recognition only; title, artist, duration sent, never audio; text deleted with the job, never in records, logs or Git; scraped sites and NetEase banned. Privacy policy: one line on the lyrics lookup service. In force.
- [x] DJAI-366 Trained classifier head (about 139 kB) counts as model weights under DJAI-037: not in Git; private release, address in docs/SETUP.md. Coordinator's decision. In force.
- [ ] DJAI-367 Reference-lyrics gate: bigram Dice >= 0.5 against our ASR words; title floor 0.7, artist floor 0.35, duration tolerance 20 s (placeholders until measured). Switch DJAI_LYRICS_REF=on|off. In progress.
- [x] DJAI-368 Owner: delete duplicated or useless branches, files and code; no dead code, duplicate modules or scaffolding merged. Extends DJAI-193. In force.
- [ ] DJAI-369 Deep dive of Cd1s/OpenProLink (extension of DJAI-354/355). Deliverable docs/research/deep/openprolink.md (PR #401). Rekordbox export stays dropped. In progress.
- [x] DJAI-370 Owner: "i am not an expert to do that on github". Never ask the owner to do GitHub steps; archive points recorded as commit SHAs in docs/PROGRESS.md when tags cannot be pushed. In force.
- [ ] DJAI-371 Intro recipe (owner-pasted, recorded as data): beat tracker, rigid grid, 4-bar drum window, 8 or 16 bars by genre, 5 to 10 ms splices, mute last beats before drop, optional HPF sweep. Gap check against #311 pending owner go-ahead. Planned. Follow-up "where the music really starts" recipe (4 Dec, data): stage 1 RMS onset (-50 dBFS); stage 2 downbeat within 150 ms of B0; stage 3 B_groove (drum-bar RMS at least 0.4 times median) and club-edit skip; stage 4 splice 5 to 10 ms before anchor. Planned, part of #311 gap check.
- [x] DJAI-372 Intro anchor: "From first groove (recipe)"; plays from B_groove after the drum intro; skits and pads skipped by default, full-intro mode keeps them. Supersedes #311 "resume at first vocal" (mark in #311). In force.
- [x] DJAI-373 Owner: "Not yet" to merging #311. Stays open; coordinator plans gaps only. In force.
- [ ] DJAI-374 Best 4-bar drum-loop scoring (low, steady, clean, hats, seam; 3% tie to earlier; optional bass blend for house, tech house, reggaeton). Planned in docs/products/INTROS-V2.md.
- [ ] DJAI-375 Intro edge cases and extras (half/double time under 85 BPM, fade rejection, mono, Camelot tags, crates, no-separation fast path, FP16, SHA-256 cache, A/B bars 7 to 10, toggles, non-destructive, needs-review report). Cue export closed 4 Dec (owner: "Keep it dropped"; DJAI-357 stands). Camelot key and BPM in ID3 tags and filename only.
- [ ] DJAI-376 Intro and outro polish (planned, docs/products/INTROS-V2.md): elastic loop tempo (Rubber Band R3); sub-bass-safe splices (30 Hz HPF, zero crossing); de-bleed on drum loop; outro edit (Intro, Outro, Intro+Outro); DJ-intro detection; MP3 gapless or WAV/AIFF; automated tests. True-peak conflict resolved 4 Dec (coordinator's call): DJAI-347 governs mastered output; edits keep source loudness (plus or minus 1.0 LU), true peak no higher than source plus 0.1 dB and never above -0.3 dBTP.
- [ ] DJAI-377 Intro-to-song transition FX: HPF sweep, beat-4 mute (optional pickup), noise riser, snare roll, reverse suck-back; "Transition FX" dropdown with Auto (85 to 115 BPM mute or suck-back; 118 to 132 HPF sweep; 133 to 175 riser plus snare roll). Planned in docs/products/INTROS-V2.md. Linked to DJAI-371.
- [ ] DJAI-378 More transition FX (width collapse, tape stop, dub echo throw, 1-beat sub-kill), golden FX rules (duck 1.5 to 2.5 dB, HPF 120 Hz on FX, cut 5 ms before B_first), and one customer control "Transition Energy" (Clean, Club default, Hype); genre-Auto picks the effect (DJAI-377). Planned in docs/products/INTROS-V2.md.
- [ ] DJAI-379 Quick Edit (intro, verse 1, chorus 1, 8-bar loop outro); acapella-out outro (last 4 bars vocals with echo); customer DJ drop or voice tag (deleted with job unless saved); five-track edge-case self-test suite on synthetic fixtures in CI, built before DSP tuning. Planned in docs/products/INTROS-V2.md.
- [x] DJAI-380 Owner: full-intro mode adds no drum loop (skit or pad untouched); loop only in the default club edit. PR #311 archived, not merged; superseded by INTROS-V2 PR-1 to PR-n (#406); supersedes #311 "resume at first vocal" (see DJAI-372). Coordinator calls: 0.4 threshold is -8 dB amplitude; 16 bars for dnb, dubstep, amapiano, else 8; default mute 1 beat.
- [ ] DJAI-381 Automated QA validator on every exported edit: grid re-track (45 s, plus or minus 15 ms / 5 ms / 1.5 percent), splice clicks (1.5 times 50 ms average), loudness (-2.5 to +0.5 LU; true peak -0.3 dBTP governs), vocal and mud ratio and low-end correlation above 0.85, diagnostic PNG (not a gate). OPEN: owner wrote "6 checks" but listed five. Failed check means refuse or fall back. Planned in INTROS-V2 (#406).
- [x] DJAI-382 Owner: hold the own model for later; use commercially allowed stem separation for now. Own3 work and US$12 budget runs (DJAI-330) paused; code dormant on main. Licence audit: docs/stems/COMMERCIAL-SEPARATORS.md; default chosen after it. In force.
- [ ] DJAI-383 Judge four-stem separation for the intro builder: with ground truth (drums SDR above 6.5 dB, SIR above 12 dB, bass SDR above 5.5 dB, SAR above 7 dB, below 4.5 dB unusable); blind checks (residual below -25 dBFS, vocal-to-drum correlation below 0.15, transient and sustain checks) as per-song gates; automated proxies for the DJ ear test. Eval on commercially clean clips, not MUSDB18. Chooses the separator under DJAI-382. Planned.
- [ ] DJAI-384 Owner: paid commercially licensed separator acceptable at up to about US$0.10 per track if it passes DJAI-383. Hosted API needs vendor DPA, no training on uploads, deletion within 24 h, Terms 9.5 and DJAI-110 update before customer audio is sent (coordinator's note). Planned in docs/stems/COMMERCIAL-SEPARATORS.md.
- [x] DJAI-385 Owner: shipping separator decided before launch; own model resumes before launch. Now: cascade for internal intro testing only, not shipped. Priority: end-to-end intro build tests (INTROS-V2 PR-0, PR-1, PR-2). Vendor comparison deferred. In force.
- [x] DJAI-386 Owner: intro tests (stems-batch, real-track intro benchmark) use only owner-supplied songs; not the 24-song playlist release or other held songs. Refines DJAI-385. In force.
- [ ] DJAI-387 Owner test songs in two stages: 3 songs attached in the chat (intro test, results checked first), then 60 or more songs from a link. Refines DJAI-386. Planned; waiting for the 3 songs.
- [ ] DJAI-388 Owner: owner-song intro test runs only on the INTROS-V2 engine once on main (PR-0, PR-1, PR-2, QA gate); no baseline run on the old intro engine. In force; waiting for INTROS-V2 on main.
- [x] DJAI-389 Owner: owner tests use real-world inputs as supplied (old or low-bitrate included), never swapped for better copies; report shows builds, warns or refuses, with reason (song 4 of the 3-song set is an 87 kbps MP3). In force.
- [ ] DJAI-390 Melody stem blueprint: 1 to 2-bar motif, zero vocal overlap, stabs over pads; 8-bar and 16-bar arrangements; Drums Only / Drums + Tease toggle. Planned, INTROS-V2 PR-3.
- [ ] DJAI-391 Melody rules: tail preservation (150 to 250 ms, exponential fade); fallbacks to drums plus bass or Intro Beat Add / Re-Drum; root-note alternative; genre rules. Planned, INTROS-V2 PR-3.
- [ ] DJAI-392 Melody frequency map (HPF 200 Hz at 24 dB/oct, dip at 350 Hz, core 800 Hz to 3.5 kHz, low-pass 4 to 6 kHz) and bar 5 to 9 sweep; default Drums + Tease when gates pass, else Drums Only with reason. Supersedes the static 2.5 kHz of DJAI-390. Planned, INTROS-V2 PR-3.
- [x] DJAI-393 Rationale: zero low-end collision, progressive opening, full-spectrum release at the drop. Information only.
- [ ] DJAI-394 Four stem-sourced transition effects (reverse suck-back, vocal echo throw, snare roll, 808 drop-out) with the bar 5 to 9 timeline. Planned, INTROS-V2 PR-4 (corrected from PR-3).
- [ ] DJAI-395 Progressive arrangement summary (bars 1 to 4 drums; bars 5 to 8 bass, melody stab, sweep; one bar-8 FX). Information. Planned.
- [ ] DJAI-396 Automated effect picker from BPM, delta E_drop, R_sub and V_start with a priority matrix and guardrails; replaces genre-Auto; Transition Energy scales it (Clean, Club, Hype). Planned, INTROS-V2 PR-4 (corrected from PR-3).
- [ ] DJAI-397 DSP turntable scratch from the stems (no sample packs): vocal syllable slice, time-varying resampling with crossfader, bar-8 pattern, polish, auto-select for hip-hop and related genres. Built as INTROS-V2 PR-5 after PR-4; sits after the pickup rule in the DJAI-396 picker; sole primary driver; never on Clean. Planned.
- [ ] DJAI-398 Scratch intro trigger: green light 80 to 115 BPM with hip-hop, boom-bap, old-school R&B, funk, reggaeton, dancehall, open-format or top-40, and a sharp word or signature stab; red light for four-on-the-floor 120 to 145 BPM, low-crest emotional or ballad tracks, and vocal pickups. Auto only if 80 to 115 BPM, vocal crest above 4.5, not Clean or Purist. Refines DJAI-397. Planned, INTROS-V2 PR-5.
- [x] DJAI-399 Owner: run the 3-song intro test after everything, including scratch: once INTROS-V2 PR-2, PR-3, PR-4 and PR-5 are all on main; no intermediate test. Refines DJAI-388. In force; waiting for PR-5.
- [x] DJAI-400 Owner: any stalling sub session? The coordinator checks sub-sessions every 5 minutes, flags and acts on stalls (session-only 5-minute check). In force.
- [x] DJAI-401 Owner: "update" (asked repeatedly). Short status reports on demand. In force.
- [ ] DJAI-402 Owner: "of couse i allow". Approved: intro-inputs-fetch workflow on the GitHub runner downloads the owner's songs from his share link into private draft release djai-private-intro-test-inputs for the RunPod stems-batch. No audio in Git (DJAI-037); only owner songs (DJAI-386). In progress (RunPod session's PR).
- [ ] DJAI-403 Owner: "why the songs are on cpu. send to runpod". Owner's songs are separated on RunPod GPU whenever reachable, not on session CPU. Private Dropbox link provided (URL not recorded). In progress, waiting for #434 to merge, then fetch and stems-batch.
- [ ] DJAI-404 Owner: "use whatever. we need to finish quickly". Speed merges by any sound means: required fast test gate of 10 min or less; full suite after merge and nightly in a non-required test-full job. Branch-protection changes stay with the owner. In progress (CI session PR).
- [x] DJAI-405 Owner listening, song 1 intro edit: sudden drop at second 14. Silence was the beat-4 mute (coordinator default); bare silent beats withdrawn, mute only under a fill layer (supersedes the DJAI-380 1-beat mute call). Sub and low 10 to 15 dB over the song at the entry; new QA checks dropout and handover. Passing QA is not listening-accepted; coordinator scans joins before any owner send. In force.
- [x] DJAI-406 Owner: "dont skip any song. song 4 need an intro". Every song gets an intro; has_dj_intro is an info flag, never a skip or refusal; a refusal is a defect. Supersedes the DJ-intro skip in DJAI-376(e) and DJAI-380. In force.
- [x] DJAI-407 Owner: "just make sure that these tests are actually improving our rules and code". Each failure on owner songs gets a general rule fix, a regression test from real measured numbers (JSON fixtures, no audio; fails on old code, passes on new), and a before/after table in the PR body; a fix breaking another song does not merge. In force.
- [x] DJAI-408 Owner, song 04 "Akhasmak Ah" intro: "something is wrong with akhasmak ah. sudden switch, no effect". Every default intro gets an audible transition effect at the switch (no bare cut, no "Clean = no FX"). Info-only plan flags no longer disable FX. Picker fallback = HPF sweep + riser/reverse swell over the last beat + last-beat mute under that fill. With has_dj_intro, the loop prefers the song's opening drum section. Cause: picker returned fallback with effects [] whenever any plan flag was present.
- [x] DJAI-409 Owner: "keep updating every 5 mins and always ping the sub sessions as well every 5 minutes". The coordinator sends the owner a status update every 5 minutes and pings every active sub-session for status every 5 minutes (extends DJAI-400/401).
- [ ] DJAI-410 Owner, song 31 "Qalb Qalb": "sudden switch and no effect". Song 31 is NOT listening-accepted: abrupt switch, no audible transition effect, despite QA pass and a claimed hp_sweep. QA must verify the claimed effect is audible and the transition is not a hard cut (extends DJAI-405/408).
- [x] DJAI-411 Owner: "i have to listen to all the of them cause it seems like there are many issues and the reviewer is not built well". Owner listens to every song intro, refused ones included. Automatic QA and the coordinator scan are advisory, not a gate. Refused intros are still rendered and delivered, labelled REFUSED with reasons. Owner's ear is the acceptance criterion; each owner verdict becomes a QA rule with a real-number test (extends DJAI-405/407/410).
- [x] DJAI-412 Owner decision (option a): the render session may commit and push to its own claude/ branch (#445).
- [x] DJAI-413 Owner: "and all songs need to have an intro. thats not optional". Every song gets an intro edit; refusal is not an allowed outcome. The engine falls back tier by tier to a guaranteed intro with an audible transition effect. QA findings are reported alongside the audio, not used to withhold it (extends DJAI-406/411).
- [ ] DJAI-414 Owner, song 01 "Badna Nwalee El Jaw" (main fa835df6, QA-refused for splice): intro loop accepted by ear; transition NOT accepted (no audible effect on the last bar, abrupt switch). Same systematic defect as DJAI-410 (extends DJAI-410/413).
- [ ] DJAI-415 Owner, song 02 "Ya Ghayeb" (main fa835df6): NOT accepted. Measured digital silence of about 400 ms before the switch (17.4 to 17.8 s) breaks DJAI-405. Same no-effect and hard-switch defect as DJAI-410/414.
- [x] DJAI-416 Owner: "all what you have shared with me so far are fine in terms of the drum loop used for the intro, the issue is always the last bar". Drum loop choice accepted by ear on songs 31, 01 and 02; do not change loop selection for them. The defect is the last bar and transition. Transition work has priority.
- [ ] DJAI-417 Owner, song 03 "Sabry Aleel" (main fa835df6): same last-bar defect as DJAI-414/415 (no audible effect, sudden switch). Loop raised no complaint. Extends DJAI-416.
- [ ] DJAI-418 Owner, song 04 "Akhasmak Ah" (main fa835df6): same last-bar defect (no audible effect, sudden switch). Loop raised no complaint. Extends DJAI-416/417.
- [ ] DJAI-419 Owner: "yea so the reviewer need to take a look at the wave as well cause its so clear". QA judges the 3-band waveform around the transition (gaps, effect visibility, band jumps at the switch). Coordinator inspects the 3-band picture of every song; every delivered intro comes with its waveform picture (extends DJAI-405/410/411).
- [ ] DJAI-420 Owner: "another thing that would help the reviwer, is actually a 4th color added to the wave showing the effect created with the exact length of it". Waveform gets a 4th colour: each applied transition effect over its exact span, labelled by name. Render records fx_timeline (name, start, end); reviewer checks each span shows a measured change (extends DJAI-419).
- [ ] DJAI-421 Owner: "also there should be a vertical line coming from the beat grid marked at the kicks as well with a counter, this helps as well". Review waveform shows the edit's beat-grid lines, detected kicks marked on them, and a bar.beat counter. Kicks off the grid are visible and flagged by the reviewer (extends DJAI-419/420).
- [ ] DJAI-422 Owner: "fine add your upgrades". All 8 reviewer upgrades approved, built in the intro review picture/page: short-term loudness line; vocal lane; song phrase markers (8/16-bar, first vocal, first chorus); loop join marks; original song waveform aligned under the edit; zoomed spectrogram of the last 2 bars; clipping and low-band stereo marks; per-song review page with playhead and timestamped notes (extends DJAI-419/420/421).
- [ ] DJAI-423 Owner: "dont render songs till these updates are merged". No song renders (previews, audition runs or WIP checks) until the pending intro fixes are merged to main: last-bar FX fix, #455 fallback, #456, #457, #458. Verification happens after the merge, from main.
- [ ] DJAI-424 Owner: "Prepare a handover fully and hold the work". The coordinator writes a full handover, all sessions pause, and nothing merges until the owner resumes. #346 stays a draft.
- [ ] DJAI-425 (first recorded as DJAI-338 on the ledger branch; renumbered 4 Dec 2026 because main already used DJAI-338 for the test tiers) Personal, non-commercial use only; stated in Terms, Copyright, Privacy (PR #328); checked by research (DJAI-336). In progress.
- [ ] DJAI-426 Owner, 4 Dec: merge every green, checked intro-thread PR, then render his songs from main only (after the merges, DJAI-423) and send a zip of audio plus review pictures; sub-agents in parallel, 5-minute heartbeat. #445's later uncommitted work (other account) is not included. Merges done up to #461; renders in progress.
- [ ] DJAI-435 Owner, 5 Dec, Q1, confirmed ("i never complained about mud or loudness in the tracks, the issue has been always the last bar in the intro and the no effect matter"): mud and loudness checks are advisory only (reported with the exact reason, never fail, refuse or trigger a fallback; they give way to the handover, the last bar and the effect). Planned.
- [ ] DJAI-436 Owner, 5 Dec, Q2: "there isnt WAV format. Just mp3". Only MP3 is delivered; the review page plays MP3; delivery code stops writing WAV. Planned.
- [ ] DJAI-437 Owner, 5 Dec, Q3: "why would something fails? I need to know the exact reason". Each QA failure reports check, measured value, limit, time and bar.beat in plain words, in the report, picture, page and verdict. Planned.
- [ ] DJAI-438 Owner, 5 Dec, Q4: "scratches are not required now, will be done later". The scratch rule is off by default; code kept. Rule 4 (bass drop-out) unanswered. Planned.
- [ ] DJAI-439 Owner, 5 Dec, Q5: "yea confirmed". The 2-bar sweep replaces the 2-beat 30 to 700 Hz sweep; INTROS-V2 section 12 is updated after PR #463 fixes the final cutoffs. Confirmed.
- [ ] DJAI-440 Owner, 5 Dec: "Thats too tight. We need to be realistic with tolerance"; "Within 1 bpm it should be fine as tolerance" (drift, tempo change); "Up to 100 ms is fine" (read as grid error). Limits loosened after PR #463; measured error stays in reports. Planned.
- [ ] DJAI-441 Owner, 5 Dec: check all parameters and tolerances; be realistic for old and live recordings, not a free pass; the rejection count is far too high. Inventory and real-song diagnosis running. In progress.
- [x] DJAI-442 Owner, 5 Dec: "Not_4_4? What is that". Answered (bar spread over 3 %); limit audited under DJAI-441. Answered.
- [ ] DJAI-443 Owner, 5 Dec: audit only the generated intro and its join, not the whole song; a song that drifts after the entry (Dancing Queen, about 100 to 101 BPM) is fine; the intro is fixed at the entry's tempo. Whole-song drift and later tempo changes become advisory; loop retimed to the entry tempo. Planned.
- [ ] DJAI-444 Owner, 5 Dec: the whole song is analysed, but only intro defects refuse or fail a song; problems in the original after the intro (loudness, a gap, noise) go in as notes with the exact measurement. Source-recording verdict checks become notes. Planned.
- [ ] DJAI-445 Owner, 5 Dec: "Any tolerance related to time, switch it to 50 ms". All timing-alignment tolerances become 50 ms (supersedes the 100 ms reading and the 20 ms / 10 ms kick and transient limits); windows, silence durations and 1 BPM unchanged. Planned.
- [ ] DJAI-446 Owner, 5 Dec: "For peak ceiling, be realistic if my numbers are tight, adjust them". One peak rule for QA and verdict; hot sources allowed up to source + 0.1 dB; only true clipping fails. Planned.
- [ ] DJAI-447 Owner, 5 Dec: measurement windows and silence in our intro 50 ms; source-song issues are notes; 1 BPM tempo gate withdrawn (intro is retimed to the entry tempo, tempo wander is a note); peak ceiling -1 dBTP everywhere, -0.3 dropped; asked what the 150 ms clean-cut limit is (answered: song-start classification). Planned.
- [ ] DJAI-448 Owner, 5 Dec: songs start up to about 500 ms early or late; clean-start limit 150 ms becomes 500 ms, beyond it is a note; grid_after_audio falls back instead of refusing. Planned.
- [ ] DJAI-449 Owner, 5 Dec: songs 15 (clean drum loop 31 to 45 s) and 21 (15 to 30 s) have clean loops; all no_loop_window songs do. Test cases: engine must find a window there or name the rejecting filter with value and limit. Planned.
- [ ] DJAI-450 Owner, 5 Dec: "There is no excuse not to generate an intro." Every song gets an intro; no refusal for quality, grid, groove or window; last-resort tier plus a test forcing each refusal reason; only unreadable or silent audio errors. Planned.
- [ ] DJAI-451 Owner, 5 Dec: not satisfied at all with the current engine output; he will share his own earlier tracks with and without intros as the reference for what the engine should produce. Recorded in HANDOVER.md. Waiting for the examples.
- [ ] DJAI-452 Owner, 5 Dec: beat grid on the review waveform like rekordbox (a line per beat, taller downbeat lines, bar counts, intro and body in different colours) so the reviewer can check it. Planned.
- [ ] DJAI-453 Owner, 5 Dec: the reviewer will later be a Sonnet model through the API; fixed rules alone will not work, it must adapt, learn and intervene in the render. Planned, later.
- [ ] DJAI-454 Owner, 5 Dec: the website needs a media player for streaming. Planned.
- [ ] DJAI-455 Owner, 5 Dec: commercial accounts as well, in January. Planned.
- [ ] DJAI-456 Owner, 5 Dec: tracks available offline in the app, like Spotify. Planned.
- [ ] DJAI-457 Owner, 5 Dec: a proper effects library with at least 20 to 30 variations. Planned.
- [ ] DJAI-458 Owner, 5 Dec: another agent in the app for lyrics that can browse the internet to confirm song structure and metadata. Planned.
- [x] DJAI-459 Owner, 5 Dec: share the render in zips of 10, the last of 12. Batches 1 to 4 sent; superseded by DJAI-460.
- [x] DJAI-460 Owner, 5 Dec: the output lost the songs' metadata; give one zip with all songs and their original metadata. Done (all52.zip). Output always keeps the original tags.
- [x] DJAI-461 Owner, 21 Dec: audit every line and make a detailed plan of upgrades and fixes. Plan in `docs/AUDIT-20261221.md`; the fixes themselves are not started.
- [ ] DJAI-462 Owner, 21 Dec: add the Google API, because the project needs a model that can listen. Access works; the listening bench and the reviewer are planned (E1 to E3).
- [x] DJAI-463 Owner, 21 Dec: "all gemini models hear in mono?" Answered: yes for the five tested; our code measures stereo.
- [x] DJAI-464 Owner, 21 Dec: fixes go to up to 10 parallel Sonnet helpers with a clear spec each. In use.
- [ ] DJAI-465 Owner, 21 Dec: repository private at the end of the build; launch includes streaming, built last. Open.
- [ ] DJAI-466 Owner, 21 Dec: Gemini is the standing listening auditor and must show and explain each fault. In progress; customer files: DJAI-472.
- [ ] DJAI-467 Owner, 21 Dec: riser across bars 7 to 8 of the 8-bar intro, from bar 6 on some songs. In progress.
- [ ] DJAI-468 Owner, 21 Dec: whole song remade to one exact tempo; supersedes the untouched-body rule. In progress.
- [ ] DJAI-469 Owner, 21 Dec: intro level even with the song. In progress.
- [ ] DJAI-470 Owner, 21 Dec: the owner's 40 reference edits are the intro target (`docs/products/INTROS-V3.md`); clean stems and a kick library. In progress; mixing waits.
- [ ] DJAI-471 Owner, 21 Dec: accept instrumentals; RunPod allowed when faster; compare with originals through official previews. In progress.
- [ ] DJAI-472 Owner, 21 Dec: the listening API checks every finished file, customers' included, as a verifying stage in the code. In progress; the Privacy Policy and Terms must name Google first.
- [ ] DJAI-473 Owner, 21 Dec: host in the UAE later; website and app open only from the UAE. Cloudflare rule for the site, country check on every page of the app. Planned.
- [ ] DJAI-474 Owner, 21 Dec: engine as strong as professional DJ and production software; launch with intros, mixes and genre change (for example pop to Afrobeat). Research and plan come after the intros.
- [ ] DJAI-475 Owner, 21 Dec: fully automated by two expert agents, a DJ and a producer/engineer, with their own knowledge, tools (simulated decks and mixer included) and correction loop. Design comes with the DJAI-474 plan.
- [ ] DJAI-476 Owner, 21 Dec: for now he hears new test renders before the listening model does.
- [ ] DJAI-477 Owner, 21 Dec: the engine sees every finished file on a beat grid as DJs do (waveform, grid, kick positions, drift) and acts on it. In progress.
- [ ] DJAI-478 Owner, 21 Dec: our intro replaces the song's own instrumental opening; the song enters at its first sung phrase. In progress.
- [ ] DJAI-479 Owner, 22 Dec: three V3 intros rejected (loop cut mid-phrase, melody cropped, voice sudden). Phrase rules added to INTROS-V3. In progress.
- [ ] DJAI-480 Owner, 22 Dec: parallel work in separate Sonnet sessions, song runs on RunPod. In use.
- [ ] DJAI-481 Owner, 22 Dec: never skip verse 1 or the song's own opening; add a beat where they have none. In progress.
- [ ] DJAI-482 Owner, 22 Dec: mixes keep the song's order (verse 1, chorus 1, verse 2, switch in chorus 2); chorus-first dropped. Code and tests done; listening not done. Owner kept the 2-minute limit: longer songs are left out of web mixes.
- [ ] DJAI-483 Owner, 22 Dec: lyrics-based section map feeds the intro engine. In progress.
- [ ] DJAI-484 Owner, 22 Dec: opening longer than 8 bars keeps its last 8. In progress.
- [ ] DJAI-485 Owner, 22 Dec: previews of test songs 13, 23, 28 accepted ("perfect"); the engine must reproduce them by itself. In progress.
- [ ] DJAI-486 Owner, 22 Dec: quiet openings get the beat plus the song's own music under it. In progress.
- [ ] DJAI-487 Owner, 22 Dec: a film scene or talk before verse 1 that is not in the lyrics is not the song's opening. In progress.
- [ ] DJAI-488 Owner, 22 Dec: the stage-2 agents get the engine's functions as tools, lyrics and section map included. Stage 2.
- [ ] DJAI-489 Owner, 22 Dec: a voice in the opening that is not verse 1 is removed; verse 1 never loses its voice (check on every file). In progress.
- [ ] DJAI-490 Owner, 22 Dec: three complete songs (20, 23, 29) accepted by ear; rekordbox grid not confirmed yet.
- [ ] DJAI-491 Owner, 22 Dec: upgrade the engine to match rekordbox's beat grid and analysis; five parts, scored on labelled public data. Tempo and grid, phrases and key implemented and measured on held-out public data (docs/analysis/measurements/); single song record implemented (vocals and waveform measured, cues not); scoreboard in progress. Not compared with rekordbox, not listening-accepted.
- [x] DJAI-492 Owner, 22 Dec: keep building while he sleeps; his own decisions are collected for when he is back. He is back since 07:00 UTC.
- [ ] DJAI-493 Owner, 22 Dec: a RunPod machine for the song rebuilds (stated $1.28 an hour). Running; it is deleted when the rebuilds are done.
- [x] DJAI-494 Owner, 22 Dec: full songs 07, 19, 40, 41 and 42 accepted by listening (eight accepted so far).
- [ ] DJAI-495 Owner, 22 Dec: songs 08, 11, 25, 27 and 31 accepted by ear on a phone speaker; loudness, grid, references and intro structure must be proven by measurement. First comparison with his 40 reference intros done on the 13 accepted songs: grid steadier than the references, loudness about 5 LU lower. Open: one loudness level; the comparison as a step in the engine.
  - DJAI-495: comparison with the 40 reference intros built as an engine step (`reference_match.py`, in each QA report, information only); run on all 52 test songs of the last full build: 289 of 416 values (69 %) inside the references' 10 to 90 % ranges (the references themselves: 80 % by definition). Most often outside: bass share of the intro (26 songs), level under the fullest part (22), highs against the song (21).
- [x] DJAI-496 Owner, 22 Dec: every song set to the published standard, -14 LUFS (ITU-R BS.1770-5) with true peak at or under -1 dBTP; quiet songs up, loud ones down. Built (`standard_level.py`), checked again on the finished MP3, and measured on all 52 test songs: 50 at -14.0, one at -14.2, one at -17.7 (limited by its peaks, stated in its report). Not yet heard by the owner at this level.
- [x] DJAI-497 Owner, 22 Dec: songs 14, 15, 39 and 45 accepted by ear; in 21 a small hi-hat sounded off. Cause measured (leftover copy of the song's own opening hats) and the rule built; the same fault was measured in 01 and 33. Song 21 accepted by ear with the sound kept whole, then see DJAI-498.
- [x] DJAI-498 Owner, 22 Dec: the camera shutter in the opening of 21 removed. Built (`beat_layer._left_of_effect`) and measured: hits on the 16ths 0.44 for the shutter, 0.90 and 1.00 for the real hats of 01 and 33. Accepted by ear on 22 Dec ("Yea better for 21"), within the limits of DJAI-495.
- [ ] DJAI-499 Owner, 22 Dec: all songs levelled, by measurement and not by ear. Intro rule built (`groove_finish.heard_raise`), applies to all songs including 14, 15 and 45. Song 50 was the one file under the standard (-17.7 LUFS): the hits of its drum intro held the song down. They are now tamed first (`groove_finish.tame_hits`) and the file measures -14.0. Songs 51 (no drums of its own: its music with a beat under it) and 52 (tracker counted 93 for 124 BPM; near-silent start replaced by eight full bars) have new intros, accepted by ear (DJAI-500); 52 still fails `beat_one`. All 52 rebuilt and their MP3s measured with ffmpeg: 51 at -14.0 LUFS, 37 at -14.1; true peaks at or under -1.0 dBTP except 27 at -0.9 before the export's own trim (`groove_export`).
- [x] DJAI-500 Owner, 22 Dec: songs 50, 51 and 52 accepted by ear. Still failing by measurement: 51 `instrumental_start` (10.1 bars, limit 9), 52 `beat_one` (syncopated low drum; the grid itself measures right).
- [ ] DJAI-501 Owner, 22 Dec: order of work: intros verified, engine upgrades, mixing with varied transitions (scratches, effects, loops, word-match loops), then the app. The regular transition is enough to launch. Started 22 Dec: `mix --style groove` makes mixes from the new intro files with the regular transition; chosen transitions (`--varied-joins`) a loop roll and a word loop exist (six samples sent, not heard yet). Scratches, choosing pairs by a shared word and the app are not started.
- [ ] DJAI-502 Owner, 22 Dec: scratch lessons must be heard, not only transcribed; the DJ agent must look up, apply and test that knowledge; simulated DJ controller approved.
- [ ] DJAI-503 Owner, 22 Dec: last stage: player, streaming, analysis shown (BPM and the rest), offline saving inside the app, no file downloads; tracks stay in the account always (30-day deletion of DJAI-341 to be changed in spec, terms and code).
- [x] DJAI-504 Owner, 22 Dec: songs 10 and 32 accepted by ear.
- [x] DJAI-505 Owner, 22 Dec: a too full intro melody is lowered band by band (multi-band equaliser on the melody only), never removed, so the track mixes easily; first on song 23, then as a measured rule for every song.
- [ ] DJAI-506 Owner, 22 Dec: the lighter melody strength (23b) is the rule for every song; rebuild the songs it changes and send them to hear.
- [x] DJAI-507 Owner, 22 Dec: songs 37 (bad loop) and 38 (off) rejected by ear; an opening the singer enters a bar early keeps its last bar. Fixed in code; 37 and 38 are better to his ear (DJAI-508), 12 and 15 accepted (DJAI-509).
- [x] DJAI-508 Owner, 22 Dec: 37b and 38b are better; confirm that the first grid line of 38b is on the kick (measured: 0.4 ms).
- [x] DJAI-509 Owner, 22 Dec: 15b is better than 15a and replaces it; 12b is good.
- [ ] DJAI-510 Owner, 22 Dec: fully automated, nobody listens to orders. Every correction is a general rule; his verdicts become a test set for the checks and the reviewing agent; measured on unseen songs; the agent repairs and rechecks alone.
- [x] DJAI-511 Owner, 22 Dec: songs 02 and 43 accepted; song 03 rejected: find the cause and fix it as a rule. Done 22 Dec: the engine builds the accepted 03 by itself (DJAI-515).
- [ ] DJAI-512 The agent judges and adjusts each song by listening (Gemini) plus the engine's measurements, comparing several versions; rules are only the floor. First step implemented 22 Dec (`src/djai/lean/decide.py`, `build_song(decide=True)`, off by default); not yet run on a real song (no Google credit).
- [ ] DJAI-513 One organised knowledge pool (rule, reason, when it applies, certainty, fix, judged examples) that the reviewing agent looks up for every judgement. The pool exists; the deciding step looks up what it hears and writes the entries beside its reason, but does not yet choose the fix from their text.
- [x] DJAI-514 Research public guides and fill the knowledge pool (`src/djai/lean/knowledge/topics/`), topic by topic, each entry with its source. First fill 22 Dec: 266 entries in 11 topics; 228 of the 260 new ones checked against their source, 48 are marked as our own judgement. A standing permission: more is added as gaps show.
- [x] DJAI-515 Owner, 22 Dec: song 03 (version 03b) accepted. The engine must choose such a passage by itself: an opening where no bar has drums and melody together gives way to one that has both. Measured 22 Dec: built with no hint, the intro is the same sound as 03b.
- [ ] DJAI-516 Handover with the chat history, refreshed every 30 minutes while work runs. Started 22 Dec; stays open as long as work runs.
- [ ] DJAI-517 Audit on the new account: state checked by running it, open points and upgrades listed (`docs/handover/2026-12-27.md`).
- [ ] DJAI-518 Finish and confirm the intros on the songs he shares by Dropbox, then make mixes from them.
- [ ] DJAI-519 The DJ agent uses the knowledge pool and every technique: `dj_mind.py` for transitions, the pool's text in `decide.py` for intros. Found not connected on 27 Dec.
- [ ] DJAI-520 Helper sessions on Sonnet, as many as needed.
- [ ] DJAI-521 First mixes use only the normal transition: bass hands over slowly across all 8 bars, riser and echo on the last. After the intros are confirmed.
- [ ] DJAI-522 No mixes until the intros are confirmed; mixes are tested on his new tracks only.
- [ ] DJAI-523 Confirm the beat grid of finished files over the whole song with an independent tracker.
- [ ] DJAI-524 Confirm that the DJ reaches all the knowledge: the list of every entry is read first, what was opened is recorded, and a with/without comparison on real songs shows that it is used.
- [x] DJAI-525 Merging to main is the coordinator's decision, only with passing tests: the intro engine and the RunPod batch job are merged (PR 480).
- [ ] DJAI-526 The knowledge pool as the DJ's brain: all current musical rules of the owner in it, conflicts resolved, set planning added, read before every decision.
- [ ] DJAI-527 A reviewer agent, separate from the DJ, with access to the knowledge; measured on his verdicts first.
- [ ] DJAI-528 A kick that can be heard in songs without drums (song 51 first, by his ear); his ear never proves a grid.
- [ ] DJAI-529 Beat grid of all accepted songs measured and reported, failures included.
- [x] DJAI-530 Owner, 27 Dec: songs 33, 36, 44 accepted by ear.
- [ ] DJAI-531 Owner, 27 Dec: song 36 with a thinner melody; intros still too full after the normal strength are thinned further, and the DJ agent decides it.
- [ ] DJAI-532 Owner, 27 Dec: song 34 rejected; a short opening with a doubled bar must not pass; rebuild 34.
- [ ] DJAI-533 Owner, 27 Dec: the agent chooses each song's intro from several candidates; no rule or score changed because of one song.
- [x] DJAI-534 Owner, 27 Dec: rebuilt 50 and 42 accepted by ear.
- [ ] DJAI-535 Owner, 27 Dec: the agent may hear new versions of his test songs before he does; not the old builds; customer songs stay closed.
- [ ] DJAI-536 Owner, 27 Dec, rule number 1: he does not listen from now on; the agent decides, the reviewer challenges, no listening questions to him.
- [ ] DJAI-537 Owner, 27 Dec: bring the DJ agent to the level of a senior international DJ, and prove it against him.
- [ ] DJAI-538 Owner, 27 Dec: no more songs until his four questions (agent level, engine against DJ software, number of agents, access to knowledge) are proven.
- [ ] DJAI-539 Owner, 27 Dec: the agent's set is the customer's playlist, not a venue; upgrade and exam follow it.
- [ ] DJAI-540 Owner, 27 Dec: the bar for the agent is the winners of the top international DJ competitions, proven by blind scoring of finished mixes.
- [ ] DJAI-541 Owner, 27 Dec: written work of the DJ agent by Opus, Gemini only listens; the exam runs on Opus.
- [ ] DJAI-542 Owner, 27 Dec: exactly the Opus version he named, pinned and checked on every run.
- [ ] DJAI-543 Owner, 27 Dec: closed-book exam, nothing but the knowledge pool, no internet.
- [ ] DJAI-544 Owner, 27 Dec: the exam is at the level of an international DJ championship winner, not about our own rules.
- [ ] DJAI-545 Owner, 27 Dec: do not rely only on the files he shared; wide research of our own.
- [ ] DJAI-546 Owner, 27 Dec: his own verdicts are not the answer key; judge the agent on his reasons.
- [ ] DJAI-547 Owner, 27 Dec: he sees the exam before the agent takes it.
- [ ] DJAI-548 Owner, 27 Dec: too early for mixing; first the agent himself, then intros.
- [ ] DJAI-549 Owner, 27 Dec: no room for faults; every step proven before the next one starts.
- [ ] DJAI-550 Owner, 27 Dec: the tools the agent needs to carry out what he knows.
- [ ] DJAI-551 Owner, 27 Dec: the agent himself says what he needs from the engine (asked; matching with the engine open).
- [ ] DJAI-552 Owner, 27 Dec: the DJ agent sorts the songs himself; the solver only checks.
- [ ] DJAI-553 Owner, 27 Dec: no playlist for the agent until the owner is confident he is a senior DJ.
- [ ] DJAI-554 Owner, 27 Dec: a mixer and a virtual turntable with fader for the agent, so that he can scratch.
- [ ] DJAI-555 Owner, 27 Dec: scratching is not off; the agent may use it once he is shown to do it well (supersedes DJAI-438).
- [ ] DJAI-556 Owner, 27 Dec: build every tool the agent needs; he makes a 10 minute mix from the tracks we have; the owner judges it.
- [ ] DJAI-557 Owner, 27 Dec: the 10 minute mix has at least 15 songs and is made like a competition entry.
- [ ] DJAI-558 Owner, 27 Dec: no next step before the knowledge upgrade and all his tools are merged on main and green.
- [ ] DJAI-559 Owner, 27 Dec: use RunPod where it helps; a workspace there with all tools installed for good.
- [ ] DJAI-560 Owner, 27 Dec: our own DJ program with the best of ours and Mixxx, then Mixxx is deleted (no code copied: GPL).
- [ ] DJAI-561 Owner, 27 Dec: our DJ program is called Sonobolt.
- [ ] DJAI-562 Owner, 27 Dec: before any Google test: (1) knowledge, (2) tools and engine, (3) Sonobolt with the agent happy and Mixxx deleted, each on main and green; then the exact breakdown to him.
- [ ] DJAI-563 Owner, 27 Dec: the listener may be any maker's model; choose the best ear by our own fault test.
- [ ] DJAI-564 Owner, 27 Dec: Qwen3.8-Omni-Flash is the listener; it takes the fault test first, other models only if it fails.
- [ ] DJAI-565 Owner, 27 Dec: song list with BPM, key and details on the Sonobolt screen, and each song's lyrics by intro, verse, chorus; the agent reads the same.
- [ ] DJAI-566 Owner, 27 Dec: the screen gets what rekordbox, Serato and VirtualDJ show and a DJ needs, scratching first; the agent gets the same facts.
- [x] DJAI-567 Owner, 27 Dec: better looks with Nano Banana: dropped by DJAI-568, nothing generated.
- [ ] DJAI-568 Owner, 27 Dec: the booth screen is not for customers, so its looks are fine as they are; the facts for the DJ still come.
- [ ] DJAI-569 Owner, 27 Dec: a lyrics agent, automatic for every song: browses for the breakdown, lays it on the uploaded recording, also for remixes; proven on known answers.
- [ ] DJAI-570 Owner, 27 Dec: keep the lyrics lookup simple: song name, open the page, read the breakdown. Genius itself is closed to this workspace.
- [ ] DJAI-571 Owner, 27 Dec: lyrics tested in Arabic, all dialects; the search works in both scripts.
- [ ] DJAI-572 Owner, 27 Dec: lyrics as a permanent step of the engine for any uploaded song, not a fix for the present ones.
- [ ] DJAI-573 Owner, 27 Dec: the agent has all knowledge for the whole mix, not only intros.
- [ ] DJAI-574 Owner, 27 Dec: he works like a real DJ: tries the next song against the playing one before he commits, and hears it once the listener is allowed.
- [ ] DJAI-575 Owner, 27 Dec: the standard to beat is rekordbox, Serato and VirtualDJ, not Mixxx; "better" only with their results on the same songs or a named published test.
- [ ] DJAI-576 Owner, 27 Dec: every function of those three that is relevant to a DJ is in Sonobolt and usable by the agent; what is left out is listed with its reason.
- [ ] DJAI-577 Owner, 27 Dec: feature list for Sonobolt answered; energy, mood, genre, vocal density, groove and likeness of songs reach the DJ's song list.
- [ ] DJAI-578 Owner, 27 Dec: our own key finder, at least as good as Essentia, from published methods and without its code.
- [ ] DJAI-579 Owner, 27 Dec: everything with a licence problem is replaced by our own version and deleted, once ours is at least as good in a test.
- [ ] DJAI-580 Owner, 27 Dec: a paid stem separator is fine if our own takes long; offer with price per song first.
- [ ] DJAI-581 Owner, 27 Dec: useful functions of the shared repositories are rebuilt as our own: sections, key, beats, effects, phrase transitions.
- [ ] DJAI-582 Owner, 27 Dec: paying for stems is agreed; show service, checked price per song and handling of songs for the final yes.
- [ ] DJAI-583 Owner, 27 Dec: he sends no more links; own research finds what is useful.
