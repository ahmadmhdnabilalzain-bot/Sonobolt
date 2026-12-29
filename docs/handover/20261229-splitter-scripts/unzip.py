import os, shutil, sys, zipfile
want = {"drums", "bass", "vocals", "melody", "beat_bass", "instrumental"}
with zipfile.ZipFile(sys.argv[1]) as z:
    for i in z.infolist():
        base = os.path.basename(i.filename)
        stem, ext = os.path.splitext(base)
        if ext == ".flac" and stem in want:
            with z.open(i) as a, open(os.path.join(sys.argv[2], base), "wb") as b:
                shutil.copyfileobj(a, b)
