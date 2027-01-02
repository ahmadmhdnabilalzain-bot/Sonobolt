"""Which of the recorded instruments suit the song's own tune, if any (DJAI-683, board row 12).

``best(material)`` gives at most three, best first, each with its reason, its octave and the ornaments that suit, and the
play that puts it under the recording: the song's own notes on the recording's own strokes, never a tune of ours. It reads
four facts: the scale (a maqam or quarter tones), the range of the tune, the speed of its notes and the instruments the
original plays (``originals``, as whoever heard it names them). Where nothing fits it returns nothing, and the recorded tune
stands alone.

**The second way** (``sung``), for a song whose instrument has no figure: the SUNG HOOK that the material marks, a loop of a few
bars, never the whole line (the owner refused that, DJAI-702, which also says a drop's tune may come from a loop of the singer).
A candidate is refused when the hook runs out of what was recorded of it, or when more than one note in ten is shorter than
its attack. ``lead`` plays it where no singer is; ``gaps`` puts its notes only where the taken voice is silent. Grace notes
stand only where the singer comes into a note from another pitch. Nobody claims taste for it: the producer chooses.

The weights below are our judgement of common practice, written as points; they are not measured and not a probability.
Nothing here was judged by ear.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import hashlib

import numpy as np

from . import anchors, packs, sound_registry, sounds_instruments, tunes
from . import score as sc

MOST, NEEDED = 3, 2.0            # how many are offered, and the points an instrument needs to be offered at all
FAST_S, SLOW_S = 0.2, 0.45       # the usual gap between two strokes: under the one quick, over the other slow


@dataclass(frozen=True)
class Fit:
    sound: str
    family: str                  # what an original instrument is matched on
    oriental: float              # points where the song is in a maqam or has quarter tones
    western: float               # points where it does not
    quick: float                 # points added for quick notes, and taken for slow ones
    bends: bool                  # can a player of it give a quarter tone
    ornament: float              # the share of ornaments that suits it
    character: str


FITS = (
    Fit("zither.qanun", "zither", 3.0, 0.5, 0.5, True, 0.4, "plucked qanun, the usual answering instrument of Arabic music"),
    Fit("strings.violin", "bowed", 2.5, 1.5, -0.5, True, 0.0, "solo violin, singing and legato"),
    Fit("strings.violin_short", "bowed", 2.0, 1.0, 0.5, True, 0.0, "solo violin, short bow"),
    Fit("organ.accordion", "accordion", 1.5, 1.0, 0.0, True, 0.0, "button accordion, held"),
    Fit("wind.bamboo", "flute", 1.0, 0.5, -0.5, True, 0.5, "breathy bamboo flute (not a ney)"),
    Fit("fiddle.erhu", "bowed", 0.5, 0.5, -0.5, True, 0.0, "erhu, a sliding two-string fiddle"),
    Fit("lute.sitar", "lute", 0.0, 0.0, 0.5, True, 0.3, "sitar"),
    Fit("zither.tranh", "zither", 1.0, 0.5, 0.5, True, 0.2, "dan tranh zither (not a qanun)"),
    Fit("guitar.nylon", "guitar", 0.0, 2.0, 0.5, False, 0.0, "nylon guitar"),
    Fit("piano.house", "piano", 0.0, 2.0, 0.5, False, 0.0, "bright piano"),
    Fit("mallet.marimba", "mallet", 0.0, 1.5, 0.5, False, 0.0, "marimba"),
    Fit("mallet.balafon", "mallet", 0.0, 1.0, 0.5, False, 0.0, "balafon"),
    Fit("wind.flute", "flute", 0.5, 1.0, -0.5, True, 0.0, "concert flute"),
    Fit("reed.sax", "reed", 0.5, 1.0, -0.5, True, 0.0, "straight soprano sax"),
)
# words a listener may use for what the original plays, and the family they belong to
HEARD = {"qanun": "zither", "kanun": "zither", "zither": "zither", "dulcimer": "zither", "santur": "zither", "santoor": "zither",
         "koto": "zither", "guzheng": "zither", "oud": "lute", "buzuq": "lute", "bouzouki": "lute", "saz": "lute", "lute": "lute",
         "sitar": "lute", "violin": "bowed", "strings": "bowed", "fiddle": "bowed", "rababa": "bowed", "cello": "bowed",
         "accordion": "accordion", "ney": "flute", "nay": "flute", "flute": "flute", "bansuri": "flute", "mizmar": "reed",
         "zurna": "reed", "oboe": "reed", "sax": "reed", "saxophone": "reed", "clarinet": "reed", "guitar": "guitar",
         "piano": "piano", "keyboard": "piano", "marimba": "mallet", "balafon": "mallet", "xylophone": "mallet"}


NOT_KNOWN = "the song's language is not known (no words read, none noted): chosen without it"


def language(material) -> str:
    """"arabic", "other", or "" where it is not known: the letters of the words read of the singer, and only where none
    were read the language noted by hand (``material.language``). The words win over the note."""
    letters = [c for w in getattr(material, "words", None) or [] for c in str(w.get("word", "")) if c.isalpha()]
    if letters:
        return "arabic" if 2 * sum("\u0600" <= c <= "\u06ff" for c in letters) >= len(letters) else "other"
    noted = str(getattr(material, "language", "") or "").strip().lower()
    if not noted:
        return ""
    return "arabic" if noted.startswith(("ar", "\u0639\u0631\u0628")) else "other"


def arabic(material) -> bool:
    return language(material) == "arabic"


NEAR = 1.5                                      # this close to the best fit, an instrument suits as well as it


def ranked(found: list[dict], material) -> list[dict]:
    """The most points first; those within ``NEAR`` of the best all suit the song, and among them its number decides, so
    that different songs get different instruments and one song always the same."""
    no = getattr(getattr(material, "song", None), "no", None)
    turn = lambda f: 0 if no is None else int(hashlib.sha256(f"{no}:{f['sound']}".encode()).hexdigest()[:8], 16)
    top = max((f["points"] for f in found), default=0.0)
    near = lambda f: no is not None and top - f["points"] <= NEAR
    return sorted(found, key=lambda f: (not near(f), turn(f) if near(f) else -f["points"], turn(f)))


def _said(reasons: list, material, oriental: bool) -> str:
    """The reasons of a candidate; where the language could have changed the choice and is not known, that is said."""
    return "; ".join([*reasons, *([NOT_KNOWN] if not oriental and not language(material) else [])])


def facts(material) -> dict | None:
    """What is read of the song's instrumental tune; None where it has none (no figure on an instrument returns)."""
    figure = getattr(material, "figure", None)
    if not figure or figure.get("part") not in ("melody", "bass") or figure["part"] == "bass" or not figure.get("raw"):
        return None
    rows = sorted(figure["raw"], key=lambda n: (n[0], n[1]))
    pitches = [sc.midi(n[3]) for n in rows]
    at = [((n[0] - 1) * 16 + n[1] - 1) * 15.0 / material.bpm for n in rows]
    loop = figure["bars"] * 240.0 / material.bpm
    gaps = np.diff([*at, at[0] + loop])
    quarter = any(0.3 <= abs(p - round(p)) for p in pitches)
    return {"low": min(pitches), "high": max(pitches), "gap_s": float(np.median(gaps)), "quarter_tones": quarter,
            "oriental": quarter or bool(getattr(material, "maqam", None)) or arabic(material), "take": list(figure["take"]), "sure": figure.get("state") == "sure"}


def octave_for(low: float, high: float, floor: float, ceiling: float) -> int | None:
    """The octave shift that puts ``low`` to ``high`` inside the instrument and nearest its middle; None where none does."""
    inside = [k for k in (0, 1, -1, 2, -2) if floor <= low + 12 * k and high + 12 * k <= ceiling]
    middle = (floor + ceiling) / 2
    return min(inside, key=lambda k: (abs((low + high) / 2 + 12 * k - middle), abs(k))) if inside else None


def best(material, originals: Sequence[str] = (), *, most: int = MOST) -> list[dict]:
    """``[{sound, points, reason, octave, values, play}]``, best first; [] where nothing fits.

    ``values`` are the track's, ``play`` a score play without ``from`` and ``to``: the caller puts it where the recorded
    tune is taken (any song bars may stand in ``song``; those given are where the figure is clearest)."""
    song = facts(material)
    if song is None:
        return []
    known = sound_registry.sounds()
    heard = {HEARD[w] for name in originals for w in str(name).lower().replace("-", " ").split() if w in HEARD}
    found = []
    for fit in FITS:
        sound = known.get(fit.sound)
        if sound is None or not sound.ready() or (song["quarter_tones"] and not fit.bends):
            continue
        octave = octave_for(song["low"], song["high"], sound.low, sound.high)
        if octave is None:
            continue
        points = fit.oriental if song["oriental"] else fit.western
        reasons = [fit.character]
        if song["quarter_tones"]:
            reasons.append("it can give the tune's quarter tones")
        elif song["oriental"] and fit.oriental >= 2:
            reasons.append("the song is in a maqam")
        if song["gap_s"] < FAST_S:
            points += fit.quick
            reasons += ["suits its quick notes"] if fit.quick > 0 else []
        elif song["gap_s"] > SLOW_S:
            points -= fit.quick
            reasons += ["suits its held notes"] if fit.quick < 0 else []
        if fit.family in heard:
            points += 2.0
            reasons.append("the original plays an instrument of its family")
        if points < NEEDED:
            continue
        values = {}
        if "ornament" in sound.params:
            # the recording has its own ornaments and its own timing: none added to the tune, no loosening
            values = {"ornament": 0.0, "loose": 0.0}
        found.append({"sound": fit.sound, "points": points, "reason": _said(reasons, material, song["oriental"]), "octave": octave,
                      "values": values,
                      "ornaments_if_alone": fit.ornament,
                      "play": {"under": "melody", "song": song["take"], "octave": octave}})
    found = ranked(found, material)
    return found[:most]


# ------------------------------------------------------------------------------------------------- the sung hook
PAST = 2.0                      # semitones past the outermost recorded note that a recording is still shifted
ATTACK_AT = 0.7                 # a note has spoken when it first reaches this share of its peak
SHORT_SHARE = 0.1               # this share of the notes may be shorter than the attack
GAP_STEPS = 4                   # a silence of the singer shorter than this many sixteenths is no gap


def hook_of(material) -> dict | None:
    """The sung hook as the material marks it (notes in the song's tuning, why, where); None where the hook is none or not sung.
    Only its surely read notes where the reading says which (``tunes.sure_line``)."""
    found = getattr(material, "tunes", None) or {}
    hook = found.get("sung") or found.get("hook")
    if not (isinstance(hook, dict) and hook.get("part") == "voice" and hook.get("notes")):
        return None
    sure = getattr(tunes, "sure_line", None)
    return (sure(hook) if sure else None) or hook


def recorded(inst) -> tuple[float, float]:
    """The lowest and highest note there is a recording of (the narrowest over the voices that sound together)."""
    notes = [list(sounds_instruments.zones(voice)) for voice in inst.voices]
    return max(min(n) for n in notes), min(max(n) for n in notes)


def attack_s(inst, midi: float) -> float:
    """Seconds the recording nearest ``midi`` takes to speak, from where the sampler begins it."""
    zmap = sounds_instruments.zones(inst.voices[0])
    note = min(zmap, key=lambda n: (abs(n - midi), n))
    layers = zmap[note]
    path = layers[min(int(0.8 * len(layers)), len(layers) - 1)][0]
    if packs.on_demand() and not path.is_file():                          # this one recording is all that is measured
        pack = inst.voices[0][0][0]
        packs.need([(pack, name) for name in packs.packs()[pack].files if packs.packs()[pack].path(name) == path])
    take = sounds_instruments.read_take(path, note, inst.loop, inst.onset,
                                        "chorus" if inst.chorus else "bars" if inst.bars else "", inst.once)
    head = np.abs(take.audio[:take.rate // 2]).max(axis=1)
    width = max(int(0.005 * take.rate), 1)
    level = np.sqrt(np.convolve(np.square(head, dtype=np.float64), np.ones(width) / width, "same"))
    return float(np.argmax(level >= ATTACK_AT * level.max()) / take.rate)


def takes_of(inst) -> tuple[int, int, int]:
    """``(notes recorded, most loudness layers of a note, most takes of a layer)``, of the first voice."""
    zmap = sounds_instruments.zones(inst.voices[0])
    return len(zmap), max(len(layers) for layers in zmap.values()), max(len(takes) for layers in zmap.values() for takes in layers)


def _allows(inst) -> str:
    said = {"pluck": "grace notes, rolls, slides from the note before", "wind": "grace notes, scoops, falls", "bar": "grace notes"}
    return said.get(inst.hand) or ("grace notes, smooth joins between notes, held notes" if inst.legato else
                                   "grace notes, held notes" if inst.loop else "grace notes")


def sung(material, originals: Sequence[str] = (), *, most: int = 6) -> dict:
    """``{"candidates": [...], "refused": [(sound, why)]}`` for the sung hook; both empty where there is none.

    A candidate: ``sound, points, reason, octave, range`` (MIDI it plays), ``recorded`` (MIDI there is a recording of),
    ``attack_ms, short_ms`` (the tenth shortest note), ``ornaments`` (what its recordings allow), ``values``."""
    hook = hook_of(material)
    if hook is None:
        return {"candidates": [], "refused": []}
    pitches = [sc.midi(n[3]) for n in hook["notes"]]
    low, high = min(pitches), max(pitches)
    short = float(np.percentile([n[2] * 15.0 / material.bpm for n in hook["notes"]], 100 * SHORT_SHARE))
    oriental = bool(getattr(material, "maqam", None)) or arabic(material) or any(0.3 <= abs(p - round(p)) for p in pitches)
    quarter = any(0.3 <= abs(p - round(p)) for p in pitches)
    heard = {HEARD[w] for name in originals for w in str(name).lower().replace("-", " ").split() if w in HEARD}
    known = sound_registry.sounds()
    insts = {i.name: i for i in sounds_instruments.INSTRUMENTS}
    found, refused = [], []
    for fit in FITS:
        sound, inst = known.get(fit.sound), insts.get(fit.sound)
        if sound is None or inst is None or not sound.ready():
            continue
        if quarter and not fit.bends:
            refused.append((fit.sound, "cannot give the hook's quarter tones"))
            continue
        bottom, top = recorded(inst)
        octave = octave_for(low, high, max(sound.low, bottom - PAST), min(sound.high, top + PAST))
        if octave is None:
            refused.append((fit.sound, f"the hook runs out of what was recorded ({bottom:g} to {top:g})"))
            continue
        attack = attack_s(inst, (low + high) / 2 + 12 * octave)
        if attack > short:
            refused.append((fit.sound, f"speaks in {1000 * attack:.0f} ms, longer than its shorter notes ({1000 * short:.0f} ms)"))
            continue
        points = fit.oriental if oriental else fit.western
        notes, layers, takes = takes_of(inst)
        reasons = [fit.character, f"speaks in {1000 * attack:.0f} ms against notes of {1000 * short:.0f} ms and more",
                   f"recorded: {notes} notes at {layers} strength{'s' if layers > 1 else ''}, {takes} take{'s' if takes > 1 else ''}; made: "
                   + ", ".join((["softer notes duller and slower to speak"] if layers == 1 and inst.touch else [])
                               + (["a repeated note from the neighbour's recording"] if takes == 1 else [])
                               + ["small differences of timing and pitch" if inst.hand else "nothing else"])]
        if fit.family in heard:
            points += 2.0
            reasons.append("the original plays an instrument of its family")
        if limit := sound_registry.NOT_FOR.get(fit.sound, {}).get(sound_registry.DROP_LEAD):
            if not limit.narrow:
                refused.append((fit.sound, f"may not carry a drop alone: {limit.why}"))
                continue
            reasons.append(f'alone on the tune in a drop its strip needs {{"kind": "width", "width": {sound_registry.NARROW}}} '
                           f"({limit.why})")
        found.append({"sound": fit.sound, "points": points, "reason": _said(reasons, material, oriental), "octave": octave,
                      "range": [low + 12 * octave, high + 12 * octave], "recorded": [bottom, top], "attack_ms": round(1000 * attack, 1),
                      "short_ms": round(1000 * short, 1), "ornaments": _allows(inst), "layers": layers, "takes": takes,
                      "values": {"ornament": 0.0} if "ornament" in sound.params else {}})
    found = ranked(found, material)
    return {"candidates": found[:most], "refused": refused}


def approaches(material) -> dict[int, float]:
    """``{index of a hook note: MIDI the singer comes into it from}``, read on the voice at the passage the hook was read at: the
    first 60 ms of the note stand 0.7 to 4 semitones from where it settles."""
    hook = hook_of(material)
    if hook is None:
        return {}
    song = material.song
    first = int(hook["from"])
    x = song.read("vocals", int(round(song.at(first))), int(round(song.at(first + hook["bars"])))).mean(axis=1).astype(np.float32)
    if not np.any(x):
        return {}
    midi, _, step = tunes.pitch_track(x, song.rate)
    sixteenth = 15.0 / material.bpm
    out = {}
    for k, n in enumerate(hook["notes"]):
        at = ((n[0] - 1) * 16 + n[1] - 1) * sixteenth
        settled_from, end = at + 0.1, at + max(n[2] * sixteenth, 0.16)
        head = midi[int(at / step):int((at + 0.06) / step)]
        body = midi[int(settled_from / step):int(end / step)]
        head, body = head[np.isfinite(head)], body[np.isfinite(body)]
        if len(head) >= 2 and len(body) >= 3:
            by = float(np.median(head) - np.median(body))
            if 0.7 <= abs(by) <= 4.0:
                out[k] = sc.midi(hook["notes"][k][3]) + by
    return out


def _written(material, octave: int, semitones: float = 0.0, graced: bool = True) -> list[list]:
    """The hook's notes as a score writes them, moved; the singer's approaches as short notes before their note."""
    hook = hook_of(material)
    came = approaches(material) if graced else {}
    pitches = [sc.midi(n[3]) for n in hook["notes"]]
    rows = []
    for k, (bar, step, length, pitch, velocity) in enumerate((n[0], n[1], n[2], sc.midi(n[3]), n[4]) for n in hook["notes"]):
        moved = 12 * octave + semitones
        grace = 0.5 if k in came and length > 1.0 else 0.0                     # half a sixteenth, taken from the note
        if grace:
            from_ = min(pitches, key=lambda p: abs(p - came[k]))              # the tune's own degree where one is near
            rows.append([bar, step, grace, tunes.named((from_ if abs(from_ - came[k]) <= 0.7 else came[k]) + moved), round(0.7 * velocity, 2)])
        accent = 0.06 if (step - 1) % 4 == 0 else -0.06 if (step - 1) % 2 else 0.0        # a hand leans on the beat
        rows.append([bar, step + grace, length - grace, tunes.named(pitch + moved), round(float(np.clip(velocity + accent, 0.2, 1.0)), 2)])
    return rows


def lead(material, candidate: dict, start: float, to: float, *, semitones: float = 0.0) -> dict:
    """The play that makes the hook the lead from remix bar ``start`` to ``to``. Only for bars where no voice is taken."""
    return {"notes": _written(material, candidate["octave"], semitones), "bars": int(hook_of(material)["bars"]), "from": start, "to": to}


def gaps(material, candidate: dict, take: Sequence[float], at: float, *, semitones: float = 0.0) -> dict | None:
    """The play for the singer's gaps where the voice's song bars ``take`` are put at remix bar ``at`` (same length): the
    hook's notes, each at its own place of the bar, kept only where the singer is silent for ``GAP_STEPS`` or more around
    them. None where no note falls in a gap."""
    hook = hook_of(material)
    a, b = int(take[0]), int(take[1])
    db, gate = anchors._voice_levels(material.song)
    on = (db > gate).astype(float)[None]
    steps = anchors._per_step(on, anchors._edges(material.song, 0.01, len(db)))[0]
    silent = steps[(a - 1) * 16:(b - 1) * 16] < 0.25
    free = np.zeros_like(silent)
    i = 0
    while i < len(silent):                                   # only runs long enough to be a gap
        j = i
        while j < len(silent) and silent[j]:
            j += 1
        if j - i >= GAP_STEPS:
            free[i:j] = True
        i = j + 1
    loop = int(hook["bars"])
    rows = []
    for first in range(0, b - a, loop):
        for bar, step, length, pitch, velocity in _written(material, candidate["octave"], semitones):
            where = (first + bar - 1) * 16 + step - 1
            lo, hi = int(where) - 1, int(np.ceil(where + length - 1e-9)) + 1      # a sixteenth of air before and after:
            if first + bar <= b - a and lo >= 0 and hi <= len(free) and free[lo:hi].all():      # the render may move a phrase
                rows.append([first + bar, step, length, pitch, velocity])
    return {"notes": rows, "bars": b - a, "from": at, "to": at + (b - a)} if rows else None
