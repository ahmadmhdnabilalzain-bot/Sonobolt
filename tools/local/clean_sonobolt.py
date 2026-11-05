"""Clear redundant Sonobolt files. Explicit list only. Prints the list and changes nothing unless run with --go.

Never touches: code on GitHub, work/tracks, work/inputs, work/mvsep, MP3s, the newest mixes, end-to-end data,
active worktrees, the old checkout's .git, source or benchmarks, or anything outside this project.
"""
import fnmatch
import os
import shutil
import stat
import subprocess
import sys
import time

GO = "--go" in sys.argv
LEAN = os.environ.get("DJ", "C:/Users/Opera/Projects/DJAI-lean")
OLD = os.environ.get("DJAI_MAIN_CHECKOUT", "C:/Users/Opera/Projects/DJAI")
DESK = os.environ.get("DJAI_DESKTOP", "C:/Users/Opera/OneDrive/Desktop")
KEEP_OUT = {"e2e_data", "integrated2_new10", "integrated2_b204ebe_new10", "lyric_video_owner", "lyric_video_test", "parts"}
SCRATCH_FILES = ("*.npy", "*.wav")
SCRATCH_DIRS = {"decks", "deck_signals"}
RECENT_S = 4 * 3600
WORKTREES = """attest audit compliance critic2 e2e ears1 flow fonts found genre infra integ jobiso kit legacy legal lift logo
melody music notes render round2-edits round2-levels social splitmix splitstr standards stemcheck structure study""".split()
FOLDERS = [
    f"{LEAN}/stemlab/out", f"{LEAN}/stemlab/scratch", f"{LEAN}/stemlab/weights/sw", f"{LEAN}/stemlab/weights/spleeter",
    f"{LEAN}/stemlab/weights/scnetxl", f"{LEAN}/numba-cache", f"{OLD}/.runtime", f"{OLD}/demo-output", f"{OLD}/outputs",
    f"{OLD}/.pytest-tmp", f"{OLD}/.pytest_cache", f"{OLD}/.venv", f"{OLD}/models",
]
SHORTCUTS = ["DJAI Music Analyzer.lnk", "DJAI Analysis Demo.lnk", "AI DJ Mixer.lnk", "AI DJ - Add Songs.lnk"]


def size(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.lstat(os.path.join(root, name)).st_size
            except OSError:
                pass
    return total


def force(func, path, _exc):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def remove(path):
    if os.path.isdir(path):
        shutil.rmtree(path, onerror=force)
    elif os.path.exists(path):
        os.remove(path)


def git(cwd, *args):
    return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, errors="replace")


def scratch_items():
    out = f"{LEAN}/work/out"
    now = time.time()
    for name in sorted(os.listdir(out)):
        run = os.path.join(out, name)
        if name in KEEP_OUT or not os.path.isdir(run):
            continue
        for root, dirs, files in os.walk(run):
            for found in [d for d in dirs if d in SCRATCH_DIRS]:
                path = os.path.join(root, found)
                if now - os.path.getmtime(path) > RECENT_S:
                    yield path
                dirs.remove(found)
            for found in files:
                path = os.path.join(root, found)
                if any(fnmatch.fnmatch(found, p) for p in SCRATCH_FILES) and now - os.path.getmtime(path) > RECENT_S:
                    yield path


def main():
    freed = 0
    groups = {"Test-mix temporary files": list(scratch_items()), "Old generated folders": [p for p in FOLDERS if os.path.exists(p)]}
    for title, items in groups.items():
        total = sum(size(p) for p in items)
        freed += total
        print(f"{title}: {len(items)} items, {total / 1e9:.1f} GB", flush=True)
        if len(items) < 20:
            for path in items:
                print(f"  {path}  {size(path) / 1e9:.2f} GB")
        if GO:
            for i, path in enumerate(items, 1):
                try:
                    remove(path)
                except OSError as err:
                    print(f"  could not remove {path}: {err}", flush=True)
                if len(items) < 20 or i % 50 == 0:
                    print(f"  cleared {i} of {len(items)}", flush=True)
    git(OLD, "fetch", "-q", "origin")
    main_sha = git(OLD, "rev-parse", "origin/main").stdout.strip()
    done = skipped = 0
    for name in WORKTREES:
        path = f"{LEAN}/{name}"
        if not os.path.isdir(path):
            continue
        clean = not git(path, "status", "--porcelain").stdout.strip()
        merged = git(path, "merge-base", "--is-ancestor", "HEAD", main_sha).returncode == 0
        if not (clean and merged):
            print(f"  kept {name}: changed or not on main")
            skipped += 1
            continue
        freed += size(path)
        done += 1
        if GO:
            result = git(OLD, "worktree", "remove", path)
            print(f"  removed code copy {name}" if result.returncode == 0 else f"  could not remove {name}: {result.stderr.strip()[:120]}", flush=True)
    print(f"Finished code copies, all on GitHub: {done} removed or removable, {skipped} kept")
    for name in SHORTCUTS:
        path = f"{DESK}/{name}"
        if os.path.exists(path):
            print(f"Old desktop shortcut: {name}")
            if GO:
                os.remove(path)
    print(f"{'Freed' if GO else 'Would free'} about {freed / 1e9:.1f} GB. {'Done.' if GO else 'Nothing changed. Add --go to clear.'}")


if __name__ == "__main__":
    main()
