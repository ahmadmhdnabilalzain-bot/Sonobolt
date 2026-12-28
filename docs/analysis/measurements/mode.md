# Songs that are not in major or minor: how they are found, and how well (28 December 2026)

The Camelot wheel knows major and minor keys. The key finder gave one to every song, so a song in bayati on B was called D major and
set "6 steps apart" from its neighbour, and the repair offered a key move for it (`docs/research/DJ-WISH-LIST.md`, wish 2).
`djai.lean.booth.mode` now says first whether the wheel applies at all. The method and its limits stand at the top of the module.
It is our own, from the measurements below: no code, model or data of another key finder.

Nobody has listened to anything here, and no song of the owner's was used.

## Made-up songs (`python -m tools.analysis.mode_songs 30000 40`: seeds not used before)

A sung part, an instrument with chords, and a bass, in 13 known modes, tuned up to 40 cents off. In half of the hard quarter-tone
songs the keyboard has no quarter tones and leaves those notes out; half stand in a semitone scale for up to half of the song; the
singers are up to 30 cents out and swing up to 80.

```
plain songs
  major           major or minor 20
  minor           major or minor 20
  harmonic minor  major or minor 20
  dorian          major or minor 20
  mixolydian      major or minor 20
  blues           major or minor 19, quarter-tone mode 1 | tonic right 1 of 1
  kurd            major or minor 20
  hijaz           hijaz 20 | tonic right 20 of 20
  rast            quarter-tone mode 20 | tonic right 20 of 20
  bayati          quarter-tone mode 20 | tonic right 20 of 20
  saba            quarter-tone mode 20 | tonic right 20 of 20
  sikah           quarter-tone mode 20 | tonic right 20 of 20
  huzam           quarter-tone mode 20 | tonic right 20 of 20
hard songs
  major           major or minor 20
  minor           major or minor 20
  harmonic minor  major or minor 20
  dorian          major or minor 20
  mixolydian      major or minor 20
  blues           major or minor 20
  kurd            major or minor 20
  hijaz           hijaz 20 | tonic right 20 of 20
  rast            quarter-tone mode 16, not sure 3, major or minor 1 | tonic right 16 of 16
  bayati          quarter-tone mode 11, major or minor 5, not sure 4 | tonic right 11 of 11
  saba            quarter-tone mode 11, major or minor 5, not sure 4 | tonic right 11 of 11
  sikah           quarter-tone mode 14, major or minor 6 | tonic right 14 of 14
  huzam           quarter-tone mode 14, major or minor 5, not sure 1 | tonic right 14 of 14
```

- Quarter-tone songs found: 100 of 100 plain, 66 of 100 hard. Of the 34 missed, 22 were called major or minor, 12 "not sure". Two
  earlier sets of hard songs, while the method was still being changed, gave 57 and 80 of 100, so take it as roughly two in three.
- **A miss looks like a normal key.** It happens when only a slack voice sings the quarter tones and the instruments leave them out.
- Major, minor, dorian, mixolydian, blues and kurd songs given a quarter-tone mode: 1 of 280 (a blues with sung blue thirds).
- Tonic right in every song that was given its mode. That is easier than real music: the made-up basses lean on the tonic.
- The 45 made-up songs of the three wish-list sets: 45 right, with the tonic of all eight that are off the wheel.

## Real recordings with an open licence

| What | How many | Quarter-tone | Hijaz | Wheel applies | Not sure |
|---|---|---|---|---|---|
| Scales whose player names the mode (huseyni, huzam, ussak) | 3 | 2 | 0 | 1 (ussak) | 0 |
| Moroccan Andalusi orchestra and its soloists | 7 | 0 | 0 | 6 | 1 |
| Other Arabic, Turkish and neighbouring recordings | 26 | 7 | 0 | 5 | 14 |
| GuitarSet, Western guitar, 14 to 50 s | 360 | 2 | 1 | 342 | 15 |
| Other singing and playing from freesound.org | 101 | 2 | 0 | 51 | 48 |
| AAM, made songs | 24 | 0 | 0 | 23 | 1 |
| JamendoLyrics, songs with a band | 4 | 0 | 0 | 4 | 0 |

- The huseyni scale is read as C, D half-flat, Eb, F, G, A half-flat, Bb: the notes the mode is taught with.
- The ussak scale, 19 s on a kemence, is read as major or minor: its second note was measured near 100 cents, not 150.
- Moroccan Andalusi music is taught as having no quarter tones, and none were found.
- An Arab group (violin, oud, darbuka) recorded in Abu Dhabi reads as G A B-half-flat C D F-half-sharp, tonic G: rast. Nobody named
  its mode, so this is no proof.
- Two weddings recorded in the open in Al Ain are too loose to judge ("not sure"): many voices far from the microphone.
- The four wrong quarter-tone calls among 489 others: two guitar accompaniments, a hip-hop sample and an amateur choir.
- "Not sure" counts 15 recordings with too few held notes to read anything (8 guitar, 3 Arabic, 4 other). In the booth such a song
  keeps the key it was given: nothing speaks against it.
- Where a quarter-tone call rests on little (clear under 0.70 or share under 0.05), the text says "probably". All four wrong calls
  lie there, and so do five of the nine calls on Arabic and Turkish recordings (huzam among them).
- "Not sure" is common for singing without a band (34 of 101 are too loose for any scale) and rare with one.

**What this does not show.** Only three real recordings name their mode, and there is no finished Arabic pop song among them: none
with an open licence was found. The large labelled Turkish and Arabic collections are for non-commercial use only and were not used.
How well it does on produced Arabic songs can only be seen on the owner's songs. These recordings are whole mixes; the booth reads
separated parts. The limits against noise and guitar bodies were set after looking at some of these recordings, so they are a check,
not a blind test.

## Do the notes of two songs go together?

`fit` is the share of the pitch of each song that stands on a note the other one uses too, after both decks' key moves; the weaker of
the two sides counts. Made-up major and minor songs, 60 of them in pairs, give the scale:

| Steps apart on the wheel | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Fit, middle value | 0.90 | 0.83 | 0.75 | 0.59 | 0.49 | 0.39 | 0.30 | 0.24 |

From 0.75 the words are "go together", from 0.60 "some rub", below that "clash", the fault that more than two steps are for songs on
the wheel. A key move is offered only when it betters the fit by 0.10 and ends at 0.60 or more. In the same songs bayati beside bayati
on the same tonic gives 0.86, a semitone off 0.34, a fourth off 0.73; bayati beside minor on the same tonic 0.83, beside major 0.51.
The fit counts notes over whole songs: it does not know which notes meet at the join, and it is not a judgement of taste.

## Sources

GuitarSet (Xi and others, CC BY 4.0, Zenodo 3371780), AAM (CC BY 4.0, Zenodo 5794629), JamendoLyrics (the four songs under plain
CC BY). The recordings below, all CC0 or CC BY, were measured from freesound.org's own preview files, up to 7 minutes of each; none
is kept in this repository. freesound.org number and maker:

Arabic, Turkish and neighbouring: 28464 sazman, 115227 xserra, 115398 xserra, 115399 xserra, 115614 xserra, 115615 xserra, 140141 xserra, 140143 xserra, 162204 xserra, 162418 hieronyme, 182728 xserra, 182730 xserra, 182731 xserra, 182732 xserra, 182733 xserra, 182734 xserra, 182735 xserra, 186702 xserra, 189261 neomoha, 194637 ajaysm, 194638 ajaysm, 194639 ajaysm, 197373 Sumanguru Gyra Jones, 211133 barisbozkurt, 267475 RastSound, 348175 redafs, 402709 KasDonatov, 440816 avnonsen, 486407 Martineerok, 510745 nemaavla, 580677 Dunny45, 580678 Dunny45, 690455 muri_kuri, 713120 DYEKHO, 749332 Hybridkin, 853180 Ismode.

Other: 32806 JOHNWALLY, 65199 uair01, 76851 tim.kahn, 77269 juskiddink, 91743 gynation, 125118 dobroide, 128114 kafokafo, 159564 Kyster, 172318 klankbeeld, 180448 klankbeeld, 184280 unfa, 221795 Plaedo, 232410 RTB45, 233872 felix.blume, 237575 theblockofsound235, 253960 RTB45, 253962 RTB45, 259195 robgrace, 277014 miastodzwiekow, 277319 Plaedo, 277320 Plaedo, 327901 P_Chester, 328628 o_ultimo, 331126 Plaedo, 333855 beautifuldaymonster1968, 339315 FullMetalJedi, 346448 klankbeeld, 350312 AmeAngelofSin, 387123 GioMilko, 416063 emirdemirel, 423445 florianreichelt, 423453 florianreichelt, 429155 deleted_user_4397472, 433618 klankbeeld, 435812 tootoos24, 457103 the_very_Real_Horst, 464243 XHALE303, 473611 JPBILLINGSLEYJR, 479940 liezen3, 492854 TigerDuchess, 496896 bogenseeberg, 510946 TheoJT, 528631 Prime45, 536250 Cloud-10, 538974 BaDoink, 546829 Casonika, 556946 denmate1960, 560601 oleviolin, 560876 BaDoink, 562924 BaDoink, 566219 BaDoink, 584984 bainmack, 609209 kjartan_abel, 612736 LimecupYT, 625399 drotzruhn, 630466 alexyquest42, 631575 f-r-a-g-i-l-e, 653927 yunclas, 661185 giuseppeaceto, 664616 kevp888, 664911 kevp888, 665081 kevp888, 665142 kevp888, 665175 kevp888, 665213 kevp888, 665221 kevp888, 665223 kevp888, 665905 kevp888, 674933 Seth_Makes_Sounds, 679486 f-r-a-g-i-l-e, 691896 RikkyBoy399, 693208 kevp888, 693273 klankbeeld, 703653 espae, 703662 espae, 717724 kevp888, 719397 kevp888, 719658 kevp888, 721148 Ncone, 721977 Jim-Bretherick, 725772 J.C.MAC, 730226 kevp888, 730229 laffik, 733012 szegvari, 738227 blainksaint, 738229 blainksaint, 738836 Vrymaa, 745731 guajir0, 763183 itinerantmonk108, 791242 kontraamusic, 799181 EvanBoyerman, 801792 klankbeeld, 810882 kevp888, 811710 kevp888, 814449 kevp888, 814779 kevp888, 814920 kevp888, 817609 CVLTIV8R, 851415 opticalnoisee, 868996 Vogyik, 869839 SignatureSoundsOrg.
