"""Contract tests; transport doubles replace only the external HTTP boundary."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
import wave

MODULE = Path(__file__).resolve().parents[1] / "gemini_reviewer.py"
spec = importlib.util.spec_from_file_location("gemini_reviewer", MODULE)
client = importlib.util.module_from_spec(spec)
spec.loader.exec_module(client)


def response(report=None, finish="STOP"):
    if report is None:
        report = {"preference": "B", "findings": [{"clip": "A", "issue_type": "timing_gap", "start_seconds": .2, "end_seconds": .4, "severity": "major", "description": "Brief interruption."}], "summary": "B connects more continuously.", "uncertain": False}
    return json.dumps({"candidates": [{"finishReason": finish, "content": {"role": "model", "parts": [{"text": json.dumps(report)}]}}], "usageMetadata": {"promptTokenCount": 101, "candidatesTokenCount": 50, "thoughtsTokenCount": 30, "totalTokenCount": 181}}).encode()


class ReviewerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.clips = []
        for label, value in (("A", b"\x01\x00"), ("B", b"\x02\x00")):
            path = Path(self.temp.name) / (label + ".wav")
            with wave.open(str(path), "wb") as stream:
                stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                stream.writeframes(value * 8000)
            self.clips.append({"label": label, "path": str(path), "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "duration_seconds": 1.0})

    def test_payload_embeds_verified_real_wav_bytes_without_source_names(self):
        payload = client.build_payload(self.clips, "Compare audible continuity.")
        self.assertIsInstance(payload, dict)
        parts = payload["contents"][0]["parts"]
        self.assertEqual(parts[1]["text"], "Clip A; duration 1.000000 seconds. Timestamps are relative to this clip.")
        self.assertEqual(base64.b64decode(parts[2]["inlineData"]["data"]), Path(self.clips[0]["path"]).read_bytes())
        self.assertEqual(parts[2]["inlineData"]["mimeType"], "audio/wav")
        self.assertNotIn(self.temp.name, json.dumps(payload))
        self.assertEqual(payload["generationConfig"]["responseMimeType"], "application/json")
        self.assertEqual(payload["generationConfig"]["thinkingConfig"], {"thinkingLevel": "low"})
        self.assertEqual(payload["generationConfig"]["maxOutputTokens"], 2048)

    def test_modified_recording_is_rejected_before_http(self):
        Path(self.clips[0]["path"]).write_bytes(b"changed")
        with self.assertRaises(ValueError):
            client.build_payload(self.clips, "Review.")

    def test_incorrect_duration_is_rejected(self):
        self.clips[0]["duration_seconds"] = 2
        with self.assertRaises(ValueError):
            client.build_payload(self.clips, "Review.")

    def test_duplicate_or_missing_blind_labels_are_rejected(self):
        for labels in (("A", "A"), ("A", "C")):
            for clip, label in zip(self.clips, labels):
                clip["label"] = label
            with self.assertRaises(ValueError):
                client.build_payload(self.clips, "Review.")

    def test_oversize_encoded_request_is_rejected(self):
        with self.assertRaises(ValueError):
            client.build_payload(self.clips, "x" * (20_000_000))

    def test_report_and_token_usage_are_returned(self):
        result = client.parse_response(response(), {"A": 1, "B": 1})
        self.assertIsInstance(result, tuple)
        report, usage = result
        self.assertEqual(report["preference"], "B")
        self.assertEqual(report["findings"][0]["start_seconds"], .2)
        self.assertEqual(usage, {"promptTokenCount": 101, "candidatesTokenCount": 50, "thoughtsTokenCount": 30, "totalTokenCount": 181})

    def test_timestamp_outside_clip_or_nonfinite_is_rejected(self):
        for start, end in ((-.1, .4), (.3, 1.1), (.4, .4), (.5, .4), (float("nan"), .4), (.2, float("inf")), (True, .4)):
            report = json.loads(json.loads(response())["candidates"][0]["content"]["parts"][0]["text"])
            report["findings"][0].update(start_seconds=start, end_seconds=end)
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                client.parse_response(response(report), {"A": 1, "B": 1})

    def test_unknown_schema_and_invalid_enums_are_rejected(self):
        report = json.loads(json.loads(response())["candidates"][0]["content"]["parts"][0]["text"])
        mutations = [{**report, "confidence": .99}, {**report, "preference": "good"}, {**report, "uncertain": "false"}, {**report, "findings": [{**report["findings"][0], "issue_type": "perfect"}]}]
        for item in mutations:
            with self.assertRaises(ValueError):
                client.parse_response(response(item), {"A": 1, "B": 1})

    def test_blocked_truncated_and_malformed_results_are_rejected(self):
        for raw in (b"not JSON", b'{"promptFeedback":{"blockReason":"SAFETY"}}', response(finish="MAX_TOKENS"), response(finish="SAFETY"), b'{"candidates":[]}'):
            with self.subTest(raw=raw[:30]), self.assertRaises(ValueError):
                client.parse_response(raw, {"A": 1, "B": 1})

    def test_thought_text_is_not_parsed_as_the_report(self):
        raw = json.loads(response())
        raw["candidates"][0]["content"]["parts"].insert(0, {"thought": True, "text": "private reasoning"})
        result = client.parse_response(json.dumps(raw).encode(), {"A": 1, "B": 1})
        self.assertIsInstance(result, tuple)
        self.assertEqual(result[0]["preference"], "B")

    def test_generate_uses_header_key_fixed_endpoint_and_bounded_timeout(self):
        observed = []
        def external_http(request, timeout):
            observed.append((request, timeout))
            return response()
        result = client.generate_review("test-secret", self.clips, "Review.", transport=external_http)
        self.assertIsInstance(result, tuple)
        request, timeout = observed[0]
        self.assertEqual(request.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:generateContent")
        self.assertEqual(request.get_header("X-goog-api-key"), "test-secret")
        self.assertEqual(request.get_method(), "POST")
        self.assertLessEqual(timeout, 60)
        self.assertNotIn("test-secret", request.data.decode())

    def test_http_error_is_redacted_and_does_not_retry(self):
        count = []
        def external_http(request, timeout):
            count.append(1)
            raise urllib.error.HTTPError("https://x?key=test-secret", 403, "test-secret denied", {}, None)
        with self.assertRaises(RuntimeError) as caught:
            client.generate_review("test-secret", self.clips, "Review.", transport=external_http)
        self.assertEqual(str(caught.exception), "Reviewer HTTP failure (status 403); no automatic retry.")
        self.assertIsNone(caught.exception.__cause__)
        self.assertEqual(count, [1])

    def test_connection_error_is_redacted_and_does_not_retry(self):
        def external_http(request, timeout):
            raise TimeoutError("test-secret possibly billed")
        with self.assertRaises(RuntimeError) as caught:
            client.generate_review("test-secret", self.clips, "Review.", transport=external_http)
        self.assertEqual(str(caught.exception), "Reviewer transport failure; billing is uncertain; no automatic retry.")
        self.assertIsNone(caught.exception.__cause__)

    def test_blank_key_is_rejected_without_transport(self):
        with self.assertRaises(ValueError):
            client.generate_review("", self.clips, "Review.", transport=lambda *args: self.fail("HTTP must not run"))

    def test_count_tokens_uses_same_contents_and_header_only_key(self):
        observed = []
        def external_http(request, timeout):
            observed.append(request)
            return b'{"totalTokens":2450}'
        counter = getattr(client, "count_input_tokens", lambda *args, **kwargs: None)
        result = counter("test-secret", self.clips, "Review.", transport=external_http)
        self.assertEqual(result, 2450)
        request = observed[0]
        self.assertEqual(request.full_url, "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash:countTokens")
        self.assertEqual(json.loads(request.data), {"contents": client.build_payload(self.clips, "Review.")["contents"]})
        self.assertEqual(request.get_header("X-goog-api-key"), "test-secret")
        self.assertNotIn("test-secret", request.data.decode())

    def test_count_tokens_rejects_missing_nonpositive_or_boolean_totals(self):
        counter = getattr(client, "count_input_tokens", lambda *args, **kwargs: None)
        for raw in (b'{}', b'{"totalTokens":0}', b'{"totalTokens":-1}', b'{"totalTokens":true}', b'{"totalTokens":1.5}', b'bad JSON'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                counter("test-secret", self.clips, "Review.", transport=lambda *args: raw)

    def test_redirect_handler_prevents_credential_forwarding(self):
        handler = getattr(client, "_NoRedirect", lambda: None)()
        self.assertIsNotNone(handler)
        request = urllib.request.Request("https://generativelanguage.googleapis.com/", headers={"x-goog-api-key": "test-secret"})
        with self.assertRaises(urllib.error.HTTPError):
            handler.redirect_request(request, None, 302, "redirect", {}, "https://different.example/")

    def test_nested_invalid_provider_envelope_is_safely_rejected(self):
        for raw in (b'{"promptFeedback":null}', b'{"promptFeedback":"str"}', b'{"candidates":[{"finishReason":"STOP","content":null}]}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                client.parse_response(raw, {"A": 1, "B": 1})


if __name__ == "__main__":
    unittest.main()
