# Deep dive: lyrics sources, matching and display (lyrics.ovh, Instant-Lyrics, Synology-LrcPlugin)

Written 3 December 2026 by a helper session for the coordinator. Research only: no product code changes, ledger and
CHECKLIST untouched (as instructed). The three repos were shallow-cloned into a scratch directory and read as data; nothing
from them was run. We copy nothing verbatim; every proposal below is our own implementation.

Status words (AGENTS.md): everything here is **read, not measured**. The two numbers in section 0.2 are from running our own
`lyrics_ref.py` functions on a handful of strings, nothing more.

## 0. Read this first

### 0.1 The three repos are small, and mostly about *fetching plain text*

| Repo | Size | What it really is | Sync / timing | Display |
|---|---|---|---|---|
| NTag/lyrics.ovh | `lyrics.js` 666 lines, `index.js` 68, tiny frontend | Node API: title+artist → plain lyrics text, from 9 sources (LRCLIB first, then 8 scrapers in parallel) | None. Only strips LRC stamps from NetEase to get plain text | Static page, `white-space: pre-line`, copy button |
| bhrigu123/Instant-Lyrics | 2017, ~500 lines Python/GTK | Reads Spotify's title/artist over D-Bus, Googles "`<song> metrolyrics`", scrapes the first hit | None | One centred, wrapped `Gtk.Label` in a vertical scroller |
| LudySu/Synology-LrcPlugin | `netease.php` 373 lines | Synology Audio Station plugin: NetEase search → ranked list → LRC download, optional Chinese translation merged per line | LRC passes through untouched; one time-tag parser (with a bug, finding S6) | None (Audio Station renders) |

**What is NOT in any of them** (the brief asked about these; I looked and they are absent, so nothing below pretends otherwise):
`[offset:]` handling, enhanced / word-level LRC (`<mm:ss.xx>`), karaoke highlight, scroll smoothing, playback latency
compensation, RTL / Arabic shaping, profanity filtering, romanisation (one unchecked TODO in the Synology README: kana → romaji "via
Google translate"). Where section 4 touches those topics, the proposal comes from reading **our own** code against the same
questions, and is labelled *(ours)*, not attributed to a repo.

### 0.2 We are already ahead of all three on the hard parts

- Duration-aware candidate choice with a synced-lyrics preference: `lyrics_ref.score_candidate` / `best_candidate`
  (none of the three uses duration at all).
- Multi-timestamp LRC lines: `lyrics_ref.parse_lrc` emits one entry per stamp (`finditer`). Synology's parser takes only the first tag.
- Re-timing reference lines onto **this file's own** Whisper words with a two-pass semi-global alignment, local-offset curve, monotonic chain:
  `structure/alignment.py:align_lines`, `_align`, `_local_offset`, `_monotonic`, `_fill_unmatched`. None of the repos has anything like it.
- Negative cache that does **not** cache network errors: `lyrics_ref.fetch_reference` (comment "Network errors are *not* cached"). lyrics.ovh
  arrived at the same idea ("unsure", finding L9).
- Production switch that forbids the outside call: `lyrics_ref.lookup_allowed` (`DJAI_PRODUCTION=1` → off).

### 0.3 Copyright verdict (decision for the coordinator)

Short form: **lyric text from every third-party service in these repos is copyrighted and none of it may be shown to customers;
none of it is licensed for our commercial use in anything I could verify. Internal, never-shown, never-stored-in-Git reference
use in development is the only defensible use, and the owner has already decided production uses none (I1, 9 Nov 2026).**

| Source (as used by the repos) | Terms / licence I could verify | Verdict |
|---|---|---|
| Genius, AZLyrics, Letras.mus.br, Lyrics.com, Paroles.net, LyricsMania, eLyrics.net, MetroLyrics (Instant-Lyrics) | **Scraped HTML, no API, no licence.** lyrics.ovh's own deployment *turns off* genius, azlyrics, lyricsmania, letras, lyricscom because they block its datacenter IP (`docker-compose.prod.yml:13`, README "Lyrics sources"). Blocking is a "no". | **Never.** Not for alignment, not for display. Scraping against a block is also a ToS and possibly a computer-misuse problem, separate from copyright. |
| NetEase Cloud Music (`music.163.com/api/...`) | Unofficial web endpoints. The Synology README (Aug 2022) says NetEase now **blocks overseas IPs**. No developer licence found in either repo. | **Never** (unofficial API, blocked abroad, lyric text under rights-holders' copyright). Its `tlyric` translations are a further derivative work. |
| LRCLIB (`lrclib.net`) | Free open API, crowd-contributed. lyrics.ovh sends a `User-Agent` because LRCLIB asks clients to identify themselves (`lyrics.js:370-373`). I tried to fetch LRCLIB's terms/licence page: it is a JavaScript page and returned nothing readable here, so **its licence for the lyric text is unverified**. An open API does not license the underlying lyrics: songwriters and publishers still hold them. | **Internal-only, dev-only, as today.** Never in the customer record (spec §0 point 5), never in Git (`lyrics_ref.py` docstring), off when `DJAI_PRODUCTION=1`. Do not turn it on for production without the I1 steps in `docs/legal/CODE-CHANGES.md`. |
| Our own Whisper transcription of the **customer's own uploaded file** | Not a third-party source. It is lyric text of a work the customer warranted rights in (Terms 6.2(a), 6.6(a); `CODE-CHANGES.md` B7), produced on our machine and shown only back to that customer, deleted at "ready". | **The only text the customer lyrics view should ever show.** Legal still has to confirm this reading (DJAI-105: no lawyer has read the terms). |

Separate the two uses explicitly:

1. **Internal, never shown** (allowed in dev): reference lyrics as an *alignment target and a test oracle*: measure how often Whisper
   mishears or drops a word (section 5, X1), measure the explicit-word matcher's recall against reference lines, tune thresholds.
   Output = numbers only. No lyric text in a committed file, in a log, or in a report (rule already in `CODE-CHANGES.md` D9).
2. **Shown to customers**: only text derived from the customer's own audio. No third-party text, including "just the first line",
   including a translation fetched from outside.

Open question the coordinator should put to the owner/lawyer: whether showing a customer the lyrics Whisper heard in *their own
song* needs any lyric licence beyond the rights warranty they already give. I have not found anything in `docs/legal/` that answers this
for display (as opposed to processing); `CODE-CHANGES.md` section 4 raises it only for the paused lyric video.

### 0.4 Tests that already pin parts of this

I did not re-run the repo test suite. Our current `lyrics_ref` helpers behave as follows (run in isolation, `python3 -I`, 3 Dec):

- `parse_lrc("[00:10.00][00:50.5]Hello <00:10.50>world")` → the words come out as `Hello <00:10.50>world`: **enhanced-LRC tags stay inside the text**
  and become pseudo-tokens ("00", "10", "50") in `tokenize`.
- `[offset:+500]` is ignored (a header line with no time stamp is skipped, and nothing reads it).
- `clean_title("Song (Remix)")`, `("Song (Radio Edit)")`, `("Song (Official Video)")`, `("06 Song")` → **unchanged**. Only "feat./with/ft." in brackets and a handful of
  " - Remastered" style tails are removed. The better cleaner (`analysis/metadata.clean_title`) exists but `lyrics_ref` does not use it (spec row 6 plans the switch).
- `primary_artist("A featuring B")`, `("A with B")`, `("A and B")`, `("A × B")`, `("A vs. B")` → **unchanged** (only `/ , & ; feat. ft. x` split).
- `_sim("Love", "Lovely Day")` = 1.0 and `_sim("Yellow", "Yellow Submarine")` = 1.0, because any substring counts as a perfect match.
  The duration term in `score_candidate` usually saves us; with no duration (`dd = 30.0`) it does not.

Priority key: P1 = do soon, small and clearly useful; P2 = worth doing, needs a decision or is bigger; P3 = nice to have or reject-with-reason.
Effort: S ≤ 1 day, M ≤ 3 days, L more.

---

## 1. NTag/lyrics.ovh: 14 findings

Paths are relative to the repo root. `lyrics.js` line numbers are the file's own.

### L1. Free-text garbage guard before any lookup: P2, S
- **Where:** `index.js:18-27` (`GARBAGE` set: `artist, title, unknown, undefined, null, no song playing, _, ""`), checked at `index.js:35`.
- **What:** Rejects placeholder metadata with a 400 before touching any source. Cheap, stops "Unknown Artist / Track 01" from poisoning the cache and the miss-cache.
- **Ours:** `analysis/metadata.build` returns `title: None, source: "unknown"` for an empty title, but a tag that literally says "Unknown", "Track 01", "Audio Track", "Untitled" is trusted as `source: "tags"`. `lyrics_ref.track_meta` has no guard.
- **Build:** `metadata.is_placeholder(text)` (casefolded, strips digits/punctuation; the lyrics.ovh set plus "unknown artist", "track NN", "untitled", "audio track", "various artists", Arabic "غير معروف"); used in `metadata.build` (tag falls through to filename) and `lyrics_ref.fetch_reference` (no query). Test: table of placeholder strings → falls through to filename; a real title "Unknown Pleasures" is *not* a placeholder (whole-string match only).
- **Maps to:** metadata, reference lookup (dev), cleaner titles on the customer page.

### L2. Query-variant ladder (strip brackets, primary artist, track number): P1, S
- **Where:** `lyrics.js:620-661` (`findLyrics`; the variants are at 628-649): in parallel adds (a) title without `(...)`/`[...]`, (b) primary artist after splitting on `feat.|ft.|featuring|&|/|,|;`, (c) only after everything fails, title without a leading `0N` track number (`^0\d\s*[-._)]?\s+`); comment: "so a real title such as 99 Luftballons never loses its number".
- **What:** Turns one query into up to four, so "Song (Live) feat. X" still finds "Song". The track-number strip is deliberately tried **last** and only for zero-padded numbers.
- **Ours:** `search_lrclib` already has a four-query ladder (get with duration, search by fields, free-text `q`, original artist). Missing: bracket-stripped title, the extra artist separators (`featuring`, `with`, ` and `, `×`, ` vs. `), track-number last-resort. `lyrics_ref.clean_title` is weaker than `analysis/metadata.clean_title` (section 0.4). `web/util.display_title` strips `^\s*\d{1,3}[.\-)_:]\s*` unconditionally for display.
- **Build:** in `lyrics_ref.py`: use `metadata.clean_title` (one cleaner, as the spec wants); `primary_artist` gains the separators above; `search_lrclib` adds one more query (title with all brackets removed) and a final "number stripped" query only when the first three returned nothing. Keep the "last, not first" ordering so "1999" or "21 Guns" survive. Tests: fixture table title/artist → ordered query list (no network, `session` is already injectable); "99 Luftballons" keeps its 99 in queries 1-3.
- **Maps to:** reference lookup (dev) only. In production there is no lookup, so this does not touch ASR accuracy or the customer view.

### L3. Title match: normalise → equal → contains → relative Levenshtein ≤ 0.30: P2, S
- **Where:** `lyrics.js:74-92` `titleMatches`; Levenshtein at `lyrics.js:31-45`; `deburr` at `lyrics.js:47-49`.
- **What:** Normalisation = NFD with combining marks removed, lowercase, **delete `(...)` and `[...]` groups**, keep only `[a-z0-9]`. Accept if equal, or either contains the other, or `levenshtein/maxLen ≤ 0.3`. The same 0.30 rule is reused for artist names (`artistMatches`, `lyrics.js:415-425`).
- **Ours:** `lyrics_ref._sim` + `score_candidate`: fold (NFKD, `\W` → space), contains → 1.0, else `SequenceMatcher.ratio()`; reject below `ts < 0.55`. Ours keeps non-Latin letters (theirs deletes every non-`[a-z0-9]` character, so **an Arabic or Korean title normalises to an empty string and never matches**: `if (!a || !b) return false`). Ours is better for our users on that point.
- **Gap (real, small):** the "contains" shortcut accepts "Love" ↔ "Lovely Day" (1.0, measured in 0.4). theirs has the same hole. And `0.55` is looser than their 0.70 similarity.
- **Build:** in `_sim`, treat containment as 1.0 only when the shorter folded string is ≥ 60 % of the longer **or** the shorter appears on token boundaries (`\bshort\b`) and is ≥ 2 tokens; otherwise fall through to the ratio. Do not copy the Latin-only normalisation. Test: ("Love", "Lovely Day") < 0.6; ("Yellow", "Yellow (Live)") still ≥ 0.9; Arabic title equal to itself = 1.0; ("Hotel California", "Hotel California - 2013 Remaster") ≥ 0.9.
- **Maps to:** reference lookup (dev).

### L4. Two-tier source order: one open API first, scrapers only on a miss: P3 (reject for scrapers), S
- **Where:** `lyrics.js:507-519` (`PRIMARY_SOURCES` = lrclib; `SECONDARY_SOURCES` = netease, genius, azlyrics, parolesnet, lyricsmania, letras, lyricscom, elyrics), `lookup` at `lyrics.js:577-583`: `Promise.any(primary)` then `Promise.any(secondary)`.
- **What:** Cheap/open first, fan out in parallel only on a miss; first success wins, no cross-check between sources.
- **Ours:** single provider (LRCLIB), sequential queries. **Reject the fan-out:** the secondary sources are scraped (section 0.3). "First answer wins" with no cross-validation is also the wrong design for us, where the reference is an alignment oracle and a wrong song poisons the measurement.
- **Possible, not recommended now:** if a *licensed* second provider ever exists, a duration-and-title agreement check between two providers is a cheap confidence signal.

### L5. Soft-404 detection (`rejectRedirects`) and placeholder text rejection: P3, S
- **Where:** `lyrics.js:119-140` (`REJECT_PATTERNS`: "no lyrics found", "lyrics not available", "submit lyrics", "paroles introuvables", "não possui letra"; `cleanLyrics` throws if text < 20 chars, or < 80 chars and matches a pattern), `lyrics.js:142-157` (`fetchHtml` fails if a redirect happened and `rejectRedirects` is set; sites redirect unknown songs to the artist page).
- **What:** A scraper can "succeed" with an error page. These guards stop that. Also collapses `\n{3,}` → `\n\n` and strips trailing spaces.
- **Ours:** LRCLIB returns JSON with an `instrumental` flag and null lyrics when there are none, so soft 404s do not occur. `score_candidate` already returns −1e9 for `instrumental`. Gap: a candidate whose `plainLyrics` is a one-line placeholder (some community entries are "Instrumental" text) is accepted.
- **Build:** `lyrics_ref._usable(c)`: needs ≥ 20 characters and ≥ 3 distinct folded tokens, or ≥ 1 timed line with text; used in `best_candidate`. Test: placeholder strings rejected; a short real chorus ("na na na na hey") not rejected.
- **Maps to:** reference lookup (dev).

### L6. Credit and metadata lines inside LRC bodies: P1, S
- **Where:** `lyrics.js:427-435` `lrcToText`: strips leading `[mm:ss.xx]` stamps, drops header lines matching `^\s*\[[a-z]+:.*\]\s*$` (`[ti:]`, `[ar:]`, `[by:]`…), and drops credit lines like `作词 : …` / `作曲 : …` (`^\s*[一-鿿]{1,8}\s*[:：]`); `lyrics.js:465` also rejects the instrumental marker `纯音乐`.
- **What:** Timed credit lines ("词: …", "Lyrics by …", "Produced by …") appear *inside* synced lyrics as ordinary timed lines at 00:00.
- **Ours:** `parse_lrc` keeps every stamped line; `align_lines` tokenises them. A credit line becomes ~4 reference tokens that no Whisper word matches. They get `n_matched = 0` and are time-filled from the nearest line (`_fill_unmatched`), and they feed `_local_offset`/`_time_only_offset` with a bogus `t = 0.0`. Not measured; this is a read of the code.
- **Build:** `lyrics_ref.parse_lrc`: drop (a) header tags `[ti|ar|al|au|by|length|re|ve|offset:...]` after reading `offset` (see S7), (b) timed lines whose text matches a small credit pattern set (written / lyrics / composed / produced / mixed / mastered / arranged by, "الكلمات", "ألحان", "توزيع", plus the CJK ones) **only when t < first sung line or text has ≤ 8 tokens**. Keep the removed lines in a `dropped` list for the measurement note. Test: synthetic LRC with a credit line at 00:00.00 → `align_lines` coverage unchanged, `_time_only_offset` unchanged vs. the same LRC without the credit line.
- **Maps to:** section lyric lines (alignment quality), ASR-vs-reference measurement (X1). Dev only.

### L7. Disk-less LRU cache and a *time-limited* negative cache: P3, S
- **Where:** `lyrics.js:8-29` (`CACHE_MAX = 10000`, Map-based LRU), `lyrics.js:587-611` (`MISS_TTL = 6 h`, `MISS_MAX = 50000`; `unsure(error)` → a failure caused by timeout / 429 / 503 is **not** cached as a miss).
- **Ours:** `fetch_reference` caches `found: false` with no expiry (until `refresh=True`), does not cache network errors. So the "unsure" idea is already ours; the TTL is not.
- **Build:** add `fetched_at` age check: a `found: false` older than 30 days is re-queried (LRCLIB gains entries). Test with an injected clock. **Do not add a cross-job title → lyrics cache**: customer data is deleted at ready (DJAI-157, `DELETION-PROOF.md`); a shared cache would outlive the job.
- **Maps to:** dev lookups.

### L8. Provider cool-down on 429/503 and per-source outcome counters: P3, S
- **Where:** `lyrics.js:520-525` (`DISABLED_SOURCES` env), `lyrics.js:528-545` (`count`/`outcomeOf`: `found | miss | http<code> | timeout`, logged every 60 s), `lyrics.js:549-575` (5 000 ms cool-down after a 429/503; skipped calls count as `skipped`).
- **Ours:** `search_lrclib` retries once with a 1.5 s × attempt sleep; no cool-down, no counters.
- **Build:** counters only, for our research batches: `search_lrclib` returns/logs `{found, miss, http, timeout}` so a measurement note can say "lookup found 31 of 40; 4 timeouts" (spec PR-11 wants stated coverage). A cool-down is not needed at our query volume. Test: a fake session returning 429 then 200 → counted once each.
- **Maps to:** measurement notes.

### L9. LRCLIB flow: exact `get` first, then `search`, title filter, closest artist: P3 (we have it), S
- **Where:** `lyrics.js:375-409`. `GET /api/get?artist_name&track_name` (no duration), then `GET /api/search` with the same params, filter `plainLyrics && !instrumental && titleMatches`, pick min Levenshtein of artist; only `plainLyrics` is used (synced ignored).
- **Ours:** better on every axis (adds `duration`, `q=` free text, scoring with +25 for synced, −min(Δduration, 60 s), early exit at ≤ 2 s). One idea left: their search runs *after* a non-404 miss only; ours always runs the next query unless the 2 s rule fires. Fine.
- **Nothing to build.** Recorded so nobody re-proposes it.

### L10. Path-parameter `+` → `%20`: P3, S
- **Where:** `index.js:12-16`. Clients send `+` for spaces in path segments.
- **Ours:** no public lookup API. Relevant only to the customer API (`web/`): `GET /api/jobs/{id}/tracks/{n}/analysis` takes ids, not names. **Not applicable.** Noted because any future title-in-URL route would hit it.

### L11. Autocomplete via Deezer (`/suggest`): P3, reject for production
- **Where:** `index.js:47-58` proxies `api.deezer.com/search?limit=15&q=…`; `frontend/search.js:11-14` debounce 300 ms, `:41-49` de-duplicates on "title - artist", `:45` shows 5.
- **What:** Canonical title/artist (and Deezer returns duration) from free text.
- **Ours:** would be a way to fix a missing artist. **Rejected for production:** it is an outside call carrying customer metadata (`ANALYSIS-SPEC.md` decision 8, "no fingerprint, no outside service"). Fine as a dev tool only. Not worth building.

### L12. Plain display: escaping, `pre-line`, copy button: P2, S
- **Where:** `frontend/search.js:20-24` (`escapeHtml` via `textContent` → `innerHTML`), `:84-93` (title + `div.lyrics-text` with escaped text), `style.css:155-158` (`line-height: 1.8; white-space: pre-line`), `:95-104` copy with a 2 s "Copied!" label.
- **What:** Lyrics are plain text with `\n`; blank lines separate stanzas; nothing is parsed as HTML. No `dir`, no `lang`, no bidi handling: an Arabic song renders right-to-left only because the browser's default bidi algorithm does it per paragraph, and a mixed Arabic/English line can reorder punctuation.
- **Ours:** nothing in `site-v3` shows lyrics (the only hits are copy strings in `chrome.mjs` and `concepts/data/mix.js`).
- **Build:** for the customer lyrics view (X4): render every line with `textContent` (never `innerHTML`), `white-space: pre-line` for stanza breaks, **each line its own `<p dir="auto" lang="…">`** so Arabic lines get RTL and English lines in the same song stay LTR, `unicode-bidi: plaintext` on the line, and `lang` from the ASR language vote. No copy button (we do not offer to export lyrics). Test (headless browser is already planned in PR-10): Arabic line has computed `direction: rtl`, English `ltr`, a line with `<img onerror>` text renders as literal text.
- **Maps to:** customer lyrics view.

### L13. Regression fixture shape: should-find and should-not-find lists across languages: P2, S
- **Where:** `lyrics.test.js:10-58` (about 30 known songs in English, French, Spanish, Portuguese, German, Italian, Korean), `:62-76` (10 impossible title/artist pairs that must *reject*, "no false positives").
- **What:** The "should NOT find" half is the valuable part: it pins the matcher's false-positive rate.
- **Ours:** `tests/test_lean_structure.py:71-86` has one `parse_lrc`/`clean_title`/`primary_artist` test and one `best_candidate` test (duration + synced preference). There is no offline fixture for the accept/reject boundary (grep of `tests/` for these function names found only that file).
- **Build:** `tests/test_lyrics_ref_matching.py`: 12 canned LRCLIB-shaped candidate lists (no network) with expected pick or None: wrong artist same title, same artist wrong title, "(Live)" vs studio duration 40 s apart, instrumental flag, containment trap ("Love" / "Lovely Day"), Arabic title. This replaces their live-network tests, which are flaky and need internet. Effort S.
- **Maps to:** reference lookup (dev), keeps L2/L3 honest.

### L14. Deployment guard rails (memory 500 M, 1 CPU, 2 replicas, log caps): P3, reject
- **Where:** `docker-compose.prod.yml:19-27`, `Dockerfile` healthcheck. Operational only; nothing for our engine.

---

## 2. bhrigu123/Instant-Lyrics: 7 findings (the repo is tiny; 7 is what it honestly supports)

Dated April 2017, Python 2/3 + GTK3, **no licence file in the repo**. It is useful mostly as a catalogue of what *not* to do.

### I1. Search-engine-as-matcher: Google "`<song> metrolyrics`", first hit: P3, reject
- **Where:** `src/lyrics.py:13` appends " metrolyrics", `:20` builds a Google URL, `:23-28` finds the first `http://www.metrolyrics.com` substring in the Google HTML and cuts at the next `html`.
- **What:** Zero metadata matching: trusts the search engine's ranking and a substring cut of raw HTML. Scraping Google results is against Google's ToS; MetroLyrics (as far as I know, not verified here) has since closed. The returned page may be a different song and nothing checks it.
- **Ours:** `score_candidate` compares title, artist and **duration** against an open API. Ours is far better. Nothing to take.

### I2. In-band errors: P2 (test idea), S
- **Where:** `src/lyrics.py:25` returns the string "Lyrics not found on Metrolyrics" **as if it were lyrics**; `windows.py:96` then displays it.
- **Lesson:** a failure that looks like data. For us the equivalent is a `lyrics` block with text but `status` `ok` when the source was an error string.
- **Build:** a schema test in the analysis record (PR-8): `lyrics.status != "ok"` ⇒ `words == []`; a hallucination phrase list match (`lyrics.HALLUCINATIONS`) never reaches `lyrics.lines`. Mostly already guaranteed by `drop_hallucinations`; the test pins it.
- **Maps to:** lyrics record, customer view.

### I3. Spinner stops only on success: P2 (UI rule), S
- **Where:** `windows.py:91-98` (`put_lyrics`: `spinner.start()`, fetch, `spinner.stop()` with no `try/finally`); worker is a daemon thread (`:105-108`). An exception leaves the spinner spinning forever.
- **Ours:** `site-v3` has no analysis view yet.
- **Build (rule + test):** the customer analysis page must put loading state in `finally` and show "not available" for a `not_run`/`failed` block (PR-10 already says "render as not available"). Test: a failing fetch of `/analysis` → no spinner left in the DOM, message shown.
- **Maps to:** customer lyrics view.

### I4. Markup built by string concatenation: P2 (rule), S
- **Where:** `windows.py:102` (`"<b><big>" + input + "</big></b>"` from the text box, unescaped), `:121-123` (only `&` escaped for Pango markup; `<` and `>` in a title break or inject markup).
- **Lesson:** user/ID3 text must never be put into markup. Our titles come from ID3 tags and file names, which are customer-controlled.
- **Build:** a lint-style test in `site-v3` (and in any server-rendered email/report): titles and lyric lines go through `textContent`/`encodeURIComponent` only; grep test that forbids `innerHTML +=` with a variable in the analysis view files. Same item as L12.
- **Maps to:** customer lyrics view, email.

### I5. Metadata from the player over MPRIS D-Bus: P3, reject
- **Where:** `windows.py:110-124` reads `xesam:title` and `xesam:artist[0]` from `org.mpris.MediaPlayer2.spotify`; `:149` queries `song + " " + artist`.
- **What:** "Take the first artist of a list" = what our `primary_artist` does. MPRIS also carries `mpris:length` and `Position` (not read here), which is what a synced karaoke player would use for sync.
- **Ours:** we read tags with ffprobe (`metadata.read_tags`). Nothing to build; the position idea belongs to the player (X4).

### I6. Display: one centred, wrapped label in a vertical scroller: P3 (baseline), S
- **Where:** `windows.py:74-78` (`Gtk.Label`, justify centre, `margin_left/right = 40`, line wrap), `:41-43` (`ScrolledWindow`, horizontal `NEVER`, vertical `AUTOMATIC`), `:23-26` default 350 × 650 from `utils.py:16-17` ("window width" 350, "window height" 650).
- **What:** The whole text is one widget; no per-line widgets, so no highlight, no auto-scroll, no line index. A typical "plain lyrics" panel.
- **Ours:** for plain (untimed) lyrics the lesson is only "no horizontal scroll, centre, wrap". For a timed view we need one element per line (L12/S-section).
- **Build:** none; baseline for the layout test (no horizontal overflow at 360 px, `site-v3` already enforces phone width elsewhere).

### I7. Config handling: `isdigit()` validation: P3, reject
- **Where:** `windows.py:245-255`, `utils.py:10-35`. Positive-integer check by `str.isdigit()`, reset-to-default, write ini. Nothing relevant; recorded as reviewed.

---

## 3. LudySu/Synology-LrcPlugin: 9 findings

Apache-2.0 (the `LICENSE` file is 201 lines): licence of the plugin *code* only; it grants nothing over the lyric text it fetches.

### S1. Search by title only, then rank locally: P3 (we have a better one), S
- **Where:** `netease.php:260-280`: `POST music.163.com/api/search/get/web` with `s=<title>`, `offset 0`, `limit 20`, `total true`, `type 1` (song; 100 artist, 10 album, 1000 playlist, 1002 user per the comment). The artist is **not** in the query, only used for ranking afterwards.
- **Ours:** LRCLIB search takes `track_name` + `artist_name` + (get) `duration`. Nothing to build.

### S2. Exact-title tier, then partial tier, else keep all: P2, S
- **Where:** `netease.php:49-66`: case-insensitive equality → `exactMatchArray`; else either name contains the other → `partialMatchArray`; the result list is the exact tier if non-empty, else partial, else the whole list.
- **What:** Tiers before scoring, so a perfect title can never lose to a near-title with a better artist.
- **Ours:** one linear score, `10 * ts + 8 * ar - min(dd, 60) + 25 * synced`. With ts ≈ 1.0 for a substring (L3), a near-title with the right duration can beat the exact title with a bad duration. Not measured; plausible from the formula.
- **Build:** in `best_candidate`: compute `exact = [c for c ... if folded(clean_title(c.trackName)) == folded(title)]` and rank within `exact` when non-empty. Test: canned list from L13 where an exact-title candidate with Δduration 12 s must beat "Title (Part 2)" with Δ0.5 s. (Check against the duration rule first: a 12 s difference may indicate another edit; the test pins the chosen policy.)
- **Maps to:** reference lookup (dev).

### S3. Best artist among a song's several artists: P2, S
- **Where:** `netease.php:78-86`: for multi-artist songs it scores each artist against the requested artist and shows the best-matching one.
- **Ours:** `score_candidate` uses `max(_sim(candidate artist, artist), _sim(primary_artist(...), primary_artist(...)))` on a *single* string; LRCLIB gives one `artistName` string such as "A, B". It does cover "requested artist = first of candidate list" via `primary_artist`. Gap: requested artist is the *second* credited name ("B feat. A" tagged under B, LRCLIB lists "A, B").
- **Build:** score the requested artist against **every** split part of the candidate (`max` over parts). Test: ("B", "A, B") scores like an exact match.
- **Maps to:** reference lookup (dev).

### S4. Artist+title similarity = `similar_text` percent, summed, as sort key: P3, reject the sort
- **Where:** `netease.php:172-191`: `getStringSimilarity` = PHP `similar_text(a, b, &percent)` (percentage of the common-substring recursion, 0–100); `cmp` returns `(artistR + titleR) - (artistL + titleL)`.
- **What:** Equal weight to artist and title. In PHP the `usort` comparison result is taken as an **integer**; a fractional difference like 0.6 can truncate to 0, so close candidates compare "equal" and keep the search order (my reading of PHP semantics, not run).
- **Ours:** `SequenceMatcher.ratio()` is the same family of measure; ours weights title 10, artist 8, duration up to 60. Nothing to take; the lesson is "never sort with a float-difference comparator in a language that truncates it". Python's `key=` sort (as in `best_candidate`) is safe.

### S5. Translation per line, merged on **identical time tag**, with a moving cursor: P3, M
- **Where:** `netease.php:120-170`: the API returns `lrc.lyric` and `tlyric.lyric` (a Chinese translation, for some songs only). For each original line the loop scans the translation lines from `transCursor`; stops early when a translation tag is later than the original's; on exact tag equality takes it and advances the cursor; appends it as ` 【translation】`.
- **What:** Two-pointer merge of two time-keyed lists; an O(n) way to attach a second language to each line. Match key is the *string* tag, so a 3-digit vs 2-digit fraction mismatch makes it fail silently.
- **Ours:** no translation anywhere. If the customer lyrics view ever shows a translation (for example English under an Arabic line), the data model should be `line.translations[lang]`, keyed by our own `line_id`, not by time string.
- **Build (later, only if the owner wants it):** `analysis/lyrics_record.py` lines carry `translations: {}` (empty). A local machine-translation model would be the only compliant source (no outside call; `ANALYSIS-SPEC.md` rule). **Do not build now:** local MT quality on sung Arabic/dialect ASR text is unmeasured, and translations of lyrics are derivative works. Decision for the coordinator.
- **Maps to:** customer lyrics view (future).

### S6. LRC time parsing by **character position**, and what breaks: P1 (test cases for us), S
- **Where:** `netease.php:193-198` `getTimeFromTag`: `min = substr(tag, 1, 2)`, `sec = substr(tag, 4, 2)`, `milli = substr(tag, 7, len-8)`; result `milli + sec*1000 + min*60*1000`. `isValidLrcTime` (`:232-248`): starts with `[`, length **9 to 11**, characters only `0-9 : .`.
- **Defects (read, not run):** (a) the fraction is used **as written**, never scaled: `[00:12.34]` → 34 ms, `[00:12.340]` → 340 ms, so two-digit LRC (centiseconds, the common form) is read 10× too small and mixed two/three-digit files compare wrongly; (b) a minute field of 3 digits or `[1:02.3]` fails the length rule; (c) `processLrcLine` (`:215-230`) takes only the text before the **first** `]` as the tag, so `[00:10.00][00:50.00]chorus` keeps the second stamp inside the text and loses the repeat.
- **Ours:** `parse_lrc` uses `float(sec_with_dot)`, so `12.34` = 12.34 s and `12.340` = 12.34 s (correct for both), and loops over all stamps (correct for (c)). So we already avoid all three. They are useful as **test cases**.
- **Build:** `tests/test_lyrics_ref_lrc.py`: `[00:12.34]`, `[00:12.340]`, `[00:12.3]`, `[00:12:34]` (colon fraction, which `parse_lrc` already accepts), `[100:00.00]` (long track), `[1:02.50]`, two stamps on one line, a stamp with trailing spaces, unsorted input (output is sorted), CRLF line endings. Expected seconds for each. No code change except what L6 and S7 add.
- **Maps to:** reference lookup (dev), section lyric lines.

### S7. The LRC features the repo *skips* and our parser also lacks: P1, S *(ours, prompted by S6)*
- **Where:** nothing in `netease.php` reads `[offset:]`, enhanced word tags, or `[length:]`.
- **Ours, verified by running `parse_lrc` (section 0.4):** (a) `[offset:+500]` ignored; (b) `<00:10.50>` word tags remain inside `text`, so `tokenize` creates the tokens "00", "10", "50" that can never match Whisper words and lower `match_ratio` on those lines.
- **Build:** `parse_lrc` (and a new `parse_lrc_words`): read `[offset:±ms]`; players disagree on its sign, so pick one convention, test it, and record the applied value in the cache as `offset_ms_applied` (`align_lines` re-times every line on our own words, so a wrong sign costs little); strip `<mm:ss.xx>` from `text`; keep the word times in `words: [{t, text}]` when present. Tests: offset sign table, tags stripped, word times parsed, line time unchanged.
- **Why it matters:** if a reference has word-level times, `_local_offset` could use per-word anchors (more points than one per line), which is better evidence for the offset curve. Dev only.
- **Maps to:** reference alignment, ASR-vs-reference measurement (X1).

### S8. Optional-on-by-flag build variants; plugin packaging: P3, reject
- **Where:** `build.sh:3-16` flips `NEED_TRANSLATION` with `sed` to build two `.aum` archives; `INFO` declares the module. Packaging for Audio Station only.

### S9. Alias list and album in the result row: P3, S
- **Where:** `netease.php:71-76`: `alt = alias[0] . "; Album: " . album name`, shown in the pick list, plus the song id as "preview".
- **What:** NetEase returns alternative titles (translations, romanisations). Matching on aliases is how a Latin-script title finds an Arabic/Chinese catalogue entry.
- **Ours:** LRCLIB has no alias field. For Arabic songs we never look up (always clean), so no use now. Noted for a *transliteration-aware matcher*: normalising Arabic ↔ Latin in `_sim` would need a local transliteration table; not worth it.
- **Provider health note (README, "Update Aug 2022"):** NetEase **blocks overseas IPs**; the authors point to a QQ Music plugin instead. Lesson for us: a lyric provider can disappear for our region overnight; nothing in the customer path may depend on one.

---

## 4. Where each idea fits (summary table)

| Area | Ideas that apply | Source of the idea |
|---|---|---|
| **ASR accuracy / explicit recall** | X1 reference-vs-ASR measurement (dev only); L6 + S7 make the reference cleaner so the measurement is not polluted; **no production use**, because production has no reference (I1, spec decision 7) | synthesis; L6, S7 |
| **Section / phrase lyric lines** | L6 credit-line filter, S7 enhanced tags, L2/L3/S2/S3 matching hygiene (affects only dev runs); I2 pins `lyric_lines` never contains hallucinations | lyrics.ovh, Synology |
| **Customer lyrics view (site-v3)** | L12 + I4 safe rendering and `dir="auto"` per line; I3 loading state; X4 line-level highlight from our own ASR times; S5 `translations` slot (later) | lyrics.ovh, Instant-Lyrics, Synology |
| **Clean-edit word timing** | Nothing in the three repos times words. Only X2 (below), which comes from reading our own `lyrics.py` and `alignment.py` | synthesis |

## 5. Synthesis: ideas that are *not* in the repos but come from reading them against our code

The coordinator asked for useful things for the four areas, so I am marking these as ours.

### X1. Measure how often Whisper mishears or drops a word, using references as an oracle: P1, M (dev-only)
- **Where:** `structure/alignment.py:align_lines` already produces, for every reference line, the matched Whisper tokens (`w_first`, `w_last`, `n_matched`, `match_ratio`) and the pairs from `_align`. The unmatched reference tokens are exactly "words the song says that Whisper did not give us".
- **Gap:** nobody reads that output as an error rate. `ANALYSIS-SPEC.md` row 9 says no error-rate numbers exist on sung lyrics of our songs; PR-8's measurement is "label-free consistency (two Whisper runs)" plus public datasets.
- **Build:** `tools/measure_asr_vs_reference.py` (dev, not shipped): for songs 01-40 with a cached `lyrics_ref.json` (already local, never in Git), report per song and overall: (a) token recall = matched reference tokens / reference tokens; (b) how many **listed explicit tokens** in the reference had no matching Whisper token within ±1.5 s of their line (explicit-word recall of ASR itself, an upper bound on what the matcher can find); (c) the spelling pairs (reference token ↔ Whisper token) where `SequenceMatcher` ratio is 0.72-0.9, **printed as counts and a hashed list, never the text**, to size how much a fuzzy match would add. Output: one measurement note with numbers only. Test: synthetic reference + synthetic Whisper words with known dropped/misspelled tokens → exact expected counts.
- **What it changes in production:** nothing directly. It tells us the real ceiling and which fuzzy edit distance (spec: "only when the list entry is flagged fuzzy") is worth it for the explicit matcher, **without** using third-party text in the product.
- **Limits to state:** LRCLIB lines describe another edit as often as this file (`reference.splice_unreferenced`); a reference token with no Whisper match may be missing from *this edition*, not misheard. Report with that caveat.
- **Maps to:** ASR accuracy, explicit recall (PR-8 measurement), section lines.

### X2. Word-time sanity for the clean edit: P2, S
- **Where:** `lyrics.transcribe` (word start/end from Whisper, no forced re-alignment) feeds `clean_edit` spans (spec decision 3: trim exactly the word, fades ≤ 5 ms). The three repos never time words, so there is nothing to copy; but `alignment._line_results` shows the pattern we already use for lines: a lead-in correction (`lo = t_first - (0.45*lead + 0.25)`).
- **Gap:** a Whisper word that is long (`end - start` > ~1.2 s) or zero-length is the usual cause of leakage or a clipped neighbour. PR-9 measures leakage after the fact.
- **Build:** a pre-edit check in `analysis/clean_edit.py` (PR-9's file): flag explicit words whose Whisper duration is outside [0.05, 1.5] s or whose span touches a neighbour word with < 20 ms gap; report as `edit_risk`; do not change the span (decision 3 forbids padding). Test: synthetic word lists. This only reports; the retry rule stays as decided.
- **Maps to:** clean-edit word timing. (The vocal-stem onset snapping idea is a different research item; not from these repos.)

### X3. Line-level karaoke timing for the customer view from our own words: P2, M
- **Where:** `structure/asr_lines.pseudo_lines` already builds lines with `onset`/`end`; `ANALYSIS-SPEC.md` record has `lyric_lines: [{start_s, end_s, text, word_ids}]` and `lyrics.words[]` with times.
- **Design (ours; the three repos have no sync code):** highlight the active line with `activeIndex = last i with start_s ≤ t + lead`, where `t` is the audio element's `currentTime` read in `requestAnimationFrame`; default `lead = 0` and a single tunable constant so output latency can be corrected later; the next line gets a "coming" style from `start_s - 0.5 s`. Word-level highlight only when `p ≥ 0.5` and the word duration is plausible, otherwise fall back to line highlight (ASR word times are estimates, spec). Smooth scroll: `scrollIntoView({block:"center", behavior: matchMedia("(prefers-reduced-motion)").matches ? "auto" : "smooth"})` only when the active line changes.
- **Test:** pure function `active_line(lines, t)` in JS with a table (before first line, in a gap, overlap, exactly at a boundary, after last); headless-browser check that the highlight moves when `currentTime` is set; reduced-motion path uses `auto`.
- **Limits:** needs the stream-only player to expose `currentTime` for the *mix* (the lyric times are per song; the mix places songs at offsets, so `t_song = t_mix - offset + trim`). That mapping belongs to the mix manifest, not to this PR. I have not looked at how `site-v3` reads the mix manifest.

### X4. Customer lyrics view contents and policy: P2, M *(decision first)*
- Show `lyrics.words` / `lyric_lines` **from our own ASR**, filtered by `clean_asr_words`. Mark explicit words with `explicit: true` only when the customer chose "explicit" (when "clean" was chosen, the shown line is the cleaned text with the listed word replaced, and the number of listed words found is reported, never the word list).
- Arabic songs: show the ASR text with `dir="auto"`, `lang="ar"`; no transliteration (not built; no source in the repos). Because Arabic songs are "always clean" and not matched, say "Not checked for explicit words" instead of "clean".
- Do not show reference lyrics, ever (section 0.3).
- **Needs the coordinator:** is a lyrics panel wanted on the customer page at all, given that every line shown is an act of display of a literary work (even though it is the customer's own song)? The legal file asks this only for the video (`CODE-CHANGES.md` section 4).

---

## 6. Top 5

| # | Item | Goes in | Test | Effort | Priority |
|---|---|---|---|---|---|
| 1 | **LRC parse hardening** (S6, S7, L6): strip credit/header lines, strip `<mm:ss.xx>` tags (keep word times), read `[offset:]`; add the LRC edge-case test table | `lyrics_ref.parse_lrc` (+ `tests/test_lyrics_ref_lrc.py`) | fixture table: `[00:12.34]`/`.340`/`.3`, two stamps, offset signs, credit line at 00:00 doesn't change `align_lines` coverage | S | P1 |
| 2 | **One title/artist cleaner + query ladder** (L1, L2): `lyrics_ref` uses `analysis/metadata.clean_title`; more artist separators; bracket-stripped and last-resort number-stripped queries; placeholder guard | `lyrics_ref.py`, `analysis/metadata.py` | offline fixture of titles → ordered queries; "99 Luftballons" keeps its number; "Unknown Pleasures" is not a placeholder | S | P1 |
| 3 | **Reference-vs-ASR measurement** (X1): explicit-token recall of Whisper and fuzzy-gain sizing, numbers only | new `tools/measure_asr_vs_reference.py`, note under `docs/analysis/measurements/` | synthetic reference + words with known drops/misspellings → exact counts; output contains no lyric text | M | P1 |
| 4 | **Matcher hygiene** (L3, S2, S3, L13): fix containment false positives, exact-title tier, requested artist vs each credited part, offline fixture suite incl. a "must reject" half | `lyrics_ref._sim`, `best_candidate`, `tests/test_lyrics_ref_matching.py` | ("Love","Lovely Day") < 0.6; exact title beats near title; ("B","A, B") = exact | S | P2 |
| 5 | **Customer lyrics view from our own ASR words, safe by construction** (L12, I3, I4, X3, X4): per-line `dir="auto"`, `textContent` only, loading state in `finally`, `active_line(lines, t)` highlight; **pending the display decision** | `site-v3` analysis view (PR-10 area) | `active_line` table; headless: Arabic line `rtl`, injected markup stays literal, failed fetch leaves no spinner | M | P2 |

Not recommended (reasons above): the eight scraped sources (L4), Google-as-matcher (I1), Deezer suggest (L11), NetEase (S1-S5 as a data source), cross-job lyric caches (L7).

## 7. Finding counts

lyrics.ovh 14 (L1-L14), Instant-Lyrics 7 (I1-I7; the repo is tiny), Synology-LrcPlugin 9 (S1-S9), plus 4 synthesis items (X1-X4) that are ours, not the repos'.
Of the 30 repo findings: 4 are P1 (L2, L6, S6, S7), 9 are P2 (L1, L3, L12, L13, I2, I3, I4, S2, S3), 17 are P3 (already ours, reject, or later).

## 8. Limits of this note

- Read-only. No repo code was run; our own `lyrics_ref` was exercised on ~25 short strings (section 0.4); nothing was measured on songs.
- LRCLIB's licence for lyric text could not be read (JavaScript page); marked unverified, not assumed.
- Statements about PHP `usort`/`similar_text` semantics and about MetroLyrics' closure are from general knowledge, not tested here.
- PRs #343 (explicit matcher) and #362 (unified sections) are open at the time of writing; I mapped to their stated roles in `ANALYSIS-SPEC.md`, not to their code.
- I did not read `site-v3` beyond a keyword search, so how the player exposes `currentTime` and the mix manifest is not covered.
