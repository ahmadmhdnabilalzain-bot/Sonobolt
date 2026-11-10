# How the mixes are made: what was public, what changed, what stays

10 November 2026. DJAI-272, with the owner's corrections DJAI-273 and DJAI-274. The owner's rule: the technical detail of how Sonobolt makes a mix must not show anywhere public (website, app pages, API answers, emails, invoices, downloaded files, error messages, metadata). What the law or the sale needs (price, privacy and where data is processed, the terms, what the customer gets) stays, in plain words. The repository is private (checked with the GitHub API on 10 November 2026: `private: true`).

Line numbers below are on `main` at `a0c5e7ad`, before this change.

## 1. Findings and fixes

| Where | What was public | Fix in this PR |
|---|---|---|
| `docs/legal/PRIVACY.md:69`, `PRIVACY.ar.md:69` (site copies `site-v3/src/legal/PRIVACY*.md:67`) | The three analysis models by name: "Beat This!, Whisper and BS-Roformer" | "The software that analyses your audio runs on servers we rent in the UAE. Your audio is not sent to the makers of any software we use." The privacy facts (UAE only, nothing sent to model makers, no outside lyrics source) are unchanged |
| `PRIVACY.md:58`, `PRIVACY.ar.md:58` | "a graphics-processor (GPU) machine" | "a machine that we start for your order and delete when it ends"; the providers (Azure UAE North, AWS UAE), the role and the country stay |
| `PRIVACY.md:47`, `PRIVACY.ar.md:47` | "We separate and transcribe vocals to find where songs can be cut and joined" (the purpose names a step of the method) | "Our software isolates the vocals and detects the words in them, only to make your mix." Voice processing is still disclosed, as the privacy law needs |
| `PRIVACY.md:69` and `:119` (and Arabic) | The malware scanner's product name, ClamAV | "Our malware scanner runs on our own server". Not the mixing method, but naming the scanner tells an attacker what to evade |
| `docs/legal/TERMS.md:35-38`, `TERMS.ar.md:36-38` (site copies) | A step list of the method: tempo, beats, key, energy and structure analysis; separation into vocals, drums, bass; tempo change, cutting, rearranging | Four outcome lines: checks and analyses each song; prepares each song (where the servers are, the temporary machine, no outside lyrics source); sets the order, edits, joins with transitions, renders; checks and delivers. The licence table in 2.2 still lists every act the customer licenses (copy, analyse, separate into stems, transcribe, alter tempo and pitch...): that scope is the legal basis for processing the songs, so it stays |
| `TERMS.md:228-229`, `TERMS.ar.md:228-229` | Clause 11 forbade reverse engineering and ML training in one line each; nothing on decompiling, automated access, competing services or confidentiality | Clause 11 now forbids: copying, decompiling, disassembling or reverse engineering the Service or its software, and working out how a mix is made, including by analysing outputs for that purpose; bots, scrapers, crawlers and scripts except a feature we offer; using the Service or its outputs to build, train, test or improve a product, software or model that makes mixes or competes; training ML models. A new paragraph says the software, its methods and the way a mix is made are our confidential information and trade secrets, and the customer gets no right in them. Same structure and voice in English and Arabic |
| `site-v3/src/pages/questions.mjs:15` | "Sonobolt orders your songs by energy and BPM" (the ordering rule) | "Sonobolt sets the running order." The same words as the SEO branch (#268), so the two merge cleanly |
| `site-v3/build.mjs:24-31` with `concepts/data/mix.js` | The whole `META` of the reference transition was bundled into public JavaScript (`dist/js/j/chunk-*.js`, app `assets/w/data-*.js`): where the swap, the echo and the handover fall, both songs' own tempo and the meeting tempo, overlap, true peak, loudness spread. Together they describe how that join was built | Only the fields a scene draws are shipped (`META_SHIPPED`: durations, bar times, sample rates, meeting BPM, alignment ms). The rest stays in the private repository |
| `site-v3/build.mjs:45,82` | `legalComments: 'none'` stripped three.js's MIT notice from the copy we ship (a licence duty, not a method leak) | `legalComments: 'eof'` on the two bundles that carry three.js: its one `@license` comment travels with it. No other comment is kept |
| `src/djai/lean/web/app.py:160` | `/openapi.json` was on by default: every route, field and schema, admin routes excepted | `openapi_url=None` unless `DJAI_OPENAPI=1` and not production (`app.openapi_url`) |
| FastAPI default 422 | A malformed request got the validator's internals: field paths, error types, the input echoed back and a link to the validator's documentation (its version) | One handler: `{"detail": "That request could not be read. Please reload the page and try again."}`. The page only shows `detail` when it is a string, so nothing it shows changed |
| `src/djai/lean/web/planning.py:12-29` (`mix/report.py:200` `CLIENT_WORDS`) | The job page's notes named the transition technique per join: "a filter fade into the next song", "drums and bass drop away", "the kick drops out, the next song's hook lands", "the first song echoes out and the next one drops in cleanly on the beat", and any new technique by its internal name | What is heard, not how: "A hands over to B at 12:34 in a short change rather than a long blend." and "A and B are too far apart in tempo to blend (124 -> 96 BPM), so at 12:34 the mix changes tempo in one clean switch, the way DJs do." DJAI-064 (tell the customer about tempo changes) still holds; the BPMs are the tracklist's own |
| `src/djai/lean/web/pipeline.py:325` | A failed order said "tempos more than 10 BPM apart or no chorus found" (a rule and its threshold) | "Fewer than two of these songs can be joined into a mix. Add songs that are closer in tempo." |
| `src/djai/lean/web/views.py:10` | The filter that replaces technical failure messages missed model and tool names (Roformer, Beat This, CUDA, GPU, FFmpeg, torch), rule words (chorus, phrase, downbeat, BPM) and file paths | Added; any of them, or a path, gives the generic message |
| `src/djai/lean/web/request_parse.py:260` | "Sonobolt sets the tempo and the BPM order of the mix" | "the tempo and the running order" |
| `src/djai/lean/web/pricing.py:180` via `/api/quote`, `POST /api/jobs` and its 409 | `estimate.method`: "every song is shortened to its best part... ≈1.4 min of mix each, plus the intro"; for full songs "±7% for the tempo changes between songs" | Removed from the answer (the page never showed it). The method stays in `pricing.py` and `docs/LENGTH-ESTIMATE.md` |
| `src/djai/lean/web/routes/public.py:56` (`/api/config`, unauthenticated) | `length_estimate`: seconds of mix per song, fixed seconds, the full-songs band, the hold margin | Removed (the page never read it) |
| `src/djai/lean/audio_io.py:44` (every delivered `mix.mp3`) | ID3 `TSSE` tag "Lavf60.16.100" and the codec's "Lavc60.31" string in the LAME header: the tool and its exact version | `-map_metadata -1 -fflags +bitexact -flags:a +bitexact`: no ID3 tag, no version. A 4-byte "Lavf" vendor mark stays in the LAME/Info header (ffprobe shows `encoder=Lavf lame`): decoders read the encoder delay only when that mark is there, and without it the critic's and verify step's decode would shift by about 1,100 samples. It names a common open-source tool, not a version or a method. Decoded audio is sample-identical (checked) |
| `.dockerignore` | `!docs/legal` put every legal working paper in the image (LEGAL-BRIEF, RED-TEAM, PDPL-RECORD and others, which name the models) | Only the six customer documents the app serves (Terms, Privacy, Copyright, English and Arabic) |
| `infra/README.md:57` | Registry credentials "only if the GitHub image is private", which reads as if a public image were fine | The image is private and must stay so; a read-only `read:packages` token |
| `site-v3/src/robots.txt` | No rule for AI training crawlers | Training crawlers refused (GPTBot, CCBot, Google-Extended, ClaudeBot, anthropic-ai, Applebot-Extended, Bytespider, meta-externalagent, cohere-ai, cohere-training-data-crawler, AI2Bot, Diffbot, Omgilibot, Timpibot, PanguBot); search crawlers keep the old rules, so indexing is unchanged. The preview still refuses everyone (`site-preview.yml`). robots.txt is a request that honest crawlers follow, not a lock |

Checked and already right, no change:

- Emails (`web/mail.py`): delivery, codes, receipt, reminder, withdrawal. Outcome words only.
- Invoices (`web/invoices.py`, JSON and printable page): operator, lines by length, amounts. No method.
- The job view (`views.public_job`): state, overall percent, tracklist (title, BPM, key, Camelot, energy), notes, mix length and link. Stage names, timings, critic scores, findings, logs and the revise rounds stay in the admin view. Since 5 November (owner's rule). A test now pins its keys.
- Admin routes: `include_in_schema=False`, the token, and Caddy answers 404 to anyone outside `DJAI_ADMIN_ALLOW_IPS`.
- 500 errors: Starlette's plain "Internal Server Error", no trace (test added).
- `Server` header: `uvicorn --no-server-header` in the image and `-Server` in the Caddyfile; FastAPI sends no `X-Powered-By`.
- Front-end: esbuild minifies every bundle and inline script, writes no source map, keeps no comment except three.js's licence; the build refuses HTML comments in pages. The debug module (`world/debug.js`) is a frame-rate readout fetched only with `?hud`, `?stats` or `?capture`.
- Marketing copy (home, pricing, questions, about, contact, 404, titles, descriptions, Open Graph): outcome words. "How does it work? The method is ours." is already on the Questions page.
- No `llms.txt`, `humans.txt`, sitemap or JSON-LD on `main` (the SEO branch adds the last two; section 3).

## 2. What stays public, and why

| Stays | Why |
|---|---|
| Tracklist with BPM, key (with its Camelot code) and energy per song | It is what the customer buys (Pricing "What's included"). It describes the songs, not how they were joined |
| "Software makes the mix", "a person may listen to a held mix only to judge its quality", "our software rates each mix" | Privacy law: automated processing and human review must be disclosed |
| Where audio is processed: UAE servers rented from Azure (UAE North) or AWS (UAE), a temporary machine deleted after the job, deletion times, no outside lyrics source, nothing sent to model makers, no ML training on customer audio | Privacy law: recipients, countries, retention. These are facts about data, not the method |
| "Stems" and "transcribed words" as data categories in Privacy 2 and 4, the deletion rule "songs and stems" in Terms 9 | They are kinds of personal data the customer must be told about and promised deletion of |
| The licence table in Terms 2.2 (copy, analyse, separate into stems, transcribe, alter tempo and pitch, cut, rearrange, combine, render) | The customer's licence must name the acts it covers, or the processing has no basis |
| "Songs more than 10 BPM apart" and similar rules | No longer anywhere public after this PR |
| Third-party notices: three.js MIT (now shipped with the bundle); `third_party/` notices for the model code and weights (kept in the repository); DB-IP "IP Geolocation by DB-IP" CC BY 4.0 credit when PR #262 merges (its Privacy section 3 line) | Licence duties. They name a library or a data source, not how a mix is made. The model notices are needed when that code is distributed; running it on our own servers distributes nothing, so they need not be on the website |

## 3. The two open site PRs (not changed here; exact wording for their authors)

**PR #266, `claude/site-intro-hub-20261110`**

| File | Text now | Replace with |
|---|---|---|
| `site-v3/src/pages/home.mjs` (intro caption, `ix-cap`) | `${META.bpmA.toFixed(1)} and ${META.bpmB.toFixed(1)} BPM, meeting at ${META.meetBpm.toFixed(1)}` (renders "100.0 and 95.2 BPM, meeting at 97.6": both songs' tempo and that they meet in between) | `Two songs. One mix.` (no figures). If a number must stay: `${META.meetBpm.toFixed(1)} BPM` alone |
| `site-v3/src/pages/home.mjs` (`import` of `concepts/data/mix.js` at build time) | Reads `META` directly, outside the build's allow-list | Read only `META.bars` and `META.meetBpm` (what the waveform strip needs); never print `bpmA`, `bpmB`, `swap`, `echo`, `handover`, `overlap` |
| `site-v3/src/pages/questions.mjs:15` | "Sonobolt orders your songs by energy and BPM." (unchanged from main on that branch) | "Sonobolt sets the running order." (as in this PR and #268) |
| How it works, step 2 | "Two songs, one room, a few bars to share it. Sonobolt sets the tempo and builds the transition between them." | Acceptable as it stands: it says what happens, not how. If the owner wants it tighter: "Two songs, one room, a few bars to share it. Sonobolt makes the handover." |

After this PR merges, #266's build also passes through the shipped-file check (`checkShipped`): a model or library name anywhere in its output now fails the build.

**PR #268, `claude/site-seo-ui-20261110`**

- Its copy is already in outcome words: titles, descriptions, Organization, Person, Service and FAQPage JSON-LD, the 404 page and the two Questions answers it rewrote ("Sonobolt sets the running order", "Every finished mix is checked before it reaches you"). No change needed.
- `docs/SEO-OWNER.md` lists press and directory outreach (Mixmag UAE interview, "There's An AI For That" listing and others). For every such text use the outcome description only: "Sonobolt turns your own songs into one continuous DJ mix, up to 4 hours, in one file." No models, steps, rules or numbers about how a join is made, in interviews too.
- Its `robots()` appends the sitemap line to `src/robots.txt`, so the AI-crawler rules of this PR carry through.

## 4. Owner notes: protecting the method

What the law can protect, in plain terms (DJAI-273):

- **Copyright** protects the code and the written works as written: the source files, the website text, the documents. It does not protect the idea or the method behind them. Someone who works out the method and writes their own code is not copying the code. Registration with the Ministry of Economy and Tourism ("Intellectual Works Rights Registration") gives dated evidence of authorship. `docs/legal/IP-FILING.md` has the filing, prepared.
- **The method itself** is protected only by keeping it secret, as a trade secret. That works only as long as it really stays secret, so the practice is what protects it:
  - keep the GitHub repository private, and give access only to people who need it;
  - the engine runs only on our own servers; it is never shipped in an app, a download, a plugin or a demo that runs on someone else's machine;
  - anyone given access (a developer, a contractor, an investor's technical reviewer) signs a confidentiality agreement first;
  - no technical detail in public: no posts, talks, interviews, pitch decks, competition or grant applications, job adverts or directory listings that say which models, steps, rules or numbers make a mix. Outcome words only;
  - the Terms (clause 11) now forbid reverse engineering and building or training a competing product from the Service or its outputs, and say the method is a trade secret.
- **The name and logo** are protected by trademark registration, a separate filing (IP-FILING.md, section 5).
- **What to deposit** with a registration: identifying material that proves authorship, never the mixing engine. `tools/legal/ip_deposit.py` builds that deposit; do not upload or hand over the whole repository or the engine to anyone, including for a registration.

## 5. Decisions for the owner

1. **Transition notes (DJAI-064 against DJAI-272).** The job page still tells the customer where the mix changes tempo, with the two BPMs, in outcome words. If he wants no per-join note at all, delete `tempo_cut_notes` from the job view; the tracklist alone remains.
2. **"Stems" in the legal texts.** Kept as a data category and in the licence table (section 2). Replacing it with "working files" everywhere is possible, but it would change the binding Arabic in many places.
3. **The 4-byte "Lavf" mark in the MP3 header.** Kept for correct playback alignment. Rewriting it to "LAME" (also true, the encoder is LAME) is possible but needs the header's checksum recomputed on every file.
4. **Terms and Privacy version.** Text changed, version lines not bumped: nobody has accepted the 2026-11-09 texts (`docs/legal/CHECKLIST.md`, launch gate). If anyone has accepted them before these changes go live, bump `TERMS_VERSION` and every Version line in the same deploy.
5. **The ghcr.io package.** PR #257 publishes `ghcr.io/ahmadmhdnabilalzain-bot/sonobolt-web`. A new package under a personal account starts private; after the first publish, open GitHub, Packages, sonobolt-web, Package settings and confirm "Private". This session cannot read package settings (its token is limited to the repository).
6. **Arabic.** The new Arabic lines (Terms 2.1, clause 11 and its paragraph, Privacy 2, 3 and 7) were written from the English in this PR and checked line by line by the same author; no separate back-translation was made. `docs/legal/AR-CHECK.md` describes the method used before, if a second check is wanted.

## 6. How it stays this way

- `site-v3/build.mjs` `checkShipped`: every text file each build writes (marketing site and app pages) is read back; a model, library, provider or dataset name, a source map or a `sourceMappingURL` fails the build. In HTML (outside scripts) "GPU", "critic", "CUDA" and "torch" fail too.
- `site-production.yml` refuses source maps in `dist` again before deploying.
- `tests/test_lean_web_method_exposure.py`: no `/openapi.json`, `/docs` or `/redoc`; generic 422 and 500 bodies; quote and config without method or constants; the job view's keys; transition notes without technique words; failure messages filtered; the MP3 has no ID3 tag and no tool version; the legal texts (English, Arabic, both copies) name no model, scanner or GPU; clause 11's words in both languages; the site copies equal the documents; robots.txt; the image context.
