"""One-off edits to the stemsl worktree; run from its root."""
def edit(p, pairs):
    s = open(p, encoding='utf8', newline='').read(); nl = '\r\n' if '\r\n' in s else '\n'
    for a, b in pairs:
        a, b = a.replace('\n', nl), b.replace('\n', nl)
        assert a in s, (p, a[:70])
        s = s.replace(a, b, 1)
    open(p, 'w', encoding='utf8', newline='').write(s)


edit('tests/test_lean_web_isolation.py', [('    monkeypatch.setattr(stems, "local", local)\n', '    monkeypatch.setitem(stems.BACKENDS, "local", local)\n')])
s = open('docs/PROGRESS.md', encoding='utf8', newline='').read()
s = s.rstrip('\r\n') + '''

## Local stems: `stems_local.py` and the 8-genre test (5 November 2026)

`stems_local.separate(mix, out_dir)` writes drums, vocals, melody and bass from pinned commercial-candidate weights, on CPU, with no training. `web/stems.py` now uses it by default in place of HTDemucs (`DJAI_STEMS_BACKEND=htdemucs` goes back). The owner decided this; the licence risk is his: BS-Roformer 4-stem was trained on MUSDB18-HQ (educational use only on its Zenodo page) and Mega53's data is undisclosed. See `third_party/bs-roformer/NOTICE.md`. Nobody has listened to any of this.

Recipe: drums from BS-Roformer 4-stem; vocals 0.75 Mega53 + 0.25 BS-Roformer 4-stem; bass from Mega53; melody = mix - drums - vocals. On the drums, a tonal cut (250-2000 Hz, stable partials the melody estimate also holds) and pre-attack ducking above 3 kHz. Sum error 6e-8 and lag 0 on real weights.

**9/10 is not reached.** Judge on 60 s windows (`stemcheck` at 8ffa058), windows picked from mix level and word timings before separation, songs not used for tuning. The second number is the raw models without clean-up or blend:

| Genre | Song | Local | Raw | MVSEP | v>d | m>d | v>m | d>m | d>v | m>v |
|---|---|---|---|---|---|---|---|---|---|---|
| rock/metal | 26 | revise 7.0 | 7.0 | no stems | -33 | -25 | -25 | -25 | -31 | -24 |
| reggaeton/Latin | 28 | pass 9.4 | 9.1 | no stems | -42 | -35 | -45 | -46 | -33 | -36 |
| hip-hop/rap | 14 | pass 9.4 | 9.6 | pass 9.8 | -39 | -34 | -32 | -38 | -37 | -29 |
| R&B/soul | 18 | pass 9.6 | 9.2 | pass 9.3 | -51 | -42 | -36 | -43 | -44 | -34 |
| Arabic | 07 | revise 6.1 | 6.0 | revise 5.7 | -36 | -17 | -22 | -26 | -36 | -23 |
| dance/EDM | 30 | revise 6.1 | 6.5 | no stems | -25 | -25 | -27 | -28 | -22 | -26 |
| pop ballad | 05 | pass 9.3 | 9.0 | pass 8.8 | -38 | -31 | -32 | -34 | -37 | -31 |
| funk/pop/world | 25 | revise 6.7 | 6.9 | no stems | -30 | -34 | -20 | -27 | -26 | -27 |

Mean 7.95, against 7.91 raw. On the four songs with MVSEP stems: local 8.60, MVSEP 8.40. Leak figures are dB re the stem; lower is cleaner. Gating at most 4 steps per minute, chopped hits 0, on all eight.

Weak: Arabic, EDM, world, metal. Song 07's melody in drums sits at 65-183 Hz. Song 30 has the vocal chant in the drums at 300-528 Hz. Song 25's melody stem is quiet (-12.8 dB re the mix), so its vocal leak reads high. MVSEP does no better on 07, the only weak genre where its stems exist.

Measured and rejected, because the known-stem SDR fell or the gain was under 0.1 (tuning: windows of 06, 19, 22, bench songs 0 and 1, known-drums mixes of 19 and 22):

| Idea | Judge (tuning mean) | Known-stem SDR | Verdict |
|---|---|---|---|
| Soft masks on the mix, p = 2 or 3 | -1.1 to -0.2 | -5 dB | out |
| Multichannel Wiener, 1-2 iterations | -0.8 to -0.1 | -5 dB | out |
| Expander on weak drum cells | +0.1 | -0.1 to -0.5 dB drums | out |
| TTA: flip, swap, shifted grid | -0.05 | +0.1-0.2 dB, time x 2 | out |
| Second pass, drums | +0.1 | flat, time x 1.5 | out |
| Second pass, vocal head on melody | 0, but +0.4 on song 30 | +0.3 dB vocals, time x 1.5 | out, for time |
| Second pass, vocals | -0.05 | -0.9 dB vocals | out |
| Vocal residue moved from melody (the word-timed mask family) | +0.07 | -0.6 to -1.8 dB vocals | out |
| Low-band tonal cut, 60-250 Hz | -0.1 | up to -2.2 dB drums | out |
| Mono low end on bass | none | none | out |
| Tonal cut, wide (200-5000 Hz) | +0.17 | -0.3 dB drums | narrowed |

Kept: narrow tonal cut (+0.17, drums SDR -0.01 dB), pre-attack ducking (pre-echo reading 6.7 to 3.1 dB, SDR flat), vocal blend (judge -0.1, vocals +0.37 dB and melody +0.34 dB, the one kept step the judge dislikes: fidelity it cannot see). Known-stem SDR with the recipe, drums / vocals / melody: known-drums 19 11.1 / 21.7 / 20.3, 22 21.1 / 15.9 / 15.1; bench 0 20.7 / 19.2 / 18.1, bench 1 18.0 / 20.5 / 17.5. The bench voice is a synth, and the bench is easier than real songs.

What limits it: a post-filter can only move energy the model already placed, and the leak the judge reads on the weak genres is in the models' estimates. No licensed model or combination tried here changes that. I do not think a threshold is wrong, but the score cannot be read across genres as if it were one quality: MVSEP's own stems score 5.7 on 07. Limits of the judge: it cannot measure overall fidelity, content in no other stem or side-only leak, and pre-echo and musical noise are weak measures. Tuning touched the eval songs once: the band analysis and a second-pass check ran on 07 and 30, and nothing was adopted from them.

Speed, CPU only: 430 s (BS-Roformer) + 360 s (Mega53) per audio minute on 7 threads of a Core Ultra 7 155H shared with other work, so about 13 minutes per audio minute, or 50 minutes for a 4-minute song. A 10-song job takes about 8 hours here. The GPU test is deferred by the owner. Progress ticks per chunk so the 1 hour stall guard stays quiet.

Setup: `python -m djai.lean.stems_local --fetch` downloads the 1.9 GB of weights from pinned URLs and checks SHA-256; otherwise the first job does. `stems.check`: records cached from before the judge had none, so `analyze` now adds it once on a cached record.
'''.replace('\n', '\r\n')
open('docs/PROGRESS.md', 'w', encoding='utf8', newline='').write(s)
print('ok')
