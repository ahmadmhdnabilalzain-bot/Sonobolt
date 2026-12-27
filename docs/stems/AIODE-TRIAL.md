# Aiode stem separation against ours: a small trial (DJAI-582, 585)

Written on 27 December 2026, before any audio was sent.

- **Question:** does Aiode's separator (its makers state that all training audio is licensed) split as well as the present cascade?
- **Songs:** only openly licensed ones with true stems (`LICENCE-SAFE-SET.md`), no song of the owner and no customer song. Clips of 20 s (first written as 40 s, shortened before anything was sent: our cascade needs 30 min of CPU per minute of audio), chosen by a rule (the window whose quietest true stem is loudest), not by listening.
- **Asked for:** vocals, drums, bass in one request; the rest is the residual. Free signup tokens only.
- **Measure:** SDR in dB against the true stems, per part, both separators on the same file, after aligning the start.
- **Pass mark:** on the mean over the clips no part more than 1.0 dB below ours, and no single clip more than 3 dB below ours in any part. Otherwise it fails. Fewer than 6 clips scored, or one band only: "not decided".
- **Limits known before:** few songs, no Arabic one with true stems exists under an open licence; nobody has listened.
