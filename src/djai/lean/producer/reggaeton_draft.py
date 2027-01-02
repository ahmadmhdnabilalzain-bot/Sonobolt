"""A first whole reggaeton remix of a song as a score (DJAI-683): what the style's builder wrote by hand to pass the checks,
written once, so that the next song needs no hand edits.

    python -m djai.lean.producer.reggaeton_draft SONG_FOLDER OUT.json

One of the whole-song forms that holds the singing lays the singer's takes in the song's order; the drums are the patterns of ``styles/reggaeton.toml``,
the kick ``kick_choice``'s, the bass the bass line tool's, and each build is one that passes on this song (``buildups_fit``),
which carries the beat on and takes the low end out of the song's own parts. Short cuts of the singer play only where the
singer's takes are silent. A draft for the producer to change: measured on three songs, heard by nobody.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import buildups, buildups_fit, drum_sets, forms, kick_choice, material as songs, pattern_tools, score as score_words, styles

FORMS = ("verses held back", "sung long, short drops", "sung drop, then played drop", "one hook bar in the drop", "built drops", "long mix")
KEPT, LONGEST_S = 0.7, 330.0               # the share of the singing a form must hold, and the longest radio form taken
SUNG = ("voice", "lead", "backing")
DRUMS = ("kick", "snare", "hats", "percussion")
LUFS = -9.0                 # the loudest 8 bars aimed at; the hits come first (the desk takes only what they bear)
DRUM_CLIP_DB = -2.0         # what the drum bus may be clipped
DRUM_DIP = [60, -2.0, 1.4]  # Hz, dB, Q: the kick and the bass pile up at 63 Hz
BUILD_DB = -1.5             # a build's own parts, so that its drop stands over it
VOICE_IN_BUILD_DB = -2.0
LEAD_DB = 6.5               # the plucked figure in the drops, over the style's lead balance
VOICE_IN_SUNG_DROP_DB = -3.0
GUITAR_DB = 4.0
HATS_DB = -3.0
CLAP_DB = -4.5              # the style file's clap rows: under the snare, so that the lead keeps 500 Hz to 4 kHz
SONG_DB = 1.0
KIT = "kit.reggaeton_"


def variant_for(bpm: float) -> tuple[str, float]:
    """The kind of reggaeton a song's tempo asks, and the tempo it is played at: fast songs go to moombahton."""
    variant = "moombahton" if bpm >= 115 else "pop"
    tempo = styles.style("reggaeton", variant).tempo
    return variant, float(min(max(bpm, tempo.low), tempo.high)) if bpm >= 115 else float(tempo.usual)


def span(take: dict) -> tuple[float, float]:
    """Where a take sounds, in remix bars."""
    a, b = take["take"]
    return take["at"], take["at"] + (b - a) * take.get("stretch", 1)


def free_step(takes: list[dict], bar: int, want: int = 15) -> int | None:
    """A sixteenth of remix bar ``bar`` (1 to 16) where no take of the singer sounds: ``want`` if free, else the last free
    off-beat, else None."""
    def free(step):
        a = bar + (step - 1) / 16
        return not any(x < a + 1 / 16 - 1e-6 and a < y - 1e-6 for x, y in map(span, takes))

    return next((step for step in (want, 11, 7, 3) if free(step)), None)


def song_choice(material, style) -> dict:
    """What the song decides, so that two songs do not get the same remix: the drum set (``drum_sets``), which of the style's
    rows are played, the chords' rhythm and the bass's shape (a busy hook gets the sparser ones) and what plucks the figure.
    The same song always gets the same answers."""
    card = drum_sets.card(material)
    number = drum_sets.number(card)
    drums = drum_sets.choose("reggaeton", card)
    tune = next((material.tunes[t] for t in ("riff", "hook") if t in material.tunes), None)
    busy = tune is not None and len(tune["notes"]) / max(tune.get("bars", 4), 1) >= 6
    high = tune is not None and sorted(score_words.midi(n[3]) for n in tune["notes"])[len(tune["notes"]) // 2] >= 67

    def pick(options: list, shift: int):
        return options[(number >> shift) % len(options)]

    def rows(role: str, *names: str) -> list[str]:
        there = [p.name for p in style.drums if p.role == role and not p.fill]
        return [n for n in names if n in there] or there

    region = pick(["maqsum", "khaleeji"], 20)
    return {"tune": tune, "drums": drums,
            "kick": pick(rows("kick", "house four with a pickup", "even four", "one and three"), 0),
            "snare": pick(rows("snare", "dembow, first louder", "extra hit on 10"), 4),
            "loud snare": pick(rows("snare", "ghost before the last, every second bar", "dembow, first louder", "extra hit on 10"), 7),
            "fill": pick(["fill: rising last beat", "fill: sixteenths into the change"], 10),
            "hats": pick(rows("hats", "eighths", "eighths with holes"), 13),
            "shaker": "shaker: " + pick(["straight sixteenths", "leaning on the beat", "on the dembow"], 16),
            "hand drums": (f"arabic: {region} dum", f"arabic: {region} tek" + (" and claps" if region == "khaleeji" else "")),
            "timbales": "fill: timbales " + pick(["three three two", "half bar"], 24) if number & 1 else "fill: timbale pickup",
            "chords": "on the dembow" if busy else pick(["off the beat", "guitar eighths", "on the dembow"], 27),
            "bass": "halves" if busy else "tresillo",
            "lead": pick(["mallet.made_marimba" if high else "lead.pluck", "pluck.festival"], 30)}


def choose_form(material, bpm: float, number: int) -> dict:
    """The plan of the first form that holds the song's singing, the forms tried in an order the song's number sets, so that
    songs differ in form too. Where none holds it, the one that keeps most."""
    turn = number % len(FORMS)
    best = None
    for name in FORMS[turn:] + FORMS[:turn]:
        plan = forms.plan(name, material, "radio", bpm)
        kept = plan["kept"]
        if (kept is None or kept >= KEPT) and plan["bars"] * 240 / bpm <= LONGEST_S:
            return plan
        if best is None or (kept or 0) > (best["kept"] or 0):
            best = plan
    return best


def _rhythm(style, name: str) -> str:
    """A chord pattern of the style as sixteenths, "x" where it is struck."""
    struck = {int(step) for _, step, *_ in next(c for c in style.chords["patterns"] if c.name == name).notes}
    return "".join("x" if step in struck else "." for step in range(1, 17))


def level_rows(parts: list[tuple[float, float, float]]) -> list[list]:
    """A level move holding ``db`` from bar a to b of every ``(a, b, db)``, 0 between them; where two meet, the later holds."""
    rows: list[list] = []
    for a, b, db in sorted(parts):
        for row in ([a - 0.25, 0, "hold"], [a, db, "hold"], [b - 0.25, db, "hold"], [b, 0, "hold"]):
            while rows and rows[-1][0] >= row[0] - 1e-9:
                rows.pop()
            rows.append(row)
    return rows


def _pattern(style, role: str, name: str) -> str:
    return next(p.pattern for p in style.drums if p.role == role and p.name == name)


def _tile(pattern: str, bars: int, fill: str | None = None) -> str:
    own = pattern.split("|")
    out = [own[i % len(own)] for i in range(bars)]
    if fill:
        out[-1] = fill
    return "|".join(out)


def remix_chords(material, takes: list[dict], bars: int) -> list[list]:
    """The chords under the remix: those of the song bars playing; where none plays, the four that open the singer's first
    take. A chord outside the song's key (a misreading) gives way to one of those four."""
    at_song = lambda b: next((name for at, name in reversed(material.chords) if at <= b + 1e-6), material.chords[0][1])
    sung = sorted((t for t in takes if t["part"] in SUNG), key=lambda t: t["at"])
    every = sorted((t for t in takes if t["part"] not in ("drums", "bass")), key=lambda t: t["at"])
    first = int(sung[0]["take"][0]) if sung else 1
    minor = "minor" in material.key
    tonic = material.key.split()[0]
    scale = {(kick_choice.pitch_class(tonic) + d) % 12 for d in ((0, 2, 3, 5, 7, 8, 10, 11) if minor else (0, 2, 4, 5, 7, 9, 11))}
    in_key = lambda c: kick_choice.pitch_class(c[:2] if c[1:2] in ("#", "b") else c[:1]) in scale
    home = [at_song(first + i) for i in range(4)]

    def song_bar(bar):
        for group in (sung, every):
            for t in group:
                x, y = span(t)
                if x - 1e-6 <= bar < y - 1e-6:
                    return t["take"][0] + (bar - x) / t.get("stretch", 1)
        return None

    out: list[list] = []
    for bar in range(1, bars + 1):
        at = song_bar(bar)
        name = at_song(at) if at is not None else home[(bar - 1) % 4]
        if not in_key(name):
            name = next((c for c in (home[(bar - 1) % 4], home[0]) if in_key(c)), tonic + ("m" if minor else ""))
        if not out or out[-1][1] != name:
            out.append([bar, name])
    return out


def draft(material, bpm: float | None = None, variant: str | None = None) -> dict:
    """The score. ``bpm`` and ``variant`` default to what the song's tempo asks (``variant_for``)."""
    chosen, tempo = variant_for(material.bpm)
    variant, bpm = variant or chosen, float(bpm or tempo)
    style = styles.style("reggaeton", variant)
    plan = choose_form(material, bpm, drum_sets.number(drum_sets.card(material)))
    sections = plan["sections"]
    takes = [t for s in sections for t in s["takes"]]
    sung = sorted((t for t in takes if t["part"] in SUNG), key=lambda t: t["at"])
    chords = remix_chords(material, takes, plan["bars"])
    kick = kick_choice.choose(material.key, chords, bpm, "reggaeton", "bass.sub", material=material)
    its = song_choice(material, style)
    sets = its["drums"]["sounds"]
    swing = its["drums"]["swing"] or style.swing["usual"]
    drops = [s for s in sections if s["kind"] == "drop"]
    builds = [s for s in sections if s["kind"] == "build"]
    tracks: dict[str, dict] = {}
    fx: list[dict] = []
    chops: dict[str, dict] = {}
    shapes: dict[str, str] = {}

    def track(name, sound, **more):
        return tracks.setdefault(name, {"name": name, "sound": sound, **more, "play": []})

    def pat(t, pattern, a, b):
        t["play"].append({"pattern": pattern, "from": a, "to": b})

    for s in sections:
        a, b, energy, kind, plays = s["from"], s["to"], s["energy"], s["kind"], set(s["plays"])
        n, loud = b - a, kind in ("drop", "chorus")
        shapes[s["name"]] = its["bass"] if loud and s["job"] not in ("hook", "ride") else "held"
        if kind == "build":
            continue                                              # the build brings its own, and carries the beat on
        if "kick" in plays:
            main = _pattern(style, "kick", its["kick"]) if loud else "X...x...X...x..."
            pat(track("kick", kick["sound"], values=kick["values"]),
                _tile(main, n, _pattern(style, "kick", "out on beat four") if n >= 4 else None), a, b)
        if "snare" in plays:
            main = _pattern(style, "snare", its["loud snare"] if energy >= 0.8 else its["snare"])
            fill = _pattern(style, "snare", its["fill"]) if n >= 8 else None
            pat(track("dembow" if loud else "rim", "snare.dembow" if loud else "snare.rim", role="snare", sends={"room": -18}),
                _tile(main, n, fill), a, b)
            if loud and energy >= 0.75:
                pat(track("clap", sets["clap"], role="snare", level=CLAP_DB, pan=0.1),
                    _tile(_pattern(style, "snare", "clap on 4 and 12"), n), a, b)
        if "hats" in plays:
            pat(track("hat", sets["hat"], role="hats", swing=swing, pan=-0.15, choke="hats", level=HATS_DB),
                _tile(_pattern(style, "hats", its["hats"] if energy >= 0.55 else "quarters"), n), a, b)
            if loud and energy >= 0.75:
                pat(track("open hat", sets["openhat"], role="hats", pan=0.2, choke="hats", level=HATS_DB),
                    _tile(_pattern(style, "hats", "one open hat"), n), a, b)
        if "percussion" in plays:
            name = its["shaker"] if loud else "shaker: soft eighths"
            pat(track("shaker", KIT + "shaker", role="percussion", swing=swing, pan=0.25, level=HATS_DB),
                _tile(_pattern(style, "percussion", name), n), a, b)
            if loud:
                for stroke, row in zip(("doum", "tek"), its["hand drums"]):
                    pat(track("darbuka " + stroke, "perc." + stroke, role="percussion", pan=-0.25, level=-2),
                        _tile(_pattern(style, "percussion", row), n), a, b)
                pat(track("hand", sets["perc"], role="percussion", pan=0.3, level=-4),
                    _tile("..........x.....|......x.......x.", n), a, b)
            if kind in ("verse", "chorus") and n >= 4:
                pat(track("timbales", "perc.tom_high", role="percussion", pan=0.3, level=-2),
                    _pattern(style, "percussion", its["timbales"]), b - 1, b)
        if "chords" in plays:
            held = kind in ("break", "verse")
            clip = pattern_tools.chords_clip(chords, a, b, low="G3", high="E5", velocity=0.55 if held else 0.75,
                                             rhythm=None if held else _rhythm(style, its["chords"] if loud else "guitar eighths"))
            track("pad" if held else "guitar", "pad.warm" if held else "string.guitar", role="chords",
                  sends={"hall": -16, "echo": -22}, **({} if held else {"pan": 0.1, "level": GUITAR_DB}))["play"].append(clip)
        elif kind in ("intro", "break"):                          # a pad under the way in, so the drop has room to hit
            track("pad", "pad.warm", role="chords", sends={"hall": -14})["play"].append(
                pattern_tools.chords_clip(chords, a, b, low="G3", high="E5", velocity=0.5))

    # the figure of the song, plucked, in the drops
    tune = next((t for t in ("riff", "hook") if t in material.tunes), None)
    played = [s for s in drops if s["job"] != "drop-hook"]           # there the recording of the hook leads, alone
    if tune and played:
        notes = material.tunes[tune]["notes"]
        middle = sorted(score_words.midi(n[3]) for n in notes)[len(notes) // 2]
        lead = track("hook", its["lead"], role="lead", level=LEAD_DB, sends={"echo": -14, "hall": -18}, pan=-0.1)
        lead["play"] += [{"tune": tune, "from": s["from"], "to": s["to"], "octave": int(round((67 - middle) / 12))} for s in played]

    # cuts of the singer only between the singer's takes; one made strange
    if sung and drops:
        chops["ya"] = {"part": "voice", "from": round(float(sung[0]["take"][0]) + 0.25, 3), "beats": 0.5,
                       "root": material.key.split()[0] + "3"}
        stab = track("stab", "chop.ya", role="fx", sends={"echo": -12}, pan=0.2)
        for s in drops:
            for bar in range(int(s["from"]) + 1, int(s["to"]), 2):
                if step := free_step(sung, bar):
                    stab["play"].append({"hits": [[1, (step + 3) // 4 + ((step - 1) % 4) / 4, 0.7]], "bars": 1, "from": bar, "to": bar + 1})
        odd = track("odd", "chop.ya", role="fx", level=-3, values={"formant": 0.3}, sends={"hall": -14})
        pat(odd, "..........x.....", drops[-1]["from"] + 3, drops[-1]["from"] + 4)

    # the singer and the song's own instruments; in a build the song's instruments come from the build
    inside = lambda t: any(s["from"] <= t["at"] < s["to"] for s in builds)
    for take in takes:
        one = dict(take)
        part = one.pop("part")
        if part not in SUNG and inside(take):
            continue
        one.setdefault("fade", [0.1, 0.25])
        cut = one.pop("highpass", None)                           # a take the form high-passes goes on a track of its own
        name = ("voice" if part == "voice" else part) if part in SUNG else f"song {part}"
        name += f" over {cut:g}" if cut else ""
        tracks.setdefault(name, {"name": name, "part": part, **({} if part in SUNG else {"level": SONG_DB}),
                                 **({"strip": [{"kind": "eq", "highpass": cut}]} if cut else {}), "play": []})
        tracks[name]["play"].append(one)
    voices = [t for t in tracks.values() if t.get("part") in SUNG]
    silence_but = [t["name"] for t in voices]
    for s in sections:
        if s["from"] > 1 and s["kind"] in ("chorus", "drop"):
            fx += [{"kind": "silence", "from": s["from"] - 0.25, "to": s["from"], "but": silence_but},
                   {"kind": "crash", "at": s["from"], "level": -4}]
        elif s["from"] > 1 and s["kind"] in ("break", "outro", "verse"):
            fx.append({"kind": "crash", "at": s["from"], "level": -6})

    # each build: one that passes on this song, carrying the score's own beat
    beat = [t for t in tracks.values() if t.get("role") in DRUMS or t["name"] == "kick"]
    used: list[str] = []
    for s in builds:
        first, bars = s["from"], s["to"] - s["from"]
        music_bar = int(next((t["take"][0] for t in takes if t["part"] not in SUNG and first - 0.5 <= t["at"] < s["to"]), 1))
        # a whole song bar: a take must keep the song's fraction of a bar
        offered, _, _ = buildups_fit.offers(material, first, music_bar, bars=bars, style="reggaeton", bpm=bpm,
                                            not_like=used or None, beat=beat)
        made = offered[0]["build"] if offered else buildups.build(
            "snare", first, bars, "reggaeton", material.key, music_bar=music_bar, not_like=used or None, beat=beat,
            chords=buildups.chords_under(material.chords, music_bar, first, bars))
        used += made["ingredients"]
        for t in made["tracks"]:
            t["level"] = t.get("level", 0) + BUILD_DB
        tracks.update({t["name"]: t for t in made["tracks"]})
        fx = [f for f in fx if not s["from"] <= f.get("at", f.get("from", -1)) < s["to"]] + made["fx"]
        chops.update(made["chops"])

    # a key syllable of the singer leads into each drop (the checks' step 16), heard through the hole
    if "stab" in tracks:
        for s in drops:
            if s["from"] - 1 >= 1 and any(b["to"] == s["from"] for b in builds):
                bar = int(s["from"]) - 1
                tracks["stab"]["play"].append({"hits": [[1, 1, 0.8], [1, 2, 0.8], [1, 3, 0.9], [1, 3.5, 0.9]], "bars": 1,
                                               "from": bar, "to": bar + 1})
        for one in fx:
            if one["kind"] == "silence" and any(abs(one.get("to", 0) - s["from"]) < 0.01 for s in drops):
                one["but"] = [*(one.get("but") or []), "stab"]

    # who is in front in the drops, and a throw of echo into each
    for t in voices:
        rows = level_rows([*((s["from"], s["to"], VOICE_IN_BUILD_DB) for s in builds),
                           *((s["from"], s["to"], VOICE_IN_SUNG_DROP_DB if s["job"] == "drop-sung" else 0.0) for s in drops)])
        if rows:
            echo = [row for s in drops for row in ([s["from"] - 2, -20], [s["from"] - 0.5, -8, "hold"], [s["from"], -20, "hold"])]
            t["moves"] = {"level": rows, "echo": sorted({r[0]: r for r in echo}.values())}

    said = [{k: s[k] for k in ("name", "kind", "from", "to", "energy")} for s in sections]
    for one, s in zip(said, sections):
        if s["kind"] == "build":
            one["why"] = "no bass: the lows leave for the build and come back with the drop"
        elif s["why"] and "no bass" not in s["why"]:              # a light low end stays under every beat
            one["why"] = s["why"]
    drums = [t["name"] for t in tracks.values() if t.get("role") in DRUMS or t["name"] == "kick"]
    out = {"style": "reggaeton", "variant": variant, "bpm": bpm, "bars": plan["bars"], "key": material.key,
           "why": "reggaeton was asked for", "sections": said, "chords": chords,
           "tracks": [t for t in tracks.values() if t["play"]], "fx": fx, "bass_line": {"shape": shapes},
           "buses": {"drums": {"tracks": [n for n in drums if tracks[n]["play"]],
                               "strip": [{"kind": "eq", "bands": [DRUM_DIP]},
                                         {"kind": "clip", "drive_db": 0, "ceiling_db": DRUM_CLIP_DB, "relative": True}]}},
           "master": {"lufs": LUFS}}
    return {**out, "chops": chops} if chops else out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("song_folder")
    ap.add_argument("out", type=Path, help="outside the repository: the score holds the song's chords and takes")
    ap.add_argument("--bpm", type=float)
    a = ap.parse_args(argv)
    a.out.write_text(json.dumps(draft(songs.load(a.song_folder), a.bpm)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
