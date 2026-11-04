"""Cut fixed instances from the variable fonts in DJAI-lean/work/fonts into work/fonts/_static.

Chromium embeds a variable font in a PDF as nameless Type 3 outlines. Fixed instances embed as
real named TrueType subsets, so the PDF can be checked for fallback fonts by name.

Run: uv run --no-project --with fonttools python make_static_fonts.py <work/fonts>
"""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

# source file, output family, [(wght, wdth or None), ...]
CUTS = [
    ("sora/Sora[wght].ttf", "Sora", [(400, None), (500, None), (600, None)]),
    ("archivo/Archivo[wdth,wght].ttf", "Archivo", [(400, 100), (500, 100), (600, 100), (600, 125)]),
    ("saira/Saira[wdth,wght].ttf", "Saira", [(400, 100), (500, 100), (600, 100), (600, 112)]),
    ("geist/Geist[wght].ttf", "Geist", [(400, None), (500, None), (600, None)]),
    ("geistmono/GeistMono[wght].ttf", "GeistMono", [(400, None), (500, None)]),
    ("martianmono/MartianMono[wdth,wght].ttf", "MartianMono", [(400, 100), (600, 100)]),
    ("hostgrotesk/HostGrotesk[wght].ttf", "HostGrotesk", [(400, None), (500, None), (600, None)]),
    ("unbounded/Unbounded[wght].ttf", "Unbounded", [(500, None)]),
    ("hankengrotesk/HankenGrotesk[wght].ttf", "HankenGrotesk", [(400, None), (500, None), (600, None), (700, None)]),
    ("readexpro/ReadexPro[HEXP,wght].ttf", "ReadexPro", [(400, None), (500, None), (600, None)]),
    ("alexandria/Alexandria[wght].ttf", "Alexandria", [(500, None)]),
    ("notokufiarabic/NotoKufiArabic[wght].ttf", "NotoKufiArabic", [(500, None)]),
    ("changa/Changa[wght].ttf", "Changa", [(500, None)]),
    ("vazirmatn/Vazirmatn[wght].ttf", "Vazirmatn", [(500, None)]),
    ("cairo/Cairo[slnt,wght].ttf", "Cairo", [(500, None)]),
]

root = Path(sys.argv[1])
out = root / "_static"
out.mkdir(exist_ok=True)
for source, family, cuts in CUTS:
    for wght, wdth in cuts:
        font = TTFont(root / source)
        # Every axis not pinned here stays at its default; pin them all so the result is static.
        location = {a.axisTag: a.defaultValue for a in font["fvar"].axes}
        location["wght"] = wght
        if wdth:
            location["wdth"] = wdth
        font = instantiateVariableFont(font, location)
        name = f"{family}-{wght}" + (f"-W{wdth}" if wdth and wdth != 100 else "")
        for record in font["name"].names:
            if record.nameID in (1, 3, 4, 6, 16):
                record.string = name
        font.save(out / f"{name}.ttf")
        print(name)
assert not any("fvar" in TTFont(p, lazy=True) for p in out.glob("*.ttf")), "a cut is still variable"
