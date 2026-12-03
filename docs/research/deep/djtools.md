# Deep dive: a-rich/DJ-Tools (library tooling)

Date: 3 December 2026. Branch `claude/deep-djtools-20261203`. Research only: no product code, no ledger or CHECKLIST edits.

**Method.** Shallow clone of https://github.com/a-rich/DJ-Tools at its default branch, read in full: `src/djtools/collection/*` (playlist builder, filters, shuffle, copy, Rekordbox track/collection), `spotify/*`, `sync/*`, `utils/*`, `scripts/**`, the tagging and file-standardisation guides, and the config defaults. Nothing was run. The code is data; every technique below is described in our words and nothing is copied. Our side was checked by reading `src/djai/lean/` (`setplan.py`, `genre.py`, `genre_rules.json`, `energy.py`, `mix/keyclash.py`, `reason/setlogic.py`, `filehash.py`, `audio_io.py`, `web/util.py`).

**What this repo is, honestly.** DJ-Tools is a Rekordbox-XML library manager. It has no beat tracker, key detector, or genre model. BPM, key, genre, rating and cues all arrive as metadata from Rekordbox or Mixed In Key. The only signal processing is peak normalisation and silence trimming through pydub. So the value for us is in library handling, tag logic, set-building rules and a few robust small algorithms. It is not in audio features. Our `setplan.py` is already much further ahead on song order than anything here: a hard 10 BPM limit, half/double time, a Camelot score, an energy shape with a running-drop rule, DP, beam and annealing solvers, and named reasons per pairing. Where theirs is weaker I say so. There are 21 findings; F18 and F20 are areas where we are already ahead and the finding is mostly a regression test, and F21 is a recommendation not to build.

Priorities are by customer impact on Mix (order and flow) and on genre tagging. Effort: S under a day, M a few days, L a week or more. Acceptance is automated only.

---

## Findings

### F1. Set-algebra query over a library (union, intersection, difference, wildcards, nesting)
- **Where:** `collection/helpers.py:710-858` (`parse_expression`, `BooleanNode`), docs `how_to_guides/combiner_playlists.md`, entry in `collection/playlist_builder.py:187-226`.
- **What:** A playlist is named by an expression such as "(Dubstep ~ [1-3]) | {playlist: X} | (\*Techno & [135-145])". Operands are tags, wildcard tags (`*` becomes a regex over all tag names), numeric selectors in `[ ]` and string selectors in `{ }`. `&` is intersection, `|` union, `~` difference. Nested parentheses are supported. Evaluation is strictly left to right with no operator precedence. An expression is malformed when the operator count is not the operand count minus one.
- **Ours:** None. We have no library-query layer. `setplan.plan_order` takes a ready profile list.
- **Build:** `lean/library/query.py`, a tokenizer plus a precedence-correct parser (`&` binds tighter than `|` and `~`, which is an improvement on theirs). It works on our per-song profile fields: BPM range, Camelot set, energy range, genre family, language, explicit flag. It is the engine behind "pick my 12 house songs between 120 and 128 BPM" on the site and behind saved set rules.
- **Test:** table-driven. 30 expressions against a fixed 40-profile fixture give exact id sets. Precedence cases (`a | b & c`) are checked. Malformed input raises with a column position. A property test checks that De Morgan identities hold.
- **Effort:** M. **Priority:** P2.

### F2. Typed numeric selectors with range disambiguation
- **Where:** `collection/helpers.py:27-34` (limits: rating 0 to 5, BPM 6 to 999, year at least 1000) and `541-583` (`parse_numerical_selectors`).
- **What:** One bracket syntax covers rating, BPM and year. `[5]` or `[130-140]` is treated as a rating, BPM or year by which allowed range the whole span fits into, and a span that fits no range is logged as bad. A track matches when its rounded BPM, its rating or its year string is in the set. This is ambiguous: `[4]` matches BPM 4, rating 4 and year 4.
- **Ours:** We have typed fields, so no ambiguity.
- **Build:** do not copy the ambiguity. In F1 use explicit fields (`bpm:130-140`, `energy:0.4-0.7`) and accept half/double (`bpm~:`) by reusing `setplan.bpm_gap`.
- **Test:** `bpm~:70` matches 140 BPM songs. A selector with no field name is rejected.
- **Effort:** S (inside F1). **Priority:** P3.

### F3. "Pure X" purity rule: all of a track's genre tags must contain X
- **Where:** `collection/helpers.py:97-152` (`_build_pure_tag_playlist`), `236-245`.
- **What:** A "Pure Techno" playlist keeps a track only when every one of its genre tags contains the word (so {Hard Techno, Melodic Techno} is pure, {Hard Techno, Tech House} is not). `playlist_filters.py:48-168` (`HipHopFilter`, `MinimalDeepTechFilter`) apply the same idea by parent folder: "Minimal Deep Tech" under House keeps tracks with a house tag, under Techno keeps those with a techno tag; "Hip Hop" outside Bass keeps only hip-hop/R&B-only tracks.
- **Ours:** `genre.classify` returns one family plus `alternatives` and `margin` (`genre.py:148-171`) but no purity notion. The set planner ignores genre entirely.
- **Gap and build:** a `genre_purity` value per song (the top family's share of total family score, using the margin and `scores` we already return) and a Mix option "keep one genre per block". In `setplan.transition_score` add an optional `genre` term (same family 1.0, listed neighbour 0.6, else 0.2) that is off by default. Neighbour pairs come from `genre_rules.json` data.
- **Test:** on the 40-song measured set, a "single genre" request never yields a family change inside a block unless the BPM limit forces it. The reasons text names each forced change.
- **Effort:** M. **Priority:** P2.

### F4. Multi-genre string normalisation (slash-separated, trimmed, merged with other tags)
- **Where:** `collection/rekordbox_track.py:59-60` (genre split on `/`, each trimmed), `76-83` (a tag list is genre plus a second block parsed from `/* a / b */` inside the comments field), `342-343` (rejoined with " / "), `collection/base_collection.py:37-55` (collection tags split into genre vs other).
- **Ours:** `_artist` in `setplan.py:382-388` reads only the artist from ffprobe. Nothing reads the customer's own genre, key or BPM tags. `grep` shows no ID3 reading beyond artist/title (`lyrics_ref.py`).
- **Build:** `lean/filetags.py`: read genre, key, BPM, title, artist and comment through ffprobe. Normalise genre strings: split on `/`, `;`, `,`, `&`, and ID3v1 numeric `(17)` codes; trim; map synonyms to our 15 families through a data table in `genre_rules.json` ("deep house", "tech house", "uk garage" and so on). Use the result as a **prior** in `genre.classify` (a new weight `tag_prior`, default small) and as a cross-check that raises a warning when audio and file tag disagree strongly. The customer's tag is a hint, not truth: DJ-Tools itself shows that tags are inconsistent, since its docs spend pages telling users to fix them.
- **Test:** unit table of 60 raw genre strings to family lists. An end-to-end test with a fixture MP3 carrying TCON "Deep House / Tech House" gives `tags_prior == [house]`. Absent tags change nothing (the output is identical to today).
- **Effort:** S-M. **Priority:** P1 (genre tagging accuracy and customer trust).

### F5. Key notation normaliser and key-tag cross-check
- **Where:** `rekordbox_track.py:201-207` (key is the file's Tonality field passed through), `docs/conceptual_guides/file_standardization.md` (advises Mixed In Key and says it beats Rekordbox's key detection; recommends turning Rekordbox key analysis off so MIK tags are not overwritten).
- **Ours:** `setplan.camelot_code/parse_camelot` (`setplan.py:89-105`) handle Camelot only. `estimate_key` is chroma/key-profile with confidence = margin of top two (`setplan.py:137`). Customer key tags are ignored.
- **Build:** `filetags.normalise_key()`: accept Camelot (`8A`), Open Key (`1m`), musical (`Am`, `A minor`, `F#min`, `Db`), and ID3 TKEY forms, always returning a Camelot code. In `song_profile`, when our `key_conf` is under 0.05 (`transition_score` already pulls those toward 0.5) and a trusted file key exists, use the file key and mark `key_source: "file_tag"`. When both exist and differ by more than 1 wheel step, log it in the profile rather than silently choosing.
- **Test:** 48 notations (24 keys times 2 spellings) map to the right Camelot. Property: `camelot_code(parse(x)) == x`. A profile with low confidence and a file key uses the file key and says so.
- **Effort:** S. **Priority:** P2.

### F6. Vibe (mood) tag taxonomy as a second axis beside genre
- **Where:** `scripts/collection/sort_tags.py:19-37` (canonical order groups: 14 vibe tags Aggro, Atmospheric, Bounce, Dark, Deep, Gangsta, Groovy, Heavy, Hypnotic, Melancholy, Melodic, Rave, Strange, Uplifting; instrument tags Flute, Guitar, Horn, Piano, Strings, Vocal; Loop, Scratch; DELETE), `scripts/collection/user_vibe_analysis.py` (per-user histogram of vibes), `docs/conceptual_guides/tagging_guide.md` (error toward more tags; "genre is for macro grouping, vibes capture the rest").
- **Ours:** `energy.py` gives one scalar; `genre.py` gives family. No mood layer. `grep` for mood/vibe finds only request parsing and judges.
- **Build:** `lean/vibe.py`: derive 8 to 10 vibe scores from what we already compute, as heuristics and not as claims: PANNs AudioSet labels via `tagger.py` (for example "Dark" from minor key + low spectral centroid + slow harmonic rhythm; "Uplifting" from major + rising energy + chorus lift (`setplan.chorus_lift_db`); "Hypnotic" from low novelty + steady loop repetition from `structure`). Then a flow term: the Jaccard overlap of top vibes between adjacent songs, weight small (0.1) in `transition_score`, and a "vibe arc" line in the reasons text. State clearly in the output that vibe scores are heuristic and not validated by listening.
- **Test:** determinism and range (0 to 1) on the 40 songs; swapping two songs with identical vibes changes no score; a regression fixture pins the vibe vector for 5 reference songs so a later change shows up as a diff.
- **Effort:** M-L. **Priority:** P2.

### F7. Ratings as an energy prior
- **Where:** `rekordbox_track.py:65-73` and `351-364` (Rekordbox rating 0, 51, 102, 153, 204, 255 maps to 0 to 5), `tagging_guide.md` "Ratings as Energy Levels" (author builds low/medium/high energy playlists from the rating).
- **Ours:** `energy.py` fits audio descriptors to published energy values and has an optional online lookup when the audio estimate is unsure (`setplan.py` header). No use of a customer-supplied rating or Mixed In Key energy.
- **Build:** when a file tag carries a rating (POPM) or a comment like "Energy 7", map to 0..1 and use it as the fallback when the audio estimate is flagged unsure, in the same slot as the online lookup (cheaper and private). Record `energy_source`. Do not blend it silently with the audio value; the existing nested leave-one-out noise (0.08) is the reference for how far apart they may be before a warning.
- **Test:** the POPM byte table is exact; "Energy 7" gives 0.7 in fixtures; precedence audio-confident > file tag > online lookup is asserted.
- **Effort:** S. **Priority:** P3.

### F8. Per-track "transition" annotations: bracketed tempo or genre tokens
- **Where:** `playlist_filters.py:248-340` (`TransitionTrackFilter`): in the comments, `[128/130]` (floats, slash-separated) marks the BPMs the track can transition to; `[House/Techno]` marks genres. Playlists whose name holds "transition" and "tempo" or "genre" keep only tracks with matching annotations; naming both raises an error.
- **Ours:** `plan_order` accepts only `start` and `end` fixed songs. `FORBID_PENALTY` exists for explanations (`setplan.py`, `reason.setlogic.explain`) but not as a customer input.
- **Build:** let the customer set per-pair constraints in the Mix request: `must_follow(a, b)` and `never_adjacent(a, b)`, plus `pin_position(a, n)`. Implement in `setplan._Problem`: must-follow becomes a very large negative cost on every other successor of a; never-adjacent reuses `FORBID_PENALTY`. Read the same constraints from comment-embedded tokens when a library file carries them (a low-priority import path).
- **Test:** for 8 random profile sets, a must-follow pair is adjacent in order; a never-adjacent pair is never adjacent unless the BPM limit forces it, and then the plan reports the violation, same as `energy_violations`. Determinism with a fixed seed.
- **Effort:** M. **Priority:** P1 (a DJ-customer will say "these two must go together").

### F9. Near-duplicate and version detection before ordering
- **Where:** `utils/helpers.py:43-66` (`compute_distance`: Levenshtein ratio of the "title - artist" strings, accepted at the configured ratio, default 80 in `utils/config.py:93`), `69-120` (`find_matches`: full cross product, threaded), `spotify/config.py:34` (default 70 for Spotify matching), `spotify/helpers.py:190-256` (update with duplicate threshold 90.0), `utils/helpers.py:427-443` (`reverse_title_and_artist`: swaps the two halves when files are artist-first).
- **What:** DJ-Tools finds "the same song" by string similarity on the filename, tolerating artist-first/title-first. It does not use audio.
- **Ours:** `filehash.py` is an exact SHA-256 only. No near-duplicate check; a customer who uploads "Song.mp3" and "Song (Radio Edit).mp3" gets both ordered into one Mix.
- **Build:** `lean/dupes.py` with three tiers: (1) exact hash; (2) normalised-name similarity (lowercase, strip bracketed version words, strip leading track numbers as `_title` already does, try both orders and take the better score), threshold 90; (3) audio check for tier-2 candidates only: duration within 3 s ratio, BPM within 1, chroma-vector cosine over the first 60 s above 0.95. Report "possible duplicate: A and B" to the customer and keep both unless they confirm. Names alone are not enough: their ratio 70 to 80 is loose and a remix pair "Title (Remix)" matches the original. Our audio tier is what makes it safe.
- **Test:** fixture set: same song at two bitrates (flagged), clean and explicit versions (flagged as versions, not removed), two different songs with similar titles (not flagged), artist-first vs title-first naming (flagged). All deterministic, no network.
- **Effort:** M. **Priority:** P1.

### F10. Title and artist parsing from free-text names
- **Where:** `spotify/helpers.py:364-387` (`_parse_title`: split on " - ", else on " by ", then cut each part at the first "(" or "["), `390-430` (`_process`: try both orders; a direct Spotify link is returned as is), `utils/process_recording.py:128-133` and `utils/helpers.py` (`process_parallel`) (a warning when a filename has more than one " - ", since the splitter then breaks).
- **Ours:** `setplan._title` (`setplan.py:354-364`) strips only a leading "NN. ". `lyrics_ref.py` reads ID3 and falls back to the filename.
- **Build:** one `lean/names.py` parser used by the order report, lyrics lookup and the online energy lookup: tag first, filename second, both-order scoring against a lookup when one is available, "feat." handling, and a flag `ambiguous_name` when there are two or more separators. Dropping bracketed text for lookup but keeping it for display is the good part of theirs.
- **Test:** 40 name patterns (including "Artist - Title - Remix", Arabic names, "by" form) to expected title/artist; ambiguous ones carry the flag and never raise.
- **Effort:** S. **Priority:** P2.

### F11. Writing tags into delivered files (BPM, key, genre, comment) — a product gap
- **Where:** theirs: `utils/process_recording.py` and `utils/normalize_audio.py:55-71` (export keeps or writes ID3 tags: title, artist, album, label, year; tags are read first with ffprobe and re-applied after re-encoding so metadata is not lost), `docs/conceptual_guides/file_standardization.md` (the order of tag work: key, genre, comments, year, label), min bitrate 256 kbps, 320 default (`utils/config.py:88`, valid range 36 to 320).
- **Ours:** `audio_io.encode_mp3` (`audio_io.py:49-51`) writes MP3 at 320k with no tag copying and no analysis tags. Our stem packs, Intros and Mixes leave the platform without BPM, key or genre in the file, so a DJ importing them into Rekordbox, Serato or Traktor has to re-analyse. This is the most direct customer-visible gap I found.
- **Build:** `audio_io.write_tags(path, bpm, camelot, genre, comment)` (ID3v2.3 TBPM, TKEY in the notation the DJ app expects, TCON, COMM; FLAC/WAV via sidecar or RIFF INFO) and preserve source tags on re-encode. For a Mix, write the order and each song's cue as a CUE sheet file next to the audio. State the values as our estimates in the comment ("analysed by Sonobolt").
- **Test:** round trip: encode, read back with ffprobe, the values match; source title/artist survive re-encoding; a file without tags still works.
- **Effort:** S-M. **Priority:** P1.

### F12. Auto-built playlist tree with aggregate "All X", minimum size and remainder buckets
- **Where:** `collection/playlist_builder.py:100-185`, `collection/helpers.py:155-262` (`build_tag_playlists`), `375-417` (`aggregate_playlists`: each folder with more than one playlist gets an "All <folder>" playlist at index 0), `playlist_builder.py:152-185` (tags not named in the config go to an "Unused Tags" folder or playlist), `_ignore` folder, `minimum_tag_playlist_tracks` and `minimum_combiner_playlist_tracks` (`collection/config.py:99-100`), and the guide's warning that too-specific genres give 3-song playlists.
- **Ours:** none. `_longest_blendable_chain` (`setplan.py:1159`) splits songs into BPM-blendable segments, but the customer never sees "your library as suggested sets".
- **Build:** `lean/library/suggest.py`: partition a customer's uploaded songs into suggested Mix sets: by genre family, then by blendable BPM chain (reuse `_split`), each set at least N songs (default 6), all leftover songs in a visible "Other" set (never dropped, matching DJAI-064 "every client song plays"). A folder-level "All" set shows every song.
- **Test:** every song appears in exactly one suggested set plus the "All" set; no set below the minimum except "Other"; every non-Other set is blendable with zero tempo cuts; stable under input reordering.
- **Effort:** M. **Priority:** P2.

### F13. Clustering songs for set suggestions (and the flaws to avoid)
- **Where:** `scripts/collection/cluster_tracks.py:105-160` (KMeans, DBSCAN or spectral clustering over one-hot "other" tag vectors; `n_init=10`; DBSCAN uses `eps` equal to the requested cluster count and `min_samples=10`; labels are then enumerated with `range(num_clusters)`, which drops DBSCAN noise (-1) and any labels beyond that range).
- **Ours:** none.
- **Build:** for F12, cluster on our continuous features: log BPM, energy, vibe vector (F6), a Camelot circle embedding (cos and sin of the wheel position, so 12A and 1A are close), genre family one-hot. Use KMeans with silhouette-chosen k between 2 and 6 and fixed seeds, and put noise into "Other". Do not reuse a cluster count as a density parameter, which is their error.
- **Test:** the same input gives the same clusters on repeat; 12A and 1A land in the same cluster in a synthetic fixture; no song is lost (clusters plus noise equals input).
- **Effort:** M. **Priority:** P3.

### F14. Tag statistics histogram per generated set
- **Where:** `collection/helpers.py:880-967` (`print_playlists_tag_statistics`, `scale_data` to a maximum of 25 rows with a floor of 1, `print_data` ASCII bars), `scripts/collection/user_vibe_analysis.py`.
- **Ours:** `setplan.set_metrics` and `profile_table/order_table` print numbers; there is no composition summary.
- **Build:** the Mix "set card" on the site: genre-family share, vibe share (F6), key spread (a 24-bin Camelot count), BPM range and energy curve sparkline, computed from the ordered profile list (`setplan.set_metrics`). This is data only; `site-v3` draws it.
- **Test:** shares sum to 1 within 1e-9; the BPM min/max matches the profiles; empty set returns a defined empty structure.
- **Effort:** S. **Priority:** P3.

### F15. Complexity count of non-genre tags
- **Where:** `playlist_filters.py:170-245` (`ComplexTrackFilter`): a track is "complex" when at least 3 tags remain after removing genre tags and a fixed exclusion list (instrument, DELETE, Scratch, Vocal tags). The default is 3.
- **Ours:** none. Nearest is `structure` section counts.
- **Build:** a transition-difficulty hint: songs with many sections, bpm changes or key changes (our `section_bpm`, `entry_exit_bpm`) are "complex" and the planner prefers a longer, cleaner overlap for them. Expose the count in the report. This is a smaller idea than the others; only worth doing after F6.
- **Test:** monotonic: adding a section or a BPM change never lowers the count.
- **Effort:** S. **Priority:** P3.

### F16. Coarse-to-fine offset search against known boundaries (recording splitter)
- **Where:** `utils/helpers.py:446-` (`trim_initial_silence`) and `utils/process_recording.py:33-133`. Given a long recording and the expected track durations (from a playlist, plus 500 ms playback gap per track), it finds the start offset by scoring each candidate offset: for each expected boundary count how many of the ±5 ms samples are below -50 dBFS. It starts at a 100 ms step across [0, leading silence], keeps the 2 best offsets, halves the step, and repeats down to 1 ms.
- **Ours:** none; we take separate songs.
- **Build:** optional intake path "upload your recorded set, we split it" (some customers have only a recorded mix). Use our `phrases`/`structure` boundaries plus the same coarse-to-fine search over beat-grid-anchored candidates, and a lower noise floor (-50 dBFS is a pydub value and fails on live recordings with room noise; use a relative floor against the 10th percentile level).
- **Test:** synthetic: 5 sine bursts with 300 ms gaps and a 1.7 s offset, the splitter recovers all boundaries within 10 ms; with added noise at -45 dBFS it still does.
- **Effort:** M. **Priority:** P3.

### F17. Hot-cue lettering and the "first three cues" rule
- **Where:** `scripts/collection/get_hot_cue_timings.py:21-35` (cues sorted by their slot number and lettered A to H; the start time is in seconds), `docs/conceptual_guides/tagging_guide.md` ("older CDJs only see the first three hot cues, so put the three most useful in A, B and C").
- **Ours:** `phrases.py` and `waveform.py` produce markers; nothing exports them as cues.
- **Build:** with F11, export cue points for each song in a stem pack: A = first beat of bar 1, B = mix-in (first phrase boundary with drums), C = mix-out (last phrase boundary before the outro), then drop, breakdown, chorus. Order by usefulness, not by time.
- **Test:** cues lie on downbeats of our grid within one frame; A, B, C are always the first three; the count never exceeds 8.
- **Effort:** M. **Priority:** P2 (DJ-facing deliverable).

### F18. Peak-normalise with a tolerance skip (idempotence)
- **Where:** `utils/normalize_audio.py:46-49` and `utils/helpers.py:33` (`HEADROOM_TOLERANCE = 0.001` dB; a file is re-encoded only when its peak is farther than that from the target headroom), `scripts/repair/normalize_audio.py` (per-file max dBFS collected into a histogram on a log count axis).
- **What:** sample-peak normalisation to a headroom value, 0 dB by default. A second run skips files already at target.
- **Ours:** `limiter.py` and `loudness.py` do true-peak limiting to -6 dBTP. Ours is the better method: sample peak does not catch inter-sample peaks, and their approach re-encodes lossy audio which they accept.
- **Build (small):** confirm and test idempotence: master twice and the second pass changes nothing audible (peak and loudness within 0.05 dB, no extra encode generation). Their per-library peak histogram is worth a "library loudness spread" report that drives gain matching in a Mix.
- **Test:** `master(master(x))` within 0.05 dB of `master(x)` in true peak and LUFS; a file already at target is passed through unchanged.
- **Effort:** S. **Priority:** P3 (we already have the method).

### F19. Hierarchical genre taxonomy with context-sensitive resolution
- **Where:** `playlist_filters.py:48-168` and `collection/helpers.py:97-152`: the same name ("Hip Hop", "Minimal Deep Tech") means different things under a different parent folder, so the filter looks at ancestors. The guide: genres are macro groups, specifics go to other tags.
- **Ours:** 15 flat families in `genre_rules.json`.
- **Build:** add a `parent` and `children` structure to the rules data: family (house) with sub-genres (deep, tech, progressive), resolved by BPM band and drum-pattern template when we can tell, else left at family level with `subgenre: null`. Rule: never claim a sub-genre we cannot separate from the evidence, and say which evidence decided.
- **Test:** every sub-genre has exactly one parent; classify output includes `subgenre` only when its margin over its siblings is above a data-set threshold; on the 40 songs no family changes versus today.
- **Effort:** M. **Priority:** P2.

### F20. Reproducible shuffle and "numbering as order" (we have it, ours is better)
- **Where:** `collection/shuffle_playlists.py:30-73`: shuffles each named playlist's track keys with Python's `random.shuffle`, concatenates them, then writes TrackNumber 1..N to emulate order, in a thread pool.
- **Ours:** `setplan._anneal(..., seed=0)` (`setplan.py:912`) is seeded and constraint-aware. Theirs shuffles each playlist separately and appends, so there is no global shuffle and no seed.
- **Take-away:** only that the order is stored as a plain integer field per song, which makes export trivial. Our plan JSON already holds order. Nothing to build beyond a regression test that the same seed gives the same order.
- **Test:** same seed, same order; different seed, different order; all constraints hold in both.
- **Effort:** S. **Priority:** P3.

### F21. Reddit/Spotify playlist pipeline, cloud sync, webhook (skip)
- **Where:** `spotify/helpers.py:107-187` (fetch hot/new/top posts, cache submission ids so reruns skip them, 8 worker threads, fuzzy-match each post title to a Spotify track), `190-256` (cap playlist length, add new tracks, drop oldest, skip candidates at 90 or more similarity to an existing track), `sync/helpers.py:28-70` (build an `aws s3 sync` command: exclude everything, then include chosen directories), `sync/helpers.py:209-` (webhook of the upload report).
- **Ours:** not applicable: the site streams only, with no music provider links and no Reddit or Spotify account.
- **Recommendation:** do not build. It needs third-party accounts and terms of service we do not accept, and nothing in it improves set order. The only reusable idea is the capped, duplicate-suppressing list, which F9 already covers.
- **Effort:** none. **Priority:** none.

---

## Cross-checks: what we already have

| Idea in DJ-Tools | Ours | Verdict |
|---|---|---|
| Shuffle playlist (F20) | `setplan._anneal` seeded, constrained | ours better |
| Peak-normalise (F18) | `limiter.py`, `loudness.py` true peak -6 dBTP | ours better |
| Filename whitelist and sanitising | `web/util.py:27 sanitize_filename` | equal for our purpose |
| Key relation | `setplan.camelot_relation/camelot_distance`, `mix/keyclash.py` | ours better (graded clash, confidence) |
| Energy-based playlists from rating (F7) | `energy.py` from audio | ours better, but no prior from file |
| BPM-range selector | `MAX_BPM_GAP`, half/double | ours better |
| Hard rules for neighbours | `energy_rule_excess`, running drop, decline run cost | ours much better; theirs has none |

## Things I looked for and did not find

DJ-Tools computes no audio features beyond peak dBFS: no BPM or key detection, no genre classifier, no energy measure, no waveform, no section analysis, no Spotify audio-features calls. There is no harmonic-mixing logic either: key is carried as a tag and used only as a string selector. Do not expect more from a second pass on this repo.

## Top 5 to build first

1. **F11 Write BPM, key, genre and cue data into delivered files** (`audio_io.py`, new `write_tags`). Closes a visible gap: today a DJ must re-analyse everything we deliver. Effort S-M.
2. **F9 Near-duplicate and version detection** (new `lean/dupes.py`, called before `plan_order`). Stops the same song appearing twice in a Mix; the audio tier is the safe part. Effort M.
3. **F8 Pair constraints in the planner** (`setplan._Problem`: must-follow, never-adjacent, pinned position). Highest direct value for Mix order control. Effort M.
4. **F4 Genre-string normaliser feeding `genre.classify` as a prior** (new `lean/filetags.py`, `genre_rules.json` synonym table), together with **F5** key-notation normaliser as the second reader in the same module. Effort S-M.
5. **F6 Vibe layer and flow term** (new `lean/vibe.py`, small weight in `setplan.transition_score`, reasons text). Largest improvement to "flow" beyond harmonic and energy; highest effort, so start with the data model and a pinned regression fixture. Effort M-L.

Next in line: F17 cue export, F1 query engine, F12 set suggestions, F19 sub-genres.

*Limits.* This is a reading of source, not a measurement. Every threshold quoted is from their code or config defaults. None of our proposed weights (0.1 vibe, 0.95 chroma cosine, 90 name similarity) has been tuned; they are starting values and each needs measuring on the 40-song set before use. No proposal here has been implemented or accepted by listening.
