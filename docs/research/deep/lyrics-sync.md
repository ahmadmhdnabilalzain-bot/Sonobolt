# Lyrics sync deep dive: better-lyrics, sptlrx, DynamicLyrics, Lyrics King

Written 3 December 2026 by a helper session for the coordinator. Research only: no engine, site or ledger change. Acceptance for every proposal below is an automated test (the owner verifies nothing).

**Method and limits.** Line numbers in Part 3 and 4 were corrected by a replace pass and not re-read; spot-check before relying on them. Each repository was shallow-cloned outside this repo and read as data; nothing from them was run or built. File:line references are to the cloned HEAD of each repo. We copy no code; numbers quoted are their documented constants, listed so we can choose our own. Their heuristics are not measured by us; "implemented", "measured" and "listening accepted" stay separate, and every proposal here is *proposed* only. Our existing code was checked first (`lyrics_ref.py`, `lyrics.py`, `structure/alignment.py`, `structure/tokens.py`, `structure/asr_lines.py`, `docs/analysis/ANALYSIS-SPEC.md`); `analysis/{explicit,clean_edit,lyrics_record}.py` are still stubs on this main.

## Decision for the coordinator: copyright of lyric text

1. **Lyric text from any of these sources is third-party copyrighted work.** None of the four repos grants a content licence, and none states one for its sources. Their *code* licences (better-lyrics GPLv3, sptlrx MIT, DynamicLyrics GPL, Lyrics King MIT) say nothing about the lyrics.
2. **No source here is verified safe for commercial display.** LRCLIB (crowd-sourced, our current source), KuGou, QQ Music, Lyrics.ovh, Spicy Lyrics, BiniLyrics, Unison (community store), YouTube Music/captions: all **unverified**; KuGou, QQ, YouTube Music and Google's `gtx` translate endpoint should be treated as **not usable** commercially.
3. **Internal use only** (reference for alignment and verification, never stored in the customer record or shown): consistent with `ANALYSIS-SPEC.md` (customer record holds our own ASR words; LRCLIB off when `DJAI_PRODUCTION=1`). Even internal use sends title/artist to an outside service; that stays a development-only choice. A customer upload's own lyrics file (a local `.lrc` they supply, SP-5) is the only reference source we could use in production without a third-party service, and its rights are the customer's.
4. **Showing lyrics to customers.** What the customer page may show on safe ground is *our own ASR transcription* of the customer's own song, shown back to that customer only, stream-only and deleted with the job (already the plan). Whether that is a reproduction needing a licence is a legal question for the owner/counsel; this note does not settle it. Showing third-party reference text (LRCLIB etc.) to customers needs a written licence from LRCLIB's rights holders or a licensed provider (e.g. a lyrics licensor); none is in hand.
5. Reusing their **code** is out: copying GPL code would make Sonobolt GPL. We use methods only.

## Counts

| Repo | Findings | Notes |
|---|---|---|
| better-lyrics | 15 (BL-1..15) | Parsers/animation engine live in npm packages not in the checkout; some timing maths unverifiable |
| sptlrx | 8 (SP-1..8) | Small Go repo; no Spotify lyrics path, no cache, no offset or profanity handling |
| DynamicLyrics | 12 (DL-1..12) | Old Objective-C; several are anti-patterns to avoid |
| Lyrics King | 7 (LK-1..7) | ~1.7k lines, mostly boilerplate; fewer than 8 are real, not padded |

## Where each idea fits

| Target | Findings |
|---|---|
| ASR accuracy / explicit recall (reference-to-ASR checks, text hygiene) | BL-1, BL-6, BL-12, DL-4, DL-12, SP-3 |
| Section and phrase lyric lines | BL-5, BL-15, SP-4, DL-9 (RTL requirement), BL-8 |
| Customer lyrics view in site-v3 | BL-7, BL-8, BL-9, BL-10, BL-11, DL-5, DL-6, DL-7, SP-1, SP-2, SP-6, LK-4 |
| Clean-edit word timing | BL-8, BL-7 (word-level lead and duration numbers as a guard-band reference) |
| Dev/research only (outside services) | BL-2, BL-3, BL-4, BL-13, BL-14, DL-1, DL-2, LK-1..3 |

## Top 5

1. **BL-1: verify a reference against an independent text.** Bigram Dice at 0.5 between the fetched lyric and an independent text; for us the independent text is our own ASR words. Goes in `lyrics_ref.py`/`structure/alignment.py` (reject a wrong-song LRCLIB match before alignment). Dev/research only while LRCLIB is dev-only. P1, S/M.
2. **SP-3 + DL-3 + DL-4: harden `lyrics_ref.parse_lrc`.** Handle `[offset:]`, enhanced `<mm:ss.xx>` word tags (today they stay in the parsed text), fraction padding, and credit/header lines. Directly improves reference lines and a customer-supplied `.lrc` (SP-5, the only production-safe reference). Pure function, unit tests. P1, S.
3. **BL-9 + DL-5 + DL-6 + SP-2: playback clock for the customer view.** Local clock extrapolated between player ticks, resync guard, emit only on line change, a lyric lead constant and a user nudge. Goes in `site-v3` lyrics view. Tested with a fake clock. P1, M.
4. **BL-7 + BL-8: karaoke word fill.** Fill starts 0.1 x word duration before the word and lasts 1.6 x duration with a 0.1-word soft edge; line-synced text gets a fixed 50 ms stagger. Drives `site-v3` highlight; the same word-time model is the reference for clean-edit guard bands. Tested on synthetic word lists. P1/P2, M.
5. **BL-11 + DL-9: RTL and mixed Arabic/English lines.** Logical word order, `dir="auto"` per line, script-aware language trust. Required before any Arabic lyric lines appear on the page. Tested in a headless browser on mixed lines. P1, S/M.

Also flagged P1: **SP-1** (current-line lookup property test; their code has an equality bug we must not reproduce), **DL-7** (current plus next line, no spoilers), **DL-12** (anti-patterns: lyric exfiltration, embedded keys; protects the "no outside API receives lyrics" decision).

---

# Part 1: better-lyrics


Source read: a scratch clone of the repo (git HEAD `c7546ba0ad63`). Paths below are repo-relative to that checkout. Nothing was run; the checkout was treated as data.

Scope limits, stated once:
- The lyric **parsers** (LRC, QRC, TTML, plain) and the **renderer / animation engine** live in npm packages `@braccato/parsers 0.4.3`, `@braccato/core 2.0.0-beta.15` (`package.json:46-48`), which are NOT in the checkout. So the exact tick interval, any rAF loop in the main panel, lead-time maths and the offset sign convention could not be verified. What is cited for timing/scroll/swipe comes from the repo's own theme documentation (`STYLING.md`, `STYLING-SKILL.md`) and from the picture-in-picture host (`src/modules/ui/pictureInPicture/pipHost.ts`), which does run its own loop.
- Lyrics are fetched through the project's own proxy (`lyrics.api.dacubeking.com`, `src/core/constants.ts:124-126`), whose server code is not here. How the proxy matches title/artist/duration is therefore unknown; the client only sends the fields (BL-4).
- Heuristic values in this file are theirs, not measured by us. Per AGENTS.md: "implemented" / "measured" / "listening accepted" are separate; every proposal below is automated-test acceptance only.

Product constraints that shape every proposal (from our own `docs/analysis/ANALYSIS-SPEC.md`, lines 31, 61, 171, 278): customer record holds **our ASR words only, never LRCLIB text**; **no outside API may receive customer audio or lyrics**; LRCLIB is off when `DJAI_PRODUCTION=1`. So ideas that need third-party text or an outside call are marked as dev/research-only.

---

### BL-1. Verify a fetched lyric against an independent text before showing it (bigram Dice, 0.5, then majority vote)
- **Where:** `src/modules/lyrics/lyricParseUtils.ts:11-32` (stringSimilarity); `src/modules/lyrics/sourceAgreement.ts:117-149` (threshold 0.5, `agreeingKeys`); `src/modules/lyrics/lyrics.ts:451-517` (check against YouTube's own lyrics after display, withdraw on mismatch, reinstate when most sources agree).
- **What it does:** Every provider result except Unison and YT itself is compared with YouTube Music's own lyrics text using a character-bigram Dice coefficient (`2*matches/(len1+len2-2)`, case-folded, shorter-than-2 chars returns 0). Score >= 0.5 passes (`LYRICS_MATCH_THRESHOLD`). If nothing matches YT (YT text may be truncated or for another song) but more than half of the distinct upstream sources, and at least two, agree with each other at >= 0.5, those are let through. Sources sharing an upstream count as one voice.
- **We have it?:** Partly. `lyrics_ref.score_candidate` (`src/djai/lean/lyrics_ref.py:148`) scores by title similarity (hard floor 0.55), artist, duration delta (capped 60 s) and a +25 synced bonus, but never compares the candidate's **text** with anything. `structure/alignment.align_lines` aligns ref lines to ASR words with `MATCH_SIM 0.72` and returns a coverage-style result, but there is no "is this even the right song" gate before the alignment is trusted. Theirs is better at one thing: it uses a content check that is independent of metadata, which catches an LRCLIB entry with the right title but another song/edit/language. Ours is better on alignment itself (DP with local offset).
- **Proposal:** Add `lyrics_ref.text_gate(ref_lines, asr_words) -> {dice, ok}` (new function in `src/djai/lean/lyrics_ref.py` or a small `lean/structure/refgate.py`): fold both sides with `structure/tokens.fold`, compute bigram Dice on the joined text restricted to the ASR-covered time span, mark the reference `rejected` below a threshold chosen from our 40 songs (start at their 0.5 as a placeholder, state it is theirs, not measured by us). When rejected, structure falls back to ASR-only and records `flags: ["ref_rejected_text_gate"]`. For multi-candidate LRCLIB results, rank candidates by the gate before the duration tiebreak. Test (automated, pytest): identical text -> ~1.0; same title different song lyrics -> below threshold; truncated ref (60 % of lines) still passes; ASR garbled with 30 % wrong words still passes; Arabic text and empty input behave (0, not exception). Effort **S**.
- **Fits:** section+phrase lyric lines; ASR accuracy (protects alignment from wrong reference).
- **Priority:** P1.

### BL-2. Provider ranking with pending/rejected/displayable verdicts, a 150 ms quiet window, and later upgrade
- **Where:** `src/modules/lyrics/selection.ts:13-105`; `src/core/constants.ts:238` (`LYRICS_SELECTION_QUIET_MS = 150`) and `:461-498` (16 ranked provider keys: syllable-synced, then word, then line, then unsynced); `src/modules/lyrics/lyrics.ts:441-449`.
- **What it does:** All providers are asked concurrently. Each reports `pending`, `rejected` or `displayable`. The best-ranked displayable is shown once nothing ranked above it is still pending; until then a 150 ms timer lets a burst of answers settle so the view is built once. After display, a better-ranked late arrival replaces it, a worse one is ignored; if the shown one is withdrawn and all providers have answered with nothing, a "not found" state is shown. Default order puts sync granularity first (syllable, word, line, plain) and only then source.
- **We have it?:** No; we have one external provider (LRCLIB) and the ASR path, chosen statically in `lyrics_ref.fetch_reference`. Their approach matters only if we add sources.
- **Proposal:** Do not build now. If a second reference source is ever added (or "ASR-only now, ASR+ref later" upgrade in the web job), implement a tiny pure state machine `lean/structure/pick.py: Selection(order).report(key, verdict)` with injectable clock, copying only the idea. Test: out-of-order arrival sequences (hand-written event lists) produce the expected displayed key sequence; a withdrawn best falls to the next; "all rejected" gives not-found. Effort **S** (when needed).
- **Fits:** customer lyrics view (site-v3) if the view upgrades from ASR-only to aligned.
- **Priority:** P3.

### BL-3. Cache design: versioned entries, 7-day positive TTL, 30-minute negative TTL, per-provider keys, in-flight dedupe, "do not cache" flag
- **Where:** `src/modules/lyrics/providers/shared.ts:16` (`LYRIC_CACHE_VERSION = "2.2.0"`), `:194-224` (save), `:226-243` (in-flight WeakMap), `:250-284` (read); `src/core/constants.ts:230-236` (7 d positive, 30 min negative, Unison negative 5 min, Unison "recently validated" 30 s, max 50 served entries); `src/modules/lyrics/providers/unison.ts:163,187-195`.
- **What it does:** Key is `blyrics_<videoId>_<providerKey>`; the value carries the cache format version and a version mismatch is treated as a miss. Found results live 7 days, "missing" markers 30 minutes, so a song that gets lyrics later is retried soon. Plain/unsynced results (`cacheAllowed:false`, e.g. LRCLIB plain, YT lyrics) are never cached. A second ask for a source already in flight joins the first request. Unison keeps one entry per song (not per key) so a changed lyric can move between its keys; a lookup confirmed within 30 s is not repeated.
- **We have it?:** Partly. `lyrics_ref.fetch_reference` (`lyrics_ref.py:222-262`) caches to `lyrics_ref.json` with `version: 1` and `fetched_at`, caches negative results (`found: false`), and does not cache network errors. Gaps: `version` is never checked on read; a negative result is honoured **forever** unless `refresh=True` (line 232-235), where theirs expires in 30 minutes; no TTL on positives; no in-flight dedupe (matters if the web layer analyses several tracks of one album in parallel). Ours is better in one respect: negative results include the candidate list for debugging, and errors are correctly not cached.
- **Proposal:** In `src/djai/lean/lyrics_ref.py`: (1) a module constant `CACHE_VERSION` checked on read (mismatch = miss); (2) `NEGATIVE_TTL_S` (start 24 h for our batch use, their 30 min suits an interactive client; state the choice) using the existing `fetched_at`; optional positive TTL for dev runs only; (3) a small `threading.Lock`-keyed in-flight map keyed by `(clean_title, primary_artist, round(duration))`. Test: write a cache file with an old version -> refetched (mock session counts calls); negative cache older than TTL -> refetched, younger -> not; two threads asking the same key -> one HTTP call; error never cached. Effort **S**.
- **Fits:** ASR accuracy / section+phrase (reference freshness) - mostly research runs, since production has the lookup off.
- **Priority:** P2.

### BL-4. What is sent to the lyrics lookup, and what comes back and overrides local metadata
- **Where:** `src/modules/lyrics/providers/unified.ts:240-245` (ISRC regex `^[A-Z]{2}[A-Z0-9]{3}\d{7}$`), `:247-275` (`findIsrc` searches an object tree to depth 6), `:315-343` (form fields: `videoId`, `song`, `artist`, `duration` rounded to integer seconds, `album`, `isrc`, `alwaysFetchMetadata`), `:351` (20 s timeout via `AbortSignal.any([signal, AbortSignal.timeout(20000)])`), `:354-358` (a 403 retries once with a fresh token), `:460-478` (server `metadata` event replaces song/artist/album/duration); `src/modules/lyrics/lyrics.ts:74-76` (`normalizeArtist`: `", & "` -> `", "`), `:362-382` and `:640-655` (prefetch uses the same overrides).
- **What it does:** The client sends everything it knows (title, artist, rounded duration, album, ISRC if any is found in the player data) and takes back canonical metadata from the server, which then drives all later providers. The client does almost no title cleaning of its own (`trim()` plus the artist tweak); "feat./Remix" handling, if any, is server-side and not visible. The one-sentence rule worth keeping: canonical metadata returned by a first source overrides what the player claims, for all later lookups.
- **We have it?:** Yes for cleaning, ours is more explicit: `lyrics_ref.clean_title` (`:51`, removes "(feat. ...)", "- Remastered", "- Radio Edit", "- Live" etc.), `primary_artist` (`:58`), and a four-query ladder (`get`, `search` by fields, `search` by `q`, `search` with full artist; `:179-219`) that stops early when a synced candidate is within 2 s of the duration. Theirs has nothing to add on cleaning. Gaps: we never send `album_name` (LRCLIB `/api/get` accepts it as an optional extra signal per LRCLIB's public API; **not verified from this repo**), and we do not take canonical title/artist back from a match to refine later queries or the `track_meta` shown to the customer.
- **Proposal:** (a) `search_lrclib` adds `album_name` to the `get` query when ID3 has an album (`lyrics_ref.track_meta`, `:87`); (b) when the best candidate's `trackName/artistName` agree with ours at `_sim >= 0.9`, store them as `canonical` in `lyrics_ref.json` (dev only; do not put LRCLIB text in the customer record). Test with a stub session: query params include album when present; ladder stops early; canonical stored only above threshold. Effort **S**.
- **Fits:** section+phrase lyric lines (better matches); customer view only through metadata, which must not come from LRCLIB in production.
- **Priority:** P3.

### BL-5. Fill silences between lyric lines with instrumental lines (gap > 5000 ms) and detect "instrumental only"
- **Where:** `src/modules/lyrics/segmentMap.ts:8` (`INSTRUMENTAL_GAP_MS = 5000`), `:61-112` (`retimeToSegmentMap`: running maximum of line ends because duet/background lines overlap, gap > 5000 ms inserts an instrumental line, an existing instrumental line is stretched to the next line, outro filled to the song length at `:102-109`); `src/modules/lyrics/lyrics.ts:65-68` (`/^\[?instrumental\s*only\]?$/i` on a single-line result) and `:480` (setting to hide it).
- **What it does:** Lines are copied (never mutated). Gap bookkeeping uses `sungUntil = max(sungUntil, line end)` rather than the previous line's end, so overlapping background vocals do not create false gaps. The same 5 s rule is used by the parsers when they fill a source's own gaps, so a gap is not filled twice. The segment map itself shifts lines between a music-video timeline and the audio timeline; that part is YouTube-specific and not relevant to us.
- **We have it?:** Partly. Sections get `inst` when a vocal gap spans >= 2 bars (`structure/__init__.py:24`, `structure/sections.py:180-203`), which is bar-based and section-level. There is no **line-level** gap list for the customer lyrics view (the analysis record's `lyric_lines` has no instrumental entries, `analysis/schema.py:100-101`). Ours is better for structure (bars); theirs is the simple rule a lyrics view needs between two lines.
- **Proposal:** Pure function `fill_gaps(lines, duration_s, min_gap_s=5.0) -> lines` in the new `src/djai/lean/analysis/lyrics_record.py` (the stub, owned by PR-8), using running-max end, marking `instrumental: true` with `start_s/end_s`; plus the outro rule. Also expose the gap length so site-v3 can show a countdown/dots (like their `intermissionCountdown`, `src/modules/ui/pictureInPicture/intermissionCountdown.ts`; only the file's existence was checked). Test: overlapping lines produce no gap; 5.0 s exactly produces none, 5.01 s one; outro filled; input list not mutated; idempotent when run twice. Effort **S**.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines.
- **Priority:** P2.

### BL-6. Text hygiene on caption/lyric lines: strip music-note glyphs, sentence-case all-caps, drop vocal-only noise
- **Where:** `src/core/constants.ts:228` (`MUSIC_NOTES` = the glyph set of eighth/sixteenth/etc. notes); `src/modules/lyrics/providers/ytCaptions.ts:6-15` (prefer manually authored tracks; skip any track whose `displayName` contains "auto-generated"), `:63-84` (trim, remove one leading and one trailing note glyph per glyph kind, replace newlines with space), `:86-95` (if every line is upper-case, convert each to first-letter-capital).
- **What it does:** A small, deterministic clean-up pass on caption text before it becomes lines. All-caps is detected over the **whole** track (every line equal to its upper-case form), so a single shouted line is left alone. Auto-generated caption tracks are refused outright as lyrics.
- **We have it?:** No. Searching `src/djai/lean` for the note glyphs finds nothing. `lyrics.normalize` (`:82`) folds punctuation and Arabic diacritics for matching but the displayed words keep whatever Whisper emitted, and Whisper commonly emits note glyphs and other symbols around sung text (our `drop_hallucinations`, `lyrics.py:99`, targets a different class: sign-offs and Arabic channel plugs). Their "refuse auto-generated" rule matches our decision to treat ASR as less trustworthy than a reference, but our product **is** ASR so it does not carry over.
- **Proposal:** `lyrics.clean_display(word)` (display form only; keep `normalize` for matching): strip note/music symbol glyphs and standalone punctuation tokens, collapse whitespace, and a track-level `fix_all_caps(words)` applying the whole-track rule. Wire into `analysis/lyrics_record.py` when it builds `words[].text`. Test: "♪ la la ♪" -> "la la"; word consisting only of a note -> dropped; all-caps line list -> sentence case but "I" and Arabic untouched; mixed-case list unchanged. Effort **S**.
- **Fits:** customer lyrics view (site-v3); ASR accuracy (cleaner output); clean-edit word timing (a dropped glyph must not shift word ids: keep time spans of neighbours).
- **Priority:** P2.

### BL-7. Karaoke word fill: exact lead, duration and soft-edge numbers for a word-level highlight
- **Where:** `STYLING.md:805-815` (timing model), `:420-424` (knobs: `blyrics-swipe-lead-ratio` 0.1, `blyrics-swipe-duration-ratio` 1.6, `blyrics-long-word-threshold` 1500 ms), `:228` (`--blyrics-highlight-swipe-easing: linear`), `:235-237` (glow duration ratio 1.2, minimum 1.2 s), `STYLING-SKILL.md:96-100` (edge positions in word widths: start-from -0.2, start-to 1.4, end-to 1.5, so the soft edge is `end-to - start-to` = 0.1 word widths), `STYLING-SKILL.md:494`, `STYLING.md:717` (line-synced words skip the swipe and fade in word by word).
- **What it does:** For each timed word: swipe begins at `wordStart - 0.1*dur`, lasts `1.6*dur`, so the lit edge reaches the word end exactly at `wordStart + dur` (the remaining `0.5*dur` is the tail leaving the word). Edge position is expressed in widths of the word and runs from -0.2 to 1.4 with a fixed 0.1-wide soft edge, linear easing, mixing inactive colour to active colour; the glow starts when the edge reaches the word, lasts `max(1.2*dur, 1.2 s)`. Words longer than 1500 ms are flagged (`data-long-word`) for held-note effects and, over twice `blyrics-long-word-wrap-threshold` (10 characters), may wrap inside themselves. Rich-sync words become visible instantly at `wordStart`. Drawing is on a WebGL canvas, not a CSS gradient (older `background-clip:text` versions removed, `STYLING.md:803`).
- **We have it?:** No view exists yet (site-v3 has no lyrics page). Our data has what is needed: `words[].start_s/end_s` in the record schema (`analysis/schema.py:101-106`). Theirs is better because the numbers are tuned for perceived smoothness and the long-word rule is explicit; ours is better on timing source (own Whisper words, not third-party).
- **Proposal:** A pure JS module `site-v3/src/app/lyrics/swipe.mjs` exporting `swipeAt(tNow, word) -> progress in [0,1]` using lead 0.1/duration 1.6 as defaults, plus `isLongWord(word, 1.5)`, and a CSS variable-driven fill using `linear-gradient` with `mask-size` (our own implementation; a canvas is not required for a static-site view). Tests (Node, existing `site-v3/test`): progress is 0 before `start-0.1d`, exactly 1.0 at `start+d` (float tolerance), monotonic, zero-duration word handled (fallback to a minimum duration), words > 1.5 s flagged; also render test that the produced CSS custom property is clamped to [0,1]. Effort **M**. Acceptance is automated; "looks good" is listening/visual acceptance and stays a separate, unclaimed status.
- **Fits:** customer lyrics view (site-v3); clean-edit word timing (same word boundaries).
- **Priority:** P1.

### BL-8. Line-synced lyrics get synthetic word times: fixed 50 ms stagger per word; syllable parts inside a word
- **Where:** `STYLING.md:399,415` (`blyrics-line-synced-animation-delay = 50` ms "delay each word gets when highlighting"), `STYLING.md:717`; `src/modules/lyrics/providers/ttmlSource.ts:36-67` (TTML parse returns `isWordSynced` and routes the result to the "richsynced" or "synced" key); `src/modules/lyrics/providers/shared.ts:80-100` (`Lyric.parts[]`, each with `startTimeMs/durationMs/isBackground/explicit`); `STYLING.md:670` (syllable parts of one word stay in one word group).
- **What it does:** Sync level is a first-class property: syllable > word > line > unsynced (`src/modules/unison/syncType.ts:4-8` maps format+syncType to it). When a source only has line times, words are lit one after another 50 ms apart rather than all at once; when a source has syllable parts they are grouped so a word does not break.
- **We have it?:** Partly. Our words are real ASR times, so we only need a fallback for low-confidence spans (`p` below a floor, or words dropped by `clean_asr_words`, `lyrics.py:123`) or when we only trust line starts (`structure/asr_lines._timed_lines`, `:189`). `alignment._fill_unmatched` (`structure/alignment.py:151`) interpolates times for unmatched ref lines. There is no explicit "synthetic word times inside a line" step and no `sync` quality marker on a line.
- **Proposal:** In `analysis/lyrics_record.py`: per line `sync: "word" | "line"`; where a line's words lack trustworthy times, distribute `start_s` across words proportional to character count within `[line_start, line_end]` (their 50 ms stagger is a UI default; proportional-to-length is our choice and should be stated as such). Test: distributed times are monotone, inside the line span, sum of durations equals span, single-word line, zero-length line. Effort **S**.
- **Fits:** customer lyrics view (site-v3); clean-edit word timing (must not claim word precision where times are synthetic: mark `sync:"line"`, and clean edit must widen the mute window for such words).
- **Priority:** P2.

### BL-9. Playback clock, offsets and nudges: how a lyrics view stays on the audio
- **Where:** `src/modules/ui/pictureInPicture/pipHost.ts:483-490` (clock extrapolation and zero-time suppression), `:518-530` (requestAnimationFrame loop, one tick per frame); `src/modules/ui/mainLyricsView.ts:23-35` (tick options: `globalLyricOffset`, `lyricOffset`, `richsyncOffsetTrim`, `lineOffsetTrim`, `playbackRate`, `eventCreationTime`); `src/modules/lyrics/lyrics.ts:256` and `:263` (`suppressZeroTime = Date.now() + 5000`); `src/modules/ui/lyricsDock/offset.ts:7-10` (step 0.1 s, large step 0.5 s), `:23-25` (round to 0.1), `:36-50` (debounced 400 ms sync write), `:99-116` (per `(videoId, source)` offset persisted, loaded on song change); `src/core/constants.ts:243`; `STYLING.md:269-271` (defaults `--blyrics-timing-offset 0.115s` for synced, `--blyrics-richsync-timing-offset 0.150s`, `--blyrics-scroll-timing-offset 0.5s`).
- **What it does:** The player only reports `currentTime` occasionally. The view stores `{currentTimeS, wallTime, playbackRate, isPlaying}` and each frame computes `t = currentTimeS + max(0, now - wallTime) * playbackRate / 1000` (clamped to the duration; zero elapsed while paused). Frames that report time 0 right after a reload are ignored for up to 5 s so the view does not jump to line 1 and back. Offsets stack: a global trim, a per-sync-type trim (rich vs line), and a per-song-per-source nudge in 0.1 s steps. The documented default highlight offsets are 0.115 s (line synced) and 0.150 s (rich synced), and the scroll is started 0.5 s after those. **Not verified:** the sign convention and whether the offsets are lead (early) compensation, because the engine is in `@braccato/core`.
- **We have it?:** No (no lyrics view). Our times come from the same audio the customer streams, so a per-song nudge is mostly device output latency, not lyric error. Theirs is better in having a tested design for the three layers of offset; ours is better in not needing a per-source nudge for third-party timing differences.
- **Proposal:** `site-v3/src/app/lyrics/clock.mjs`: `playbackTime(snapshot, now)` with the formula above; `latencyCompensation()` that reads `AudioContext.outputLatency || baseLatency` when available (our own addition; their repo has no such thing), a fixed default (start from their 0.115 s only as a placeholder, say so), and a single per-device nudge stored in `localStorage` (try/catch) in 0.1 s steps. Tests: extrapolation at rate 1 and 1.5; paused gives no drift; clamp at duration; zero-time frame ignored inside the window and accepted after; offset rounding to 0.1; localStorage unavailable still renders. Effort **M**.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P1.

### BL-10. Auto-scroll: target position, easing, per-distance durations, early look-ahead, passive scroll
- **Where:** `STYLING.md:299-317` (the line-scroll duration formulas), `:365` (`--blyrics-lyric-scroll-timing-function: cubic-bezier(0.86, 0, 0.2, 1)`), `:416-417` (`blyrics-lyric-ending-threshold-s` 0.5, `blyrics-early-scroll-consider-s` 0.54), `:420` (`blyrics-target-scroll-pos-ratio` 0.37), `:429-430` (unsynced passive scroll 3.5 s per line, 1.5 s pause at the bottom), `:287-289` (prefers-reduced-motion: scroll stays but side-specific differences are suppressed), `:445`; `src/modules/ui/resumeScrollButton.ts` (resume control; only existence checked), `src/modules/lyrics/lyrics.ts:59-63` (seek also resumes autoscroll).
- **What it does:** The active line is placed at 37 % of the viewport height (0 top, 1 bottom). Every line glides, each on its own duration; for lines **below** the active one `750 ms + ln(|i|+2)*80 ms + (|i|+1)*20 ms`, for lines **above** `750 ms + min(|i|,6)*20 ms`, where `i` is the distance in lines (timings are worked out for distances up to 32, further lines use the 32nd; a missing or non-positive duration falls back to 750 ms). All use the cubic-bezier above. Lines that begin within 0.54 s after the one triggering a scroll join the same scroll, so quick consecutive lines do not cause two scrolls; entering that window alone does not trigger a scroll. A line counts as finished 0.5 s before its end for scroll purposes. Overlapping glides add together (a line still moving carries that motion into the next). User scrolling pauses autoscroll until resume or a seek.
- **We have it?:** No view yet. Nothing equivalent in `site-v3/src`.
- **Proposal:** `site-v3/src/app/lyrics/scroll.mjs`: pure functions `scrollDurationMs(i, side)` (own implementation of the stated shape), `targetOffset(viewH, ratio=0.37)`, `groupEarly(lines, tNow, lookahead=0.54)`; use CSS `scroll-behavior` is not enough, so drive `element.scrollTo` with a WAAPI animation or a CSS transform with the cubic-bezier easing; honour `prefers-reduced-motion` (no differential durations, no movement beyond a jump); a "resume" affordance after manual scroll. Tests: duration table monotone for below, capped for above; distance beyond 32 clamps; reduced motion path returns a single constant; grouping merges lines inside 0.54 s only; target offset at ratio 0.37 for a 800 px viewport = 296 px. Effort **M**.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P2.

### BL-11. Right-to-left and mixed-script lines: browser bidi, logical order, script-aware language trust
- **Where:** `STYLING.md:599` and `:1123-1143` (RTL guidance), `:640-665` (CSS: `unicode-bidi: plaintext` on lines, `.blyrics-bidi-sensitive .blyrics-word-group { display: contents }`, `.blyrics-bidi-sensitive .blyrics--word { display: inline }`, wrapper `blyrics-bidi-run dir="auto"` at `:613,623`), `:670` and `:718`, `STYLING-SKILL.md:1048` (do not force inline-block back on bidi rows); `src/modules/lyrics/nonLatinScript.ts:3-5` (script regexes), `:17-46` (script classifier with a song-level and line-level vote for Cyrillic/Greek words that look like stylised Latin); `src/modules/lyrics/injectLyrics.ts:304-307` ("authoring tools stamp a default `xml:lang` on every file, so a language the script contradicts cannot veto"); `src/core/constants.ts:132-158` (26 languages that can be romanised, including `ar`, `fa`, `ur`, `he`).
- **What it does:** Do not reverse DOM order or rely on `inline-block` word boxes for RTL: `inline-block` makes each Arabic word correct inside itself but can reorder the sequence of words; instead keep text in logical order, let `unicode-bidi: plaintext` / `dir="auto"` decide, and make word wrappers `display: contents` on rows that contain RTL script. The renderer draws and moves each word itself so highlighting still works on those rows. A `.blyrics-rtl` class is applied when RTL content is detected. Separately, per-line script detection overrides a language label that disagrees with the script, and a Cyrillic/Greek "lookalike" word inside a Latin line (e.g. stylised titles) is not counted as non-Latin: decided by the word's own balance, else the line's, else the song's.
- **We have it?:** Partly. Our ASR path is Arabic-aware (`lyrics.normalize` removes diacritics/tatweel, folds alef forms, `lyrics.py:79-89`; per-word `lang` in the schema, `analysis/schema.py:106`) and `site-v3/src/nav.js:45` handles `dir === 'rtl'` for navigation, but there is no per-line direction/script field in the record and no lyrics rendering. Theirs is better because it is a worked solution to the real failure (word order in mixed Arabic/English lines). Our product is UAE-focused with Arabic songs and English words inside them (spec decision 5), so this is core.
- **Proposal:** (1) In `analysis/lyrics_record.py` add per line `dir: "rtl"|"ltr"|"mixed"` and `script_lang` from a pure script classifier `lean/script.py` (Unicode block counts via `unicodedata`/regex; treat the Whisper language only as a prior, never a veto when the script disagrees); (2) in site-v3 render each line as `<p dir="auto">` with words as inline spans in **logical order**, no flex/`order`, no reversing; fill animation must work with inline (non-box) words, so use per-word `background-clip:text` with a gradient on inline spans or a canvas overlay (their CSS-gradient approach was abandoned for a canvas; decide by testing). Tests: Python classifier on pure Arabic, Arabic with an English word, Latin with a Cyrillic lookalike, empty; JS DOM test (jsdom) that words appear in logical DOM order for an Arabic+English line and that no `inline-block`/`flex` is applied to RTL rows; screenshot comparison is not claimed. Effort **M**.
- **Fits:** customer lyrics view (site-v3); ASR accuracy (language trust); clean-edit word timing (language decides which word list applies, spec decision 5).
- **Priority:** P1.

### BL-12. Explicit/profanity: nothing to copy (only a per-word flag), and what that tells us
- **Where:** `src/modules/lyrics/providers/shared.ts:94-100` (`LyricPart.explicit?: boolean`); `src/modules/unison/types.ts:136` (`ReportReason` includes `"offensive"`); repo-wide search for `explicit|profan` in `src/**/*.ts` finds only those and unrelated YouTube badge names (`requestSniffer/NextResponse.ts:138`).
- **What it does:** The extension has **no profanity filter, word list, matcher or clean/bleep logic**. `explicit` is a boolean on a timed part that comes from the source (TTML) and is carried through. Community reports can be tagged "offensive". So the repo provides no method, list or accuracy figure for our PR-8.
- **We have it?:** We already have more: schema allows per-word `explicit`, `explicit_spans`, `wordlists` and a `clean` block (`analysis/schema.py:101-110`), and the PR-8 spec (whole-token matching, severity, fuzzy flag) is in `docs/analysis/ANALYSIS-SPEC.md:215`. `analysis/explicit.py` and `analysis/clean_edit.py` are still stubs.
- **Proposal:** No code from them. One adoption: keep their data-model convention of carrying explicitness **at the part/word level** so a source-provided flag (if we ever ingest a labelled dataset for PR-11) can be compared with our matcher output. Automated test in the PR-11 harness: when a dataset word carries a flag, precision/recall of the matcher against it is computed from that flag only. Effort **S** (inside PR-8/PR-11, no separate work).
- **Fits:** clean-edit word timing.
- **Priority:** P3.

### BL-13. Translation and romanisation: batching and splitting tricks, language detection, skip rules (conflicts with our no-outside-API rule)
- **Where:** `src/modules/lyrics/translation.ts:48-50` (batch separator `"\n\n;\n\n"`, romanisation separator `"0000"` grown until absent from the text, max URL 15000 chars), `:122-263` (translate), `:265-291` (dominant-language tally per line), `:293-299`, `:304-432` (romanise), `:434-447` (in-memory caches keyed `${target}_${text}` and by text); `src/core/constants.ts:117-122` (unofficial Google Translate web endpoint with `client=gtx`, romanisation via `tl=<lang>-Latn&dt=rm`), `:107` (Unison `/translate`); `src/modules/lyrics/injectLyrics.ts:278-358` (which lines are sent, per-language disable lists), `:332-338`.
- **What it does:** Lines are joined with a rare separator so one request translates many lines, then split back; if the service merges blocks, fall-back splits try `;` and single newlines and give up if the count still differs. Chunks are cut by encoded URL length. Non-Latin and Latin lines are grouped separately. A result equal to the source text (case-insensitive) is treated as "no translation" and is not shown. Source language comes from the lyric's declared language, but the per-line script detector wins when it disagrees; if not declared, the language with most lines wins. Only lines containing non-Latin script are romanised, music-note-only lines are skipped.
- **We have it?:** No translation/romanisation. Language detection exists only for Whisper (`lyrics.detect_language`, `lyrics.py:65`, vote over the loudest five 30-s windows).
- **Proposal:** Do **not** copy the mechanism: it sends customer lyrics to an outside service, which `docs/analysis/ANALYSIS-SPEC.md:31` forbids, and the endpoint is unofficial (terms unverified). If the customer view later wants Arabic transliteration or English glosses, it must be a local method (separate research item, licence check first). Only reusable ideas: (a) skip-when-identical, (b) per-line script vote over a declared language (see BL-11), (c) a fixed list of scripts worth romanising. Test for (a)-(c) only: pure functions. Effort **S** for the reusable parts; the feature itself **L** and unscheduled.
- **Fits:** customer lyrics view (site-v3), later.
- **Priority:** P3.

### BL-14. Unison: community submissions, revision gating by text and timing drift, signed anonymous identity
- **Where:** `src/modules/unison/types.ts:28-49` (entry fields), `:117-128` (submission: `videoId`, `song`, `artist`, `duration`, `lyrics`, `format` lrc|ttml|plain, optional `album`, `isrc`, `language`, `syncType` richsync|linesync|plain), `:136` (report reasons: wrong_song, bad_sync, offensive, spam, other), `:183-246` (revision statuses live/past/pending/superseded/rejected/withdrawn; pending reasons `sealed`, `flagged`, `large_text_drift`, `large_timing_drift`; preview returns `drift {text, timing, timingOffsetMs, textLimit, timingLimit}`, field checks ok/warn/bad with line numbers, and per-lyric and per-user edit rate limits), `src/modules/unison/errorCodes.ts:20-36`; `src/modules/unison/revisions.ts:41-50` (drift meter); `src/core/keyIdentity.ts:62,164-175` (ECDSA P-256 key pair generated in the browser, every write signed with `timestamp`, `nonce`, `keyId`; server codes TIMESTAMP_EXPIRED, NONCE_REPLAY, INVALID_SIGNATURE); `src/modules/lyrics/providers/unison.ts:42-48,163-195` (stream stages "shared" then "personal"); `README.md:243-253`; `PRIVACY.md:25-26` (no accounts).
- **What it does:** Stored per entry: lyric text in the submitted format, song, artist, album, ISRC, duration, language, linked video ids (up to 20, `constants.ts:239`), votes/score/confidence, submitter and editors (display name, tier, level), marks, and the full revision history. A new revision goes live immediately only if its text drift and timing drift versus an "anchor" revision stay under limits; otherwise it is pending review. Servers: Cloudflare Workers (`PRIVACY.md:40`), server code not in this repo (referenced as `better-lyrics-cf-api`, `unison.ts:42`). The numeric limits are server-side, not visible.
- **We have it?:** No, and a community lyric store does not fit a stream-only site that must not hold third-party lyrics. The **drift idea** is directly useful for us: PR-8/PR-11 call for label-free consistency checks (two Whisper runs, two stem sources) and none of the existing code defines a "how much did the transcript change" number.
- **Proposal:** `src/djai/lean/analysis/drift.py`: `text_drift(a_words, b_words)` = token-level edit distance divided by max length (use `structure/tokens.fold`), and `timing_drift(a_words, b_words)` = median absolute start-time difference over words aligned by the same DP (reuse `structure/alignment._align`), plus the estimated global offset (their `timingOffsetMs`). Report in the PR-11 measurement notes as consistency, not accuracy. Test: identical -> 0/0; one substituted word in ten -> 0.1 text drift; whole transcript shifted by 0.3 s -> timing drift 0.3 s and offset 0.3 s; empty inputs. Effort **S**.
- **Fits:** ASR accuracy (label-free consistency, spec decision 7); clean-edit word timing (drift between runs bounds the mute-window margin).
- **Priority:** P2.

### BL-15. Data model worth mirroring: line + parts, agent (singer), background flag, per-line translations, instrumental flag
- **Where:** `src/modules/lyrics/providers/shared.ts:80-100` (`Lyric`: `startTimeMs`, `words`, `durationMs`, `parts`, `agent`, `translations{lang:text}`, `romanization`, `timedRomanization`, `isInstrumental`; `LyricPart`: `startTimeMs`, `words`, `durationMs`, `isBackground`, `explicit`); `STYLING-SKILL.md:419` (`data-agent`, `data-line-number`, `data-direction`, `lang` attributes on a line), `STYLING.md:671` (background vocals rendered as their own line).
- **What it does:** Times are integer milliseconds relative to song start; a line carries its own words string plus timed parts; overlapping lines (duets, backing vocals) are legal (BL-5 handles overlap); per-line singer id (`agent`) drives alignment/colour; direction and language are attributes on each line.
- **We have it?:** Partly. Record words are flat (`id, text, start_s, end_s, p, explicit, lang`) with separate `lyric_lines` (`analysis/schema.py:100-106`; lines are typed loosely as `{"type": "array"}`), and section lines in `structure.json`. We have no `agent`, no `background`, no line-level `dir`/`sync`. A flat word array with ids is better for clean-edit (a mute window addresses word ids); a lines-with-parts model is better for the view.
- **Proposal:** Define the `lyric_lines` item schema in `analysis/schema.py` (currently unconstrained): `{id, start_s, end_s, word_ids[], dir, sync, instrumental, section_id}`; keep words flat; leave `agent`/`background` out (we cannot know the singer from ASR; do not invent them). Test: JSON-Schema validation of built records; every `word_ids` entry exists and is in time order; a line's span covers its words; no third-party text field (existing test intent). Effort **S**.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines; clean-edit word timing.
- **Priority:** P2.

---

## Licensing & sources

Repo licence: **GNU GPL v3** (`LICENSE`; `README.md:354-356`: "As long as you attribute me or Better Lyrics ... and comply with the rest of the license terms, you can use this project for personal or commercial purposes"). Consequence for us: copying their code into Sonobolt would make the combined work subject to GPLv3 copyleft; we are writing our own implementations and only using numbers and ideas (formulas, constants as documented). Whether documented numeric constants are copyrightable is a legal question we did not settle; keep any constants we reuse few, attribute the idea in the code comment, and do not paste their code. (This is not legal advice.)

Dependency licences seen: `lyricParseUtils.ts:4` carries an MIT header for `string-similarity-js` (Stephen Brown). `@braccato/*` packages (parsers, core renderer): licence **not verified**, not in the checkout.

Lyric sources used by the extension, and what could be verified about reuse terms (none of the repo's documents state lyric-content licences):

| Source | How used (file) | Terms in repo | Commercial use / display |
|---|---|---|---|
| LRCLIB (lrclib.net) | via proxy event `lrclib`, synced and plain (`unified.ts:493-520`); fallback, user can disable (`PRIVACY.md:41`) | Only a privacy pointer (`PRIVACY.md:49`) | **Unverified.** Crowd-sourced lyrics; the repo gives no licence. Our own spec already keeps LRCLIB text out of the customer record. |
| KuGou ("Better Lyrics Legato") | proxy event `kugou` (`unified.ts:523-537`) | none | **Unverified**; a commercial Chinese lyrics service; no sign of a redistribution licence. Treat as not reusable. |
| QQ Music ("Better Lyrics Portato", QRC word-timed) | proxy event `qq` (`unified.ts:540-560`) | none | **Unverified**; as above. |
| "Better Lyrics" / golyrics TTML | proxy event `golyrics` (`unified.ts:563-578`) | none; origin of the data not stated | **Unverified.** |
| BiniLyrics (binimum.org) | TTML via proxy (`unified.ts:581-592`) | none | **Unverified.** |
| Spicy Lyrics (spicylyrics.org) | community TTML with uploader/maker attribution (`unified.ts:595-616`, `contributorCredit.ts`) | none; `README.md:320` links the Spicy Lyrics extension as the Spotify equivalent, suggesting a Spotify-side origin (inference, unconfirmed) | **Unverified.** |
| Unison (unison.betterlyrics.org) | their own community store (`unison.ts`, `unisonApi.ts`) | no content licence or submission terms in repo; submissions are "served to everyone using the extension" (`README.md:253`) | **Unverified**; no stated licence for submitted text. |
| YouTube Music lyrics | read from the page's own responses (`yt.ts`, `requestSniffer`) and attributed "via YT" (`yt.ts:13`) | none | Third-party content shown inside YouTube Music; **not licensed to us**. |
| YouTube captions | `ytCaptions.ts` (manual tracks only) | none | **Unverified**; page-scraped. |
| Google Translate web endpoint | translation/romanisation (`constants.ts:117-122`) | none | Unofficial `client=gtx` endpoint; terms **unverified**, likely not intended for automated commercial use. |
| Cloudflare Turnstile / Workers | token for the proxy, hosting (`PRIVACY.md:40`) | Cloudflare terms | Infrastructure only. |

Bottom line for Sonobolt: nothing in this repo makes any of these lyric sources safe to redistribute or display commercially. Our existing rule (customer record holds only our own ASR words; LRCLIB for development runs only) stays correct. What we take from the repo is method (BL-1..BL-15), not data.

---

# Part 2: sptlrx


Source: `raitonoberu/sptlrx` checkout (HEAD "bump version", `Version: v1.3.1` at `cmd/root.go:46`). About 2,000 lines of Go.
Every Go file, the README and the man page were read. Ideas only; nothing is to be copied.

Corrections to the brief, checked in the code:
- This version has no `sp_dc` cookie, no lyrics proxy and no Spotify lyrics path. Spotify is used only as a *player* (OAuth, scopes `user-read-currently-playing user-read-playback-state`, `services/spotify/auth/auth.go:60`, `services/spotify/spotify.go:46`).
- The lyric sources are exactly two: LRCLIB, or a local `.lrc` folder that replaces LRCLIB when `local.folder` is set (`cmd/root.go:125-130`).
- There is no cache. The `pool` package is the polling loop, not a store.
- There is no `[offset:]` handling, no enhanced word-level LRC, no profanity filter, no translation or romanisation, and no title cleaning. A grep for `offset|cache|profan|translat|romani|sp_dc|proxy` finds only a test case that says `[offset:0]` is not a timestamp line.

Only 8 findings are real. There is no filler. The "Reviewed, nothing to adopt" section lists areas where we are already ahead.

---

### SP-1. Current-line lookup with a hint, plus an exhaustive property test (and a latent equality bug)
- **Where:** `pool/pool.go:111-133` (`getIndex`), test `pool/pool_test.go:10-38`.
- **What it does:** `getIndex(position, curIndex, lines)` starts from the previous index and scans forward or backward. It returns `i-1` for the first `lines[i].Time > position`, and the last index if none. Before the first line it returns 0, and a list of 0 or 1 lines returns 0. The forward branch uses `position >= lines[cur].Time` and `position < lines[i].Time`. The backward branch uses `position > lines[i].Time` (strict). So at exactly `position == lines[j].Time` with `j < curIndex`, the backward scan skips `j` and returns an earlier line. The test only probes midpoints, so it never sees this. The test also calls the live LRCLIB API.
- **We have it?:** The site has no lyrics view. `reason/song.py:245` uses `bisect_right(starts, t) - 1` with `max(...,0)`. That is correct and stateless, with the same edge semantics as their forward branch. Their incremental scan is O(1) amortised, but at about 50 lines the difference is irrelevant. Their test idea is the valuable part: for every line, take the midpoint and try every starting hint. The equality case is the gap they miss.
- **Proposal:** Add `site-v3/src/app/lyrics-index.js` with `indexAt(starts, t)` (binary search, `-1` or 0 before the first line, last line after the end, ties resolved to the last equal start). Test in `site-v3/test/lyrics-index.test.mjs`, with no network and a fixture of LRC-like starts. Cases:
  - every midpoint and every exact start time;
  - duplicate start times;
  - `t` before the first start, `t` after the last, and an empty list;
  - a monotonic sweep versus a random-seek sweep giving identical answers;
  - a Python twin test for `reason/song.py` using the same fixtures.
  Effort S.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines (the same lookup serves phrase highlighting).
- **Priority:** P1 (cheap, and it gates the view being correct).

### SP-2. Playback sync: poll plus local tick, emit only on change, no latency constant
- **Where:** `pool/pool.go:20-89` (loop), `pool/pool.go:96-107` (poller), `config/config.go:39-40` (defaults `TimerInterval 200`, `UpdateInterval 2000`), `services/browser/browser.go:114-117, 148`.
- **What it does:** A goroutine polls the player every 2000 ms (`updateInterval`, which the README says "doesn't really affect the precision"). A 200 ms ticker advances `state.Position += now - lastUpdate`, only while playing and only if the lyrics are time-synced. Every poll overwrites the position, so a seek or drift self-corrects within 2 s and the index is recomputed from the old hint in both directions. An `Update` is sent only if the track ID, the playing flag or the index changed (`pool/pool.go:80`). A track change (ID differs) resets the index to 0 and refetches. An empty ID clears the lines. There is no configurable lyric offset or latency compensation anywhere. The browser adapter receives integer `POSITION_SECONDS` (truncating, so up to about 1 s early) and extrapolates with wall-clock time.
- **We have it?:** Nothing in site-v3 yet. We have an advantage: our own `<audio>` element gives an exact `currentTime`, so we do not need a poll or a drift correction. Their lack of a lead constant is a gap that matters: on screen, a line that lights up exactly at its timestamp reads as late.
- **Proposal:**
  - In the site viewer, derive the active index from `audio.currentTime` on `requestAnimationFrame`, and use the `seeked`, `pause` and `ended` events to re-sync.
  - Update the DOM only when the index changes, as they do.
  - Add a named constant `LYRIC_LEAD_S` (start 0.25 s, to be measured, not a probability) applied as `t + LEAD`.
  - Extract the pure state step into `nextView(prevIdx, tNow, starts, playing)` so it can be unit-tested.
  Tests: a fake clock stepping 16 ms through a song asserts the number of emitted changes equals the number of line boundaries crossed (no per-frame churn). A seek backward and forward lands on the same index as a fresh lookup. Pause freezes the index. `LEAD` shifts boundaries by exactly that amount. Effort M.
- **Fits:** customer lyrics view (site-v3); clean-edit word timing (the lead constant is the display-side counterpart of word-time accuracy).
- **Priority:** P1.

### SP-3. LRC line parsing: what they accept and reject, and what we are missing
- **Where:** `lyrics/lyrics.go:21-53` (`IsTimestampLine`, `ParseLrcLine`); tests `lyrics/lyrics_test.go:8-93`.
- **What it does:** A line counts as timed only if it matches fixed positions: `[`, two digits, `:`, a `.` at index 6, and a `]` after index 6, with length at least 10. It reads minutes from `line[1:3]`, seconds from `line[4:6]` and the fraction from `line[7:close]`. A 1-digit fraction is multiplied by 100 and a 2-digit one by 10, so tenths and hundredths both become ms. 3 digits are used as-is. Longer fractions are read as raw ms (a latent error). Only one timestamp per line is read. A leading space, `[ti:]`, `[ar:]`, `[offset:0]` and `[01:02]` without a fraction are rejected. A bare `[00:05.00]` yields empty text. `[99:00.00]` is valid (5,940,000 ms).
- **We have it?:** `lyrics_ref.py:110-123` (`parse_lrc`) is better on the points that matter. It supports multiple timestamps per line, a variable-width regex `\[(\d+):(\d+(?:[.:]\d+)?)\]`, float seconds (no 3-digit bug), a sort by time, and it tolerates a leading space. It keeps empty text lines. The gaps are (a) the `[offset:±ms]` header is ignored, (b) enhanced word tags `<mm:ss.xx>` stay inside the text, because only the `[...]` form is stripped (verified from the regex, not run), and (c) `[mm:ss]` without a fraction is accepted by ours (fine) but untested.
- **Proposal:** In `lyrics_ref.py` add `parse_lrc_ex(text) -> {"lines": [...], "offset_s": float, "words": ...}`.
  - `[offset:N]` is in milliseconds; a positive value means lines appear earlier, per common LRC convention (**this sign is unverified**, so state it in a comment and test both an explicit fixture and a no-offset fixture).
  - Strip `<mm:ss.xx>` tags from the body. Optionally keep the word times as `{"t","text"}` sub-entries; if present, use them as per-word anchors for alignment (see SP-2/clean-edit).
  - Port their table of cases into `tests/` as a parametrised test (1/2/3/4-digit fractions, empty text, `[ti:]`/`[ar:]`/`[offset:]` header lines ignored, a leading space, a `[99:00.00]` large time, and several timestamps on one line giving two entries).
  Effort S.
- **Fits:** ASR accuracy (a wrong reference offset biases the semi-global alignment in `structure/alignment.py:_time_only_offset`); clean-edit word timing (enhanced tags give free word anchors if a source ever supplies them).
- **Priority:** P2.

### SP-4. Instrumental (empty) lines and the unsynced fallback in the viewer
- **Where:** `lyrics/lyrics.go:17-19` (`Timesynced`), `services/lrclib/lrclib.go:102-131` (`parseTrack`, `parseSynced`, `parsePlain`), `ui/ui.go:81-98`, `cmd/pipe.go:51-54`.
- **What it does:** A track is "time-synced" if it has more than one line and `lines[1].Time != 0` (a heuristic; plain lyrics get `Time 0`). Synced lyrics are preferred over plain whenever LRCLIB returns `syncedLyrics`. Plain lyrics become lines with no time, and then the position tick is skipped. The user may scroll with up/down only when paused or unsynced (`ui/ui.go:82, 90`). Empty-text lines (instrumental gaps) are kept as normal lines, so the "current line" becomes a blank row during a gap. Pipe mode prints an empty string if lyrics are unsynced.
- **We have it?:** Partly. `reference_lines` (`lyrics_ref.py:130`) prefers synced, then falls back to plain with `t: None`, and the cache stores `synced`. `parse_lrc` keeps empty lines. What we lack is a defined *display* rule. Their blank row is the weak spot: nothing tells the viewer that a gap is an intentional pause.
- **Proposal:** In the site view add an explicit rule: an empty-text entry renders as a muted interlude marker (a dot-row, not blank), shows no lead-in highlight of the next line until `next.t - 2 s`, and never counts as a lyric line in the breakdown. For references with no timed lines, render the static list without highlight, and do not use a magic `lines[1].Time` test: use an explicit `synced` flag from the data (we already have `ref["synced"]`). Tests: a fixture with an empty line in the middle and at the end (the marker appears, the line count excludes it); a plain-only fixture shows no active line. Effort S.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines.
- **Priority:** P2.

### SP-5. Local `.lrc` folder as an offline reference source
- **Where:** `services/local/local.go:15-21, 41-77, 83-112` and `cmd/root.go:125-130`.
- **What it does:** At start the folder is walked once and every `*.lrc` file name is lowercased. `_ - , . ! ? ( ) [ ]` are replaced by a space or removed, and the name is split into words. The query `artist + " " + track` is split the same way. The file with the most query words present (exact word equality, once each) wins. The scan stops early when all query words match. The first best file wins ties. Matching ignores duration and does not look at ID3 tags. A local folder disables LRCLIB entirely.
- **We have it?:** No. `fetch_reference` (`lyrics_ref.py:222`) only talks to LRCLIB, and it returns `None` whenever `lookup_allowed()` is false, which includes `DJAI_PRODUCTION=1` (`lyrics_ref.py:35-38`). So in production mode a track with no cached `lyrics_ref.json` gets no reference at all. A local, committed-free folder of `.lrc` files (kept in the private release, never in Git, per DJAI-037) would give a legal-by-owner, offline source. Their matching is weak (a word-overlap count with ties to the first file, order-sensitive on nothing but with no duration check); we would reuse our own `score_candidate`.
- **Proposal:** Add `local_reference(track_dir, folder)` in `lyrics_ref.py`. Index `*.lrc` by `_fold` of the file stem. Score candidates with the same `_sim` title/artist logic. Use the last timestamp as an approximate duration and compare it with the audio duration (reject if the last line is later than the audio by more than 10 s, a heuristic). Write the result in the same `lyrics_ref.json` shape with `provider: "local"`. Tests: a temp folder with three files (right song, same title other artist, wrong song), asserting the right one wins; punctuation and accent variants match; a too-long LRC is rejected; no network used. Effort M.
- **Fits:** ASR accuracy (reference exists when the network is off); section+phrase lyric lines.
- **Priority:** P2.

### SP-6. Terminal layout rules worth translating to a web lyrics view
- **Where:** `ui/ui.go:102-189` (`View`), `config/config.go:44-47` (default styles), `ui/ui.go:66-80` (alignment keys).
- **What it does:** The current line is rendered first at full width with the chosen alignment, and its wrapped height `curLen` is measured. Space before the line is `(h - curLen) / 2` rows and after it is `h - before - curLen`, so the current line stays vertically centred even when it wraps to several rows. Previous and next lines are then filled outward from the current one, each wrapped to the width, until the rows run out, and a wrapped line is cut at the pane edge. Defaults: before = bold, current = bold, after = faint (past lines stay readable, future ones recede). Left/right keys move alignment in steps of 0.5 between left, centre and right. Width handling is delegated to lipgloss, and the README claims it works with "long lines and Unicode".
- **We have it?:** No lyrics view exists. Their rule that the *measured wrapped height* of the active line drives the centring is the transferable detail; a naive fixed line-height scroller drifts when a line wraps.
- **Proposal:** In site-v3 implement the active line as a block centred with `scrollIntoView({block:"center"})` or a transform computed from the element's measured `offsetHeight`. Three states by class (`past`, `active`, `future`) with a distinct opacity ramp, and a `dir="auto"` attribute plus `unicode-bidi: plaintext` on each line so RTL lyrics need no code. Respect `prefers-reduced-motion` (jump, no smooth scroll). Tests: a Playwright or jsdom test is overkill; instead unit-test the pure function `layout(heights, activeIdx, viewport)` returning each row's offset, with a case where the active line is 3 rows tall and still centred, plus the first and last line cases. Effort M.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P2.

### SP-7. Pipe-mode truncation: three overflow policies with width awareness
- **Where:** `cmd/pipe.go:44-70` and `config/config.go:50-53` (`pipe.length`, `pipe.overflow`).
- **What it does:** If `length` is 0 the line is printed whole. Otherwise: `none` hard-wraps at `length` and prints only the first piece; `word` wraps at word boundaries (reflow `wordwrap`) and prints the first piece; `ellipsis` wraps at `length`, and if the line was longer re-wraps the first piece to `length-3` and appends `...`. Output is printed only when the update says something changed (the same event gating as SP-2). Gaps in their code: `length <= 3` with `ellipsis` gives nonsense, and a word longer than `length` under `word` is not cut.
- **We have it?:** No. Needed wherever a phrase has to fit a small slot (share card, OG text, a phrase chip, a mobile marquee).
- **Proposal:** A pure helper `fitPhrase(text, maxCells, mode)` in site-v3 (`Intl.Segmenter` for graphemes; count wide CJK/emoji as 2 cells). Modes `word` and `ellipsis`. It never cuts mid-grapheme and never returns more than `maxCells`. Tests: Latin, accented (NFD and NFC give the same output), CJK, emoji with ZWJ, a word longer than the limit, `maxCells` of 0, 1 and 3. Effort S.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines (phrase previews).
- **Priority:** P3.

### SP-8. Fetch inside the event loop, a swallowed error, and no cache: pitfalls to avoid
- **Where:** `pool/pool.go:46-56` (fetch inline in the `select`), `pool.go:52` versus `pool.go:63`, `services/lrclib/lrclib.go:34-64, 94`.
- **What it does:** On a track change `provider.Lyrics` runs synchronously inside the same goroutine that handles the ticker and the poll, with a 10 s HTTP timeout (`services/lrclib/lrclib.go:34`). The tick is blocked for up to 10 s. A lyric fetch error is stored into `state.Err` at line 52 and then thrown away when `state = newState` runs at line 63, so lyric errors are never shown. `lrclib.get` returns `nil, nil` on a 404 and also on an empty body, so "not found" and "failure" look alike. A `search` takes `response[0]` without scoring. Nothing is cached, so skipping back to a song refetches it. `get` sends no duration, which LRCLIB uses to select the right version.
- **We have it?:** We are ahead. `search_lrclib` sends duration, scores every candidate (`score_candidate`, `lyrics_ref.py:148`), retries once, deduplicates, and `fetch_reference` caches negative results in `lyrics_ref.json` while not caching network errors. One gap is that `fetch_reference` returns `None` for both "not found" and "provider down or lookups disabled", so a caller cannot tell the two apart.
- **Proposal:** Return a small status (`found | not_found | unavailable | disabled`) next to the reference, for example `fetch_reference_status(...)`, and have the build step that writes the site's per-track lyrics JSON record the status, so the viewer can say "lyrics unavailable" instead of showing nothing. Keep all lookups at build time, never in the customer's browser, which also keeps LRCLIB traffic off the viewer path. Tests with a fake `session`: 404, a 500 then success, a timeout, and `DJAI_PRODUCTION=1` map to the four statuses; a network error writes no cache file; a 404 does. Effort S.
- **Fits:** ASR accuracy (distinguishing missing from failed references in batch reports); customer lyrics view (site-v3).
- **Priority:** P3.

---

## Reviewed, nothing to adopt
- **LRCLIB matching** (`services/lrclib/lrclib.go:25-31, 94`): `get` with artist and track only, else `search?q=` and the unscored first hit. Ours (`search_lrclib`, `score_candidate`) is strictly stronger (duration, fuzzy title and artist, synced bonus, instrumental exclusion).
- **Title and artist cleaning:** none in sptlrx. Spotify artists are joined with a space (`services/spotify/spotify.go:66-76`), MPRIS joins the artist list with a space and strips the file extension from the title (`services/mpris/mpris_unix.go:88`), and MPRIS uses `artist + " " + title` as the track ID because `mpris:trackid` is unreliable (`services/mpris/mpris_unix.go:101`). Our `clean_title`, `primary_artist` and `track_meta` (which strips a leading `NN.` and uses the file stem) cover this.
- **Profanity, translation, romanisation:** absent. Clean edit and explicit-word handling stay entirely ours (`analysis/explicit.py`, `analysis/clean_edit.py`).
- **Word-level or enhanced LRC:** not supported. Line-level only. Our word alignment (`structure/alignment.py`) goes beyond it.
- **Players:** MPD, Mopidy, MPRIS and the browser WebSocket adapter (`services/browser/browser.go:17` hello string `ADAPTER_VERSION 1.0.0;WNPRLIB_REVISION 2`) are irrelevant to a stream-only site.
- **Tests:** their `TestGetIndex` needs the live network and `TestParseLrcLine` is table-only; we keep the cases (SP-1, SP-3), not the network dependence.

## Licensing & sources
- **Repository licence:** MIT, "Copyright (c) 2022 Denis" (`LICENSE`). Reading it for ideas is unrestricted; we write our own code, so the notice is not triggered. If any text or code were ever copied, the notice would have to be kept.
- **LRCLIB (`https://lrclib.net`):** the repo only links to it (README "Primary source is lrclib.net") and sends `User-Agent: sptlrx v1.0.0 (https://github.com/raitonoberu/sptlrx)` (`services/lrclib/lrclib.go:14`). The repo says **nothing** about LRCLIB's terms, rate limits, or commercial use or redistribution of lyric text. **Unverified** from this checkout. The lyrics are third-party copyrighted works; the right to display them to paying customers is a separate licence question and is **unverified**. Check LRCLIB's own site and API documentation, and the rights holders, before showing reference lyrics on a commercial site. Our `lookup_allowed()` switch already lets production run without LRCLIB.
- **Spotify:** in this version only the Web API `me/player/currently-playing` endpoint is used for playback state, with OAuth client credentials the user supplies (`auth.go:60`, `spotify.go:46`). **No Spotify lyrics endpoint, `sp_dc` cookie or lyrics proxy exists in this code**, so nothing about Spotify lyric terms can be derived from it. Spotify's Developer Terms for the Web API are **unverified** here and are not relevant to our design.
- **Local `.lrc` files:** the user's own files, read from disk (`services/local/local.go`); licensing of their contents is the user's responsibility and is **unverified** for any file we might ship or show.
- **Other dependencies** (bubbletea, lipgloss, reflow, cobra, gompd, go-mpris, coder/websocket): licences **unverified** (only `go.mod` was read); none of them is needed by our ideas.

---

# Parts 3 and 4: research notes: DynamicLyrics (LyricX) and Lyrics-King-React-Native

Both checkouts are untrusted data. I read the source only. Nothing was run or built, no binaries or frameworks were opened, and /home/user/Sonobolt was not modified.
Paths are relative to each checkout's root. For DynamicLyrics, `L/` means `DynamicLyrics/LyricX/`. For Lyrics King, `S/` means `screens/`.

Context from our repo that shapes every priority below. These are my reading of existing code and docs, not new measurements:
- `docs/analysis/ANALYSIS-SPEC.md` says LRCLIB is off in production (`lyrics_ref.lookup_allowed`, `DJAI_PRODUCTION=1`). It also says no third-party lyrics may enter the customer record. The customer lyrics view must therefore be built from our own ASR lines (`structure/asr_lines.py`, `lyric_lines` in the spec), not from fetched lyrics.
- Findings about fetching, ranking and LRC parsing help the dev/research path (`lyrics_ref.py`). Findings about display, clock and states help the site-v3 lyrics view.

---------------------------------------------------------------------

## Part 3: DynamicLyrics (LyricX, macOS Objective-C, iTunes lyrics overlay)

Honest scale: the real code is about 2,700 lines (excluding RegexKitLite, iTunes.h, the bundled frameworks and the zh tables). It has one lyric source (KuGou), one parser, and one display view. I found 12 findings worth recording. DL-1 to DL-8 are concrete ideas or checks. DL-9 to DL-12 are mostly absence, anti-pattern or low-relevance findings, and are marked as such.

### DL-1. KuGou two-step lookup and duration-only candidate pick
- **Where:** `L/KugouLyrics.m:13-51` (auto pick), `:53-73` (download), `:113-205` (the author's recorded sample request and response).
- **What it does:**
  - Step 1: `GET http://lyrics.kugou.com/search?ver=1&man=yes&client=pc&keyword=<title>&duration=<ms>&hash=`. Duration is seconds*1000, printed with `%.0f`. The URL is percent-escaped after formatting.
  - The response is `{status:200, candidates:[{id, accesskey, song, singer, duration(ms), score, hitlayer, krctype, language, adjust, nickname, ...}]}`.
  - The pick loop (lines 30-38) keeps the candidate with the smallest `|candidate.duration - songDuration|`. It starts from `minInterval = songDuration`, so any candidate under 100 % error qualifies. It never reads the server `score`, `song` or `singer`.
  - Step 2: `GET .../download?ver=1&client=pc&id=<id>&accesskey=<key>&fmt=lrc&charset=utf8`. The JSON `content` field is base64 of UTF-8 LRC text.
  - Any failure returns `@""`.
- **We have it?:**
  - `lyrics_ref.search_lrclib` and `score_candidate` are strictly better. We gate on title similarity (< 0.55 rejects), score artist, penalise duration difference (capped at 60 s), prefer synced lyrics, and stop early when a synced hit is within 2 s.
  - Their weakness is the lesson: duration is the only evidence, so a same-length cover or live version wins silently. They do not keep the chosen match's quality.
  - Our cache keeps the top 40 candidates and the chosen id, but not a match-confidence record.
- **Proposal:**
  - Add a `match` object to `lyrics_ref.json` in `fetch_reference`: `{duration_delta_s, title_sim, artist_sim, runner_up_score_gap, n_candidates, low_confidence}`. `low_confidence` is true when `duration_delta_s > max(10, 0.05*duration)` or the title/artist similarity is below a threshold.
  - `structure/build.py` already warns on low reference coverage (line 92). Add a warning when `low_confidence` is set, so a wrong edit is reported rather than aligned silently.
  - Test: unit test with synthetic candidates (a same-title 30 s-longer live version against the right one, and an only-wrong-edit case). Assert `low_confidence` and the warning. No network.
  - Effort S.
- **Fits:** ASR accuracy; section+phrase lyric lines (dev reference path only).
- **Priority:** P2.

### DL-2. Query construction: title-only auto query, concatenated manual query, editable search form
- **Where:** `L/KugouLyrics.m:15` (auto query), `:79` (manual query), `L/LyricsSearchWnd.m:41-43` and `:55` (form), `:58-66` (pick by double-click), `L/MainController.m:155-175`.
- **What it does:**
  - The auto path ignores its `Artist` argument. The keyword is `Title` alone, with no cleaning of any kind.
  - The manual path sends `keyword=<Title><Artist>` with no separator. The author's sample at KugouLyrics.m:115 shows `keyword=九儿谭晶`.
  - The manual form (`LyricsSearchWnd`) is prefilled with iTunes artist, title and duration (`%.3f` s). All three fields are editable, so the user can correct a bad tag and re-query.
  - Double-click on a row downloads that candidate, saves it, and posts `UserLyricsChanged`.
  - The result table shows song, singer and duration (`KeyValue_SearchLyrics`).
- **We have it?:**
  - `lyrics_ref.clean_title`, `primary_artist` and the four-query ladder (get, search by name pair, `q=`, original artist) are better than anything here.
  - Gap: there is no operator override of title, artist or duration for a single track. When the ID3 tags or the filename give a wrong title, the only recourse is to edit the file tags.
  - I did not find an override flag in `src/djai/lean/cli.py` (grep for `lyrics_ref` returned no hit). Check the CLI before building.
- **Proposal:**
  - Add optional `override: {title, artist, duration}` read from `<track>/lyrics_query.json` in `lyrics_ref.track_meta`, so `fetch_reference` uses it before ID3 or manifest values.
  - Test: tmp track dir with the file and a fake session. Assert the request params use the override.
  - Effort S.
- **Fits:** ASR accuracy (reference quality, dev path).
- **Priority:** P3.

### DL-3. LRC line regex, multi-timestamp expansion, sort, and a real fraction-padding bug
- **Where:** `L/MainController.m:342` (line regex), `:353-364` (split stamps, one entry per stamp), `:367-368` (sort by Time), `:317-336` (`ToTime`).
- **What it does:**
  - The line regex is `^((\[\d+:\d+\.\d+\])+)(.*?)$` with `RKLMultiline | RKLCaseless`.
  - It requires a fractional part. A line stamped `[01:23]` does not match and is dropped silently.
  - Group 1 (all leading stamps) is split on `]`. Each stamp becomes one `{Time, Content}` entry with the same text. The array is then sorted ascending.
  - `ToTime` uses `^(\d+):(\d+)(\.(\d+))?$` and returns `min*60000 + sec*1000 + ms`.
  - The padding lines `if ([ms length]==1) [ms stringByAppendingString:@"00"]` discard their result. KuGou's two-digit centiseconds `00:00.72` therefore become 72 ms, not 720 ms. `.5` becomes 5 ms.
  - Credit lines are kept as ordinary lyric lines (see DL-4).
- **We have it?:**
  - `lyrics_ref.parse_lrc` uses `\[(\d+):(\d+(?:[.:]\d+)?)\]` and `float()` on the seconds. It handles multiple stamps and sorts, so it is correct on the fraction-width bug (`float("00.72")`), and it also accepts `mm:ss:xx` and no-fraction stamps.
  - Existing test `tests/test_lean_structure.py:71 test_parse_lrc_and_titles` covers a basic case only.
  - Gaps: the regex is not anchored to the line start, so a stamp in the middle of a line is stripped as if it were a leading stamp. Enhanced-LRC word tags (`<mm:ss.xx>`) are not handled by us or by them.
- **Proposal:**
  - Extend the parse_lrc tests with: fraction widths 0/1/2/3 digits, CRLF, `[ti:]`/`[ar:]` tag lines ignored, three stamps on one line, a stamp in mid-line text, and an out-of-order file.
  - Optionally strip `<mm:ss.xx>` tags from the body.
  - Effort S.
- **Fits:** ASR accuracy (reference lines); clean-edit word timing (indirectly).
- **Priority:** P2.

### DL-4. Header and credit lines inside LRC, and no `[offset:]` support
- **Where:** `L/KugouLyrics.m:176-181` (sample content: `[00:00.72]谭晶 - 九儿(Live)`, `[00:01.83]作词：...`, `作曲：`, `原唱：`, `编曲：`, `唢呐：`), `L/MainController.m:342` (no tag handling).
- **What it does:**
  - The real KuGou payload begins with a "Artist - Title" line and a block of credit lines, each time-stamped like a lyric. LyricX shows them as lyrics. Its regex needs digits on both sides of `.`, so `[ti:]`/`[ar:]`/`[offset:]` lines are skipped and `[offset:]` is never applied.
  - The display of credits as sung lines is a visible flaw there.
- **We have it?:**
  - `parse_lrc` skips `[ti:]`-type tags for the same reason, but does not apply `[offset:+/-ms]` and does not strip credit or header lines.
  - Those lines would feed into `structure/alignment.align_lines` as unmatched reference lines. They lower coverage, and `_fill_unmatched` times them from the offset model.
  - I have not measured how often LRCLIB carries such lines. Verify that first on the cached `lyrics_ref.json` files.
- **Proposal:**
  - In `lyrics_ref.py` add `strip_credits(lines, title, artist)`. It drops lines before the first line whose text matches the track title, and lines matching `^\s*(作词|作曲|编曲|原唱|词|曲|lyrics?|music|composer|written by|produced by|arranged by|artist|title)\s*[:：]`. It also drops a header equal to `"<artist> - <title>"` under the existing `_fold`.
  - Apply `[offset:ms]` in `parse_lrc`. The spec says a positive offset shifts lyrics earlier, but players differ. State the limit, apply it, and record `offset_applied_ms` in the cache.
  - Test: synthetic LRC strings built from the structures above (not copied lyrics). Assert credits are removed, real lines are kept, and offset shifts every `t` by the stated amount.
  - Effort S.
- **Fits:** ASR accuracy; section+phrase lyric lines.
- **Priority:** P2.

### DL-5. Playback clock: 100 ms loop on a one-second-resolution source, with interpolation and a resync guard
- **Where:** `L/MainController.m:372-426` (loop), `:394-395` (`+= 100`, `usleep(100000)`), `:411-412` (resync), `:401-403` (picks the old or new iTunes scripting class by `SourceVersion >= 1103042001000000`), `:421-423` (`sleep(1)` when paused).
- **What it does:**
  - iTunes only reports `playerPosition` in whole seconds. The loop therefore advances a local millisecond counter by 100 every 100 ms. It resyncs to `PlayerPosition*1000` only when `(local/1000) != PlayerPosition` and `local % 1000 < 900`.
  - The `< 900` guard avoids snapping back when the local clock has run slightly ahead and is near the next second boundary. This is jitter suppression for a coarse source.
  - Each tick hands the position to the main thread with `waitUntilDone:YES`.
- **We have it?:**
  - No view or clock exists in site-v3. Nothing in `site-v3/src` implements a lyrics clock (grep for lyric found only a marketing string in `chrome.mjs:20` and concept data).
  - An HTML audio element's `currentTime` is high-resolution, so we do not need their interpolation, but we do need the same discipline: one clock source and one cursor.
  - Their loop's main-thread synchronous hand-off and the 100 ms quantisation are the weak parts.
- **Proposal:**
  - New `site-v3/src/ui/lyrics.js`. It exports a pure `lineAt(lines, t, lead)` (binary search on `start_s`) and a small `createLyricsClock(audioEl, onLine)` using `requestAnimationFrame` plus `currentTime`.
  - Handle `seeking`, `ratechange` and `pause` by recomputing the cursor with the binary search rather than scanning.
  - If a browser coarsens `currentTime`, optionally interpolate between reads with `performance.now()` and resync with a guard like their `< 900` rule. Make that a documented, tested option, not the default.
  - Test (node `--test`, as in `site-v3/test/*.test.mjs`): a fake audio element with a settable `currentTime`. Assert the line index for forward play, a backward seek, a seek past the end, and `lineAt` at exact start times.
  - Effort M.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P1.

### DL-6. Current-line selection, lead/delay constant, per-track nudge persistence
- **Where:** `L/MainController.m:257-303` (cursor scan), `:259` (`currentPlayerPosition += LyricsDelay * 1000`), `:223-224` and `:242` (delay reset or restore on track change), `L/LyricXAppDelegate.m:404-426` (`adjustLyricsDelay` / `resetLyricsDelay`), `L/en.lproj/MainMenu.xib:56-102` (menu steps).
- **What it does:**
  - The cursor `CurrentLyric` moves forward while `lyrics[cur+1].Time < pos`, then backward while `lyrics[cur].Time > pos && cur > 1`.
  - `cur > 1` is an off-by-one: the backward scan cannot reach index 0 or 1 from above. Their special-case for the first lines is the unclear initial `CurrentLyric = 0`.
  - The delay is added to the position in seconds, so a positive delay shows lyrics later. The nudge menu items are literally `-0.5s -0.2s -0.1s -0.05s +0.05s +0.1s +0.2s +0.5s`. The handler parses the number out of the menu item's title (`stringByReplacingOccurrencesOfString:@"s"`), negates it, and adds it to `LyricsDelay`.
  - The value is stored under the key `"Delay"+artist+title` as a float. The menu shows `-LyricsDelay` to two decimals.
  - A new track resets it to 0, then reloads the stored delay if the key exists.
- **We have it?:**
  - Nothing for a view.
  - Our line times come from alignment to our own Whisper words (`structure/alignment.py`), so a per-song nudge is not needed. A fixed display lead (show the next line slightly before the singer starts) is useful and cheap.
  - Keep the nudge UI out of scope for customers.
- **Proposal:**
  - In `lyrics.js` (DL-5) add a documented constant `LINE_LEAD_S`. A starting value of 0.15 s is my suggestion, not measured. Apply it as `lineAt(lines, t + LINE_LEAD_S)`.
  - Use binary search, not a scan, so there is no off-by-one class of bug.
  - Test (node `--test`): one property test over random sorted lines, asserting `lineAt` returns the last line whose start is ≤ t + lead, and `-1` before the first line.
  - Effort S.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P1.

### DL-7. Two-slot "current + next" overlay with no-spoiler rule and concrete default styling
- **Where:** `L/LyricsView.m:119-121` (no next line when current is empty), `:200-264` (single-line vs ping-pong two-line layout using `switchFlag`), `:128-157` (defaults), `:145-147` (background and corner radius), `:171-181` (shadow), `L/LyricXAppDelegate.m:30-42` (default colours and shadow).
- **What it does:**
  - Two `CATextLayer`s alternate roles. When the line that was shown as "next" becomes current, the layer holding it is re-positioned to the upper slot and the other layer takes the new "next" text in the lower slot. Text is only rewritten on the layer that changes role.
  - Upper slot `y - h/2 + fontSize`, lower slot `y - h/2 - 5`. Lines are centred with no wrapping property set.
  - Defaults: x 150, y 100, h 100, w = screen width − 2x. Font Helvetica 28, text colour yellow, background black at alpha 0.25 with corner radius 15, black glow with radius 4 and zero offset.
  - If the current line is empty (instrumental gap) the next line is also blanked (`self.nextLyrics = @""; //不剧透歌词`, "no spoilers"). A pref `PrefLyricsShowNextLine` toggles the two-line mode.
  - The window hides on stop or pause unless `PrefLyricsShowWhenPaused` is set.
- **We have it?:**
  - No lyrics view.
  - `lyrics_ref.parse_lrc` already keeps empty-text LRCLIB lines as gap markers, which maps to their no-spoiler rule.
  - ASR lines have gaps between them but nothing yet marks "instrumental".
- **Proposal:**
  - In `lyrics.js` expose `viewState(lines, t)` returning `{previous, current, next, gap}`. `gap` is true when `t` falls after the end of the current line plus a pause threshold, or before the first line. When `gap` is true, `next` is withheld, mirroring their rule (decide whether we want that; it hides the upcoming line during a long instrumental).
  - Render with two persistent DOM nodes whose `is-current` / `is-next` classes swap, and a CSS transition on `opacity` and `transform`. Respect `prefers-reduced-motion`.
  - Test: node tests on `viewState` (gap, first line, last line, no next at the end). A DOM test only if the existing headless setup supports it; otherwise cover the pure function.
  - Effort M.
- **Fits:** customer lyrics view (site-v3); section+phrase lyric lines.
- **Priority:** P1.

### DL-8. Fade constants, animation cancel-on-change, and a dead hide-fade
- **Where:** `L/MenuBarLyrics.m:55-77` (`showSmoothTitle`), `:80-106` (`hideSmoothTitle`), `:122` and `:143` (`cancelAllOperations` then enqueue), `:58` (dark-mode colour from `AppleInterfaceStyle`), `:67` (Lucida Grande 15), `:13` and `:25-35` (private `_statusItemWithLength:withPriority:`).
- **What it does:**
  - Menu-bar title fade-in: alpha 0.3 to 1.0 in steps of 0.02 with `usleep(5000)` per step, about 36 steps. That is roughly 0.18 s plus draw time, run on a single-concurrency operation queue.
  - Every new lyric cancels the queue first.
  - The hide fade is written (start at `lineDuration − 800 ms`, alpha 0.7 to 0 in 0.02 steps) but a grep of `*.m` finds no caller of `hideSmoothTitle`, so it is dead code.
  - Text colour is white in dark mode and black otherwise, read once per animation from user defaults.
- **We have it?:** No view.
- **Proposal:**
  - Use a CSS transition of about 180 ms for the line fade-in. Do not block a thread with sleeps.
  - On every line change cancel or retarget the in-flight transition, which is what `cancelAllOperations` achieves here.
  - Use theme tokens, not an OS-query colour (site-v3 already has light and dark tokens).
  - Test: assert only that the CSS contains the duration token and a reduced-motion override. No human check.
  - Effort S.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P3.

### DL-9. What is absent: line breaking, RTL and Arabic handling (requirement derived by absence)
- **Where:** `L/LyricsView.m:164-170`, `:200-205` (layer setup: `alignmentMode = kCAAlignmentCenter`, no `wrapped`, no writing-direction). A grep of `*.m` for `writingDirection|wrapped|truncat` finds only RegexKitLite hits.
- **What it does:**
  - Nothing: lines are drawn as one centred string on one `CATextLayer`.
  - There is no wrapping, no truncation, no bidi control and no per-line language.
  - The app targeted Chinese, Japanese and English lyrics. Long lines simply run off the layer.
- **We have it?:**
  - No view. Our spec makes Arabic songs always clean and core to the UAE market. Arabic with Latin words in one line is a bidi hazard.
  - Whisper provides a language per track; `lyrics.detect_language` exists.
- **Proposal:**
  - Each rendered lyric line element gets `dir="auto"` and `unicode-bidi: plaintext`, `lang` from the detected track language, `text-wrap: balance`, and `overflow-wrap: anywhere`.
  - Choose fonts per script (an Arabic-capable face in the stack).
  - Test (node): render a list of synthetic lines (Arabic, English, mixed) through the line-HTML builder and assert the attributes, plus that line text is escaped. Visual correctness is outside what we can check automatically, and I state that limit.
  - Effort S.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P1.

### DL-10. Persistence and manual-fix flow: user-defaults store, edit window, import/export, suppress
- **Where:**
  - Key scheme and cache: `L/MainController.m:138`, `:169` and `:236-246`.
  - Edit window: `L/EditLyricsWindowController.m:52` (raw text into an `NSTextView`), `:62-66` (save then post `UserLyricsChanged`).
  - Handler: `L/MainController.m:134-153`.
  - Actions: `L/LyricXAppDelegate.m:263-275` (copy full text without stamps), `:323-336` (export `.lrc`, UTF-8), `:344-350` (hide = store `""`), `:352-375` (import `.lrc`).
- **What it does:**
  - The LRC text is cached per track in `NSUserDefaults` under the key `artist + title` with no separator, so "AB"+"C" and "A"+"BC" collide. No hash or ID.
  - A "hide lyric" action stores an empty string, which later counts as "no lyrics" and suppresses re-search.
  - The edit window shows the raw LRC (timestamps included) in a text box. Save overwrites the cache and triggers a re-parse.
  - Import reads only UTF-8 (`NSUTF8StringEncoding`). On a decode failure `contents` is nil and nil is stored without a warning, so there is no GBK/UTF-16/BOM detection. The only trace of one is a commented-out `0x80000632 gb2312` note in `L/RequestSender.m:26` and `:46`.
  - Export writes UTF-8 only.
- **We have it?:**
  - Our cache is per track dir (`lyrics_ref.json`, `section_ref.json`), which avoids the key-collision class of bug.
  - Gaps: no user-edit overlay that wins over the fetched reference, and no reference-suppression marker. Negative results are cached with `found: false`, but a reviewer cannot say "this reference is wrong, use none".
- **Proposal:**
  - In `fetch_reference`, check `<track>/lyrics_override.lrc` first. If present, return a ref with `provider: "override"`, `found: true`, `syncedLyrics` from the file, and the override flag preserved in the cache.
  - Check `<track>/lyrics_ref.suppress` second, to return `None` without a network call.
  - Decode override files with `utf-8-sig`, falling back to a clearly logged `utf-16` attempt and finally `utf-8` with `errors="replace"`, recording which was used. This is better than their silent nil.
  - Test: tmp dir with each file; assert the order of precedence, the encoding paths, and zero session calls.
  - Effort S.
- **Fits:** ASR accuracy (measurement campaigns can pin a reference); section+phrase lyric lines. Dev path only.
- **Priority:** P2.

### DL-11. Traditional/Simplified Chinese conversion by longest-match phrase tables with identity guards
- **Where:**
  - `L/NCChineseConverter.m:41-90` (convert, loop at `:72`), `:95-144` (table load, split at `:139`).
  - `L/MainController.m:92-106` (choose table from the preference), `L/LyricXAppDelegate.m:41` (default "台湾正体").
  - Tables: `L/zh2TW.txt`, `L/zh2HK.txt`, `L/zh2SG.txt`.
  - Unused: `L/GB_BIG_Converter.m` (two positionally aligned 2,359-character strings `gb.txt` / `big5.txt`, per-character linear `rangeOfString`), `L/BingTranslator.m`, `L/NSString+NCAddition.m`. A grep finds them only in their own files and project listings, so they are imported but never called.
- **What it does:**
  - Each table line is `source<TAB>target`. A line that does not split into exactly two fields is skipped.
  - Convert, at each index `i`, tries substrings from the whole remaining length `j = n - i` down to 1 and takes the first dictionary hit. This is greedy longest match. It copies one character through unchanged if nothing hits.
  - I measured the tables: `zh2TW` has 10,115 entries (1,035 map to themselves), `zh2HK` 11,925 (2,680 identity), `zh2SG` 9,783 (1,025 identity). The longest source key is 13 characters. There are no duplicate keys.
  - The identity entries act as guards. A phrase that must not be converted (e.g. `不干犯	不干犯`) is matched as a whole before its single characters could be.
  - The table names (`zh2TW`, `zh2HK`, `zh2SG`, `zh2CN`) match MediaWiki's conversion table naming. The repo does not state a source, so provenance and licence are unverified.
  - Performance flaw: trying every length from the remaining length is O(n²) substring allocations per lyric. The longest key is 13, so capping `j` at 13 would be equivalent.
- **We have it?:**
  - `structure/tokens.fold` folds Latin accents and Arabic letter variants only. There is no CJK handling.
  - The technique carries over to Arabic spelling variants: a longest-match phrase table with identity guards would handle multi-word variants that single-letter folding cannot.
- **Proposal:**
  - Only if Chinese is ever in scope (Whisper language `zh`): fold both reference and ASR tokens to one script before `TokenSim` comparison, using a maintained converter library with a licence we have checked, not these tables.
  - Do not adopt the tables: their provenance and licence are unverified, and a copy would drag in a GPL-class obligation if they derive from MediaWiki.
  - Otherwise skip.
  - Test if built: round-trip fixtures of a few hand-written phrase pairs plus an identity-guard case.
  - Effort M.
- **Fits:** ASR accuracy (only for Chinese content).
- **Priority:** P3.

### DL-12. Anti-patterns to avoid: lyrics exfiltration, hardcoded keys, private API, donation nag
- **Where:**
  - `L/MainController.m:177-211` (POST of `title`, `artist`, full `content`, server title and artist to `http://martianlaboratory.com/lrc/` after every lookup and every manual pick).
  - `:81-90` and `:49` (update check on launch).
  - `L/DouBanAPI.m:33` (hardcoded Douban `apikey`), `L/BingTranslator.m:33` (hardcoded Microsoft `appId`).
  - `L/MenuBarLyrics.m:13`, `:25-35` (private `_statusItemWithLength` / `_insertStatusItem`).
  - `L/LyricXAppDelegate.m:64-69` (donation alert counter in user defaults).
  - `L/Albumfiller.m:76`, `:36`, `:133` and `L/DouBanAPI.m:33,56,61` (artwork filler).
- **What it does:**
  - Telemetry: after each lookup the app uploads the user's title, artist, the matched server title and artist, and the full lyric text. The README says this is for "a better lyrics solution in future".
  - Albumfiller:
    - It searches Douban's music API with `q=<album>&max-results=30` and a repo-embedded key.
    - It extracts image URLs from lines ending `rel="image"/>` and rewrites `spic` to `lpic` for a larger image.
    - It downloads on a 5-wide operation queue.
    - It skips a re-search when `"<albumArtist> <album>"` equals the last one searched.
    - It writes the chosen image back to iTunes through `artwork.rawData`.
  - The Albumfiller, the Bing translator (`from=zh-CHS&to=zh-CHT`) and the GB/Big5 converter are not part of any lyric-quality path.
- **We have it?:**
  - Our rule, in `ANALYSIS-SPEC.md` line 31, is that no outside API may receive customer audio or lyrics. `lyrics_ref.lookup_allowed` enforces it.
  - I found no test that proves `fetch_reference` makes zero HTTP calls when `DJAI_PRODUCTION=1`. A grep of `tests/` for `lookup_allowed` found nothing. The only `DJAI_PRODUCTION` uses are in web tests.
- **Proposal:**
  - Add `tests/test_lean_lyrics_ref_guard.py`. Monkeypatch `DJAI_PRODUCTION=1` and a fake `session` whose `get` raises, then call `fetch_reference` and `search_lrclib`. Assert `fetch_reference` returns `None` with zero session calls and `lookup_allowed()` is False. Also assert `DJAI_LYRICS_LOOKUP=1` overrides it, as documented.
  - A static test could also assert no `requests` import appears in `analysis/` modules.
  - Effort S.
- **Fits:** ASR accuracy (guardrail); customer lyrics view (privacy).
- **Priority:** P1 (cheap and protects a stated decision).

### Licensing & sources (Part A)
- **Repo licence:**
  - The README states the code is under "the GNU General Public License" and links `gnu.org/licenses/gpl.html`. It gives no version.
  - There is no LICENSE file at the repo root. The only licence file I found is Sparkle's `License.txt` inside the bundled framework (not read).
  - ShortcutRecorder, RegexKitLite and the Sparkle framework are bundled third-party code with their own terms (unverified).
  - We take ideas only and write our own code, so the GPL does not attach. Do not copy code, tables or strings.
- **Lyric source: KuGou (`lyrics.kugou.com`).**
  - It is an undocumented client endpoint (plain HTTP, no key). I did not verify any terms of use, rate limits or commercial licence. Lyrics returned are third-party copyrighted text.
  - Treat it as not usable for a commercial product. The response also advertises a `krctype` field (apparently word-level karaoke data). I did not check whether it is exposed through this API; any use would need its own terms check.
- **Other services in the code:**
  - Douban music API with an embedded key (service status and terms unverified, likely discontinued).
  - Microsoft Translator v2 with an embedded appId (dead code, terms unverified).
  - The author's own `martianlaboratory.com` endpoints (telemetry, update check).
- **Chinese tables (`zh2*.txt`, `gb.txt`, `big5.txt`):** origin and licence unverified. Do not reuse.
- **Terms verification:** I tried to fetch lyrics.ovh via the Firecrawl tool, but it returned an out-of-credits error, so no terms page was read. Everything about third-party terms in this file is marked unverified. A web lookup would be needed before any commercial use.

---------------------------------------------------------------------

## Part 4: Lyrics-King-React-Native (small Expo app: Deezer search then Lyrics.ovh)

Honest scale: the app is about 1,100 lines, including boilerplate (router, about screen, credits, social buttons, styles). The only logic is one Deezer search call, one Lyrics.ovh call, and a plain-text display. Seven findings are real and I did not pad to eight.

### LK-1. Lyrics lookup is one GET to Lyrics.ovh by `artist/title`, unencoded, unchecked
- **Where:** `S/DetailsScreen.js:49-50` (query string built), `:58-66` (fetch and state), `:53-56` (cancel flag).
- **What it does:**
  - `const lyricsQuery = `${artist.name}/${title}`;` then `fetch(`https://api.lyrics.ovh/v1/${lyricsQuery}`)`, with `response.json()` and `response.lyrics` stored directly.
  - There is no `encodeURIComponent`, so a title containing `/` or `?` or `#` breaks the path.
  - There is no HTTP status check and no handling of non-JSON replies. Errors are caught and only `console.log`ged.
  - The title used is Deezer's full `title` (the list row displays `item.title_short`; `Suggestions.js:26,34`). From Deezer's documented fields, `title` can carry version text such as "(feat. X)" or "(Remastered)". I have not run it, and the exact Deezer content is unverified here. If so, that lowers the hit rate.
  - There is a single attempt, with no fallback and no duration check.
- **We have it?:**
  - `lyrics_ref.search_lrclib` is far stronger. It has `clean_title` and `primary_artist`, a four-query ladder with retries, duration-aware scoring and a cache.
  - Nothing to adopt. The one lesson is that the canonical short title matters, which `clean_title` already enforces.
- **Proposal:** None required. Optional: add a regression test that `clean_title("Song (feat. X) - 2011 Remaster")` yields the base title, if one is not already in `tests/test_lean_structure.py`.
- **Fits:** ASR accuracy (reference matching).
- **Priority:** P3.

### LK-2. Deezer search as a metadata resolver, and a malformed query parameter
- **Where:** `S/SearchScreen.js:85` (URL), `:93-98` (fetch and cache), `components/Suggestions.js:26-52` (row fields).
- **What it does:**
  - The URL is `https://api.deezer.com/search?q=track:"${text}"&limit=20&order=RANKING?strict=on`.
  - `text` is not URL-encoded. The trailing `?strict=on` is a second `?` inside the value of `order`, so it is probably ignored. That is my reading of the URL syntax, not a tested result.
  - Each result carries the fields the app shows: `title`, `title_short`, `artist.name`, `artist.picture_medium` and `picture_xl`, `album.title` and `cover_medium`, `duration` in seconds.
  - A user types a title, picks a row, and the canonical artist, title, duration and artwork flow to the lyric lookup.
- **We have it?:**
  - Metadata comes from ID3 via ffprobe, else the dev playlist manifest, else the filename (`lyrics_ref.track_meta`, `ffprobe_tags`).
  - The spec's decision is no outside call in production. So a resolver like this is a dev-research tool only, and it gives us nothing the customer path can use.
- **Proposal:** None for production. For research runs: if a track has no title and no artist, a small dev script could query a metadata service for a canonical `(artist, title, duration)` before `search_lrclib`. I would not build it unless the empty-tag rate on real uploads is shown to matter. Count first: add the empty-tags counter to `analysis/metadata.py` output.
- **Fits:** ASR accuracy (dev path only).
- **Priority:** P3.

### LK-3. Search-as-you-type policy: throttle for short or space-ended input, debounce otherwise, plus an uncapped cache
- **Where:** `S/SearchScreen.js:54-56` (constants), `:65-75` (policy in `componentDidUpdate`), `:87-98` (cache).
- **What it does:**
  - `throttle(400, getInfo)` and `debounce(700, getInfo)`. If the text has fewer than 5 characters or ends with a space, throttle (fire at most every 400 ms, so early letters give quick results). Otherwise debounce (wait 700 ms of quiet). Empty text clears the results and dismisses the keyboard.
  - The result cache is a plain object keyed by the full URL, never evicted.
  - There is no request-order guard. If a slow earlier response arrives after a newer one, it overwrites the newer results.
- **We have it?:**
  - site-v3 has no search box, and uploads are the entry point, so this is not needed today.
  - It would apply only if a title field or lyric-search box is added.
- **Proposal:**
  - If we ever add one, write `makeSearcher({fetcher, throttleMs: 400, debounceMs: 700})` with a monotonically increasing request id so stale responses are dropped, plus an LRU cap on the cache.
  - Test with fake timers: out-of-order promise resolution must not overwrite newer results.
  - Effort S.
- **Fits:** customer lyrics view (only if search is added).
- **Priority:** P3.

### LK-4. Details screen: loading, empty and ready states, and a skeleton that never shows
- **Where:** `S/DetailsScreen.js:68-92` (`displayLyrics`), `:73` (empty text: "Sorry, no lyrics can be found for this song."), `:78-87` (`Placeholder.Paragraph lineNumber={4} textSize={12} lineSpacing={7} color="#242424" width="60%" lastLineWidth="80%" firstLineWidth="30%" onReady={isReady}`), `:62` (`isReady: true` set only on success).
- **What it does:**
  - `displayLyrics` first tests `!lyrics`. Before the fetch completes `lyrics` is `null`, so the "no lyrics" message is rendered while loading.
  - The skeleton is only reached when `lyrics` is already non-empty, and by then `onReady` is true. In effect the skeleton never shows. Loading, not found and error collapse into one message.
  - The lyrics are one `<Text>` block with `lineHeight: 22`. There are no sections, no timestamps and no translation, only whatever blank lines Lyrics.ovh returns.
- **We have it?:**
  - The spec (PR-10) says sections that are `not_run` render as "not available". The customer lyrics view does not exist yet.
  - The state split here is the thing to get right: `loading`, `ready`, `not_available` (feature not run or no vocals found), and `error`, as four distinct states.
- **Proposal:**
  - In the lyrics view module, `renderState(status, data)` returns separate markup for the four states, with a CSS skeleton (a few grey lines of 30 %, 60 % and 80 % width with a light shimmer, disabled under `prefers-reduced-motion`) for loading.
  - Test (node): feed each status and assert the distinct output. Assert that `loading` never emits the "not available" text, which is exactly the bug here.
  - Effort S.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P2.

### LK-5. Cancel-on-unmount flag for async state updates
- **Where:** `S/DetailsScreen.js:53-56` and `:62` (`isCancelled` set in `componentWillUnmount`, checked before `setState`). The in-code comment names it a fix for an issue ("fix issue #5 - setting state on unmounted component").
- **What it does:** a boolean flag is the only protection. The in-flight `fetch` is not aborted and keeps running after the screen closes.
- **We have it?:** No lyrics view.
- **Proposal:**
  - Use an `AbortController` per request in site-v3 and abort on navigation, track change or seek. This also covers the out-of-order problem in LK-3.
  - Test: a fake fetch that records `signal.aborted` after the view is destroyed.
  - Effort S.
- **Fits:** customer lyrics view (site-v3).
- **Priority:** P3.

### LK-6. Telemetry on every screen with song titles, and embedded keys
- **Where:** `S/DetailsScreen.js:44-48` (Amplitude and Google Analytics events carrying `title` and `artist.name`), `S/SearchScreen.js:60-62` (Amplitude key embedded), `app.json:21` (GA id), `utils/shareHelper.js:21-24` (events on share).
- **What it does:** each viewed song (title and artist) is sent to Amplitude and Google Analytics, with keys committed in the source.
- **We have it?:**
  - site-v3 has `consent.js` and `consent-filter.js`, and the privacy policy lives in `src/legal/PRIVACY.md`. I did not review them for lyric-view events, since the view does not exist.
  - Our spec forbids lyrics in logs. Track titles of customer uploads are also personal data of a kind.
- **Proposal:**
  - Add a test over the future lyrics module (`site-v3/test/lyrics.test.mjs`). Stub `window.fetch`, `navigator.sendBeacon` and any analytics hook, run a full render and seek sequence, and assert zero calls carry the track title, artist or any lyric text.
  - A static assertion can also grep `site-v3/src` for the analytics client names.
  - Effort S.
- **Fits:** customer lyrics view (site-v3, privacy).
- **Priority:** P2.

### LK-7. Share action: native share sheet with title, message and url, plus per-platform options
- **Where:** `utils/shareHelper.js:9-25` (`Share.share({message, url, title}, {dialogTitle, excludedActivityTypes})`).
- **What it does:** it shares an app link and message, and excludes one iOS activity type (Twitter). It logs a share event on success.
- **We have it?:** nothing on site-v3.
- **Proposal:**
  - If a share affordance is wanted, use `navigator.share({title, text, url})` with a copy-link fallback, sharing the mix page URL only. Never include lyric text: lyrics are third-party content, and the stream-only model has no public file to share.
  - Test: a fake `navigator.share` receives no `text` containing line text.
  - Effort S.
- **Fits:** customer lyrics view (site-v3), only if sharing is added.
- **Priority:** P3.

### Not found in Lyrics King (for completeness)
- No LRC or synced lyrics, no timestamps, no offset, no text normalisation, no profanity handling, no translation or romanisation, no encoding detection, no RTL handling, no persistence beyond an in-memory cache.
- The only test is `App.test.js`, which renders the root and checks it is truthy. Travis CI and ESLint (airbnb) config exist.
- The package is dated: Expo 32, React 16.14, `react-native` pinned to an Expo SDK 32 tarball.

### Licensing & sources (Part B)
- **Repo licence:**
  - MIT, `LICENSE` "Copyright (c) 2019 Stephen Kempin", and `package.json` `"license": "MIT"`.
  - The README adds a request to retain the author's credentials and a link to the repo. That is a request in prose, not a licence condition beyond the MIT notice.
  - We use ideas only. Do not copy design assets (`_design_assets`, logo, Adobe XD file).
- **Lyrics.ovh (`api.lyrics.ovh`):**
  - A free community API that returns lyric text. The README links its homepage and API.
  - I could not read its terms (see Part A: the fetch tool had no credits), so the following is all unverified: who owns the lyric text, whether it is licensed to be redistributed, and whether commercial display is allowed. Lyric text is normally third-party copyright, and the existence of a free API does not make the text licensed.
  - For us the question is moot: the customer record must not contain third-party lyrics.
- **Deezer public API (`api.deezer.com/search`):** unauthenticated search endpoint. Its terms for commercial use are unverified here. Artwork and metadata from it would carry Deezer's terms.
- **Telemetry services in the code (Amplitude, Google Analytics, Sentry via expo):** not relevant to our use and not to be copied.
- **LRCLIB (ours, for context):** its terms and the copyright status of crowd-sourced lyrics are unverified in this review. Keeping LRCLIB out of the production path is already a decision of ours.
