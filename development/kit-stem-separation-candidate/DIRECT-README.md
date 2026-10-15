# Direct kick diagnostic after the measured cascade failure

The original recorded-reference run38658932674 completed at dabb8ad71ce72632922750f235152539e8503a12. Its actual result SHA256 is bba3e0cf7debeb545cd062974c6d1dd53a89e9f0d92160b553c61977d6ac09d3. The frozen screen failed: kick raw SNR4.428976300095088dB, only0.040368683920638dB above the broad-drums kick proxy, and attack crossings outside10ms. Bass raw SNR12.541624394528533dB and its absent-target check passed this acoustic fixture. These are reported scalar metrics, not perceptual certification.

This diagnostic changes one experimental input: MDX receives the actual saved kick-plus-snare reference mixture instead of HDEMUCS-estimated drums. It makes one logical MDX call and zero HDEMUCS calls. It preserves the four raw recording identities, saved reference hashes, complete tails, fixed gain/placements, model/configuration, sample geometry and metric definitions. Fresh references use the same raw source identities, native clocks, constructor and protocol. Current file and decoded-PCM hashes are frozen before inference. The previous compact return lacks audio or decoded-PCM hashes, and FLOAT WAV PEAK metadata can contain timestamps, so exact historical WAV/PCM equality is unverified. This is new ownership rather than continuity of the original runner's physical files.

## Predeclared interpretation

The original kick criteria remain: raw SNR at least10dB, absent-target energy at most1% of reference energy, and all reference-relative kick attack crossings present within10ms. Named snare metrics remain informative without adding a new post-result acceptance threshold. No delay, gain or output assignment is fitted.

Improvement over the failed cascade supports an upstream-input or cascade-domain contribution. It does not establish that HDEMUCS is the sole cause on natural music. Failure on the true drum recording means the selected MDX recipe remains inadequate for these timbres. HDEMUCS bass/vocal/accompaniment criteria are not measured by this diagnostic. A successful workflow means execution, not clean-quality acceptance.

All functional execution remains on Ubicloud under the original600second/3072MiB/minimum1536MiB guards. No new vendor or API, vocal-cue work, commercial-weight eligibility or whole-song/cross-genre acceptance is claimed.