"""The web app against docs/legal: order-page wording, no personal data on a job link, the Terms
tick, takedown notices, strikes, legal pages. The audio engine is mocked; no legal judgement here."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient  # noqa: E402

from djai.lean.web import app as web_app, compliance, retention, statements  # noqa: E402
from djai.lean.web.jobs import Settings  # noqa: E402
from test_lean_web import CREATE_JS, THREE, FakeEngine, sign_in, wait_for  # noqa: E402

from djai.lean.web.statements import sha256 as _sha, shown as _shown  # noqa: E402
SHOWN = _sha(_shown(24))
NAME, EMAIL = "Unique Customer", "unique.customer@example.com"
ORDER = {"preset": "dj", "hours": "1", "name": NAME, "email": EMAIL, "request": "keep my secret order",
         "rights": "1", "age": "1", "terms": "1", "residence": "1", "statements_sha256": SHOWN}
NOTICE = {"kind": "copyright", "signature": "R. Holder", "work": "My Work", "material": "order 123",
          "name": "R. Holder", "address": "1 Main St", "phone": "+1 555 0100", "email": "r@example.org",
          "good_faith": "1", "accurate": "1"}
ADMIN = {"X-Admin-Token": "tok"}
DAY = 86400.0
WEB = Path(web_app.__file__).parent
DOCS = Path(web_app.__file__).resolve().parents[4] / "docs" / "legal"


class Clock:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def env(tmp_path):
    clock = Clock()
    legal = tmp_path / "legal"
    legal.mkdir()
    app = web_app.create_app(Settings(data_dir=tmp_path / "data", cleanup_interval_s=0, admin_token="tok",
                                      legal_dir=legal), FakeEngine(), clock=clock)
    with TestClient(app) as client:
        client.mgr, client.clock, client.legal = app.state.manager, clock, legal
        sign_in(client, name=NAME, email=EMAIL)
        yield client


def order(client, **fields):
    if "name" in fields or "email" in fields:          # A1: whoever orders is the signed-in account
        sign_in(client, name=fields.pop("name", NAME), email=fields.pop("email", EMAIL))
    return client.post("/api/jobs", data={**ORDER, **fields},
                       files=[("files", (n, d, "audio/mpeg")) for n, d in THREE])


def done_job(client, **fields):
    r = order(client, **fields)
    assert r.status_code == 201, r.text
    jid = r.json()["id"]
    wait_for(client, jid, lambda j: j["status"] not in ("queued", "running"))
    return jid


def notices(client):
    return client.get("/api/admin/notices", headers=ADMIN).json()["notices"]


def strike(client, jid):
    r = client.post(f"/api/admin/jobs/{jid}/strike", json={"notice": "N-1"}, headers=ADMIN)
    assert r.status_code == 200, r.text
    return r.json()


# ---------------------------------------------------------------- wording

def test_no_commercial_wording_on_the_page_or_in_the_config(env):
    shown = env.get("/create/").text + env.get("/api/config").text
    assert not re.search(r"(?<!no-)\bstores?\b|\bvenues?\b|say it right|\bhits?\b|\bchart", shown, re.I)
    assert "Full songs" in shown                                        # the preset itself stays


@pytest.mark.parametrize("path", sorted(p for p in WEB.rglob("*") if p.suffix in (".py", ".html")),
                         ids=lambda p: p.name)
def test_no_commercial_phrases_in_the_web_source(path):
    text = path.read_text(encoding="utf-8").lower()
    for phrase in ("say it right", "stores and venues", "background music", "store set", "store playlist",
                   "official video", "public playback"):
        assert phrase not in text


def test_upload_area_says_only_music_the_uploader_has_rights_to(env):
    js = CREATE_JS.read_text(encoding="utf-8")          # the page's script and its strings table (site-v3/src/app)
    copy = (CREATE_JS.parent / "copy.mjs").read_text(encoding="utf-8")
    assert js.index('class="drop"') < js.index("${T.rights}") < js.index('class="rows"')          # said in the upload area, before the list
    assert "/terms/#6" in js[js.index("${T.rights}"):js.index('class="rows"')]
    words = re.search(r"rights: '(.*?)', rightsLink", copy, re.S).group(1)
    assert "right to use" in words and "does not by itself" in words
    ar = re.search(r"rights: '(.*?)', rightsLink", copy[copy.index("  ar: {", copy.index("export const create")):], re.S).group(1)
    assert "يحق لك" in ar and "بحد ذاته" in ar


# ---------------------------------------------------------------- job link

def test_job_link_never_shows_name_or_email_while_the_mix_is_live(env):
    r = order(env)
    assert EMAIL not in r.text and NAME not in r.text
    jid = r.json()["id"]
    assert wait_for(env, jid, lambda j: j["status"] == "done")["result"]["tracklist"]
    for path in ("", "/invoice", "/invoice.html"):
        page = env.get(f"/api/jobs/{jid}{path}")
        assert page.status_code == 200 and EMAIL not in page.text and NAME not in page.text
    named = env.mgr.invoices.get(jid)["customer"]                       # still held for the order record
    assert named == {"name": NAME, "email": EMAIL}


def test_after_expiry_the_job_link_is_a_status_only_and_the_record_stays(env):
    jid = done_job(env)
    env.clock.t += 25 * 3600
    assert env.mgr.cleanup_expired() == [jid]
    body = env.get(f"/api/jobs/{jid}")
    job = body.json()
    assert job["expired"] and job["invoice"]["number"] and env.mgr.get(jid)["audio_deleted"]
    assert job["tracks"] == [] and job["mix"] is None
    for gone in ("songs", "result", "request", "log", "order"):
        assert gone not in job
    for secret in (EMAIL, NAME, "keep my secret order", "Alpha", "Beta Track", "Gamma"):
        assert secret not in body.text
    kept = json.loads((env.mgr.job_dir(jid) / "job.json").read_text(encoding="utf-8"))
    assert kept["order"]["customer"]["email"] == EMAIL and kept["result"]["tracklist"]
    invoice = env.get(f"/api/jobs/{jid}/invoice.html")
    assert invoice.status_code == 200 and EMAIL not in invoice.text and "not shown on this link" in invoice.text


def test_expired_view_applies_on_the_clock_before_the_cleanup_runs(env):
    jid = done_job(env)
    env.clock.t += 25 * 3600
    assert "result" not in env.get(f"/api/jobs/{jid}").json()


def test_named_invoice_needs_the_admin_token_and_escapes(env):
    jid = done_job(env, name="<script>x</script>", email="script@example.com")          # a new account, that name
    url = f"/api/admin/jobs/{jid}/invoice.html"
    assert env.get(url).status_code == 403
    page = env.get(url, headers=ADMIN)
    assert "script@example.com" in page.text and "<script>x" not in page.text and "&lt;script&gt;x" in page.text


# ---------------------------------------------------------------- Terms tick

@pytest.mark.parametrize("value", ["", "0"], ids=["blank", "false"])
def test_terms_tick_is_required_and_nothing_is_stored(env, value):
    r = order(env, terms=value)
    assert r.status_code == 400 and "Terms" in r.json()["detail"]
    assert list(env.mgr.jobs_dir.iterdir()) == [] and env.mgr._jobs == {}


def test_terms_acceptance_and_version_are_in_the_evidence(env):
    jid = order(env).json()["id"]
    rec = json.loads((env.mgr.job_dir(jid) / retention.ATTESTATION_FILE).read_text(encoding="utf-8"))
    assert rec["statements"]["terms"] == {"en": statements.TERMS_STATEMENT, "ar": statements.TERMS_STATEMENT_AR}
    assert rec["terms_version"] == statements.TERMS_VERSION and statements.TERMS_VERSION in statements.TERMS_STATEMENT


def test_terms_tick_on_the_page_is_unticked_and_linked(env):
    page = CREATE_JS.read_text(encoding="utf-8")
    assert "checked" not in re.search(r'<input type="checkbox" data-t="\$\{k\}">', page).group(0)
    docs = page[page.index("const docs"):page.index("show(`", page.index("const docs"))]          # the two document links beside the tick
    assert 'href="/terms' in docs and 'href="/privacy' in docs and 'target="_blank"' in docs
    assert "tick('terms', `${stmt(st.terms)} ${docs}`)" in page          # the server's words, then the links
    assert "fd.append(k, '1')" in page and "b.checked" in page          # sent only for a ticked box


# ---------------------------------------------------------------- takedown notices

def test_notice_is_stored_with_every_required_field(env):
    r = env.post("/copyright", data=NOTICE)
    assert r.status_code == 201
    [rec] = notices(env)
    assert rec["id"] in r.text and rec["kind"] == "copyright" and rec["time_utc"]
    assert rec["fields"] == {k: v for k, v in NOTICE.items() if k not in ("kind", "good_faith", "accurate")}
    assert len(rec["statements"]) == 2 and "penalty of perjury" in rec["statements"][1]


@pytest.mark.parametrize("field", ["signature", "work", "material", "name", "address", "phone", "email",
                                   "good_faith", "accurate"])
def test_notice_missing_a_required_field_is_refused(env, field):
    assert env.post("/copyright", data={**NOTICE, field: ""}).status_code == 400
    assert notices(env) == []


def test_eu_or_other_notice_uses_its_own_shorter_field_list(env):
    data = {"kind": "other", "work": "why", "material": "where", "name": "A", "email": "a@example.org",
            "good_faith": "1"}
    assert env.post("/copyright", data=data).status_code == 201
    assert env.post("/copyright", data={**data, "good_faith": ""}).status_code == 400
    assert [n["kind"] for n in notices(env)] == ["other"]


def test_notice_form_is_on_the_copyright_page_with_every_field(env):
    page = env.get("/copyright").text
    assert page.count('action="/copyright"') == 2
    for key in NOTICE:
        assert f'name="{key}"' in page


def test_stored_notice_text_reaches_no_page_and_cannot_break_the_log(env):
    evil = "<script>alert(1)</script>\n{\"id\":\"forged\"}"
    r = env.post("/copyright", data={**NOTICE, "work": evil})
    assert r.status_code == 201 and "alert" not in r.text and "alert" not in env.get("/copyright").text
    listing = env.get("/api/admin/notices", headers=ADMIN)
    assert listing.headers["content-type"].startswith("application/json")
    [rec] = listing.json()["notices"]
    assert rec["id"].startswith("N-") and "<script>" in rec["fields"]["work"]   # kept as sent, served as JSON
    assert "Content-Security-Policy" in r.headers


def test_notice_size_limits(env):
    assert env.post("/copyright", data={**NOTICE, "name": "x" * 201}).status_code == 400
    assert env.post("/copyright", data={**NOTICE, "work": "x" * (compliance.NOTICE_MAX_BYTES + 1)}).status_code == 413
    assert notices(env) == []


def test_notice_rate_limit_per_client_then_recovers(env):
    codes = [env.post("/copyright", data=NOTICE).status_code for _ in range(11)]
    assert codes == [201] * 10 + [429] and len(notices(env)) == 10
    env.clock.t += 3601
    assert env.post("/copyright", data=NOTICE).status_code == 201


def test_rate_limit_has_an_overall_cap_and_forgets_idle_clients():
    limit = compliance.RateLimit(per_client=5, overall=3)
    assert [limit.allow(c, 0.0) for c in "abcd"] == [True, True, True, False]
    assert limit.allow("e", 86400.0) is True and set(limit._hits) == {"e"}


def test_admin_routes_need_the_token(env):
    assert env.get("/api/admin/notices").status_code == 403
    assert env.get("/api/admin/strikes").status_code == 403
    assert env.post("/api/admin/jobs/" + "0" * 32 + "/strike", json={}).status_code == 403
    assert env.post("/api/admin/strikes/S-1/remove", json={}).status_code == 403


# ---------------------------------------------------------------- strikes

def test_repeat_infringer_is_refused_at_three_strikes_and_nothing_is_stored(env):
    jobs = [done_job(env) for _ in range(3)]
    assert strike(env, jobs[0])["refused"] is False and strike(env, jobs[1])["refused"] is False
    assert order(env).status_code == 201                                # two strikes still order
    assert strike(env, jobs[2])["refused"] is True
    before = set(env.mgr._jobs)
    r = order(env, email="Unique.Customer+new@EXAMPLE.com")             # same mailbox, other spelling
    assert r.status_code == 403 and "Copyright Policy" in r.json()["detail"]
    assert set(env.mgr._jobs) == before
    assert order(env, email="someone.else@example.com").status_code == 201


def test_the_strike_log_holds_a_keyed_hash_and_no_email(env):
    strike(env, done_job(env))
    log = (env.mgr.data / "strikes.jsonl").read_text(encoding="utf-8")
    assert EMAIL not in log and json.loads(log)["email_hash"] == compliance.email_hash(EMAIL, env.mgr.data)


def test_three_strikes_within_any_12_months_is_permanent_and_slower_ones_are_not(tmp_path):
    s = compliance.Strikes(tmp_path)
    for t in (0.0, 100 * DAY, 200 * DAY):
        s.add("a@example.com", t, job_id="j")
    for t in (0.0, 200 * DAY, 400 * DAY, 600 * DAY):
        s.add("b@example.com", t, job_id="j")
    assert s.refused("a@example.com") is True                           # no clock involved: it never wears off
    assert s.refused("b@example.com") is False                          # never three inside 12 months


def test_removing_a_strike_lifts_the_refusal_and_keeps_the_history(env):
    jobs = [done_job(env) for _ in range(3)]
    ids = [strike(env, j)["strike"]["id"] for j in jobs]
    assert order(env).status_code == 403
    assert env.post(f"/api/admin/strikes/{ids[0]}/remove", json={"note": "counter-notice stands"},
                    headers=ADMIN).json() == {"removed": ids[0]}
    assert env.post(f"/api/admin/strikes/{ids[0]}/remove", json={}, headers=ADMIN).status_code == 404
    assert {s["id"] for s in env.get("/api/admin/strikes", headers=ADMIN).json()["strikes"]} == set(ids[1:])
    assert order(env).status_code == 201
    assert ids[0] in (env.mgr.data / "strikes.jsonl").read_text(encoding="utf-8").split('"removes"')[0]


# ---------------------------------------------------------------- legal pages

def test_markdown_renderer_escapes_first_and_drops_comments():
    out = compliance.render_markdown("# T <b>\n\n<!-- secret\nnote -->\n1.1 **Bold** <script>x</script> [COMPANY]\n\n"
                                     "- item\n\n> quote\n\n| A | B |\n|---|---|\n| c <i> | d |\n")
    assert "<h1>T &lt;b&gt;</h1>" in out and "secret" not in out and "<script>" not in out
    assert "<b>Bold</b>" in out and "[COMPANY]" in out and "<li>item</li>" in out
    assert "quote<br>" in out and "<blockquote>" in out
    assert "<tr><th>A</th><th>B</th></tr>" in out and "<tr><td>c &lt;i&gt;</td><td>d</td></tr>" in out


@pytest.mark.parametrize("path, name", [("/terms", "TERMS.md"), ("/privacy", "PRIVACY.md")])
def test_legal_page_carries_a_draft_banner_until_the_placeholders_are_filled(env, path, name):
    missing = env.get(path)
    assert missing.status_code == 404 and "Draft" in missing.text
    (env.legal / name).write_text("# Title\n\nRun by [COMPANY].\n", encoding="utf-8")
    page = env.get(path)
    assert page.status_code == 200 and "[COMPANY]" in page.text and 'class="draft"' in page.text
    (env.legal / name).write_text("# Title\n\nRun by Acme.\n", encoding="utf-8")
    page = env.get(path)
    assert 'class="draft"' not in page.text
    for doc in ("terms", "privacy", "copyright"):          # the page is the site's own template: its footer links the documents
        assert f'href="https://sonobolt.com/{doc}/"' in page.text
    assert "<h1>Title</h1>" in page.text and "Host Grotesk" in page.text and "location.replace" not in page.text


def test_order_page_links_the_documents_in_its_footer(env):
    for page in ("/create/", "/ar/create/"):
        footer = re.search(r'<footer class="ft">.*?</footer>', env.get(page).text, re.S).group(0)
        for doc in ("terms", "privacy", "copyright"):
            assert re.search(rf'href="https://sonobolt\.com/(ar/)?{doc}/"', footer), (page, doc)          # the documents, on the marketing site


@pytest.mark.skipif(not (DOCS / "TERMS.md").exists(), reason="docs/legal/TERMS.md is not on this branch yet")
def test_the_real_documents_render_and_match_the_recorded_version():
    assert f"Version {statements.TERMS_VERSION}" in (DOCS / "TERMS.md").read_text(encoding="utf-8")
    for doc in compliance.LEGAL_DOCS:
        html, status = compliance.legal_page(DOCS, doc)
        assert status == 200 and "<!--" not in html
        assert ('class="draft"' in html) == bool(compliance.PLACEHOLDER_RE.search(html))
