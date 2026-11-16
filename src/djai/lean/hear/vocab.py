"""Our own vocabulary of short descriptions for music and DJ sets (DJAI-311).

Every entry is a key, a category and four to five phrasings written for this engine: instruments, voices, DJ techniques
and transitions, song parts, genres, production faults and a few plain test sounds. The phrasings of one entry are
embedded separately and averaged (``calib.Vocabulary``), because a single sentence is a fragile probe. Nothing is
taken from another project's list; the words were chosen for what a DJ or a producer would say about a track.

``validated`` means that at least one construction in ``probes`` or the CC0 kit labels the key, so ``calibfit`` could
measure precision for it. Everything else (genre, instruments inside a mix, voices, structure) is a hint: the model may
be right, nothing here proves it.
"""
from __future__ import annotations

from dataclasses import dataclass

# key: (category, "phrase|phrase|...")
_RAW: dict[str, tuple[str, str]] = {
    # ---- drums and percussion (one-shots and in a mix)
    "kick": ("drums", "a kick drum hit|a deep punchy bass drum|the thump of a kick drum sample|a single kick drum one-shot|four-on-the-floor kick drum"),
    "snare": ("drums", "a snare drum hit|a crisp snare crack|a single snare drum one-shot|the backbeat snare of a drum kit"),
    "clap": ("drums", "a hand clap sound|a single clap sample|a drum machine clap|people clapping their hands"),
    "hihat_closed": ("drums", "a closed hi-hat tick|a short tight hi-hat hit|a single closed hat one-shot|fast ticking hi-hats"),
    "hihat_open": ("drums", "an open hi-hat that rings out|a sizzling open hat hit|a single open hi-hat one-shot|a long hissing hi-hat"),
    "crash": ("drums", "a crash cymbal hit|a loud cymbal crash that rings|a single crash cymbal sample|a cymbal splash before a new section"),
    "ride": ("drums", "a ride cymbal ping pattern|a jazz ride cymbal|a steady ride cymbal|a bell-like ride cymbal"),
    "tom": ("drums", "a tom drum hit|a low floor tom|a tuned tom tom fill|a single tom drum one-shot"),
    "drum_fill": ("drums", "a drum fill on toms and snare|a fast drum roll leading into a new bar|a snare roll building up|a drummer playing a fill"),
    "breakbeat": ("drums", "a sampled breakbeat drum loop|a funky old school break|a chopped drum break|a dusty drum break from a record"),
    "shaker": ("percussion", "a shaker rattling|a maraca shake|a single shaker one-shot|a steady shaker rhythm"),
    "tambourine": ("percussion", "a tambourine shaking|a jingling tambourine|a tambourine on the offbeat|a single tambourine hit"),
    "cowbell": ("percussion", "a cowbell hit|a metallic cowbell pattern|a single cowbell one-shot|a clanking bell percussion"),
    "bongo": ("percussion", "a bongo drum hit|a pair of bongos played with the hands|a single bongo one-shot|bright hand drum slaps"),
    "conga": ("percussion", "a conga drum hit|a deep conga tone|a single conga one-shot|latin conga percussion"),
    "darbuka_dum": ("percussion", "a deep darbuka dum stroke|a low goblet drum hit|a single darbuka bass stroke|a resonant darbuka dum"),
    "darbuka_tak": ("percussion", "a sharp darbuka tak stroke|a high crisp goblet drum hit|a single darbuka rim stroke|a snappy darbuka tak"),
    "808_drums": ("drums", "a 808 drum machine pattern|a boomy 808 kick and sharp hats|a trap drum programming|a classic analogue drum machine beat"),
    # ---- bass
    "sub_bass": ("bass", "a deep sub bass tone|a long 808 sub bass note|a rumbling low sine bass|a heavy bass that shakes the speakers"),
    "synth_bass": ("bass", "a buzzing synthesizer bass line|a squelchy acid bass|a plucky synth bass riff|a rolling electronic bass line"),
    "bass_guitar": ("bass", "an electric bass guitar line|a funky slap bass|a warm picked bass guitar|a walking upright bass"),
    # ---- harmony and lead
    "piano": ("harmony", "a piano playing chords|an acoustic piano melody|a grand piano with a soft touch|a sampled piano loop"),
    "electric_piano": ("harmony", "an electric piano with a warm bell tone|a Rhodes style keyboard|a soulful electric piano chord progression|a mellow keyboard riff"),
    "organ": ("harmony", "a Hammond style organ|a church organ chord|a smooth organ pad under the beat|a gospel organ"),
    "acoustic_guitar": ("harmony", "a strummed acoustic guitar|fingerpicked nylon string guitar|an acoustic guitar riff|a flamenco guitar"),
    "electric_guitar": ("harmony", "an electric guitar riff|a clean funky electric guitar|a distorted rock guitar|a guitar solo with sustain"),
    "strings": ("harmony", "a string section playing a melody|sweeping orchestral strings|a violin line over the beat|cinematic strings"),
    "brass": ("harmony", "a brass section stab|trumpets playing a fanfare|a horn riff|a big band brass hit"),
    "saxophone": ("harmony", "a saxophone solo|a smooth sax melody|a raspy tenor saxophone|a saxophone riff"),
    "flute": ("harmony", "a flute melody|a breathy flute|a light airy flute line|a dancing flute loop"),
    "oud": ("harmony", "an oud plucked in an Arabic melody|a lute style string instrument|a middle eastern oud taqsim|a plucked oud riff"),
    "synth_pad": ("harmony", "a warm synthesizer pad|a lush evolving pad|a soft atmospheric synth chord|a wide ambient synth wash"),
    "synth_lead": ("lead", "a bright synthesizer lead melody|a screaming saw lead|a squealing synth hook|a catchy electronic lead line"),
    "arpeggio": ("lead", "a fast synth arpeggio|a sequenced arpeggiated pattern|a plucked arpeggio running up and down|a bubbling sequence of notes"),
    "bells_mallets": ("lead", "bells ringing a melody|a glockenspiel or music box tune|a marimba or vibraphone melody|a sparkling chime sound"),
    "horn_stab": ("lead", "a short orchestra hit stab|a sampled horn stab|a stab chord hit|a punchy chord stab"),
    "vinyl_crackle": ("texture", "vinyl crackle and dust|the pops and hiss of an old record|a needle on a worn vinyl record|lo-fi record noise"),
    # ---- voices
    "male_vocal": ("vocals", "a man singing|a deep male voice|a male lead vocal|a baritone singer"),
    "female_vocal": ("vocals", "a woman singing|a high female voice|a female lead vocal|a soprano singer"),
    "rap_vocal": ("vocals", "a rapper rapping fast verses|rhymed spoken word over a beat|a hip hop MC flow|an emcee rapping on a track"),
    "sung_hook": ("vocals", "a catchy sung chorus|a melodic sung hook|a singer holding a long note|a pop vocal chorus"),
    "backing_vocals": ("vocals", "stacked backing vocals|a choir singing harmonies|group vocals in harmony|layered background singers"),
    "vocal_chops": ("vocals", "chopped vocal samples|short pitched vocal chops|a stuttering vocal sample|a sliced vocal hook"),
    "speech": ("vocals", "a person talking|spoken words without music|an announcer speaking|a voice over"),
    "dj_shout": ("vocals", "a DJ shouting over the music|a hype man shouting|an MC calling out to the crowd|a radio style DJ drop"),
    "crowd": ("texture", "a crowd cheering|a club audience shouting|applause from a large audience|people singing along live"),
    # ---- DJ techniques
    "scratching": ("dj_technique", "a DJ scratching a record on turntables|fast turntable scratching with a fader|wicka wicka record scratch sounds|a scratch solo over a beat"),
    "scratch_baby": ("dj_technique", "slow baby scratches back and forth|a DJ pushing and pulling a record by hand|rhythmic forward and backward record scratches|a basic baby scratch"),
    "scratch_chirp": ("dj_technique", "chirp scratches with a sharp fader|short bird-like scratch chirps|crisp transformer style chops of a sample|a flare scratch with quick cuts"),
    "fader_cuts": ("dj_technique", "rapid on and off cuts of a sound|a sample chopped by a crossfader|a stuttering gate that cuts the sound on and off|transformer cuts"),
    "backspin": ("dj_technique", "a record backspin|a rewind sound as a record is spun backwards|a DJ spinning the record back to a stop|a fast reverse spin of the vinyl"),
    "tape_stop": ("dj_technique", "a tape stop slowing to a halt|the pitch dropping as a turntable powers down|a record slowing to a stop|a slowdown effect at the end of a phrase"),
    "echo_out": ("dj_technique", "an echo out where the sound repeats and fades|a delay tail ringing after the music stops|repeating echoes fading into silence|a feedback delay throw on the last beat"),
    "filter_sweep": ("dj_technique", "a filter sweep opening up|a resonant low pass filter sweeping upward|the music getting brighter as a filter opens|a DJ filter sweeping across the track"),
    "riser": ("dj_technique", "a rising noise sweep before the drop|a tension riser that builds upward|a white noise build up|an uplifter sweep"),
    "impact": ("dj_technique", "a big impact boom|a cinematic hit with a sub drop|a heavy thud at the start of a section|a downlifter with an impact"),
    "reverse_cymbal": ("dj_technique", "a reverse cymbal swell|a backwards cymbal building up|a reversed crash leading into the downbeat|a swelling reverse sound"),
    "airhorn_siren": ("dj_technique", "an air horn blast|a siren sound effect|a dancehall style horn effect|a police siren used as a DJ effect"),
    "loop_stutter": ("dj_technique", "a short slice repeating over and over|a stuttering loop of one beat|a repeated sample loop|a beat repeat effect"),
    "crossfade": ("dj_technique", "one song fading into another|a smooth blend of two tracks|two records mixed together during a transition|a long crossfade between songs"),
    "hard_cut": ("dj_technique", "an abrupt cut from one song to the next|the music stopping suddenly and a new track starting|a sudden swap of tracks on the beat|a quick cut mix"),
    "beat_match": ("dj_technique", "two tracks with beats playing in sync|overlapping drums of two songs in time|a layered mix of two drum loops|a blend of two songs at the same tempo"),
    "acapella_over_beat": ("dj_technique", "an acapella vocal over an instrumental|a rap vocal laid over another track's beat|a voice with no drums mixed over a beat|a vocal mashup"),
    # ---- structure of a track
    "drop": ("structure", "the drop where the bass and drums come back in|a heavy bass drop after a build up|the main groove hitting after a break|a big energy release with full beat"),
    "breakdown": ("structure", "a breakdown with the beat taken out|a sparse section with only pads and melody|the drums dropping out in a quiet section|a calm break before the build"),
    "build_up": ("structure", "a build up with rising tension|snare rolls speeding up before the drop|a section getting louder and denser|a tension building section"),
    "intro": ("structure", "a sparse intro with a few elements|the beginning of a track with a slow start|an intro with a pad and a simple beat|an introduction before the drums enter"),
    "outro": ("structure", "an outro with elements fading away|the ending of a track thinning out|a fade out at the end of a song|a long outro for mixing out"),
    "silence": ("structure", "silence with nothing playing|an almost silent room|a gap between two tracks|quiet with no music"),
    "a_cappella": ("structure", "an unaccompanied voice with no instruments|a solo singer a cappella|only vocals and no beat|a voice alone"),
    "instrumental": ("structure", "an instrumental track with no vocals|a beat without any singing|a purely instrumental groove|music without a singer"),
    "full_mix": ("structure", "a full dense mix with drums bass and vocals|a loud complete song|a fully produced track with every element|a busy mix playing at full energy"),
    # ---- genres (hints)
    "hip_hop": ("genre", "a hip hop track|an old school rap beat|a hip hop instrumental with a dusty sample|an east coast rap song"),
    "boom_bap": ("genre", "a boom bap beat with hard snare and swung drums|a nineties hip hop instrumental|a sampled jazz loop under heavy drums|a gritty golden era hip hop track"),
    "trap": ("genre", "a trap beat with rolling hi-hats and 808 bass|modern trap music|a dark trap instrumental|a hard trap banger"),
    "rnb": ("genre", "a smooth R and B song|a modern rnb groove|a slow jam with a soulful vocal|a sensual rnb track"),
    "pop": ("genre", "a polished pop song|a radio friendly pop track|an upbeat pop hit with a catchy chorus|a bright dance pop single"),
    "arabic_pop": ("genre", "an Arabic pop song|a middle eastern dance track with darbuka|a lebanese or egyptian pop song|a pop song with Arabic singing"),
    "house": ("genre", "a house music track|a four on the floor house groove|a deep house track with warm chords|a classic club house record"),
    "tech_house": ("genre", "a tech house groove with a rolling bassline|a minimal tech house track|a stripped down club track with percussion|a tech house beat for a warehouse"),
    "afro_house": ("genre", "an afro house track with african percussion|a tribal house groove|a deep afro house song with chants|an afro house dance track"),
    "amapiano": ("genre", "an amapiano track with log drum bass|a south african piano house groove|a smooth amapiano song|amapiano with shakers and a piano"),
    "afrobeats": ("genre", "an afrobeats song|a west african pop groove|a laid back afrobeats rhythm with a singer|a nigerian pop track"),
    "reggaeton": ("genre", "a reggaeton track with a dembow beat|a latin urban song|a reggaeton party song|a perreo rhythm"),
    "dancehall_reggae": ("genre", "a dancehall riddim|a reggae song with offbeat guitar|a jamaican dancehall track|a roots reggae groove"),
    "techno": ("genre", "a driving techno track|a dark industrial techno loop|a hypnotic techno beat|a hard warehouse techno track"),
    "drum_and_bass": ("genre", "a drum and bass track at high speed|a jungle break with a rolling bass|a liquid drum and bass tune|a fast breakbeat dnb track"),
    "dubstep": ("genre", "a dubstep track with a wobble bass|a heavy brostep drop|a half time bass music track|a growling bass drop"),
    "edm_festival": ("genre", "a festival edm anthem|a big room electronic dance track|a loud progressive house drop|an electro house banger"),
    "disco_funk": ("genre", "a disco track with strings and a bassline|a funk groove with a tight rhythm section|a boogie dance record|a seventies disco song"),
    "rock": ("genre", "a rock song with distorted guitars|a loud rock band|a live sounding rock track|a guitar driven rock song"),
    "metal": ("genre", "a heavy metal song|fast double kick drums and screaming|a metal riff with palm muted guitars|a loud aggressive metal track"),
    "jazz": ("genre", "a jazz combo|an improvised jazz tune|a swinging jazz piece with a walking bass|a smooth jazz recording"),
    "classical": ("genre", "a classical orchestral piece|a symphony orchestra playing|a piano sonata|a baroque chamber work"),
    "lofi": ("genre", "a lo-fi chill beat|a dusty relaxed study beat|a mellow lo-fi hip hop loop|a warm tape saturated instrumental"),
    "ambient": ("genre", "an ambient soundscape|a slow evolving drone|a calm atmospheric piece without drums|a floating spacious texture"),
    "latin": ("genre", "a salsa or latin dance song|a bachata guitar groove|a merengue party tune|a latin rhythm with brass"),
    "country_folk": ("genre", "a country song with a twangy guitar|a folk singer with an acoustic guitar|a bluegrass tune|a country ballad"),
    "soul_gospel": ("genre", "a soul song with a powerful voice|a gospel choir|a motown style groove|a church style soul vocal"),
    # ---- character of the performance or the sound
    "high_energy": ("character", "a high energy track that makes you want to dance|a driving fast and loud groove|an intense peak time track|an exciting party tune"),
    "chill": ("character", "a calm relaxed track|a laid back mellow groove|a soft gentle song to unwind to|a slow and chilled piece"),
    "dark": ("character", "a dark brooding track|an ominous minor key piece|a menacing low drone with a slow beat|a tense and gloomy track"),
    "happy": ("character", "a happy bright tune|a cheerful major key song|a joyful uplifting track|a sunny feel good groove"),
    "live_recording": ("character", "a live concert recording with a crowd|a band recorded on stage|a performance with room ambience|a recording with audience noise"),
    "polished_master": ("character", "a clean professional studio mix and master|a polished commercial release|a well balanced wide mix|a radio ready modern production"),
    "lo_fi_demo": ("character", "a rough lo-fi demo recording|a crude homemade recording|a cheap sounding amateur mix|a low quality bedroom production"),
    # ---- production faults (hints for the producer, not for the "sounds like" line)
    "clipping": ("fault", "harsh digital clipping distortion|a track pushed so loud that the peaks are squashed flat|a crackly overdriven master|distorted peaks from hard clipping"),
    "over_compressed": ("fault", "an over compressed flat loud master with no dynamics|a squashed lifeless mix|brickwall limiting that crushes the drums|a fatiguing loud and flat track"),
    "muddy_low_mids": ("fault", "a muddy boxy mix with too much low mid energy|a woolly cloudy sound with no clarity|a congested mix where the bass and guitars smear together|a boomy unclear mix"),
    "thin_no_bass": ("fault", "a thin sound with no bass|a weak mix missing its low end|a tinny track without body|a small sounding mix lacking weight"),
    "harsh_highs": ("fault", "a harsh piercing top end|a shrill fatiguing treble|an ear piercing bright mix|sharp sibilant hiss in the highs"),
    "dull_muffled": ("fault", "a dull muffled sound with no high frequencies|a track as if heard through a wall|a lifeless sound with the top cut off|a muted dark recording with no air"),
    "pumping": ("fault", "an audible pumping compressor ducking the whole mix on every beat|sidechain pumping that breathes in and out|the level dipping with each kick|a mix that gasps with the beat"),
    "watery_artefacts": ("fault", "watery warbling separation artefacts|a gargled underwater sounding voice|musical noise from a stem separation|a phasey smeared sound with chirpy bubbles"),
    "phasey_comb": ("fault", "a hollow phasey sound with comb filtering|a swirling flanged smear|a thin out of phase sound that cancels in mono|a hollow nasal tone from phase problems"),
    "noisy_hiss": ("fault", "constant background hiss|a noisy recording with tape hiss|a loud noise floor under the music|static noise running through the track"),
    "mains_hum": ("fault", "a low electrical hum|a steady mains buzz|a constant 50 hertz hum under the audio|ground loop buzz"),
    "lossy_codec": ("fault", "a low bitrate mp3 with swishy artefacts|a heavily compressed sounding file with a cut off top end|digital codec warble and birdies|a file ripped at poor quality"),
    "boomy_sub": ("fault", "an uncontrolled booming sub bass|a bass that overwhelms the track|a muddy rumble in the low end|bloated sub frequencies"),
    "mono_narrow": ("fault", "a narrow mono sounding mix|everything stuck in the centre|a flat mix with no stereo width|a cramped one speaker sound"),
    "reverb_wash": ("fault", "too much reverb washing out the mix|a distant drenched sound in a big room|a blurry mix with a long tail on everything|a cavernous echoing mix"),
    # ---- plain test sounds
    "sine_tone": ("texture", "a pure sine wave tone|a steady beep|a test tone at one pitch|a single flute-like whistle tone"),
    "sine_tone_low": ("texture", "a very low sine wave hum|a deep pure bass tone|a low test tone|a smooth sub frequency sine"),
    "white_noise": ("texture", "white noise hiss|a static noise like an untuned radio|steady broadband noise|a rushing noise"),
    "clicks": ("texture", "a train of clicks|a metronome ticking|regular short clicks|a repeating ticking sound"),
}

# category names that do not describe what a sound is: they are left out of the "sounds most like" line
NOT_CONTENT = ("fault",)
# hints: nobody has measured these here (no labelled audio): genre, voices, instruments inside a mix, structure, character
HINT_CATEGORIES = ("genre", "vocals", "harmony", "lead", "bass", "character", "structure")


@dataclass(frozen=True)
class Entry:
    key: str
    category: str
    phrasings: tuple[str, ...]


ENTRIES: tuple[Entry, ...] = tuple(Entry(k, c, tuple(p.split("|"))) for k, (c, p) in _RAW.items())
KEYS = tuple(e.key for e in ENTRIES)
BY_KEY = {e.key: e for e in ENTRIES}

# keys with labelled audio (constructed probes, CC0 kit samples, plain signals, the freestyle reference)
VALIDATED_KEYS = frozenset({
    "kick", "snare", "clap", "hihat_closed", "hihat_open", "crash", "tom", "shaker", "bongo", "conga", "darbuka_dum",
    "darbuka_tak", "scratching", "filter_sweep", "echo_out", "riser", "backspin", "fader_cuts", "loop_stutter",
    "impact", "crossfade", "clipping", "muddy_low_mids", "thin_no_bass", "harsh_highs", "dull_muffled", "pumping",
    "watery_artefacts", "sine_tone", "sine_tone_low", "white_noise", "clicks"})

# descriptions of single struck sounds: validated on one-shot samples, so on a clip longer than a few seconds (a mix, where
# a hat is always somewhere) they are shown as hints, not as what the clip "reads as"
ONE_SHOT_KEYS = frozenset({"kick", "snare", "clap", "hihat_closed", "hihat_open", "crash", "ride", "tom", "shaker",
                           "tambourine", "cowbell", "bongo", "conga", "darbuka_dum", "darbuka_tak"})
ONE_SHOT_MAX_S = 3.0

# related keys that count as right in the lenient reading (a snare for a clap, a closed hat for an open hat)
FAMILY = {"kick": "kick", "snare": "snare_clap", "clap": "snare_clap", "hihat_closed": "hats", "hihat_open": "hats",
          "tom": "tom", "crash": "cymbal", "ride": "cymbal", "shaker": "shake", "tambourine": "shake",
          "bongo": "hand_drum", "conga": "hand_drum", "darbuka_dum": "hand_drum", "darbuka_tak": "hand_drum",
          "scratching": "scratch", "scratch_baby": "scratch", "scratch_chirp": "scratch", "fader_cuts": "scratch",
          "sine_tone": "tone", "sine_tone_low": "tone"}


def validated(key: str) -> bool:
    return key in VALIDATED_KEYS


def check() -> None:
    """Raise when the vocabulary is malformed (duplicate phrasings, too few phrasings, unknown validated keys)."""
    seen: set[str] = set()
    for e in ENTRIES:
        if not 4 <= len(e.phrasings) <= 6:
            raise ValueError(f"{e.key}: four to six phrasings expected, got {len(e.phrasings)}")
        for p in e.phrasings:
            if p in seen:
                raise ValueError(f"duplicate phrasing: {p}")
            seen.add(p)
    unknown = VALIDATED_KEYS - set(KEYS)
    if unknown:
        raise ValueError(f"validated keys not in the vocabulary: {sorted(unknown)}")
