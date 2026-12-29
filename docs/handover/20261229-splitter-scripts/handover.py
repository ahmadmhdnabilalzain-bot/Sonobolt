import glob, hashlib, json, re
S = "/tmp/claude-0/s/838170113327/scratchpad/liwa"
def sha(d):
    f = glob.glob(f"{S}/{d}/*.mp3"); return hashlib.sha256(open(f[0], "rb").read()).hexdigest() if f else "deleted after its sheet"
def sheet(p):
    try: t = open(f"{S}/{p}", encoding="utf-8").read()
    except OSError: return None
    out = [f"{m[1]} ({m[2]}/{m[3]})" if m[2] else m[1] for m in (re.match(r"(\w+):(?:.*\(value (-?[\d.]+), limit (-?[\d.]+)\))?", l.strip()[8:]) for l in t.splitlines() if l.strip().startswith("[fault]")) if m]
    return ", ".join(out) or "none"
def qa(d):
    f = glob.glob(f"{S}/{d}/*_qa.json")
    if not f: return "?"
    q = json.load(open(f[0]))
    return ", ".join(f"{c['name']} ({round(float(c['value']), 2) if isinstance(c.get('value'), (int, float)) else c.get('value')}/{c.get('limit')})" for c in q.get("checks") or [] if c.get("judged") and not c.get("passed") and not c.get("advisory")) or "none"
old = "before 22785a54 (never reads beat_bass/instrumental: rebuild)"
rows = []
def add(n, head, d, sh=None, note=""):
    s = sheet(sh) if sh else None
    rows.append(f"| {n} | {head} | {('sheet: ' + s) if s is not None else ('build checks: ' + qa(d))} | {sha(d)} | {note} |")
for n in (53, 54, 55, 57, 58, 64, 72, 86, 87, 89): add(n, "ac240479", f"OUT2/{n}")
for n in (59, 63): add(n, "991c7412", f"OUT/{n}")
add(69, "1037e0f2, sheet 1d946b70", "ROUND20/69/build", "sheetsI_69/song-01.txt", "approved and sent; mix_out is a way-out line")
add(82, "ac240479-era", "OUT3/82")
for n in (96, 101, 103): add(n, old, f"OUT8/{n}")
add(97, "1037e0f2, sheet 1d946b70", "OUT20/97", "sheetsI_97/song-01.txt", "approved and sent")
add(102, "22785a54 + grid baab6e4e, sheet by that head", "OUT18/102", "sheets18_102/song-01.txt", "known doubled kick, bar 10")
add(111, "1037e0f2, sheet 1d946b70", "ROUND20/111/build", "sheetsI_111/song-01.txt", "approved and sent")
add(112, "22785a54", "OUT8/112", "sheets112/song-01.txt")
add(113, "1037e0f2, sheet 1d946b70", "OUT20/113", "sheetsI_113/song-01.txt", "not sent to the DJ")
add(115, "22785a54 + grid baf1400d", "OUT19/115", "sheets19_115/song-01.txt", "intro drop is the song's own stop; made beat should carry it")
for n in (116, 117, 120, 121): add(n, "e7f9c739 (old low_sixteenths placement)", f"SURVEY/OUT/{n}", f"SURVEY/sheets/{n}.txt")
add(118, "51fba0b6", "ROUND21/118/build", "ROUND21/118/sheet-1.txt", "timing by drums not judgeable")
add(119, "1d946b70 (kept build, no sheet of it)", "OUT25/119", None)
add("119 (survey)", "e7f9c739", "SURVEY/OUT/119", "SURVEY/sheets/119.txt", "sheet lines of the survey build")
add(122, "1d946b70, intro-only", "ROUND25/122/build", "ROUND25/122/sheet-1.txt", "DJ: usable, beat 1 open")
add(124, "3327b874, intro-only", "SURVEY3/OUT/124", "SURVEY3/sheets/124.txt", "maps_tried in the text")
add(129, "70b7ec54 round", "ROUND/129/build", None, "set-order session's song")
print("\n".join(rows))
