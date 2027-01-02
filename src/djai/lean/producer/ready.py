"""Before a paid run: is everything the run needs here (DJAI-712)? Free and under a minute, so that the first real run does not
die after money is spent.

    python -m djai.lean.producer ready FOLDER --out OUT [--hear] [--style any] [--rights ...] [--source ...]

One line each, ``ok``, ``missing`` or ``not known``, in a plain sentence with what to do; exit 1 on anything missing. ``make``
asks ``stops`` before its first paid call.

What is looked at: the song's folder (the parts the booth's song reads, the sheet's tempo, key and bars, the lyric lines);
OUT outside the checkout, writable and with room; memory and cores; ffmpeg; Surge XT; the recorded sounds of the styles
offered; the tempo reader's weights (the only weights a run needs: the parts come split, and nothing else downloads); the
thinking model and, with ``--hear``, the listening one, each asked for the least there is; the caps, rights and source.

Limits: a line says a thing is there, not that it is good. The api door and the listening service are asked for their list
of models, which is free and proves the key, not that money is left on the account. The client door has no such list: it is
asked one word at low effort, which costs about a cent; the last line says what the check cost. Disk and memory figures are measured on other runs and songs.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from ..booth import sections as section_file
from ..booth.song import FILES, PARTS
from . import agent

MODEL_ENV, VIA_ENV, KEY_ENV = "DJAI_PRODUCER_MODEL", "DJAI_PRODUCER_VIA", "ANTHROPIC_API_KEY"
CAP_USD, EARS_CAP_USD = 5.0, 1.50
SONG_ARRAYS = ("mix", *PARTS.values(), *FILES)        # the booth's song reads exactly these beside song.json
BUILD = "python -m djai.lean.booth.deck RECORDING STEMS OUT NO"
# The most one process of the chain held (render with checks): GB, the song's store number, and the commit whose handover
# records the measurement (the agent's whole loop, 2 January). A longer song, 99, held 9.3 GB there. One place to set it anew.
MEASURED_PEAK = (7.9, 66, "99276cd3")
LONG_PEAK_GB = 9.3
NEED_GB, LONG_SONG_GB = math.ceil(MEASURED_PEAK[0]), LONG_PEAK_GB + 0.2
NEED_CORES = 4
# Room for one run: the tracks kept for reuse (at most 4 GB, ``render``; 3.8 GB after whole runs of four songs) and the run's
# own folder (229 MB after a whole stand-in run of song 95, 8 turns, 2 January).
NEED_DISK_GB = 5.0
DISK_FROM = "4 GB of kept tracks at most, and a run's folder, which was 0.23 GB on song 95"
PROBE_S = 40
WEIGHTS = "beat_this-final0.ckpt"


@dataclass(frozen=True)
class Line:
    state: str          # "ok" | "missing" | "not known"
    name: str
    text: str
    usd: float | None = 0.0     # what finding it out cost; None: a paid question was asked and no price was named


def _refusal(code) -> str | None:
    return {401: "the key was refused (401): set a key that is valid", 403: "the key may not use it (403): give the key that right",
            404: "there is no model of that name (404): check the name"}.get(code)


class Machine:
    """The facts of this machine and the two services; a test stands in for any of them."""

    def __init__(self, api: Callable | None = None, command: Callable = subprocess.run, get: Callable | None = None):
        self._api, self._command, self._get = api, command, get

    def free_gb(self) -> float | None:
        """Memory a new process may still take: the machine's, and within a container's own limit."""
        try:
            free = next(int(x.split()[1]) for x in Path("/proc/meminfo").read_text().splitlines() if x.startswith("MemAvailable:")) / 1024 ** 2
        except (OSError, StopIteration, ValueError):
            return None
        try:
            limit = Path("/sys/fs/cgroup/memory.max").read_text().strip()
            used = int(Path("/sys/fs/cgroup/memory.current").read_text())
            if limit != "max":
                free = min(free, (int(limit) - used) / 1024 ** 3)
        except (OSError, ValueError):
            pass
        return free

    def cores(self) -> int:
        return len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)

    def disk_gb(self, path: Path) -> float:
        while not path.exists():
            path = path.parent
        return shutil.disk_usage(path).free / 1024 ** 3

    def which(self, name: str) -> str | None:
        return shutil.which(name)

    def surge_missing(self) -> str:
        return agent.surge_missing()

    def pack_gaps(self, styles: list[str]) -> list[str]:
        """The packs that hold recordings a style of ``styles`` plays and this machine lacks, by name."""
        from . import credits, examples, sound_registry
        from . import styles as style_tables

        known, wanted = sound_registry.sounds(), set()
        for name in styles:
            wanted |= {n for n in known if n.startswith(f"kit.{name}_")}
            if name in examples.names():
                wanted |= {t.get("sound") for t in examples.example(name).get("tracks", [])}
            table = style_tables.style(name)
            wanted |= {p.sound for p in table.drums} | {table.bass.get("sound"), table.chords.get("sound")}
        away = [n for n in wanted if n in known and not known[n].ready() and known[n].needs != "surge"]
        return sorted({pack.name for n in away for pack, _ in credits.sources(n) or []})

    def weights_missing(self) -> str:
        # where torch.hub keeps them, worked out without torch: loading it costs the run's parent 0.46 GB for as long as it lives
        cache = os.environ.get("XDG_CACHE_HOME") or "~/.cache"
        home = Path(os.environ.get("TORCH_HOME") or Path(cache) / "torch").expanduser()
        there = home / "hub" / "checkpoints" / WEIGHTS
        return "" if there.is_file() else (f"the tempo reader's weights are not here ({there}): fetch them with python -c "
                                           "\"from beat_this.inference import load_checkpoint; load_checkpoint('final0')\"")

    def model(self, env) -> tuple[str, str, float | None]:
        """``(state, text, dollars)``: the thinking model, asked the least there is through the door ``env`` names."""
        name, via = env.get(MODEL_ENV, "").strip(), env.get(VIA_ENV, "client").strip().lower()
        if via == "api":
            return self._listed(name, env.get(KEY_ENV, "").strip())
        with tempfile.TemporaryDirectory() as room:
            try:
                got = self._command(["claude", "-p", "--model", name, "--effort", "low", "--tools", "", "--strict-mcp-config",
                                     "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
                                     "--output-format", "json"], input="Answer: OK", capture_output=True, text=True, cwd=room,
                                    timeout=PROBE_S)
                said = json.loads(got.stdout)
            except subprocess.TimeoutExpired:
                return "missing", f"no answer from the claude command in {PROBE_S} s: run it once yourself and sign in", None
            except (OSError, ValueError) as exc:
                return "missing", f"the claude command gave no answer ({type(exc).__name__}): run it once yourself and sign in", None
        usd = said.get("total_cost_usd")
        usd = float(usd) if isinstance(usd, (int, float)) else None
        if said.get("is_error"):
            text = str(said.get("result", ""))[:160]
            return "missing", f"the claude command refused ({text}): sign in again, or set {VIA_ENV}=api and {KEY_ENV}", usd
        if set(said.get("modelUsage") or {}) != {name}:
            return "missing", f"another model than {name} answered: name a model this account has in {MODEL_ENV}", usd
        return "ok", f"{name} answered through the claude command", usd

    def _listed(self, name: str, key: str) -> tuple[str, str, float]:
        make = self._api
        if make is None:
            import anthropic      # deferred: only the api door needs it

            make = anthropic.Anthropic
        try:
            make(api_key=key, timeout=PROBE_S, max_retries=0).models.retrieve(name)
        except Exception as exc:  # noqa: BLE001 - whatever the service or the network did is said, never the key
            if said := _refusal(getattr(exc, "status_code", None)):
                return "missing", f"the thinking model's service says {said}", 0.0
            return "missing", f"the thinking model's service gave no answer ({type(exc).__name__}): check the network and try again", 0.0
        return "ok", f"the api door answered: the key is good and {name} is there", 0.0

    def ears(self, env) -> tuple[str, str, float]:
        """The listening model's service, asked for its models: free."""
        from .. import listen_api
        from ..listen_api import qwen

        if env.get(listen_api.NAME_ENV, "").strip() != qwen.Qwen.name:
            return "not known", "this listening service has no free question to ask: the run's first listen will show whether it answers", 0.0
        try:
            listen_api.allowed(qwen.Qwen.name)
            key, url = qwen._url()
        except listen_api.ListenerOff as exc:
            return "missing", f"nothing may be sent to the listening model: {exc}", 0.0
        get = self._get
        if get is None:
            import requests      # deferred: only the ears need it

            get = requests.get
        try:
            got = get(url.removesuffix("/chat/completions") + "/models", headers={"Authorization": f"Bearer {key}"}, timeout=PROBE_S)
        except Exception as exc:  # noqa: BLE001 - never the request or the key in the message
            return "missing", f"the listening service gave no answer ({type(exc).__name__}): check the network and its address", 0.0
        if said := _refusal(got.status_code):
            return "missing", f"the listening service says {said}", 0.0
        if got.status_code != 200:
            return "missing", f"the listening service answered {got.status_code}: check {qwen.ENDPOINT_ENV}", 0.0
        return "ok", "the listening service answered and took the key", 0.0


# --------------------------------------------------------------------------- the lines
def _song(folder: Path) -> list[Line]:
    if not folder.is_dir():
        return [Line("missing", "song folder", f"there is no song folder at {folder}: build one with {BUILD}.")]
    gone = [n for n in ("song.json", *(f"{x}.npy" for x in SONG_ARRAYS)) if not (folder / n).is_file()]
    broken = []
    for name in SONG_ARRAYS:
        if (folder / f"{name}.npy").is_file():
            try:
                np.load(folder / f"{name}.npy", mmap_mode="r")
            except (OSError, ValueError, EOFError):                  # EOFError: an empty file, as a killed build leaves
                broken.append(f"{name}.npy")
    if gone or broken:
        said = "; ".join(x for x in (f"lacks {', '.join(gone)}" if gone else "", f"has broken {', '.join(broken)}" if broken else "") if x)
        lines = [Line("missing", "song folder", f"the song folder {said}: build it again with {BUILD}, without --no-sections.")]
    else:
        lines = [Line("ok", "song folder", f"the song folder holds the {len(SONG_ARRAYS)} parts and the sheet.")]
    try:
        sheet = json.loads((folder / "song.json").read_text(encoding="utf-8"))
        absent = [word for word, there in (("tempo", float(sheet.get("bpm") or 0) > 0), ("key", bool((sheet.get("key") or {}).get("key"))),
                                           ("bars", int(sheet.get("bars") or 0) > 0)) if not there]
    except (OSError, ValueError, TypeError, AttributeError):
        absent = ["tempo", "key", "bars"]
    lines.append(Line("missing", "tempo, key and bars", f"the sheet has no {', '.join(absent)}: build the folder again with {BUILD}.")
                 if absent else Line("ok", "tempo, key and bars", f"the sheet has tempo {float(sheet['bpm']):g}, key {sheet['key']['key']} "
                                                                    f"and {int(sheet['bars'])} bars."))
    try:
        words = bool(section_file.words_of(folder))
        if not words:
            words = any(s.get("lines") for s in (section_file.read(folder) or {}).get("sections", []))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        words = False
    lines.append(Line("ok", "lyric lines", "the sung lines are there.") if words else Line(
        "missing", "lyric lines", f"no lyric lines were read: build the folder again with its words ({BUILD}, without --no-sections)."))
    return lines


def _out(out: Path, machine: Machine) -> list[Line]:
    root = Path(__file__).resolve().parents[4]
    if (root / ".git").exists() and out.resolve().is_relative_to(root):
        return [Line("missing", "output folder", f"{out} lies inside the checkout, which is public: give --out a folder outside it.")]
    try:
        there = next(p for p in (out, *out.parents) if p.exists())
        if not there.is_dir():
            raise OSError(f"{there} is not a folder")
        with tempfile.TemporaryFile(dir=there):
            pass
    except (OSError, StopIteration) as exc:
        return [Line("missing", "output folder", f"{out} cannot be written ({exc}): give --out a folder that can.")]
    lines = [Line("ok", "output folder", f"{out} is outside the checkout and can be written.")]
    free = machine.disk_gb(out)
    lines.append(Line("ok" if free >= NEED_DISK_GB else "missing", "room",
                      f"{free:.0f} GB of disk are free and a run needs {NEED_DISK_GB:g} ({DISK_FROM})."
                      if free >= NEED_DISK_GB else
                      f"only {free:.1f} GB of disk are free and a run needs {NEED_DISK_GB:g} ({DISK_FROM}): make room."))
    return lines


def _machine(machine: Machine, style: str) -> list[Line]:
    from . import styles as style_tables

    free, cores = machine.free_gb(), machine.cores()
    held = f"a run of song {MEASURED_PEAK[1]} held {MEASURED_PEAK[0]:g} GB (measured, {MEASURED_PEAK[2]})"
    if free is None:
        memory = Line("not known", "memory", f"free memory cannot be read here: see that {NEED_GB:g} GB are free.")
    elif free < NEED_GB:
        memory = Line("missing", "memory", f"only {free:.1f} GB of memory is free and {held}: close other programs or use a "
                                           f"machine with {NEED_GB:g} GB free.")
    elif free < LONG_SONG_GB:
        memory = Line("not known", "memory", f"{free:.1f} GB of memory is free: enough where {held}, but a longer song held "
                                             f"{LONG_PEAK_GB:g}.")
    else:
        memory = Line("ok", "memory", f"{free:.1f} GB of memory is free.")
    lines = [memory, Line("ok", "cores", f"{cores} cores.") if cores >= NEED_CORES else Line(
        "not known", "cores", f"{cores} cores, where {NEED_CORES} were measured: the run will take longer.")]
    lines.append(Line("ok", "ffmpeg", "ffmpeg is here.") if machine.which("ffmpeg") else
                 Line("missing", "ffmpeg", "ffmpeg is not here: install it (apt-get install ffmpeg)."))
    surge = machine.surge_missing()
    lines.append(Line("missing", "synthesizer", surge.rstrip(".") + ".") if surge else
                 Line("ok", "synthesizer", "the synthesizer Surge XT is there, or the run was told to go without it."))
    every = style_tables.names()
    asked = every if style == "any" else [style]
    if unknown := [s for s in asked if s not in every]:
        lines.append(Line("missing", "sound packs", f"there is no style {unknown[0]!r}: --style is any or one of {', '.join(every)}."))
    else:
        gaps = machine.pack_gaps(asked)
        lines.append(Line("missing", "sound packs", f"recordings are not here: python -m djai.lean.producer.packs fetch {' '.join(gaps)}.")
                     if gaps else Line("ok", "sound packs", f"the recorded sounds of {', '.join(asked)} are here."))
    why = machine.weights_missing()
    lines.append(Line("missing", "weights", why + ".") if why else Line("ok", "weights", "the tempo reader's weights are here."))
    return lines


def _models(env, hear: bool, machine: Machine) -> list[Line]:
    name, via = env.get(MODEL_ENV, "").strip(), env.get(VIA_ENV, "client").strip().lower()
    if not name:
        thinking = ("missing", f"no thinking model is named (none is built in): set {MODEL_ENV}", 0.0)
    elif via not in ("client", "api"):
        thinking = ("missing", f"{VIA_ENV} is client or api, not {via!r}: set one of the two", 0.0)
    elif via == "api" and not env.get(KEY_ENV, "").strip():
        thinking = ("missing", f"{VIA_ENV} is api and there is no key: set {KEY_ENV}, or {VIA_ENV}=client", 0.0)
    elif via == "client" and not machine.which("claude"):
        thinking = ("missing", f"the client door needs the claude command, which is not here: install it and sign in, or set {VIA_ENV}=api",
                    0.0)
    else:
        thinking = machine.model(env)
    lines = [Line(thinking[0], "thinking model", thinking[1].rstrip(".") + ".", thinking[2])]
    if hear:
        from .. import listen_api

        if not env.get(listen_api.NAME_ENV, "").strip():
            ears = ("missing", f"--hear: no listening adapter is named: set {listen_api.NAME_ENV}, or leave --hear out", 0.0)
        else:
            ears = machine.ears(env)
        lines.append(Line(ears[0], "listening model", ears[1].rstrip(".") + ".", ears[2]))
    return lines


def _answers(hear: bool, cap_usd: float, ears_cap_usd: float, rights: str, source: str) -> list[Line]:
    if cap_usd > 0 and (not hear or 0 < ears_cap_usd):
        caps = Line("ok", "caps", f"the run may spend US${cap_usd:g}" + (f", of it US${ears_cap_usd:g} on listening." if hear else "."))
    else:
        caps = Line("missing", "caps", "a cap is nothing: give --cap-usd" + (" and --ears-cap-usd" if hear else "") + " above 0.")
    return [caps,
            Line("ok", "rights", "the rights were given.") if rights.strip() else
            Line("missing", "rights", "whose permission the remix rests on was not said, and the run would ask: give --rights."),
            Line("ok", "source", "the source was given.") if source.strip() else
            Line("missing", "source", "where the source files come from was not said, and the run would ask: give --source.")]


def check(folder: str | Path, out: str | Path, *, style: str = "any", hear: bool = False, cap_usd: float = CAP_USD,
          ears_cap_usd: float = EARS_CAP_USD, rights: str = "", source: str = "", env=None, machine: Machine | None = None) -> list[Line]:
    """Every line, in the order a person would put them right."""
    env, machine = os.environ if env is None else env, machine or Machine()
    return [*_song(Path(folder)), *_out(Path(out), machine), *_machine(machine, style), *_models(env, hear, machine),
            *_answers(hear, cap_usd, ears_cap_usd, rights, source)]


def cost(lines: list[Line]) -> float | None:
    """What the check itself cost in dollars; None when a paid question was asked and no price was named."""
    return None if any(x.usd is None for x in lines) else round(sum(x.usd for x in lines), 6)


def said(lines: list[Line]) -> str:
    gone, usd = sum(x.state == "missing" for x in lines), cost(lines)
    paid = ("This check asked a paid question, and the door named no price." if usd is None else
            "This check was free." if not usd else f"This check cost about US${max(usd, 0.01):.2f}.")
    return "\n".join([*(f"{x.state:<9}  {x.name}: {x.text}" for x in lines),
                      (f"Not ready: {gone} missing. " if gone else "Ready. ") + paid])


def _of(args, machine: Machine | None) -> list[Line]:
    return check(args.folder, args.out, style=args.style, hear=args.hear, cap_usd=args.cap_usd, ears_cap_usd=args.ears_cap_usd,
                 rights=args.rights, source=args.source, machine=machine)


class Stops(list):
    """The lines of what is missing; ``usd``: what the check cost (see ``cost``), for the run's running total."""

    usd: float | None = 0.0


def stops(args, machine: Machine | None = None) -> Stops:
    """What is missing, for ``make`` to say before its first paid call; empty when the run may start."""
    lines = _of(args, machine)
    out = Stops(x.text for x in lines if x.state == "missing")
    out.usd = cost(lines)
    return out


def run(args, machine: Machine | None = None) -> int:
    lines = _of(args, machine)
    sys.stdout.write(said(lines) + "\n")
    return 1 if any(x.state == "missing" for x in lines) else 0


def parser(sub, caps: tuple[float, float] = (CAP_USD, EARS_CAP_USD)) -> None:
    """The ``ready`` command, with the words ``make`` takes."""
    p = sub.add_parser("ready", help="before a paid run: is everything here? free")
    p.add_argument("folder", type=Path, help="the song's booth folder")
    p.add_argument("--out", type=Path, required=True, help="where the run will write, outside the checkout")
    p.add_argument("--style", default="any", help="any, or one the studio has")
    p.add_argument("--hear", action="store_true", help="the run will use the listening model")
    p.add_argument("--rights", default="", help="whose permission the remix rests on")
    p.add_argument("--source", default="", help="where the source files come from")
    p.add_argument("--cap-usd", type=float, default=caps[0])
    p.add_argument("--ears-cap-usd", type=float, default=caps[1])
