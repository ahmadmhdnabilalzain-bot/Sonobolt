"""Public HTML export checks; these do not validate audio analysis quality."""
import json
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest

from djai.report import write_html


class Document(HTMLParser):
    def __init__(self):
        super().__init__()
        self.scripts = []
        self.audio = []
        self.external = []
        self._data = False
        self.report_json = ""

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "script":
            self.scripts.append(attrs)
            self._data = attrs.get("id") == "report-data"
        if tag == "audio":
            self.audio.append(attrs)
        for key in ("src", "href"):
            if attrs.get(key, "").startswith(("https://", "http://", "//")):
                self.external.append(attrs[key])

    def handle_endtag(self, tag):
        if tag == "script":
            self._data = False

    def handle_data(self, data):
        if self._data:
            self.report_json += data


def example(name="تجربة موسيقية.mp3"):
    return {
        "schema_version": "0.1.0",
        "engine": {"name": "DJAI", "version": "0.1.0"},
        "source": {"name": name, "duration_seconds": 10, "sample_rate_hz": 44100, "channels": 2},
        "technical": {"sample_peak_dbfs": None, "rms_dbfs": None, "waveform": [], "silence_intervals": []},
        "analysis": {"rhythm": {"bpm": None, "beats_seconds": []}, "timbre": {"frames": [], "chroma_mean": []}, "structure": {"boundary_candidates": []}},
        "capabilities": [{"name": "Vocals", "status": "not_implemented", "detail": "Not implemented"}],
        "warnings": [],
        "processing": {"elapsed_seconds": 0.1},
    }


class ReportTests(unittest.TestCase):
    def test_unicode_report_is_self_contained_and_round_trips(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "nested" / "map.html"
            report = example()
            write_html(report, output)
            html = output.read_text(encoding="utf-8")
            parsed = Document()
            parsed.feed(html)
            self.assertEqual(json.loads(parsed.report_json), report)
            self.assertEqual(len(parsed.scripts), 2)
            self.assertEqual(parsed.external, [])
            self.assertEqual(parsed.audio, [])
            self.assertIn("Unavailable", html)
            self.assertIn("Change candidates", html)
            self.assertNotIn("fetch(", html)

    def test_untrusted_text_cannot_escape_script_element(self):
        malicious = '</script><script>alert("x")</script><img src=x onerror=alert(1)>'
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "map.html"
            report = example(malicious)
            report["warnings"] = [malicious]
            write_html(report, output)
            html = output.read_text(encoding="utf-8")
            parsed = Document()
            parsed.feed(html)
            self.assertEqual(len(parsed.scripts), 2)
            self.assertEqual(json.loads(parsed.report_json), report)
            self.assertNotIn(malicious, html)
            self.assertNotIn("innerHTML", html)

    def test_audio_reference_is_local_and_escaped(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "map.html"
            audio = Path(temp) / 'أغنية & "quote".wav'
            write_html(example(), output, audio_path=audio)
            parsed = Document()
            parsed.feed(output.read_text(encoding="utf-8"))
            self.assertEqual(parsed.audio[0]["src"], audio.resolve().as_uri())
            self.assertEqual(parsed.external, [])


if __name__ == "__main__":
    unittest.main()
