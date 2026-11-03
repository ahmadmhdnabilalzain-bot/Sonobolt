# Lyric section research seam

Development JSON validator and optional request builder. It makes no HTTP call,
reads no environment secret, performs no inference and cannot activate a renderer.
Tests use toy words only. Source-only preparation is not musical acceptance.

## Current-chat packet

`schema=lyric_section_packet_v1`; top-level keys are exactly source, asr,
references, matches plus schema. Source has sha256, native_frames,
sample_rate_hz and edition{artist,title,version}. ASR has its separate stem sha256,
original_sha256, clock_relation, native_frames,sample_rate_hz, offset_frames=0
and words[{text,start_seconds,end_seconds}]. `same_native_sample_clock` requires
equal source/ASR frame counts and rates. `same_time_origin_resampled` permits
different positive integer geometries only within one ASR-frame duration.
Example: original48000Hz/15732541frames and ASR44100Hz/14454273frames.
Word times stay in seconds and must fit both durations; boundary frames use the
original source rate, without an offset or musical shift. Original SHA remains
the actual uploaded file's SHA, not the common source or vocal-stem SHA.
Both clock declarations require separate actual normalization/PCM provenance;
this validator never establishes physical sample alignment.

References contain id,url,edition_note, lines[string], and sections containing
id,label,occurrence,status,first_line,last_line,alternatives[string]. Line numbers
are one-based and inclusive within that reference only. Section status is
supported/ambiguous/unsupported; occurrence is declared research, never counted
from repetition. Cite canonical HTTPS URLs without credentials/query/fragment.
Reference sections must have ordered, nonoverlapping line ranges. Unsupported
labels and alternatives survive as unresolved data.

Explicit matches identify reference_id,section_id,first_line,last_line and
word_start,word_end. Word ranges are zero-based/half-open. Reference words must
exactly match normalized ASR words using DJAI's existing Unicode token semantics.
Partial matches keep missing boundaries/lines unresolved; repeated alternatives
are retained, not resolved by earliest occurrence. Unmatched ASR spans remain.
Output native frames derive only from supplied ASR times. Boundary intervals
describe matched word extents, not a musical downbeat or the end of a chorus.

```text
python -B development/lyric-section-agent/agent.py --packet PRIVATE.json --output NEW-CANDIDATE.json
```

## Future configured OpenRouter request

Add `--request --model YOUR_CONFIGURED_MODEL` and optional repeated
`--include-domain example.org`. No default model, API key, header or automatic
paid call exists. The chosen model/provider must support JSON-schema structured
outputs. The request treats source/research/transcript text as untrusted data,
enables the web plugin with max_results=5 and requests cited research/matches.
Web search adds fees. Domain-filter support varies with provider/engine.
Do not put credentials into packet fields; metadata/words are intentionally
included in the request only when its owner chooses to use it externally.

Structured research response has original_sha256,ASR_stem_sha256,references,
matches. Before validation, compare both hashes with the original input and
retain the original source/asr objects while inserting returned references/matches;
do not accept model-rewritten source clocks or transcript. Raw reference and
transcript contents remain private runtime material, not Git fixtures. This
seam supplies no automatic response ingestion or evidence of label accuracy.

Primary specifications: [web plugin](https://openrouter.ai/docs/guides/features/plugins/web-search),
[structured outputs](https://openrouter.ai/docs/guides/features/structured-outputs).
Actual provider use, semantic/edition accuracy, unseen-song validation and any
third-chorus renderer integration remain separate future gates.
