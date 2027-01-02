# Free tools and sounds the owner named: may we use them? (1 January 2027)

Read with the built-in web search only; nothing installed, no sign-up. **A quoted sentence is what the search returned for
that address; the pages themselves were not opened**, so check the wording before relying on it. Not found = **unclear**.
This is a reading for the owner, not legal advice.

Questions: **Music** = may we make music with it for paying customers. **Server** = may it run on our own server without a
screen. **Inside** = may its sounds live inside our engine.

| What it is | Its licence sentence, and where | Music | Server | Inside |
| --- | --- | --- | --- | --- |
| **Triaz Player** (Wave Alchemy): free drum plugin with its own samples | None found. Product page: "100% FREE plugin and sample player" (an offer, not a licence), https://www.wavealchemy.co.uk/product/triaz-player/ | unclear | unclear | unclear |
| **Steven Slate Drums 5.5 Free**: drum sampler, one kit, account needed | No licence agreement found. Listed as a Windows and macOS plugin, https://stevenslatedrums.com/ssd-free/ | unclear | **no** on Linux (no Linux version listed) | unclear |
| **Vital**: wavetable synth, free tier | "...commercial or non-commercial music and audio productions without the prior permission from VITAL AUDIO"; you may not "redistribute presets, samples, wavetables, skins, LFOs or other media created from any unaltered VITAL AUDIO content", https://vital.audio/eula/ | yes | unclear (not addressed) | **no** for factory content |
| **Dexed**: 6-operator FM synth (DX7) | "Dexed is licensed on the GPL v3.", https://github.com/asb2m10/dexed | yes (1) | yes (1) | unclear (factory cartridges: no licence found) |
| **Odin 2**: synth by TheWaveWarden | "Odin 2 is open-source!", https://thewavewarden.com/pages/odin-2 ; GPL, version not confirmed | yes (1) | yes (1) | unclear (presets: only third parties say GPL) |
| **Helm**: synth by Matt Tytel, archived | "you are the copyright holder to any sound you create with Helm", https://tytel.org/helm/faq/ ; GPL-3.0, https://github.com/mtytel/helm | yes | yes (1) | unclear (bundled patches) |
| **ZynAddSubFX**: synth with instrument banks | "ZynAddSubFX is available under the GPL-2.0-or-later license.", https://github.com/zynaddsubfx/zynaddsubfx | yes (1) | yes (1) | unclear (banks: no licence found) |
| **FluidSynth**: soundfont player, command line | "The source code for FluidSynth is distributed under the terms of the GNU Lesser General Public License.", https://www.fluidsynth.org/ | yes | yes | has no sounds of its own |
| **GeneralUser GS**: General MIDI soundfont | "You may use GeneralUser GS without restriction for your own music creation, private or commercial.", https://github.com/ad-si/GeneralUser/blob/master/LICENSE.txt (a mirror; the maker's site not reached) | yes | yes | **unclear**: the author says he cannot be sure where every sample came from, which may matter for a commercial software product |
| **FluidR3_GM**: General MIDI soundfont | Only Debian's record (MIT); the maker's own page not found | unclear | unclear | unclear |
| **sfizz**: SFZ sample player, has a command-line renderer | "sfizz is licensed under the BSD 2-Clause license.", https://github.com/sfztools/sfizz-plugins | yes | yes | has no sounds of its own |
| **Groove MIDI Dataset** (Magenta): human drum playing, MIDI and audio | "The dataset is made available by Google LLC under a Creative Commons Attribution 4.0 International (CC BY 4.0) License.", https://magenta.tensorflow.org/datasets/groove | yes, with credit | yes | yes, with credit (2) |
| **E-GMD**: the same playing re-recorded on 43 electronic kits | Same sentence, https://magenta.tensorflow.org/datasets/e-gmd | yes, with credit | yes | yes, with credit (2) |

(1) The GPL itself: "This License explicitly affirms your unlimited permission to run the unmodified Program.", and output is
covered only if it is itself a covered work, https://www.gnu.org/licenses/gpl-3.0.html (that sentence is version 3's). Running
it on our own server is use. Linking its **code** into an engine that we hand to others would put the engine under the GPL.

(2) CC BY 4.0 allows use "for any purpose, even commercially" with credit, https://creativecommons.org/licenses/by/4.0/deed.en .
The audio of both datasets comes out of Roland drum modules; the MIDI (timing, velocity) is the safe part to build on.

## In short
- Usable for the engine as data: the two Magenta datasets (credit needed). Good for human timing and fills.
- Usable as players on our server: FluidSynth, sfizz. The sounds played through them need a licence of their own.
- Triaz and Steven Slate: do not build on them until someone has read their agreements at install time.
- Synth presets and banks of others: none should go into the engine. Our own patches do not have that problem.
