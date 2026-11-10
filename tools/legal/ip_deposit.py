"""Build the identifying deposit for the UAE Ministry of Economy and Tourism's "Intellectual Works Rights Registration"
(docs/legal/IP-FILING.md, DJAI-273 and 274): a PDF that proves who wrote the Sonobolt software, without the mixing engine.

What goes in, and nothing else:
* a cover page: the work's title and type, the creation dates read from Git, and the Git commit that fixes the whole
  program's state on the day of the deposit (so the withheld part can be shown later, from the private repository);
* an inventory of the deposited files (path and line count) and one line for the withheld part (a file and line count
  only: no file name of the engine is printed, since the names themselves describe the method);
* a source listing of the deposited files, in a fixed order, cut to its first and last ``--pages`` pages (25 each by
  default) when it is longer than twice that.

Deposited: the website and app front-end (``FRONT``: the pages, scripts and styles the browser runs, already public in
minified form) and the web layer's accounts, orders-free plumbing, payments, email, invoices, legal and security code
(``WEB``). Never deposited: the mix engine (``src/djai/lean`` outside ``web/``), the web files that drive it, the
legal texts' drafting notes, data, tests and tools. Every deposited file is read before it goes in, and any file
naming a model, library or engine step (``METHOD``) stops the build.

The PDF is printed by a local Chrome, Chromium or Edge in headless mode (``--chrome`` or ``CHROME`` to name one); the
HTML is kept beside it, so without a browser the HTML can be printed to PDF by hand. Output goes outside Git.

    python tools/legal/ip_deposit.py [--out DIR] [--pages 25] [--repo .]
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TITLE = "Sonobolt"
WORK_TYPE = "Computer program (web application and website)"
LINES_PER_PAGE = 56
# The website and the app pages, as the browser runs them (site-v3/build.mjs bundles these). Not the legal texts, the
# concept scenes' measured data or the build tools.
FRONT = ["site-v3/src/chrome.mjs", "site-v3/src/nav.js", "site-v3/src/limits.js", "site-v3/src/consent.js",
         "site-v3/src/consent-filter.js", "site-v3/src/ui/idle.js", "site-v3/src/ui/parts.js",
         "site-v3/src/pages/_md.mjs", "site-v3/src/pages/home.mjs", "site-v3/src/pages/pricing.mjs",
         "site-v3/src/pages/questions.mjs", "site-v3/src/pages/about.mjs", "site-v3/src/pages/contact.mjs",
         "site-v3/src/pages/terms.mjs", "site-v3/src/pages/privacy.mjs", "site-v3/src/pages/copyright.mjs",
         "site-v3/src/pages/404.mjs", "site-v3/src/pages-js/forms.js", "site-v3/src/css/site.css",
         "site-v3/src/app/pages.mjs", "site-v3/src/app/copy.mjs", "site-v3/src/app/css.mjs", "site-v3/src/app/api.js",
         "site-v3/src/app/auth.js", "site-v3/src/app/create.js", "site-v3/src/app/mixes.js",
         "site-v3/src/app/account.js", "site-v3/src/app/world/world.js", "site-v3/src/app/world/peaks.js",
         "site-v3/src/app/world/lanes.js", "site-v3/src/app/world/landscape.js", "site-v3/src/app/world/cut.js"]
# The web layer's parts that have nothing to do with how a mix is made.
WEB = ["src/djai/lean/web/context.py", "src/djai/lean/web/background.py", "src/djai/lean/web/no_store.py",
       "src/djai/lean/web/security.py", "src/djai/lean/web/guards.py", "src/djai/lean/web/geo.py",
       "src/djai/lean/web/zipsafe.py", "src/djai/lean/web/avscan.py", "src/djai/lean/web/statefile.py",
       "src/djai/lean/web/health.py", "src/djai/lean/web/sitepage.py", "src/djai/lean/web/compliance.py",
       "src/djai/lean/web/notices.py", "src/djai/lean/web/accounts.py", "src/djai/lean/web/payments.py",
       "src/djai/lean/web/invoices.py", "src/djai/lean/web/mail.py", "src/djai/lean/web/alerts.py",
       "src/djai/lean/web/routes/auth.py", "src/djai/lean/web/routes/payments.py", "src/djai/lean/web/routes/public.py",
       "src/djai/lean/web/routes/mixes.py", "src/djai/lean/web/routes/admin.py"]
# The whole program, for the withheld count: everything the image or the website is built from.
PROGRAM = [("src", (".py",)), ("site-v3/src", (".mjs", ".js", ".css")), ("site-v3/concepts", (".js", ".mjs")),
           ("site-v3", (".mjs",))]
METHOD = re.compile(r"roformer|demucs|mdx-?net|cnn14|panns|whisper|beat.?this|madmom|librosa|essentia|mvsep|runpod|musdb|"
                    r"audioset|rubberband|pyloudnorm|audiobox|stems?_|setplan|chooser|\bcritic|chorus|downbeat|phrase|"
                    r"(?:stem|source|vocal)s? separat|separat\w* (?:the )?(?:stems?|vocals?)|camelot_|key detection", re.I)


def git(*args: str, repo: Path = ROOT) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True).stdout.strip()


def first_date(path: str, repo: Path) -> str:
    out = git("log", "--reverse", "--format=%ad", "--date=short", "--", path, repo=repo).splitlines()
    return out[0] if out else "unknown"


def program_files(repo: Path) -> list[Path]:
    seen = set()
    for base, exts in PROGRAM:
        root = repo / base
        if not root.is_dir():
            continue
        walk = root.iterdir() if base == "site-v3" else root.rglob("*")
        for f in walk:
            if f.is_file() and f.suffix in exts and "node_modules" not in f.parts and "__pycache__" not in f.parts:
                seen.add(f.resolve())
    return sorted(seen)


def line_count(f: Path) -> int:
    return len(f.read_text(encoding="utf-8", errors="replace").splitlines())


def deposited(repo: Path) -> list[Path]:
    files = []
    for rel in FRONT + WEB:
        f = repo / rel
        if not f.is_file():
            raise SystemExit(f"listed for the deposit but missing: {rel}")
        if m := METHOD.search(f.read_text(encoding="utf-8")):
            raise SystemExit(f"{rel} names part of the method ({m[0]!r}): take it out of the deposit or fix the file")
        files.append(f)
    return files


def pages_of(files: list[Path], repo: Path) -> list[list[str]]:
    """The listing, LINES_PER_PAGE lines a page: each file starts on a new page under its path."""
    pages = []
    for f in files:
        lines = [f"==== {f.relative_to(repo).as_posix()} ===="] + f.read_text(encoding="utf-8").splitlines()
        for i in range(0, len(lines), LINES_PER_PAGE):
            pages.append(lines[i:i + LINES_PER_PAGE])
    return pages


def build_html(repo: Path, keep_each_end: int) -> tuple[str, dict]:
    files = deposited(repo)
    rels = {f.resolve() for f in files}
    allf = program_files(repo)
    withheld = [f for f in allf if f not in rels]
    commit, when = git("rev-parse", "HEAD", repo=repo), git("log", "-1", "--format=%ad", "--date=short", repo=repo)
    facts = {
        "title": TITLE, "type": WORK_TYPE, "commit": commit, "commit_date": when,
        "first_commit": first_date(".", repo), "engine_first": first_date("src/djai/lean", repo),
        "website_first": first_date("site-v3", repo), "app_pages_first": first_date("site-v3/src/app", repo),
        "deposited_files": len(files), "deposited_lines": sum(line_count(f) for f in files),
        "withheld_files": len(withheld), "withheld_lines": sum(line_count(f) for f in withheld),
    }
    pages = pages_of(files, repo)
    total = len(pages)
    if total > 2 * keep_each_end:
        shown = [(i + 1, p) for i, p in enumerate(pages[:keep_each_end])] + \
                [(total - keep_each_end + i + 1, p) for i, p in enumerate(pages[-keep_each_end:])]
        cut = f"Pages 1 to {keep_each_end} and {total - keep_each_end + 1} to {total} of {total}."
    else:
        shown, cut = list(enumerate(pages, 1)), f"All {total} pages."
    facts.update(listing_pages=total, listing_note=cut)
    e = html.escape
    inventory = "".join(f"<tr><td>{e(f.relative_to(repo).as_posix())}</td><td class=n>{line_count(f)}</td></tr>" for f in files)
    cover = f"""<section class=page>
<h1>{e(TITLE)}</h1>
<p class=sub>{e(WORK_TYPE)}: identifying material for registration</p>
<table class=facts>
<tr><th>Title of the work</th><td>{e(TITLE)}</td></tr>
<tr><th>Type of work</th><td>{e(WORK_TYPE)}</td></tr>
<tr><th>Author</th><td>[to be filled in by the applicant]</td></tr>
<tr><th>Rights holder</th><td>[to be filled in by the applicant]</td></tr>
<tr><th>Created</th><td>From {e(facts['first_commit'])} (first recorded version) to {e(facts['commit_date'])}
(this deposit). Website from {e(facts['website_first'])}; app pages from {e(facts['app_pages_first'])}.</td></tr>
<tr><th>Version deposited</th><td>Git commit {e(commit)}, {e(when)}</td></tr>
<tr><th>What this deposit contains</th><td>The source of the website and app pages and of the web application's account,
payment, email, invoice, legal and security code: {facts['deposited_files']} files, {facts['deposited_lines']} lines.
{e(cut)}</td></tr>
<tr><th>What is withheld</th><td>The rest of the program, {facts['withheld_files']} files and {facts['withheld_lines']}
lines, including the part that makes the mixes, is withheld as confidential information and a trade secret. Its exact
state on this date is fixed by the Git commit above and can be produced from the owner's private repository.</td></tr>
</table>
</section>
<section class=page><h2>Deposited files</h2><table class=inv><tr><th>File</th><th class=n>Lines</th></tr>{inventory}
<tr><td><i>Withheld (trade secret): {facts['withheld_files']} files</i></td><td class=n>{facts['withheld_lines']}</td></tr></table></section>"""
    listing = "".join(
        f"<section class='page src'><div class=pn>{TITLE}, source listing, page {n} of {total}</div><pre>"
        + e("\n".join(lines)) + "</pre></section>" for n, lines in shown)
    doc = f"""<!doctype html><html lang=en><head><meta charset=utf-8><title>{e(TITLE)}: deposit</title><style>
@page {{ size: A4; margin: 14mm 12mm; }}
body {{ font: 11pt/1.45 "Segoe UI", Arial, "Noto Sans", "Noto Sans Arabic", sans-serif; color: #111; }}
.page {{ page-break-after: always; }} .page:last-child {{ page-break-after: auto; }}
h1 {{ font-size: 26pt; margin: 0 0 4mm; }} .sub {{ color: #555; margin: 0 0 8mm; }}
table {{ border-collapse: collapse; width: 100%; }} th, td {{ text-align: left; vertical-align: top; padding: 2mm; border-bottom: 1px solid #ccc; }}
.facts th {{ width: 34%; }} .inv td, .inv th {{ font-size: 9pt; padding: 1mm 2mm; }} .n {{ text-align: right; }}
.pn {{ font-size: 8pt; color: #666; margin-bottom: 2mm; }}
pre {{ font: 7.6pt/1.32 Consolas, "DejaVu Sans Mono", "Courier New", monospace; white-space: pre-wrap; word-break: break-all; margin: 0; unicode-bidi: plaintext; }}
</style></head><body>{cover}{listing}</body></html>"""
    return doc, facts


def find_browser(given: str | None) -> str | None:
    names = [given, os.environ.get("CHROME"), "google-chrome", "chromium", "chromium-browser", "msedge", "chrome",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for n in filter(None, names):
        if Path(n).is_file() or shutil.which(n):
            return shutil.which(n) or n
    return None


def default_out() -> Path:
    return Path("/home/user/research/ip-filing") if Path("/home/user").is_dir() else Path.home() / "sonobolt-ip-filing"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    ap.add_argument("--repo", type=Path, default=ROOT)
    ap.add_argument("--out", type=Path, default=default_out())
    ap.add_argument("--pages", type=int, default=25, help="pages kept from each end of the listing")
    ap.add_argument("--chrome", help="the browser that prints the PDF")
    a = ap.parse_args(argv)
    repo = a.repo.resolve()
    out = a.out.resolve()
    if out == repo or repo in out.parents:
        raise SystemExit("write the deposit outside the repository (--out)")
    out.mkdir(parents=True, exist_ok=True)
    doc, facts = build_html(repo, a.pages)
    page = out / "sonobolt-deposit.html"
    page.write_text(doc, encoding="utf-8")
    for k, v in facts.items():
        print(f"{k}: {v}")
    browser = find_browser(a.chrome)
    if not browser:
        print(f"no Chrome, Chromium or Edge found: open {page} in a browser and print it to PDF")
        return 0
    pdf = out / "sonobolt-deposit.pdf"
    subprocess.run([browser, "--headless=new", "--no-sandbox", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", page.as_uri()], check=True, capture_output=True, timeout=180)
    print(f"pdf: {pdf} ({pdf.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
