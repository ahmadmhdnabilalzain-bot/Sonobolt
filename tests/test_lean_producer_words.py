"""Promises of the words the producer reads (DJAI-683): knowledge entries and examples, style files, worked scores, the
manuals and the brief are followed to the letter, so what they name must exist, what they write must be playable, and two
of them must not say opposite things. Right is what the code does. A red test here is a finding about the words (or the
code they describe); it is not to be softened.
"""
import functools
import json
import re
import tomllib
from pathlib import Path

import pytest

from djai.lean import knowledge
from djai.lean.booth import fx_registry
from djai.lean.producer import agent, brief, devices, pattern_tools, sound_registry, styles
from djai.lean.producer import score as sc
from djai.lean.producer.devices_presets import chain_for

LEAN = Path(sc.__file__).parents[1]
POOL = ("knowledge/topics/remix.toml", "knowledge/topics/production.toml", "knowledge/examples/remix.toml")
STYLE_NAMES = sorted(styles.names())
SCORES = sorted((LEAN / "producer/examples").glob("*.json"))


def _strings(x, at=""):
    if isinstance(x, dict):
        for key, v in x.items():
            if key != "sources" and key != "source":       # web addresses, not words to follow
                yield from _strings(v, f"{at}.{key}")
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from _strings(v, f"{at}[{i}]")
    elif isinstance(x, str):
        yield at, x


def _style_table(name):
    return tomllib.loads((LEAN / f"producer/styles/{name}.toml").read_text())


@functools.cache
def texts() -> tuple:
    """Every piece of text the producer may read, as ``(where, words)``."""
    out = []
    for file in POOL:
        for rows in tomllib.loads((LEAN / file).read_text()).values():
            out += [(f"{file.split('/')[-2]}:{e['id']}{at}", s) for e in rows for at, s in _strings(e)]
    for name in STYLE_NAMES:
        out += [(f"style:{name}{at}", s) for at, s in _strings(_style_table(name))]
        out += [(f"style-manual:{name}", styles.manual(name))]
    for path in SCORES:
        out += [(f"example:{path.stem}{at}", s) for at, s in _strings(json.loads(path.read_text()))]
    out += [("devices.manual", devices.manual()), ("pattern_tools.manual", pattern_tools.manual()), ("tools_manual", agent.tools_manual()),
            ("ANSWER", agent.ANSWER), ("brief.WHO", brief.WHO), ("brief.THINK", brief.THINK), ("score.doc", sc.__doc__),
            ("fx.manual", fx_registry.manual())]
    return tuple(out)


def entry(ident: str) -> dict:
    for file in POOL[:2]:
        for rows in tomllib.loads((LEAN / file).read_text()).values():
            for e in rows:
                if e["id"] == ident:
                    return e
    raise KeyError(ident)


def score(*tracks, **more) -> dict:
    """The smallest score round some tracks."""
    return {"bpm": 120, "bars": 16, "key": "A minor", "sections": [{"name": "a", "kind": "drop", "from": 1, "to": 17, "energy": 1}],
            "tracks": [{"name": "kick", "sound": "kick.punch", "play": [{"pattern": "x...x...x...x...", "from": 1, "to": 17}]},
                       *tracks], **more}


def hats(**more) -> dict:
    return {"name": "t", "sound": "hat.open", "play": [{"pattern": "..x...x...x...x.", "from": 1, "to": 17}], **more}


# ---- what is named exists ----------------------------------------------------------------------------------------------

def test_every_dotted_name_is_a_sound_an_effect_a_groove_or_an_entry():
    sounds = set(sound_registry.sounds())
    ids = {e.id for e in knowledge.pool()}
    chops = {f"chop.{name}" for path in SCORES for name in json.loads(path.read_text()).get("chops") or {}}
    known = sounds | ids | chops | set(devices.grooves()) | set(fx_registry.effects()) | {"chop.ah", "chop.x", "topic.name", "drums.parallel"}
    families = {name.split(".")[0] for name in known} | {"chop", "production", "remix"}
    wrong = []
    for where, words in texts():
        words = re.sub(r"https?://\S+", "", words)
        for name in re.findall(r"(?<![\w./-])([a-z_]+(?:\.[a-z_0-9]+)+)(?![\w-])", words):
            if name.split(".")[0] in families and name not in known and not name.endswith((".toml", ".json", ".py", ".md")):
                wrong.append(f"{where}: {name}")
    assert not wrong, "\n".join(sorted(set(wrong)))


def test_style_files_name_real_sounds_roles_kinds_effects_and_patterns():
    sounds = sound_registry.sounds()
    families = {part for name in sounds for part in name.split(".", 1)}     # a style names a family or a short name: "rim"
    wrong = []
    for name in STYLE_NAMES:
        d = _style_table(name)
        variants = set(styles.style(name).variants)
        for row in d["drums"]:
            at = f"{name} drum {row['name']!r}"
            if row["sound"] not in families | set(sounds):
                wrong.append(f"{at}: sound {row['sound']!r}")
            if row["role"] not in sc.ROLES:
                wrong.append(f"{at}: role {row['role']!r}")
            if not 0 <= row["energy"][0] <= row["energy"][1] <= 1:
                wrong.append(f"{at}: energy {row['energy']}")
            if bad := sc.check(score(hats(play=[{"pattern": row["pattern"], "from": 1, "to": 17}]))):
                wrong.append(f"{at}: {bad}")
        for sound in [d["bass"]["sound"], d["chords"]["sound"], *d["hook"]["sounds"]]:
            if sound not in families | set(sounds):
                wrong.append(f"{name}: sound {sound!r}")
        for a in d["arrangements"]:
            if not 16 <= sum(s["bars"] for s in a["sections"]) <= sc.BARS[1]:
                wrong.append(f"{name} {a['name']!r}: {sum(s['bars'] for s in a['sections'])} bars")
            wrong += [f"{name} {a['name']!r}: {s['kind']} {s['energy']} {r}" for s in a["sections"] for r in s["roles"]
                      if s["kind"] not in sc.KINDS or r not in sc.ROLES or not 0 <= s["energy"] <= 1]
        for t in d["transitions"]:
            if t["into"] not in sc.KINDS:
                wrong.append(f"{name}: transition into {t['into']!r}")
            wrong += [f"{name}: transition fx {fx!r}" for fx in t["fx"] if fx not in sc.FX_SPAN + sc.FX_AT]
        tagged = [*d["drums"], *d["arrangements"], *d["bass"]["patterns"], *d["chords"]["patterns"]]
        wrong += [f"{name}: variant tag {x['variant']!r}" for x in tagged if x.get("variant") and x["variant"] not in variants]
    assert not wrong, "\n".join(wrong)


def test_every_worked_score_can_be_played():
    assert SCORES
    wrong = [f"{path.name}: {bad}" for path in SCORES
             if (bad := [x for x in sc.check(json.loads(path.read_text())) if "recordings are missing" not in x])]
    assert not wrong, "\n".join(wrong)


# ---- what a text writes can be written into a score ---------------------------------------------------------------------

def _braces(words: str):
    at = 0
    while (at := words.find("{", at)) >= 0:
        depth = 0
        for end in range(at, len(words)):
            depth += (words[end] == "{") - (words[end] == "}")
            if not depth:
                break
        yield words[:at], words[at:end + 1]
        at = end + 1


def _read(snippet: str) -> dict:
    """A snippet written as JSON or as ``{kind: eq, highpass: 50}``."""
    try:
        return json.loads(snippet)
    except ValueError:
        return json.loads(re.sub(r'(?<![\w".])(?!true\b|false\b|null\b)([A-Za-z_]\w*)(?![\w"])', r'"\1"', snippet))


def _snippets(key: str):
    for where, words in texts():
        if where in ("score.doc", "ANSWER"):
            continue
        for before, snippet in _braces(words):
            if re.match(rf'\{{\s*"?{key}"?\s*:', snippet) and "..." not in snippet:
                yield where, before, snippet


def test_every_device_written_in_a_text_can_be_made():
    wrong = []
    for where, _, snippet in _snippets("kind"):
        try:
            d = _read(snippet)
        except ValueError:
            wrong.append(f"{where}: cannot be read: {snippet}")
            continue
        if where == "devices.manual" and len(d) == 1:     # a device's bare name heads its list of settings
            continue
        if bad := sc.check(score(hats(strip=[d]))):
            wrong.append(f"{where}: {snippet}: {bad}")
    assert not wrong, "\n".join(wrong)


def test_every_duck_written_in_a_text_can_be_played():
    found = list(_snippets("by"))
    assert found
    wrong = [f"{where}: {snippet}: {bad}" for where, before, snippet in found
             if (bad := sc.check(score(hats(duck=_read(snippet)))))]
    assert not wrong, "\n".join(wrong)


def test_the_score_doc_example_can_be_played():
    """The example of the score's own words, its one section stretched over the whole of it."""
    block = next(snippet for _, snippet in _braces(sc.__doc__.split("::", 1)[1]))
    example = json.loads(re.sub(r"\s+#[^\n]*", "", block))
    example["sections"] = [{"name": "all", "kind": "drop", "from": 1, "to": example["bars"] + 1, "energy": 1}]
    assert sc.check(example) == []


@pytest.mark.parametrize("beats", [0.25, 0.125])
def test_a_stutter_in_sixteenths_or_thirty_seconds_can_be_written(beats):
    """remix.stutter-at-the-end asks for short takes repeated."""
    bars = beats / 4
    plays = [{"take": [18 - bars, 18], "at": 16 + i * bars} for i in range(4)]
    assert sc.check(score({"name": "voice", "part": "voice", "play": plays})) == []
    late = [{**play, "at": play["at"] + 1 / 32} for play in plays]         # the first grain off the grid is refused
    assert any("off the sixteenths" in line for line in sc.check(score({"name": "voice", "part": "voice", "play": late})))


# ---- numbers ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("name", STYLE_NAMES)
def test_every_number_of_a_style_is_one_the_score_takes(name):
    for variant in (None, *styles.style(name).variants):
        s = styles.style(name, variant)
        assert sc.BPM[0] <= s.tempo.low <= s.tempo.usual <= s.tempo.high <= sc.BPM[1], variant
        assert 0 <= s.swing["usual"] <= s.swing["most"] <= 0.6, variant
        assert sc.LUFS[0] <= s.lufs <= sc.LUFS[1], variant
        wrong = [(role, send, v) for role, row in s.sends.items() for send, v in row.items()
                 if send not in ("room", "hall", "echo") or not -60 <= v <= 6]
        assert not wrong, (variant, wrong)
        for role, duck in s.duck.items():
            assert 0 <= duck["depth_db"] <= 40 and 0.05 <= duck["beats"] <= 4, (variant, role)
        assert all(0 <= v <= 2 for v in s.width.values()), (variant, s.width)
        assert set(s.balance) | set(s.duck) | set(s.sends) | set(s.width) <= set(sc.ROLES), variant


def test_ranges_the_entries_give_for_a_kick_are_the_kicks_own():
    params = sound_registry.sounds()["kick.punch"].params
    assert f"{params['tune'].low:g} to {params['tune'].high:g}" in entry("production.kick-tune-to-the-key")["do"]
    assert f"{params['length'].low:g} to {params['length'].high:g}" in entry("production.kick-length-by-tempo")["do"]


# ---- two texts do not say opposite things --------------------------------------------------------------------------------

def _variant_lines(name):
    """The lines of a style's words that begin with one of its variants' names: ``tech: ... master -8.5 LUFS``."""
    s = styles.style(name)
    for variant in s.variants:
        found = re.search(rf"^(?:- )?{variant}\b[ (:](.*?)(?=^(?:- )?(?:{'|'.join(s.variants)})\b[ (:]|\n\n|\Z)", s.words, re.M | re.S)
        if found:
            yield variant, found.group(1)


@pytest.mark.parametrize("name", STYLE_NAMES)
def test_what_a_styles_words_say_of_a_variant_is_what_the_variant_plays(name):
    wrong = []
    for variant, said in _variant_lines(name):
        s = styles.style(name, variant)
        if (m := re.search(r"master (-\d+(?:\.\d+)?) LUFS", said)) and float(m[1]) != s.lufs:
            wrong.append(f"{variant}: words say master {m[1]}, the style masters at {s.lufs:g}")
        if (m := re.search(r"swing (0?\.\d+)", said)) and float(m[1]) != s.swing["usual"]:
            wrong.append(f"{variant}: words say swing {m[1]}, the style gives {s.swing['usual']:g}")
        if (m := re.search(r"(\d+) to (\d+) BPM", said)) and not (s.tempo.low <= int(m[1]) and int(m[2]) <= s.tempo.high):
            wrong.append(f"{variant}: words say {m[0]}, the style plays {s.tempo.low:g} to {s.tempo.high:g}")
        elif (m := re.search(r"(?<!to )\b(\d+) BPM", said)) and "to" not in said[:m.start()][-4:] and float(m[1]) != s.tempo.usual:
            wrong.append(f"{variant}: words say {m[0]}, usual is {s.tempo.usual:g}")
    assert not wrong, f"{name}:\n" + "\n".join(wrong)


# (entry, the words that carry the figure, low, high, the styles it speaks of); words since rewritten are not judged
LOUDNESS = [("production.loudness-slower-styles", "about -10 to -9", -10, -9, ("afro_house", "amapiano", "reggaeton"))]


@pytest.mark.parametrize("ident, said, low, high, names", LOUDNESS)
def test_the_loudness_an_entry_asks_is_the_styles(ident, said, low, high, names):
    if said not in entry(ident)["do"]:
        return
    wrong = [f"{name} {variant or ''}: {styles.style(name, variant).lufs:g}" for name in names
             for variant in (None, *styles.style(name).variants) if not low <= styles.style(name, variant).lufs <= high]
    assert not wrong, f"{ident} asks {said!r}; the styles master at: {wrong}"


def test_no_entry_asks_more_swing_than_any_style_allows():
    most = max(styles.style(n, v).swing["most"] for n in STYLE_NAMES for v in (None, *styles.style(n).variants))
    wrong = []
    for file in POOL[:2]:
        for rows in tomllib.loads((LEAN / file).read_text()).values():
            for e in rows:
                for m in re.finditer(r"swing\b[^.;]{0,30}?(0?\.\d+)(?: to (0?\.\d+))?", e["do"]):
                    if max(float(x) for x in m.groups() if x) > most and "triplet" not in m[0]:
                        wrong.append(f"{e['id']}: {m[0]!r}; no style goes past {most:g}")
    assert not wrong, "\n".join(wrong)


def _highpass(role, style):
    return next(d["highpass"] for kind, d in chain_for(role, style) if kind == "eq")


# (role, the words, the figure they give for the usual chain, entry)
HIGHPASS = [("voice", "highpasses at 90 Hz", 90, "production.voice-highpass"),
            ("chords", "cut chords at 180", 180, "production.one-main-low-source"),
            ("lead", "leads at 200 Hz", 200, "production.one-main-low-source"),
            ("percussion", "cuts at 150 Hz", 150, "production.percussion-round-the-voice")]


@pytest.mark.parametrize("role, said, hz, ident", HIGHPASS)
def test_a_highpass_an_entry_calls_usual_is_the_usual_chains(role, said, hz, ident):
    e = entry(ident)
    if said not in e["do"]:
        return
    names = [n for n in STYLE_NAMES if not e.get("styles") or n.replace("_", " ") in e["styles"]]
    got = {n: _highpass(role, n) for n in names}
    assert set(got.values()) == {hz}, f"{ident} says {said!r}; the usual chain of {role}: {got}"


def test_the_cents_are_applied_once():
    """The score tunes a drum with the rest (``cents``); an entry that has the producer add them to the kick's Hz too would
    tune it twice."""
    if "a drum with a note too" not in sc.__doc__:
        return
    said = entry("production.kick-tune-to-the-key")["do"]
    assert not re.search(r"cents.{0,60}multiply", said), said


def test_the_styles_agree_that_the_kick_is_the_zero_of_the_balance():
    assert {styles.style(n, v).balance["kick"] for n in STYLE_NAMES for v in (None, *styles.style(n).variants)} == {0}
