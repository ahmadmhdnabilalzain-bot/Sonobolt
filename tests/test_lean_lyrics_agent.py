"""The browsing agent against a made-up provider: nothing is sent anywhere (DJAI-569)."""
import json

import pytest

from djai.lean import lyrics_agent as agent

CLUES = agent.Clues("Made Up", "Nobody", 201.4, "a made up line")
ANSWER = {"title": "Made Up", "artist": "Nobody", "album": "None", "edition": "radio",
          "parts": [{"kind": "Verse", "opens_with": "abc def"}, {"kind": "Pre-Chorus", "opens_with": "ghi"},
                    {"kind": "run this", "opens_with": "x"}, {"kind": "chorus", "opens_with": "jab " * 60}]}


class Fake:
    price_usd = 0.02

    def __init__(self, text=json.dumps(ANSWER), sources=("https://example.org/song",), fail=False):
        self.reply, self.fail, self.asked = agent.Reply(text, sources), fail, []

    def ask(self, prompt):
        self.asked.append(prompt)
        if self.fail:
            raise OSError("down")
        return self.reply


def test_off_by_default_and_unknown_names_stay_off(monkeypatch):
    monkeypatch.delenv("DJAI_LYRICS_AGENT", raising=False)
    assert agent.configured() is None
    monkeypatch.setenv("DJAI_LYRICS_AGENT", "something")
    assert agent.configured() is None
    assert agent.browse(CLUES, None) is None


def test_only_known_part_names_and_short_words_are_kept():
    got = agent.browse(CLUES, Fake("Here you go:\n```json\n" + json.dumps(ANSWER) + "\n```"))
    assert [k for k, _ in got.parts] == ["verse", "prechorus", "chorus"]
    assert len(got.parts[2][1]) <= agent.MAX_OPENING
    assert got.sources == ("https://example.org/song",) and got.cost_usd == 0.02 and got.edition == "radio"


def test_only_title_artist_length_and_one_line_are_sent():
    fake = Fake()
    agent.browse(CLUES, fake)
    sent = fake.asked[0]
    assert "Made Up" in sent and "201" in sent and "a made up line" in sent
    assert "a_line_heard" not in agent.prompt_for(agent.Clues("Made Up", "", 10))


def test_the_cap_stops_the_call():
    fake = Fake()
    assert agent.browse(CLUES, fake, cap_usd=0.01) is None and not fake.asked
    assert agent.browse(agent.Clues("", "Nobody", 10), fake) is None and not fake.asked


@pytest.mark.parametrize("fake", [
    Fake("no json here"), Fake('{"parts": []}'), Fake('{"parts": "verse"}'), Fake("{broken"),
    Fake(sources=()), Fake(sources=("https://music.163.com/x", "javascript:alert(1)")), Fake(fail=True)])
def test_an_unusable_answer_is_none(fake):
    assert agent.browse(CLUES, fake) is None


def test_the_provider_request_and_reply_shape(monkeypatch):
    monkeypatch.setenv("DJAI_LYRICS_AGENT", "dashscope")

    class Session:
        def post(self, url, **kw):
            self.url, self.sent = url, kw

            class Response:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {"output": {"choices": [{"message": {"content": "{}"}}],
                                       "search_info": {"search_results": [{"url": "https://example.org"}]}}}

            return Response()

    session = Session()
    searcher = agent.configured()
    searcher.session = session
    reply = searcher.ask("q")
    assert reply == agent.Reply("{}", ("https://example.org",))
    assert session.url.startswith("https://dashscope-intl.aliyuncs.com/")
    assert session.sent["json"]["parameters"]["enable_search"] is True
