"""What to do so that a drop's lead stands over the drums (the lead's rules of 1 and 2 January 2027): read above 500 Hz on
both channels, as the checks read it (``standards.lead_role``, the louder of the lead tracks and the singer). At least 3 dB
over, and no more than 10. Only what is wrong is taken away: a short lead is raised to the near edge, 3, and a loud one is
lowered to the near edge, 10, each with ``MARGIN_DB`` for the error of the estimate. Under 3:

1. level: up to 2 dB out of the drums and chords where they cover the lead at its strongest band between 1 and 4 kHz,
   then the lead up, at most 4 dB on top of the level the score has;
2. where a recorded take leads: its own upper band as a second layer, and a pad under it (``doubling.band``, the synth
   builder's cure; no note can clash, the layer is the recording);
3. a partner instrument with the same notes: where no take leads, or where the take's notes are sure and 1 and 2 were not
   enough. Never with notes that are unsure: that is a wrong-note risk.

A thin lead (less than a quarter of its power above 500 Hz) gets 2 (or, with no take, 3) before 1. The take itself stays
as it is. The partner is chosen by what suits the song first (one the score already plays, then ``instrument_fit``'s
order), and only then by whether it does the job; it adds 1.5 to 5 dB and is a track of its own in the drop. Nothing is
raised or added where the singer sings. A drop the singer leads is left alone. Still under 3 after all of it: an open
fault.

A lead with notes that stays short takes another sound instead: the lead sounds that would reach 3 on these notes are
named (``cards``) and the first is taken. A lead more than 10 dB over the drums is brought down to 10, at most 12 dB
(the drums are the energy), unless the style's rules say ``lead_alone``. Loudness of parts is read on both channels
(``standards.part_power``).

The limiter is judged after: ``settle`` renders again and keeps the change when the limiter takes no more than before or
no more than 5.0 dB, whichever is larger; else it is undone and says why. The order for whoever calls it: drum peaks
first, the lead second, loudness last.

``lead_level`` answers for one drop from its parts (each track's audio before the buses); ``for_render`` for every drop of
a render; ``apply`` writes an answer into a score; ``settle`` does all of it. The second instrument is rendered and
measured before it is offered; the rest is figured by filtering and scaling the parts, and the render after is the proof.
Nothing here says how it sounds."""
from __future__ import annotations

import copy

import numpy as np
from scipy.signal import sosfilt

from ..daw.devices import rbj
from . import doubling, engineer, gate, instrument_fit, sound_registry, standards, styles, tone_sets
from .render_mix import loudness

RATE = 44_100
MARGIN_DB = 0.2                        # past the near edge, for the estimate's error against the render
WANT_DB = 3.0 + MARGIN_DB              # the floor is the standard's 3 dB
CUT_STEPS_DB = (0.5, 1.0, 1.5, 2.0)
RAISE_MOST_DB, LOWER_MOST_DB = 4.0, 12.0        # on top of the level the score has, in this drop
CARD_ROOM_DB = 0.5                     # another sound is named only where it would stand this much over the floor
MADE_CARDS = ("synth.", "lead.", "pluck.", "stab.")
DOUBLE_DB = (1.5, 5.0)                 # what a second instrument may add to the lead
THIN_DB = -6.0                         # a lead with less of its power above 500 Hz than this is thin
SINGS_DB = 12.0                        # the singer sings in a drop where the voice is no more than this under the lead
TRIED = 3                              # second instruments heard alone before the most suiting one is taken anyway
TONE_STEP_DB, TONE_FALLS = 1.0, 1.0    # past the aim the band goes on only while each dB more takes this off the tone figure
AT_CAP = "the limiter was at the cap before I came: lower what drives it (the drum peaks), then run lead_level again"
CENTRES = (1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0)
BELL_Q = 1.0
COVER_DB = 10.0               # a track covers the lead where it is no more than this under it in the bell's band
VOICE_PARTS = ("voice", "lead", "backing")
DOUBLE = "lead double"


def _role(track: dict) -> str:
    """The role the score gives the track, else its sound's."""
    if "role" in track:
        return track["role"]
    if "part" in track:
        return "voice" if track["part"] in VOICE_PARTS else "song"
    known = sound_registry.sounds().get(track.get("sound", ""))
    return known.role if known else "texture"


def _group(track: dict) -> str:
    """"voice", "lead", "drums", "bass", "chords" or "rest"."""
    part = track.get("part")
    if part in VOICE_PARTS:
        return "voice"
    role = standards.lead_role(track, _role(track))
    if role == "lead":
        return "lead"
    if role in standards.GROUPS["drums"] or part == "drums":
        return "drums"
    if role == "bass" or part == "bass":
        return "bass"
    return "chords" if role == "chords" else "rest"


def _both(x: np.ndarray) -> np.ndarray:
    """``(frames, 2)``: both channels are read, never their sum."""
    x = np.asarray(x, np.float64)
    return x if x.ndim == 2 else np.repeat(x[:, None], 2, 1)


def _above(x: np.ndarray, rate: int) -> float:
    return standards.part_power(x, rate)


def _band_power(x: np.ndarray, rate: int, low: float, high: float) -> float:
    power = np.mean(np.abs(np.fft.rfft(x, axis=0)) ** 2, axis=1)
    hz = np.fft.rfftfreq(len(x), 1 / rate)
    return float(power[(hz >= low) & (hz < high)].sum()) / max(len(x), 1) ** 2


def _db(a: float, b: float) -> float:
    return float(10 * np.log10(max(a, 1e-20) / max(b, 1e-20)))


def _level_now(track: dict, bar: float) -> float:
    """The track's level in the drop that starts at ``bar``, dB: its own and what a level move holds there."""
    held = 0.0
    for point in (track.get("moves") or {}).get("level") or []:
        if point[0] <= bar:
            held = float(point[1])
    return float(track.get("level", 0.0)) + held


def _notes(score: dict, lead: list[dict], plays: list[dict], material) -> list[tuple[float, float]]:
    """``(MIDI, length in sixteenths)`` of what is played: the written or read notes, for a take the song's figure."""
    from .render_parts import Clock, notes_of       # the renderer's own reading of a play
    from .score import midi

    if any("under" in p for p in plays):
        return [(midi(n[3]), float(n[2])) for n in (getattr(material, "figure", None) or {}).get("raw") or []]
    clock = Clock(float(score.get("bpm") or 124.0), RATE)
    sixteenth = 15.0 / float(score.get("bpm") or 124.0)
    track = next((t for t in lead if "sound" in t), None)
    if track is None:
        return []
    got = notes_of(dict(track, play=plays), sound_registry.sounds().get(track["sound"]), score, material, clock)
    return [(n.pitch, n.length / sixteenth) for n in got]


def cards(score: dict, track: dict, drop: dict, material, share: float) -> list[dict]:
    """``[{"sound", "share_db"}]``: what each lead sound would reach on the notes this track plays in the drop, where
    its own stands at ``share``. Each is played alone on those notes; since the renderer evens every track's loudness, what
    counts is how much of a sound's loudness lies over 500 Hz, set against the track's own: an estimate, which the render
    after is the proof of. Looked at: our own made leads, and the
    recorded instruments that suit the song (``instrument_fit``) or are the usual ones. Ordered: the lead's own family
    (made or recorded) first, then what the chooser offers for this song, then by how far over they would stand."""
    from .drop_leads import RECORDED
    from .render_parts import Clock, notes_of

    known = sound_registry.sounds()
    mine = known.get(track.get("sound", ""))
    if mine is None:
        return []
    plays = []
    for p in track.get("play") or []:
        a, b = max(p.get("from", drop["from"]), drop["from"]), min(p.get("to", drop["to"]), drop["to"])
        if b > a and "under" not in p:
            plays.append(dict(p, **{"from": a, "to": b}))
    notes = notes_of(dict(track, play=plays), mine, score, material, Clock(float(score.get("bpm") or 124.0), RATE))[:64]
    if not notes:
        return []
    events = [sound_registry.Event((n.start - notes[0].start) / RATE, n.length, n.pitch, n.velocity, k) for k, n in enumerate(notes)]
    low, high = min(n.pitch for n in notes), max(n.pitch for n in notes)
    def lies_over(x: np.ndarray) -> float | None:              # power over 500 Hz at equal loudness, dB
        x = _both(x)
        loud = loudness(x, RATE)
        return None if loud is None else _db(_above(x, RATE), 1.0) - loud

    own = lies_over(mine.make(events, RATE, mine.values(track.get("values"))))
    if own is None:
        return []
    made = mine.licence == "own synth"
    suiting = [c["sound"] for c in instrument_fit.best(material)] if material is not None else []
    names = [n for n, s in known.items() if s.licence == "own synth" and n.startswith(MADE_CARDS)]
    names += [n for n in (*suiting, *RECORDED) if n in known]
    out = []
    for name in sorted(set(names) - {mine.name}):
        sound = known[name]
        if sound.kind != "notes" or sound.role != "lead" or not sound.ready() or sound.low > low or sound.high < high \
                or sound_registry.unfit(sound, sound_registry.DROP_LEAD, track.get("strip")):
            continue
        got = lies_over(sound.make(events, RATE, sound.values()))
        if got is None:
            continue
        out.append({"sound": name, "share_db": round(share + got - own, 1)})
    pick = _made_pick(score, material)[0] if material is not None else None
    return sorted(out, key=lambda c: ((known[c["sound"]].licence == "own synth") != made, c["sound"] != pick,
                                      c["sound"] not in suiting, -c["share_db"]))


def _picked(score: dict, material) -> tuple[dict, object]:
    """``(tone_sets.choose, its card)`` for this song and style: which made lead and pad this song gets, so that two songs
    do not get the same ones; ``({}, None)`` where it cannot be asked."""
    try:
        card = tone_sets.card(material)
        return tone_sets.choose(score.get("style"), card), card
    except (AttributeError, KeyError, TypeError, ValueError):
        return {}, None


def _made_pick(score: dict, material) -> tuple[str | None, object]:
    """The chooser's lead, where it is a made sound: recordings keep ``instrument_fit``'s order."""
    got, card = _picked(score, material)
    sound = sound_registry.sounds().get(got.get("lead") or "")
    return (sound.name, card) if sound is not None and sound.licence == "own synth" and sound.ready() else (None, card)


def _stands_alone(score: dict) -> bool:
    """Whether the style's rules say its lead stands alone on purpose."""
    try:
        return bool(styles.style(score["style"], score.get("variant")).rules.get("lead_alone"))
    except (KeyError, ValueError):
        return False


def _partners(score: dict, lead: list[dict], drop: dict, material) -> list[dict]:
    """Second voices for the lead tracks of this drop, each a track of its own, in the order to try: the recorded
    instruments that suit the song (what the score already plays elsewhere first, then the chooser's order), and the synth
    builder's made doubles (``doubling.made``), which come first where every lead is a made sound. A take of the song's
    melody gets its partner under it; a lead with notes gets the same notes. An imitation takes no instrument's name."""
    if material is None:
        return []
    known = sound_registry.sounds()
    used = {t.get("sound") for t in lead}
    chosen = {t.get("sound") for t in score.get("tracks") or [] if t.get("play")} - used
    offered = [c for c in instrument_fit.best(material) if c["sound"] not in used]
    first, end = drop["from"], drop["to"]
    notes = []
    for p in (p for t in lead if "sound" in t for p in t.get("play") or [] if "under" not in p):
        a, b = max(p.get("from", first), first), min(p.get("to", end), end)
        if b > a and "take" not in p:
            notes.append(dict(p, **{"from": a, "to": b}))
    taken = any(t.get("part") in ("melody", "music") for t in lead)

    def track(sound: str, values: dict, plays: list) -> dict:
        return {"name": f"{DOUBLE} {drop.get('name') or first}", "sound": sound, "role": "lead", "values": dict(values), "play": plays}

    real = []
    for found in sorted(offered, key=lambda c: c["sound"] not in chosen):
        plays = notes or ([dict(found["play"], **{"from": first, "to": end})] if taken else [])
        if plays:
            real.append(track(found["sound"], found.get("values") or {}, plays))
    figure = getattr(material, "figure", None) or {}
    plays = notes or ([{"under": "melody", "song": list(figure["take"]), "from": first, "to": end}]
                      if taken and figure.get("take") else [])
    made = []
    if plays:
        try:
            choices = doubling.made(score.get("style"), _notes(score, lead, plays, material))
        except (AttributeError, KeyError, ValueError):       # nothing readable to play
            choices = []
        pick, card = _made_pick(score, material)
        if pick and choices:
            sound = known[pick]
            octave = instrument_fit.octave_for(card.low, card.high, sound.low, sound.high) if card.low is not None else None
            choices = [{"sound": pick, "values": {}, "octave": octave or 0}, *(c for c in choices if c["sound"] != pick)]
        made = [track(c["sound"], c["values"], [doubling.raised(p, c["octave"]) for p in plays])
                for c in choices if c["sound"] not in used]
    all_made = all("sound" in t and getattr(known.get(t["sound"]), "licence", None) == "own synth" for t in lead)
    return made + real if all_made else real + made


def _band_layers(score: dict, take: dict, drop: dict, pad: str | None = None) -> list[dict]:
    """The take's upper band and the pad under it (``doubling.band``) for the takes that start in this drop; [] for none."""
    first, end = drop["from"], drop["to"]
    plays = []
    for p in (p for p in take.get("play") or [] if "take" in p):             # what of each take sounds inside the drop
        (a, b), at, stretch = p["take"], p.get("at", 0), p.get("stretch", 1)
        lo, hi = max(at, first), min(at + (b - a) * stretch, end)
        if hi > lo:
            whole = lambda x: int(x) if x == int(x) else round(x, 4)
            plays.append(dict(p, take=[whole(a + (lo - at) / stretch), whole(a + (hi - at) / stretch)], at=whole(lo)))
    if not plays:
        return []
    alone = score | {"tracks": [take | {"play": plays}]}
    out, called = [], str(drop.get("name") or first)
    pad = pad if pad in sound_registry.sounds() and sound_registry.sounds()[pad].ready() else doubling.PAD
    for layer in doubling.band(alone, take["name"], pad=pad)["tracks"][1:]:
        if "notes" in (layer["play"][0] if layer["play"] else {}):                    # the pad: inside the drop only
            layer["play"] = [p | {"to": min(p["to"], end)} for p in layer["play"] if first <= p["from"] < end]
        out.append(layer | {"name": f"{layer['name']} {called}"})
    return out


def _tone(mix: np.ndarray) -> float | None:
    """The gate's ``third_octaves`` (dB outside the releases) of a drop's tracks summed, before buses and master."""
    figures = gate.loud_figures(_both(mix).astype(np.float32))                   # the sum is both channels already
    return None if figures is None else float(figures["thirds_out"])


def _band_gain(share, tone) -> tuple[float, str]:
    """``(dB against the synth builder's level, why there)`` for the band double. ``share(g)``: the lead over the drums with
    it at ``g``; ``tone(g)``: the tone figure there, or None."""
    if share(0.0) <= WANT_DB + 0.1:
        return 0.0, "at the synth builder's level"
    low, high = -40.0, 0.0
    for _ in range(30):                                       # where it stands at the aim
        middle = (low + high) / 2
        low, high = (low, middle) if share(middle) > WANT_DB else (middle, high)
    gain, had = round(low, 1), tone(low)
    while had is not None and gain < 0:
        further = min(gain + TONE_STEP_DB, 0.0)
        now = tone(further)
        if had - now < TONE_FALLS * (further - gain) / TONE_STEP_DB:
            break
        gain, had = round(further, 1), now
    if share(gain) <= WANT_DB + 0.15:
        return gain, "stopped at the aim"
    return gain, f"past the aim while the tone figure still fell by {TONE_FALLS:g} dB a step, to {had:.1f}"


def _sure(material) -> bool:
    return (getattr(material, "figure", None) or {}).get("state") == "sure"


def heard_many(score: dict, tracks: list, material, drop: dict) -> dict:
    """``{track name: its audio before the buses}`` over the drop's bars, with only ``tracks`` playing, in one render: a
    track's own audio does not depend on the others beside it (but for a duck or a key it names). Nothing is mastered
    (the renderer's search for loudness is most of its time and changes no track) and nothing is sent to the returns."""
    from .render import render          # the renderer imports much; only a trial needs it here

    alone = {k: v for k, v in score.items() if k not in ("tracks", "buses", "fx", "master")} | {"tracks": [t | {"sends": {}} for t in tracks]}
    got = render(alone, material, (drop["from"], drop["to"]), tracks_only=True)       # no bus, return or master is run
    return {t["name"]: got.tracks[t["name"]][got.at(drop["from"]):got.at(drop["to"])] for t in tracks}


def _play_alone(score: dict, track: dict, material, drop: dict) -> np.ndarray:
    """What ``track`` alone sounds like in this drop: rendered without everything else."""
    one = {k: v for k, v in track.items() if k != "duck"}                             # no kick there to duck under
    return heard_many(score, [one], material, drop)[track["name"]]


def lead_level(score: dict, parts: dict, rate: int, drop: dict, material=None, *, play_alone=None,
               aim: float | None = None) -> dict:
    """``{"drop", "from", "to", "leader", "share_db", "want_db", "moves", "after_db", "thin", "fault", "double", "unsure",
    "steps", "say"}`` for one drop. ``steps``: ``[{"step": "level"|"band"|"partner", "share_db"}]`` in the order taken; every
    move names its step. ``parts``: ``{track name: its audio in this drop, before the buses}``. ``moves``: ``{"track", "bell":
    {"hz", "db", "q"}}``, ``{"track", "level_db"}`` (added in this drop) and ``{"add": track}`` (the second instrument,
    also named in ``double``). ``play_alone(track)``: a second instrument's audio in the drop (rendered when not given).
    ``aim``: where the lead is to be put where that is over the floor: it is raised that far, and under the floor only are
    drums cut or anything added."""
    name, first, end = str(drop.get("name") or drop.get("kind")), drop["from"], drop["to"]
    top = WANT_DB if aim is None else max(aim, WANT_DB)
    tracks = {t["name"]: t for t in score.get("tracks") or [] if t["name"] in parts}
    groups: dict = {}
    for track_name, track in tracks.items():
        x = _both(parts[track_name])
        if np.any(np.abs(x) > 1e-5):                       # a track that is silent here is no part of this drop
            groups.setdefault(_group(track), {})[track_name] = x
    answer = {"drop": name, "from": first, "to": end, "leader": None, "share_db": None, "want_db": top, "moves": [],
              "after_db": None, "thin": False, "fault": False, "double": None, "unsure": False, "steps": [], "say": ""}
    sums = {g: sum(found.values()) for g, found in groups.items()}
    power = {g: _above(x, rate) for g, x in sums.items()}
    marked = [g for g in ("lead", "voice") if power.get(g, 0) > 1e-9]
    if not marked:
        return answer | {"say": f"{name}: no lead in this drop: nothing to do."}
    leader = max(marked, key=power.get)
    answer["leader"] = leader
    if power.get("drums", 0) <= 1e-9:
        return answer | {"say": f"{name}: no drums, nothing to stand over."}
    share = _db(power[leader], power["drums"])
    answer["share_db"] = answer["after_db"] = round(share, 1)
    if leader == "voice":
        return answer | {"say": f"{name}: the singer leads: left alone."}
    low, high = standards.standard("lead_over_drums")["low"], standards.standard("lead_over_drums")["high"]
    if share > high + 0.05 and not _stands_alone(score):           # the drums are the energy: the lead comes down
        down = round(min(share - (high - MARGIN_DB), LOWER_MOST_DB), 1)
        answer["moves"] = [{"step": "level", "track": n, "level_db": -down} for n in groups["lead"]]
        answer["after_db"] = round(share - down, 1)
        answer["steps"] = [{"step": "level", "share_db": answer["after_db"]}]
        return answer | {"say": f"{name}: the lead stood {share:+.1f} dB over the drums, and the drums are the energy: "
                                f"brought down {down:g} dB to {share - down:+.1f}."}
    voice = power.get("voice", 0)
    held_back = "the singer sings here" if voice > power["lead"] * 10 ** (-SINGS_DB / 10) else None
    enough = low if aim is None or held_back else top                    # under this the lead is turned up
    if share >= enough - 0.05:
        return answer | {"say": f"{name}: the lead stands {share:+.1f} dB over the drums: nothing to do."
                                + (f" The style's rules let it stand alone above {high:g} dB." if share > high else "")}
    lead = dict(groups["lead"])
    total = sums["lead"]
    drums = dict(groups.get("drums", {}))
    said = []

    takes = [n for n in lead if tracks[n].get("part") in ("melody", "music")]
    answer["unsure"] = bool(takes) and not _sure(material)
    of_all = _db(power["lead"], float(np.mean(total ** 2)))
    answer["thin"] = of_all < THIN_DB
    layers: list = []                     # what came in beside the lead tracks
    now, levelled, asked = share, False, False

    def sound() -> np.ndarray:
        return sum(lead.values()) + sum(layers) if layers else sum(lead.values())

    def measure() -> float:
        return _db(_above(sound(), rate), _above(sum(drums.values()), rate))

    def heard(track: dict) -> np.ndarray:
        x = _both((play_alone or (lambda one: _play_alone(score, one, material, drop)))(track))[:len(total)]
        return np.pad(x, ((0, len(total) - len(x)), (0, 0)))

    def took(step: str, before: float, words: str) -> None:
        nonlocal now
        now = measure()
        answer["steps"].append({"step": step, "share_db": round(now, 1)})
        said.append(f"{step}: {words} ({before:+.1f} to {now:+.1f} dB)")

    def level(up_too: bool = True) -> None:                # 1: what covers the lead gives way, then the lead comes up
        nonlocal drums, now, levelled
        levelled, before, words = True, now, []
        centre = max(CENTRES, key=lambda c: _band_power(total, rate, c * 2 ** (-1 / 6), c * 2 ** (1 / 6)))
        band = (centre / 2 ** 0.5, centre * 2 ** 0.5)
        mine = _band_power(total, rate, *band)
        covers = [n for g in ("drums", "chords") for n, x in groups.get(g, {}).items()
                  if mine > 0 and _db(_band_power(x, rate, *band), mine) > -COVER_DB]
        if covers and (aim is None or now < low - 0.05):
            for depth in CUT_STEPS_DB:
                bell = rbj("bell", centre, BELL_Q, -depth, rate)[None]
                cut = {n: sosfilt(bell, x, axis=0) if n in covers else x for n, x in groups.get("drums", {}).items()}
                if _db(_above(sound(), rate), _above(sum(cut.values()), rate)) >= WANT_DB:
                    break
            drums = cut
            answer["moves"] += [{"step": "level", "track": n, "bell": {"hz": centre, "db": -depth, "q": BELL_Q}} for n in covers]
            words.append(f"{depth:g} dB out of {', '.join(covers)} at {centre:g} Hz")
        now = measure()
        if up_too and now < (low if aim is None else top - 0.05) and (want := top - now) > 0:
            for n in lead:
                held = _level_now(tracks[n], first) - float(tracks[n].get("level", 0.0))
                up = round(float(np.ceil(min(want, max(RAISE_MOST_DB - held, 0.0)) * 10 - 1e-9) / 10), 1)
                if up > 0:
                    lead[n] = lead[n] * 10 ** (up / 20)
                    answer["moves"].append({"step": "level", "track": n, "level_db": up})
                    words.append(f"{n} {up:+g} dB")
        if words:
            took("level", before, ", ".join(words))

    def band_double() -> bool:                              # 2: the take's own upper band, and a pad under it
        take = max(takes, key=lambda n: _above(lead[n], rate))
        added = _band_layers(score, tracks[take], drop, _picked(score, material)[0].get("pad"))
        if not added:
            return False
        before = now
        audio = [(layer, heard(layer)) for layer in added]
        band = sum(x for layer, x in audio if "part" in layer)
        pad = sum((x for layer, x in audio if "part" not in layer), np.zeros_like(total))
        rest = sum((x for g, found in groups.items() if g not in ("lead", "drums") for x in found.values()), np.zeros_like(total))
        under = rest + sum(drums.values()) + pad
        drum_power = _above(sum(drums.values()), rate)
        gain, why = _band_gain(lambda g: _db(_above(sound() + band * 10 ** (g / 20), rate), drum_power),
                               lambda g: _tone(under + sound() + band * 10 ** (g / 20)))
        for layer, x in audio:
            if "part" in layer:                             # the pad is chords, no lead, and stays as it is
                layer = layer | {"level": round(layer["level"] + gain, 1)}
                layers.append(x * 10 ** (gain / 20))
            answer["moves"].append({"step": "band", "add": layer})
        answer["double"] = "band"
        took("band", before, f"the upper band of {take} beside it, a pad under it; {why}")
        return True

    def partner() -> None:                                  # 3: a second instrument with the same notes
        nonlocal asked
        if asked:
            return
        asked = True
        ours, tried = _above(sum(lead.values()), rate), []
        for track in _partners(score, [tracks[n] for n in lead], drop, material)[:TRIED]:
            x = heard(track)
            if (theirs := _above(x, rate)) <= 1e-12:
                continue
            adds = float(np.clip(WANT_DB - now, *DOUBLE_DB))
            lift = round(float(np.clip(10 * np.log10(ours * (10 ** (adds / 10) - 1) / theirs), -40, 12)), 1)
            x = x * 10 ** (lift / 20)
            tried.append((_db(_above(sound() + x, rate), _above(sum(drums.values()), rate)), track | {"level": lift}, x))
            if tried[-1][0] >= low:
                break
        if not tried:
            said.append("the chooser offers no second instrument")
            return
        before = now
        _, track, x = next((found for found in tried if found[0] >= low), tried[0])
        layers.append(x)
        answer["moves"].append({"step": "partner", "add": track})
        answer["double"] = track["sound"]
        if not instrument_fit.language(material) and not track["sound"].startswith(("synth.", "lead.")):
            said.append(instrument_fit.NOT_KNOWN)
        kind = "made by computer" if sound_registry.sounds()[track["sound"]].licence == "own synth" else "a recording"
        took("partner", before, f"{track['sound']} ({kind}) plays with the lead")

    def swap() -> None:                                     # the next card that would reach it
        nonlocal now
        main = max(lead, key=lambda n: _above(lead[n], rate))
        every = cards(score, tracks[main], drop, material, now) if material is not None and "sound" in tracks[main] else []
        found = [c for c in every if c["share_db"] >= low + CARD_ROOM_DB]
        if not found:
            best = max(every, key=lambda c: c["share_db"], default=None)
            said.append("no other sound would reach it on these notes"
                        + (f" (the nearest, {best['sound']}, about {best['share_db']:+.1f} dB)" if best else ""))
            return
        answer["cards"] = found[:4]
        answer["moves"].append({"step": "sound", "track": main, "sound": found[0]["sound"]})
        before, now = now, found[0]["share_db"]
        answer["steps"].append({"step": "sound", "share_db": now})
        said.append(f"sound: {main} takes {found[0]['sound']} in place of {tracks[main]['sound']} ({before:+.1f} to about "
                    f"{now:+.1f} dB)" + (f"; next {', '.join(c['sound'] for c in found[1:4])}" if found[1:] else ""))

    if held_back is None:
        banded = False
        if answer["thin"]:                                 # a thin lead is given a second layer before it is turned up
            banded = bool(takes) and band_double()
            if not takes and now < low:
                partner()
        if now < (low if aim is None else top - 0.05) and not levelled:
            level()
        if now < low and not takes:                        # a lead with notes that stays short: another sound
            swap()
        if now < low and takes and not banded:
            band_double()
        if now < low and (not takes or _sure(material)) and "cards" not in answer:
            partner()
    else:
        level(up_too=False)                                # only what takes nothing from the singer: the cuts
    answer["after_db"] = round(now, 1)
    answer["fault"] = now < low - 0.05
    say = f"{name}: the lead stands {share:+.1f} dB over the drums" + (f"; {'; '.join(said)}" if said else "")
    say += f". {'Now' if said else 'It stays at'} {now:+.1f} dB."
    if answer["thin"]:
        say += f" It is thin: {100 * 10 ** (of_all / 10):.0f} % of its power is over 500 Hz."
    if answer["unsure"]:
        say += " The take's notes are unsure: no instrument plays them."
    if answer["fault"]:
        say += f" Open fault: under {low:g} dB" + (f", and nothing more is raised or added because {held_back}." if held_back else ".")
    return answer | {"say": say}


def for_render(score: dict, rendered, material=None, *, play_alone=None, aim: float | None = None) -> list[dict]:
    """One answer per drop of a finished render."""
    out = []
    for kind, name, a, b in standards.sections(score, rendered):
        if kind != "drop":
            continue
        drop = next(s for s in score["sections"] if s["kind"] == "drop" and (s.get("name") or s["kind"]) == name)
        parts = {n: x[a:b] for n, x in rendered.tracks.items()}
        out.append(lead_level(score, parts, rendered.rate, drop, material, play_alone=play_alone, aim=aim))
    return out


def _limiting(rendered) -> float | None:
    return ((getattr(rendered, "report", None) or {}).get("master") or {}).get("max_limiting_db")


def limiter_allows(before: float | None, after: float | None) -> bool:
    """Whether a change is kept: the limiter takes no more than before, or no more than the cap, whichever is larger."""
    if after is None:
        return True
    return after <= max(before or 0.0, standards.standard("limiting")["high"]) + 1e-6


def settle(score: dict, rendered, material, *, render_it=None, play_alone=None) -> tuple[dict, object, list[dict]]:
    """``(score, render, answers)``: every drop's answer written in, rendered again and kept where the limiter allows it;
    else the score and render that came in, each answer that moved something saying why it was undone (``"kept"``)."""
    answers = for_render(score, rendered, material, play_alone=play_alone)
    new = score
    for answer in answers:
        new = apply(new, answer)
    if new == score:
        return score, rendered, [a | {"kept": False} for a in answers]
    if render_it is None:
        from .render import render as render_it
    again = render_it(new, material)
    before, after = _limiting(rendered), _limiting(again)
    if limiter_allows(before, after):
        return new, again, [a | {"kept": bool(a["moves"])} for a in answers]
    cap = standards.standard("limiting")["high"]
    why = AT_CAP if before is not None and before >= cap else f"the limiter would take {after:.1f} dB, over {cap:g}"
    return score, rendered, [a | {"kept": False, "fault": a["fault"] or bool(a["moves"]),
                                  "say": a["say"] + (f" Undone: {why}." if a["moves"] else "")} for a in answers]


def apply(score: dict, answer: dict, steps: tuple = ("level", "sound", "band", "partner")) -> dict:
    """A copy of ``score`` with the answer written in, as the engineer writes: bells on the track's strip (a recording's
    strip gets nothing its style forbids; the deeper of two bells stays, so asking twice cuts no more), levels in the one
    move by sections; a track that moves its level in its own way keeps that and gets the step on "level"."""
    out = copy.deepcopy(score)
    span = (answer["from"], answer["to"])
    for move in (m for m in answer["moves"] if m.get("step", "level") in steps):
        if added := move.get("add"):
            if not any(t["name"] == added["name"] for t in out["tracks"]):
                out["tracks"].append(copy.deepcopy(added))
            continue
        name = move["track"]
        track = next(t for t in out["tracks"] if t["name"] == name)
        if "sound" in move:                                          # the whole track: its notes, another instrument
            track["sound"] = move["sound"]
            track.pop("values", None)
            continue
        if bell := move.get("bell"):
            bands = engineer._device(out, name, _role(track), "eq").setdefault("bands", [])
            same = next((b for b in bands if b[0] == bell["hz"]), None)
            if same:
                same[1] = min(same[1], bell["db"])
            elif len(bands) < 8:
                bands.append([bell["hz"], bell["db"], bell["q"]])
        elif not engineer._section_level(out, name, [span], move["level_db"]):
            engineer._level(out, name, move["level_db"])
    return out
