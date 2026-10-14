# First voice completeness veto candidate

This is a staged safety change built on published stage ac8e04fcada9ec37e2cc9d72529ab4f94fdfbb71. It is not a completed intro engine or an expert audio reviewer. Canonical integration, publication, CI and fresh guarded musical challenges are owned by the parent task.

## Problem reproduced blind

Two development recordings ran unchanged against published engine40f9399db8844d3a1d04e94c8c5c821d0df8d49e. The German recording remained withheld. No language override, human timestamps or annotation text entered the engine requests.

KPTN passed saved PCM, eight estimated bars, handoff and peak checks. The created intro lasted17.42 seconds and entered source time29.63 seconds. The independent source voice detector had already reported a sustained interval23.2–26.414286 seconds. The human annotation for the exact pinned audio version starts its first lexical word at23.368164 seconds. Original ASR produced a whole music caption at0–2 seconds, then the first retained lexical word at31.26 seconds. The original selector accepted that later phrase while merely reporting the earlier unmatched voice interval.

The resulting edit omitted the annotated opening by6.261836 seconds. This is a semantic challenge failure despite engineering checks passing. A human word timestamp is not a downbeat annotation; MP3 time-origin calibration and lexical versus first phonation uncertainty remain unqualified. The earlier source voice interval independently makes the missing opening a contradiction that must not be silently ignored.

Rxbyn was refused for its original first-word score0.19614. Source and stem first-word estimates8.24 and8.12 seconds both remain uncertain relative to the human first-word label8.755939 seconds. The secondary stem view did not rescue its score. No score threshold was lowered.

## Minimal behavior change

The selector retains the same sustained-voice minimum150 ms, earliest word, three-word score checks, onset tolerance, caption projection and raw transcription. Before accepting that first lexical word, it refuses any earlier sustained independent voice interval ending before or exactly at the word start. There is currently no admitted explanation route for earlier voice. A caption token is not acoustic proof that an earlier singing interval is instrumental or an adlib.

The selector does not move the cue from human labels, remove earlier voice, relabel an earlier interval, delete uncertain words, relax scores or modify audio. Sub150 ms detector transients retain the prior behavior. An unchanged first phrase corroborated by the earliest sustained voice can still pass. A passing result continues to deny established quiet-voice absence, semantic lead identification and professional qualification.

## Verification

The first cloud guard93070ca1140e4b69936df5ff7f9d6e25 preserved7 failures and116 passes: seven old tests explicitly expected unsafe acceptance with earlier unexplained voice. Those assertions were changed to safe refusal checks; their original evidence and caption projection remain intact.

Fresh cloud guard04b435b0df2f4d5f9c13b4b900aa9611 completed with exit0 and123 tests passed in1.60 seconds: revised existing99, prior scoped-transcript16, and8 new completeness controls. It recorded unchanged source inventory, stdout SHA256fc0adcbd1f9a56b4ee65874fcf0bf570d1a892d11d35b9351cf577a419be4314, and empty stderr SHA256e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855. The original guard retained3072 MiB process-tree and600-second limits. Tests ran only in the existing cloud environment; no local models or builds were executed.

The separate fixed source seconds0–60 KPTN stem diagnostic completed under guard9c2c192f639647cea0e032c8e5e514e9 with exit0 and preserved primary bytes. It did not recognize the missing opening; its first30-second view emitted a subtitle-like hypothesis at17.22–17.58 seconds. This additional input view of the same ASR model is not an independent expert or a qualified rescue route.

## Remaining work

This veto prevents one demonstrated false approval. It does not prove model accuracy or find a valid cue for refused tracks. Fresh guarded runs must use the published integrated source because producer implementation closure forbids silently reusing stale reports. Automatic vocal-bar identification, separation fidelity, clean donor timbre and professional musical judgment remain unqualified. The held-out German source is still closed.

Detailed original audio, stems, full transcription, human lyrics and annotation files remain outside GitHub. Compact evidence may contain original file identities, numerical intervals, check outcomes and limitations, not full lyrics or recordings.
