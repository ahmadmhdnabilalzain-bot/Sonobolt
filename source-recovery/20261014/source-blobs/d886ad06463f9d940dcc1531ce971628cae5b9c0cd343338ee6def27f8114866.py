"""Executable admission and response contracts; no real network or credentials."""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
import wave

MODULE_PATH = Path(__file__).resolve().parents[1] / "single_reviewer.py"
SPEC = importlib.util.spec_from_file_location("single_reviewer_under_test", MODULE_PATH)
reviewer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reviewer)


class SingleReviewerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        # Hand-checked: 8000 mono PCM16 frames at 8000 Hz = one second.
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(8000)
            output.writeframes(b"\x10\x00" * 8000)
        self.data = buffer.getvalue()
        self.path = Path(self.temp.name) / "private artist name.wav"
        self.path.write_bytes(self.data)
        self.clip = {"path": str(self.path), "sha256": hashlib.sha256(self.data).hexdigest(), "duration_seconds": 1.0}

    def envelope(self, report=None):
        if report is None:
            report = {"findings": [{"issue_type": "timing_gap", "start_seconds": 0.2, "end_seconds": 0.45, "severity": "major", "description": "An interruption."}], "summary": "An interruption is audible.", "uncertain": True}
        return json.dumps({"candidates": [{"finishReason": "STOP", "content": {"role": "model", "parts": [{"text": "hidden", "thought": True}, {"text": json.dumps(report)}]}}], "usageMetadata": {"promptTokenCount": 20, "candidatesTokenCount": 30, "thoughtsTokenCount": 10, "totalTokenCount": 60}}).encode()

    def test_payload_contains_exactly_one_actual_audio_and_no_source_filename(self):
        payload = reviewer.build_payload(self.clip, "Identify audible discontinuities.")
        parts = payload["contents"][0]["parts"]
        audio = [p["inlineData"] for p in parts if "inlineData" in p]
        self.assertEqual(len(audio), 1)
        self.assertEqual(base64.b64decode(audio[0]["data"]), self.data)
        self.assertEqual(audio[0]["mimeType"], "audio/wav")
        self.assertNotIn("private artist", json.dumps(payload))
        self.assertNotIn("preference", payload["generationConfig"]["responseJsonSchema"]["properties"])

    def test_changed_source_is_rejected_before_upload(self):
        self.path.write_bytes(self.data + b"changed")
        with self.assertRaisesRegex(ValueError, "hash"):
            reviewer.build_payload(self.clip, "Review.")

    def test_manifest_duration_must_match_actual_wav(self):
        self.clip["duration_seconds"] = 2.0
        with self.assertRaisesRegex(ValueError, "duration"):
            reviewer.build_payload(self.clip, "Review.")

    def test_non_pcm16_and_truncated_audio_are_rejected(self):
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(3)
            output.setframerate(8000)
            output.writeframes(b"\x10\x00\x00" * 8000)
        for data in (b"not a wav", self.data[:-16], buffer.getvalue()):
            with self.subTest(length=len(data)):
                self.path.write_bytes(data)
                self.clip["sha256"] = hashlib.sha256(data).hexdigest()
                with self.assertRaises(ValueError):
                    reviewer.build_payload(self.clip, "Review.")

    def test_empty_prompt_is_rejected(self):
        with self.assertRaises(ValueError):
            reviewer.build_payload(self.clip, " ")

    def test_valid_report_returns_findings_and_usage_without_thought_text(self):
        report, usage = reviewer.parse_response(self.envelope(), 1.0)
        self.assertEqual(report["findings"][0]["start_seconds"], 0.2)
        self.assertEqual(usage, {"promptTokenCount": 20, "candidatesTokenCount": 30, "thoughtsTokenCount": 10, "totalTokenCount": 60})
        self.assertNotIn("hidden", json.dumps(report))

    def test_out_of_range_and_nonfinite_timestamps_are_rejected(self):
        for start, end in ((-0.1, 0.4), (0.5, 0.4), (0.5, 1.1), (False, 0.5), (0.1, float("nan"))):
            with self.subTest(start=start, end=end):
                report = {"findings": [{"issue_type": "timing_gap", "start_seconds": start, "end_seconds": end, "severity": "major", "description": "A gap."}], "summary": "Gap.", "uncertain": True}
                with self.assertRaises(ValueError):
                    reviewer.parse_response(self.envelope(report), 1.0)

    def test_extra_confidence_and_unknown_classifications_are_rejected(self):
        for change in ({"confidence": 0.9}, {"issue_type": "artist_identity"}, {"severity": "critical"}):
            report = {"findings": [{"issue_type": "timing_gap", "start_seconds": 0.2, "end_seconds": 0.4, "severity": "major", "description": "A gap.", **change}], "summary": "Gap.", "uncertain": True}
            with self.subTest(change=change), self.assertRaises(ValueError):
                reviewer.parse_response(self.envelope(report), 1.0)

    def test_blocked_incomplete_or_missing_usage_are_rejected(self):
        for envelope in ({"promptFeedback": {"blockReason": "SAFETY"}}, {"candidates": [{"finishReason": "MAX_TOKENS"}]}, {"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": '{"findings":[],"summary":"Okay.","uncertain":true}'}]}}]}):
            with self.subTest(envelope=envelope), self.assertRaises(ValueError):
                reviewer.parse_response(json.dumps(envelope), 1.0)

    def test_review_emits_single_clip_to_allowlisted_model_and_parses_response(self):
        captured = []
        def transport(request, timeout):
            captured.append(request)
            return self.envelope()
        report, usage = reviewer.review("test-key", self.clip, "Review.", model="gemini-3.1-pro-preview", transport=transport)
        self.assertEqual(report["summary"], "An interruption is audible.")
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0].full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-pro-preview:generateContent")
        self.assertNotIn("test-key", captured[0].data.decode())
        self.assertEqual(captured[0].get_header("X-goog-api-key"), "test-key")
        self.assertEqual(len([p for p in json.loads(captured[0].data)["contents"][0]["parts"] if "inlineData" in p]), 1)
        self.assertEqual(usage["totalTokenCount"], 60)

    def test_count_tokens_sends_same_single_audio_without_generation(self):
        captured = []
        def transport(request, timeout):
            captured.append(request)
            return b'{"totalTokens":123}'
        self.assertEqual(reviewer.count_tokens("test-key", self.clip, "Review.", transport=transport), 123)
        self.assertTrue(captured[0].full_url.endswith("gemini-3.8-flash:countTokens"))
        sent = json.loads(captured[0].data)
        self.assertNotIn("generationConfig", sent)
        self.assertEqual(base64.b64decode(sent["contents"][0]["parts"][-1]["inlineData"]["data"]), self.data)

    def test_unapproved_model_is_rejected_without_transport(self):
        def forbidden(request, timeout):
            self.fail("Unapproved model caused a network request.")
        for call in (reviewer.review, reviewer.count_tokens):
            with self.assertRaises(ValueError):
                call("test-key", self.clip, "Review.", model="https://other-host/key", transport=forbidden)

    def test_transport_failure_redacts_key_and_has_no_retry(self):
        calls = []
        def transport(request, timeout):
            calls.append(request)
            raise RuntimeError("test-key private response body")
        with self.assertRaises(RuntimeError) as caught:
            reviewer.review("test-key", self.clip, "Review.", transport=transport)
        self.assertEqual(len(calls), 1)
        self.assertNotIn("test-key", str(caught.exception))

    def test_invalid_token_count_is_rejected(self):
        for raw in (b'{"totalTokens":false}', b'{"totalTokens":0}', b'{"totalTokens":1,"totalTokens":2}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                reviewer.count_tokens("test-key", self.clip, "Review.", transport=lambda request, timeout: raw)

    def test_oversized_clip_is_rejected_before_reading_or_upload(self):
        with self.path.open("wb") as output:
            output.seek(6_000_000)
            output.write(b"x")
        def forbidden(request, timeout):
            self.fail("Oversized clip caused upload.")
        with self.assertRaisesRegex(ValueError, "limit"):
            reviewer.review("test-key", self.clip, "Review.", transport=forbidden)

    def test_http_error_exposes_only_status_without_retry(self):
        calls = []
        def transport(request, timeout):
            calls.append(request)
            raise urllib.error.HTTPError(request.full_url, 429, "test-key", {}, io.BytesIO(b"private body test-key"))
        with self.assertRaises(RuntimeError) as caught:
            reviewer.review("test-key", self.clip, "Review.", transport=transport)
        self.assertEqual(len(calls), 1)
        self.assertIn("429", str(caught.exception))
        self.assertNotIn("test-key", str(caught.exception))

    def test_malformed_duplicate_and_oversized_reports_are_rejected(self):
        for raw in (b"not json", b'{"candidates":[],"candidates":[]}', b"x" * 1_000_001):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                reviewer.parse_response(raw, 1.0)

    def test_empty_findings_are_valid_without_forcing_a_defect(self):
        report, usage = reviewer.parse_response(self.envelope({"findings": [], "summary": "No confident discontinuity finding.", "uncertain": True}), 1.0)
        self.assertEqual(report["findings"], [])
        self.assertTrue(report["uncertain"])


if __name__ == "__main__":
    unittest.main()
