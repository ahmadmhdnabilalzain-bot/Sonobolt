"""One splitter (owner, 28 Dec 2026: "we have our splitter now and we wont use anything else"). No other splitter's name
or weights may come back under src/, deploy/ or tools/. The few allowed lines are names of files and folders that songs
prepared earlier sit in, word lists that keep method names from customers, and Mega53's own release file name."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ("src", "deploy", "tools")

OTHER = re.compile(r"demucs|mvsep|aiode|spleeter|open[-_ ]?unmix|\bumxl|\bscnet|mdx[-_ ]?(net|23c)|bs-?roformer[-_ ]sw|"
                   r"audioshake|lalal\.?ai|moises[-_ ]?(ai|light)|mel[-_]?band[-_ ]?roformer[-_ ]?big|syh99999|\bep_17|\bbsr4|"
                   r"stems_sonobolt|sonobolt-splitter-1|stemlab|model_bs_roformer|\.ckpt[\"'].*https?://", re.I)

# (file glob, the exact text allowed there): removed from a line before it is searched
ALLOWED = [
    ("src/djai/lean/splitter.py", 'FOLDER = "htdemucs"'),
    ("src/djai/lean/splitter.py", "<stems>/htdemucs/mega/"),
    # prepared songs: a transcript, a stems folder and a provider name already written to disk
    ("*", "asr_mvsep.json"),
    ("*", '== "MVSEP"'),
    ("src/djai/lean/analyze.py", "prepared from MVSEP stems"),
    ("src/djai/lean/djedit.py", "for MVSEP stems"),
    ("src/djai/lean/music/track.py", '"stems/mvsep"'),
    ("src/djai/lean/structure/features.py", '"stems" / "mvsep"'),
    ("src/djai/lean/ears/reference.py", 'q / "mvsep" / "vocals.wav"'),
    ("tools/local/*", "work/mvsep"),
    ("tools/local/README.md", "`mvsep/NN/` (stems of songs prepared earlier)"),
    # words that must never reach a customer or the copyright deposit
    ("src/djai/lean/web/views.py", "demucs|whisper|mvsep"),
    ("tools/legal/ip_deposit.py", 'r"roformer|demucs|mdx-?net|'),
    ("tools/legal/ip_deposit.py", "essentia|mvsep|runpod"),
    ("tools/qa/e2e_job.py", "stem|demucs|critic|whisper|mvsep"),
    # Mega53's own file names, as its author released them
    ("src/djai/lean/stems_local.py", "mvsep_mega_model_bs_roformer_53_stems"),
    ("tools/*", "mvsep_mega_model_bs_roformer_53_stems"),
    # disk clean-up: names old folders on the owner's PC in order to delete them
    ("tools/local/clean_sonobolt.py", "stemlab"),
    ("tools/local/clean_sonobolt.py", "weights/spleeter"),
    ("tools/local/clean_sonobolt.py", "weights/scnetxl"),
    ("tools/local/README.md", "stemlab"),
    ("tools/dj_ear/KINDS.md", "htdemucs"),          # the record of a measurement made before the splitter changed
]


def files():
    for folder in FOLDERS:
        for p in sorted((ROOT / folder).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and "node_modules" not in p.parts:
                yield p


def test_no_other_splitter_is_named():
    found = []
    for p in files():
        rel = p.relative_to(ROOT)
        assert not OTHER.search(rel.as_posix()), f"{rel}: a file named after another splitter"
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            for glob, ok in ALLOWED:
                if rel.match(glob):
                    line = line.replace(ok, "")
            if OTHER.search(line):
                found.append(f"{rel}:{n}: {line.strip()[:120]}")
    assert not found, "another splitter is back:\n" + "\n".join(found)


def test_the_folder_name_is_only_a_path():
    """``htdemucs`` is written once, as the folder's name; everything else reads ``splitter.FOLDER``."""
    hits = [p.relative_to(ROOT).as_posix() for p in files() if p.suffix == ".py" and re.search(r"""["']htdemucs["']""", p.read_text(encoding="utf-8"))]
    assert hits == ["src/djai/lean/splitter.py"]


def test_the_only_weights_are_mega53():
    from djai.lean import stems_local as L
    from djai.lean.splitter_service import model as M
    assert list(L.MODELS) == [M.NAME] == ["mega"]
    urls = [u for p in files() if p.suffix in (".py", ".sh", ".json", ".yaml", ".yml", "")
            for u in re.findall(r"https?://[^\s\"']+\.(?:ckpt|th|pth|onnx|pt|safetensors)\b", p.read_text(encoding="utf-8", errors="ignore"))]
    # Mega53's URL is built from stems_local.RELEASE; Cnn14 is the genre tagger, not a splitter
    assert [u for u in urls if "/Cnn14_" not in u] == []


def test_no_requirement_brings_another_splitter_in():
    for name in ("pyproject.toml", "constraints-lean.txt", "deploy/Dockerfile", "deploy/splitter/Dockerfile"):
        assert not OTHER.search((ROOT / name).read_text(encoding="utf-8")), name
