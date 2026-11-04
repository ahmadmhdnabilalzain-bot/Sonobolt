# Naming round 2, list A: music and DJ roots

Checks run 4 November 2026, finished 16:26 UTC. Skill used: `founderos:brand-and-naming`. The other list (abstract futuristic names) is not covered here.

**No name passed every check.** WIPO's Global Brand Database refused searches after its bot check, so it was not searched for any name, and Threads and Facebook could not be fully confirmed logged out. The five names below passed everything else. Under the owner's rule they stay on the unverified list until WIPO is searched by hand.

No search can prove a name is free everywhere. These results say what was found on the checks listed, on this date. A trademark lawyer still has to clear any name, and nothing should be bought before that.

## Names with no failure, some checks unverified

Ranked by how the name sounds and how few near-conflicts turned up. All are 7 letters and 3 syllables. Meanings are my own linguistic judgement; native Arabic, French and Spanish speakers should confirm them.

| Rank | Name | Root and meaning | Say it | Arabic | Weak points |
|---|---|---|---|---|---|
| 1 | **Lahnelo** | Arabic *lahn* (لحن), melody | lah-NELL-oh | لحنيلو | Classical Arabic *lahn* can also mean a grammar slip. Native speakers should judge. |
| 2 | **Haflelo** | Arabic *hafla* (حفلة), party or concert | haf-LELL-oh | حفليلو | French and Spanish speakers will drop the H. The cluster "fl" is fine in both. |
| 3 | **Drumiva** | English *drum* plus a coined ending | DRUM-ee-va | درميفا | One letter from Dumiva, a Russian HIV medicine seen in web search, not a trademark hit in the classes checked. |
| 4 | **Raqselo** | Arabic *raqs* (رقص), dance | rak-SELL-oh | رقصيلو | Hard to spell after hearing it once; the Q will be typed as K. Sounds a little like RaSeL, a Spanish music artist. |
| 5 | **Mawjelo** | Arabic *mawj* (موج), waves, as in sound waves | mow-JELL-oh | موجيلو | "wj" is awkward in English. Near Mojelo (a South African DJ) and Majjelo (a men's health brand). |

## Evidence per check

Controls behaved as expected unless a row says otherwise: nasa or another real account returned a profile, and the random string `xqzvkwjpqz93` returned nothing.

| Check | Method | Lahnelo | Haflelo | Drumiva | Raqselo | Mawjelo |
|---|---|---|---|---|---|---|
| .com | Verisign RDAP | 404 | 404 | 404 | 404 | 404 |
| .ai, .app, .fm | RDAP via the IANA bootstrap | 404 all | 404 all | 404 all | 404 all | 404 all |
| Instagram | Public profile URL in browser | not available | not available | not available | not available | not available |
| TikTok | Profile URL in browser, plus oEmbed | couldn't find account | couldn't find account | couldn't find account | couldn't find account | couldn't find account |
| YouTube @handle | HTTP status | 404 | 404 | 404 | 404 | 404 |
| YouTube channel search | Channel filter, matched in results | 0 channels | 0 channels | 0 channels | 0 channels | 0 channels |
| X | Profile URL in browser | not found | not found | not found | not found | not found |
| Facebook | Public URL in browser | content unavailable | content unavailable | content unavailable | content unavailable | content unavailable |
| Threads | Public URL in browser | **unverified:** login redirect | **unverified** | **unverified** | **unverified** | **unverified** |
| Snapchat | /add/ URL status | 404 | 404 | 404 | 404 | 404 |
| SoundCloud | Profile URL status | 404 | 404 | 404 | 404 | 404 |
| Spotify artists | Web player search, 30 artists read | no exact | no exact | no exact | no exact | no exact; near: Mawelo |
| Twitch | Public DecAPI lookup; browser page also read for Lahnelo and Raqselo | not found | not found | not found | not found | not found |
| LinkedIn company | Page status | 404 | 404 | 404 | 404 | 404 |
| Web search | Exact phrase, general and social domains | no exact | no exact | no exact | no exact | no exact |
| App Store (US, UAE, France) | iTunes Search API, title contains name | none | none | none | none | none |
| Google Play (US) | Public search page in browser | no results | no results | no title match | no results | no results |
| USPTO exact | Public search page; REKORDBOX control returned 6 | none | none | none | none | none |
| TMview fuzzy, all offices | Public results page; REKORDBOX control returned 44 | 1 total | 2 total | 5 total | 0 total | 9 total |
| TMview: live marks in classes 9, 41, 42 | Read from those results | none | none | none | none | none |
| WIPO Global Brand Database | Public search page | **unverified** | **unverified** | **unverified** | **unverified** | **unverified** |

**TMview detail.** Lahnelo's one result is 라네로, Korea, class 25, ended. For Haflelo, Drumiva and Mawjelo I filtered rows by status and class, and did not read the marks outside classes 9, 41 and 42 one by one. TMview includes USPTO, UKIPO, EUIPO, WIPO, France and India records, as earlier rounds saw.

**Near-names seen in web search, none exact:** lanello (an X account) and Langelo for Lahnelo; Haflo AB (a Swedish fund) and Häfele for Haflelo; Druviva, Dormiva and Druma for Drumiva; RaSeL for Raqselo; Majjelo, Mojelo and MaJeLo for Mawjelo.

## Could not be completed

- **WIPO Global Brand Database, all names.** One REKORDBOX control worked. After that the search page returned "An internal error occured" or did not submit, and its console showed requests to `api.branddb.wipo.int/search` and `/captcha` (an ALTCHA bot check) being refused. I stopped there as instructed. TMview's WIPO records are only a partial substitute. **The owner can run these by hand in a normal browser:** Brand name, strategy Fuzzy, then Phonetic.
- **TMview, late in the run.** It began returning "Problem detected" (reference ap7in77p61v). I stopped there too, so the four names below have no TMview result.
- **Threads, all names.** A real large profile rendered; the random control and every candidate redirected to login. So did `zaffiva`, which has an Instagram account, so the redirect does not prove a handle is free. Second methods: no search result, and Instagram shows no such username, which Threads handles are tied to. Indirect only.
- **Facebook, all names.** The page says "This content isn't available", the same as the random control. Facebook says that can also mean a restricted profile, so a private account cannot be ruled out. Web search found none.
- **X, all names.** The not-found page also says the account "may be private", so a protected account cannot be fully ruled out. Real accounts, including a dormant 2011 one and a suspended one, did show.
- **Spotify.** The search reads the top 30 artists, not an exact-name lookup.
- **Also not checked:** trademarks spelled differently or in Arabic script, unregistered rights, company registers, other app stores, and premium or reserved status of any no-record domain. UAE trademarks were out of scope as the owner said. Web search here is US-only.

Two points on method. My first handle probe sent a browser-style client name rather than a generic one. I changed to a generic one for everything after that, and repeated the YouTube, SoundCloud, TikTok and Snapchat probes for the names above under it, with the same results. A direct call to USPTO's search service was refused by this session's permission guard, so USPTO was searched only through its public page.

## Passed the early checks, trademark search not completed

These have more unverified checks than the list above, and are listed so they are not lost.

| Name | Root | Passed | Not completed |
|---|---|---|---|
| Mawjiva | Arabic *mawj*, waves | Everything in the table above except trademarks: USPTO exact none | TMview (the page returned no rows just as the block began), WIPO, Threads, Facebook limit |
| Blenzavo | English *blend* | .com, YouTube @, SoundCloud, TikTok oEmbed, Snapchat, Instagram, X | Everything else |
| Tempesso | *tempo* plus *espresso* | Same as Blenzavo | Everything else. Sounds like a coffee. |
| Groovisa | English *groove* | Same as Blenzavo | Everything else. Contains "Visa", a famous mark, so I would not pursue it. |

## Rejected

Dropped at the first failure, so a name may have other failures too.

### Exact account or channel

| Name | Failure |
|---|---|
| Lahniva | YouTube channel "Lahniva", @LahnivaMusic |
| Droptara | Facebook page "Drop Tara" at /droptara |
| Blenzara | Instagram, Amira Blenzar |
| Beatiro | Instagram, Beatriz |
| Fusanza | Instagram, _FUSANZA_ |
| Haflano | Instagram account |
| Darbiva | Instagram, mahsa1370 |
| Taaliva | Instagram account |
| Zaffiva | Instagram and Facebook, Zaffiva |
| Blenzelo | Instagram account |
| Blendanza | X, Cris (@BlendaNza) |
| Raqsiva | X, Siva Raq |
| Tempaza | X, Andreas Zamvounidis |
| Dropuna | X, Dropuna |
| Nabdelo | X account exists, suspended |
| Cuelano | X returned an account state page, not a 404 (same title as the suspended account) |
| Fadanza, Bassiro, Bassiva, Beatavo, Sahrano, Sahrora | YouTube, SoundCloud, TikTok and Snapchat |
| Krosava, Fusiro | YouTube, SoundCloud and TikTok |
| Beatalo | SoundCloud, TikTok and Snapchat |
| Raksiva, Sahreo, Beatanza, Bassanza, Darbora, Awtaro, Rannelo | YouTube, TikTok and Snapchat |
| Sawtaro, Mazjora, Mazijo, Lahnara, Naghmora, Naghamo, Krosiro, Oudavo, Awtora | YouTube and TikTok |
| Mazjara, Dabkora, Otonza | YouTube and Snapchat |
| Raqsora, Mazjano, Nabdaro, Beatrivo, Droplano | YouTube |
| Haflora, Kadenvo, Tempiza, Basslano, Taalaro, Mesclara, Miscelo, Iqanza, Zaffelo, Frasiro | TikTok and Snapchat |
| Sawtano, Hafliva, Mawjora, Nabdiva, Nabanza, Sahrelo, Blendiro, Oudelo, Awtiva, Mezclaro, Cratiro | TikTok |
| Raqsano, Mawjano, Lahneo, Naghmano, Dabkaro, Seguelo, Maqavo, Rannavo, Vinyaro | Snapchat |
| Blendesa, Cuerelo, Cuevelo, Dropeva, Dropesa, Beatelo, Beatesso, Groovesa, Drumelio | At least one of YouTube, SoundCloud, TikTok, Snapchat; which one was not recorded |

### Close trademark in the same class

| Name | Failure |
|---|---|
| Sawtelo | SATTELO, registered EUIPO and UK, classes 7, 9, 12, 35, 42 |
| Sawtivo | SWATIVO, registered EUIPO, WIPO and Argentina, class 9 (Krone) |
| Sawtora | SANTORA, registered WIPO, classes 9, 11, 29, 30; one letter away |
| Blenvora | Blentora, registered UK, class 9; one letter away |
| Seguanza | SEGURANZA, registered Spain, class 42; one letter away |

### Not taken further

| Names | Reason |
|---|---|
| Krosano, Krosalo, Groovanza | Snapchat returned a rate limit (429), and enough other names were clean |
| Sawtavo, Sawtiro, Raqsavo, Raqsaro, Raksano, Haflaro, Haflavo, Mawjaro, Mawjavo, Mazjiva, Mazjelo, Mazjavo, Nabdano, Nabdavo, Lahnaro, Lahnavo, Naghmiva, Naghmaro, Taqsora, Taqsiva, Taqsaro, Sahravo, Dabkiva, Dabkano, Dabkavo, Dropanza, Tempanza, Pulsanza, Bassavo, Tracanza, Drumanza, Drumavo, Darbuvo, Darbavo, Awtavo, Taalelo, Taalavo, Mezclano, Miscelva, Zaffavo, Cratavo, Waslavo, Blendeno, Drumeno | Clean on YouTube @, SoundCloud, TikTok oEmbed and Snapchat, then not checked further: weaker sound than the names taken forward. Dropanza and Tempanza also read as Spanish *panza*, belly. **Not cleared.** |

### Dropped on sound or meaning, .com had no record

| Names | Reason |
|---|---|
| Hertzano, Hertzaro, Hertzavo, Hertzelo, Hertzora | Contain Hertz, a famous mark |
| Mezclavo, Mesclavo, Meslavo | Spanish reads *esclavo*, slave |
| Vibrazia | Reads like vibrator |
| Armonaro, Armonelo, Avazaro, Avazelo, Cadenalo, Encorelo, Iqaveo, Kadenaro, Lahnelia, Legatiro, Nawaleo, Nawaliva, Samaveo, Tarabano, Tarabeo, Tarabiro, Tarabiva, Tarabora, Watarivo | Over three syllables |
| Ngomara, Noghmano, Noghmeh, Naghmeno, Naghmesa, Naghmuro, Darbukra, Taqsimo | Hard to say in English, or too close to the plain word |
| Bassello, Basseno, Bassesa, Beatesa, Beatiza, Beatvana, Blendisa, Cuelesa, Cuezara, Dandavi, Dandesa, Dandiro, Deckesa, Drumesa, Drumisa, Fadelso, Fonduvo, Fuselvo, Haflanza, Haflesa, Hafleva, Haflisa, Haflisto, Haflito, Haflivo, Hafluno, Iqaleo, Iqaneo, Lahnari, Lahnato, Lahnavi, Lahnesa, Lahnesso, Lahneva, Lahnisa, Lahnoza, Lahnuva, Mawjeno, Mawjesa, Mawjeva, Mawjisa, Mawjito, Mawjuna, Raqsato, Raqsello, Raqseno, Raqsesa, Raqsino, Raqsita, Raqsuno, Ritmalo, Ritmanza, Sawtalo, Sawteno, Sawtesa, Sawteva, Sawtuno, Wasleno, Waslesa, Wasleto | Weaker variants of a stronger name, or sound unbranded; my judgement, not an availability result. **Not cleared.** |

### .com registered

Armonivo, Armoniza, Avazo, Avazora, Awtara, Bassaro, Bassivo, Bassora, Bassuno, Beatora, Beatova, Beatrova, Beatuno, Bitrana, Blendalo, Blendaro, Blendevo, Blendito, Blendivo, Blendora, Blendura, Blenvia, Blenzio, Cadenaro, Cadenora, Cadenvia, Cadenvo, Cadenzo, Cadiro, Cantaro, Cantavo, Cantelo, Cantiro, Cantiva, Cantivo, Cantora, Cratora, Crosano, Crossaro, Crossava, Crossiva, Cuanza, Cuelara, Cueliva, Cueniva, Cuenzo, Cuerio, Cuetara, Cuevano, Cuevra, Dabkelo, Dandaro, Dandavo, Dandelo, Dandiva, Dandora, Darbelo, Darbuka, Deckara, Deckaro, Deckelo, Deckiro, Deckiva, Deckivo, Deckora, Deckuna, Dekalo, Dekanto, Dekaro, Dekiva, Dekoria, Dropalo, Dropelo, Dropeno, Dropiro, Dropisa, Dropiva, Dropvera, Drumaro, Drumello, Drumelo, Drumora, Encoreo, Encorio, Encoriva, Enlaco, Enlavo, Enlaza, Enlazia, Enlazo, Fadelio, Fadeno, Fadenza, Fadera, Faderio, Fadesa, Fadiro, Fadiva, Fadivo, Fadoria, Fondaro, Fondelia, Fondelo, Fondia, Fondiva, Frasavo, Frasora, Frazio, Fusaro, Fusavo, Fusela, Fuseno, Fusesa, Fusiva, Fusoria, Fuzaro, Gomara, Groovana, Groovaro, Groovella, Grooveno, Grooveva, Groovira, Grovalo, Grovanza, Grovira, Iqalo, Iqaria, Iqaro, Iqasa, Iqavia, Iqavo, Iqelo, Iqeno, Iqesa, Kadenza, Kadenzo, Kadiro, Lahnora, Legaro, Legatio, Legatora, Legavo, Loopara, Loopavo, Loopelo, Loopira, Loopiro, Lupiva, Lupora, Maqalo, Maqamo, Maqaro, Maqiva, Mazilo, Mazira, Mazivo, Mazoria, Mescalo, Miscelia, Nabaro, Nabdora, Nabelo, Nabiva, Nabora, Naghara, Naghmeh, Navaleo, Navaro, Navazo, Navelia, Navora, Ondalo, Ondanza, Ondaro, Ondavo, Ondelio, Ondelo, Ondiro, Ondiva, Otavia, Otavo, Otolia, Otoria, Otovia, Otovo, Otozen, Oudano, Oudara, Oudaro, Oudiva, Oudora, Pulsano, Pulsaro, Pulsavo, Pulselo, Pulsiro, Pulsiva, Pulsora, Raksora, Ramavo, Ramazo, Ramiro, Rannara, Rannora, Remeza, Remezo, Remiva, Remivo, Remixo, Remizo, Ritmano, Ritmavo, Ritmelo, Ritmiro, Ritmora, Rubaro, Rubatio, Rubavo, Sadalo, Sadaro, Sadavo, Sadiva, Sahriva, Samalo, Samaro, Samavo, Samiva, Sawtara, Sazaro, Sazelo, Saziva, Sazora, Segara, Segovo, Seguaro, Segueo, Seguira, Seguvia, Seguvo, Setanza, Setavo, Setiro, Sonalia, Sonalo, Sonariq, Sonaro, Sonavio, Sonaza, Sonazo, Soniro, Sonivo, Spinalo, Spinara, Spinaro, Spinavo, Spinelo, Spiniva, Spinora, Spinvia, Taalora, Tablaro, Tablavo, Tabliva, Tablora, Tarabelo, Tarabesa, Tarabino, Tarabio, Tarabo, Tempalo, Tempara, Tempaso, Tempavo, Tempelio, Tempeno, Tempesa, Tempiro, Tempiva, Tempolia, Temporo, Tempuno, Tonalia, Tonalo, Tonara, Tonaro, Tonavo, Toneva, Toniro, Tonivo, Trackano, Trackaro, Trackelo, Trackiva, Tracklo, Trackora, Tracora, Transaro, Transiva, Transora, Travesa, Vibrano, Vibranza, Vibrazo, Vibrelo, Vibrora, Vinelo, Vinora, Vinyara, Vinylo, Vinyora, Waslano, Waslara, Wasleo, Wasliva, Waslo, Waslora, Wataro, Watiro, Wavano, Wavaro, Wavelo, Wavenza, Waveza, Wavira, Wavora, Zafano, Zaffano, Zaffaro, Zaffora.

In all, 576 names went through the .com check: 330 were registered and 246 had no record.

## Next step

1. Owner, or anyone in a normal browser: search the five names in the WIPO database, and sign in to check Threads and Facebook.
2. Native-speaker review in Arabic, French and Spanish.
3. Trademark lawyer. Recheck domains and handles immediately before buying; these results age quickly.
