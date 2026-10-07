# Independent assessment candidates and DJ-specific limits

7 October 2026. Primary-source research for B15/R7. No new package, checkpoint, music, inference or automatic winner was installed by this review. The customer is not required to supply judgments. These references supplement [DJ reference readiness](DJ-REFERENCE-READINESS.md) and [the independent mix audit](INDEPENDENT-MIX-REFERENCES.md).

## A local no-reference assessment candidate

Meta Audiobox Aesthetics predicts four separate axes: content enjoyment, content usefulness, production complexity and production quality. The authors release code, weights and evaluation annotations; the main repository declares CC BY 4.0 with separate MIT portions. Its documented default can download a checkpoint automatically. DJAI must instead use an explicitly acquired, immutable local checkpoint and prohibit inference-time network access. [Official implementation](https://github.com/facebookresearch/audiobox-aesthetics), [paper](https://arxiv.org/abs/2502.05139).

The publisher model card labels the weights CC BY 4.0 and lists approximately 0.1 billion F32 parameters. This implies roughly 400 MB of parameter storage before activations/runtime; it is an estimate, not a PC memory measurement. The model-metadata API was inaccessible in this review, so exact revision, tensor inventory, asset bytes and hashes remain unverified. [Publisher model card](https://huggingface.co/facebook/audiobox-aesthetics).

The inspected inference source converts to 16 kHz mono, splits into ten-second windows, pads the final window and combines predictions with duration weights. Its `forward` stacks all windows before model execution; the stored batch-size field does not bound that stack. A DJAI worker would need bounded single-window execution, parity verification for aggregation and short-final masks, and declared stereo/downmix limits. It must force CPU/local assets, preserve source/code/configuration identity and remain within the existing process-tree/time/memory guards. [Publisher inference source](https://raw.githubusercontent.com/facebookresearch/audiobox-aesthetics/main/src/audiobox_aesthetics/infer.py).

**Engineering inference:** these axes could add provisional production/aesthetic observations to actual rendered candidates. They do not establish beat/phrase alignment, chorus compliance, vocal clashes, suitable scratches or whole-set arc. Production complexity must not be maximized as a proxy for DJ quality. Scores must remain separate, uncalibrated model estimates until agreement with independent DJ-specific judgments is measured. Repeatedly optimizing a proxy risks improving its score while worsening the performance.

## Related judgment corpora do not close the DJ gate

A 2025 music-generation study reports 6,000 generated songs, 15,000 pairwise comparisons and 2,500 participants, and releases its generated-audio/evaluation data. That is evidence for studying metric/preference agreement in generated music. It does not supply matched expert judgments for transitions between the customer's existing recordings. Inspect the actual license, immutable stimuli, participants, splits and rating semantics before any acquisition. [Authors' paper](https://arxiv.org/abs/2506.19085).

MusicEval targets expert assessment of text-to-music output. MixAssist records expert/amateur dialogue during studio music mixing. Neither task is automatically equivalent to autonomous DJ transition assessment. Their prompt, source and rating contexts must remain separate from DJAI's transition/whole-set targets. [MusicEval](https://arxiv.org/abs/2501.10811), [MixAssist](https://arxiv.org/abs/2507.06329).

The 2018 Drum and Bass system is an instructive complete integration reference: its tempo/structure/selection/equalization pipeline and subjective evaluation are explicitly genre-specific. It reports an 18-listener evaluation and uses a restricted structural design. Its result supports studying that design, not transferring universal genre or competition superiority to DJAI. The article is CC BY 4.0; recording rights and reusable judgments require separate evidence. [Authors' published article](https://backoffice.biblio.ugent.be/download/8577611/8577612).

A separate public DJ-mix evaluation repository contains a reconstruction notebook and a Drive archive link. Its inspected root exposes no LICENSE or immutable audio/rating manifest. The link alone cannot establish a licensed artistic benchmark; no archive/audio was acquired. [Publisher repository](https://github.com/werthen/dj-mix-evaluation-dataset).

## Executable development sequence

1. Pin and audit the aesthetic model's exact local assets, code, configuration, licenses and training/evaluation overlap. Resolve the currently missing asset inventory without bypassing the inaccessible API.
2. Build a worker that cannot download or upload, bounds input/windows/resources, publishes all axes and uncertainty, and rejects changed/missing assets or nonfinite outputs.
3. Freeze short retained technical render fixtures and adverse controls before prediction. Verify single-window/aggregate parity, source clocks, final masks, repeatability and resource limits. These are execution checks.
4. Establish independent, licensed recording-matched DJ judgments with separate song/performer/transition families. Keep quick cuts, long blends, turntablism and complete sets as separate strata; retain rater disagreement and dependence.
5. Measure whether any proposed assessor or combination agrees with those judgments and whether bounded automatic revision improves independently judged held-out results. Audit missing-evidence handling and score exploitation.
6. Promote only the demonstrated task/domain. Keep technical failures as hard rejection gates and aesthetic suitability as separately evaluated evidence. Full A01–A03 acceptance remains open.

No source reviewed here currently closes the licensed immutable DJ-audio-plus-judgment dependency. Implementation can continue, but inventing a confident artist score would leave the user's actual target unmet.
