"""Opt-in Gemini pilot; no calls, credentials or engine activation on import.

Only the caller decides whether a billable call is authorized. Reports describe
model observations, not calibrated certainty or exact timestamp measurements.
Gemini 3.8 supports low thinking (minimal is unsupported). maxOutputTokens
includes thinking and output: https://ai.google.dev/gemini-api/docs/generate-content/thinking
"""
import base64
import hashlib
import io
import json
import math
from pathlib import Path
import urllib.error
import urllib.request
import wave

MODEL = "gemini-3.8-flash"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/" + MODEL + ":generateContent"
REQUEST_LIMIT = 20_000_000
CLIP_LIMIT = 6_000_000
RESPONSE_LIMIT = 1_000_000
ISSUES = ("timing_gap", "rhythmic_misalignment", "duplicate_attack", "energy_drop", "level_jump", "effect_discontinuity", "melodic_collision", "other")
REPORT_KEYS = {"preference", "findings", "summary", "uncertain"}
FINDING_KEYS = {"clip", "issue_type", "start_seconds", "end_seconds", "severity", "description"}


def _finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def _schema():
    finding = {
        "type": "object",
        "additionalProperties": False,
        "required": sorted(FINDING_KEYS),
        "properties": {
            "clip": {"type": "string", "enum": ["A", "B"]},
            "issue_type": {"type": "string", "enum": list(ISSUES)},
            "start_seconds": {"type": "number"},
            "end_seconds": {"type": "number"},
            "severity": {"type": "string", "enum": ["minor", "major"]},
            "description": {"type": "string"},
        },
    }
    return {"type": "object", "additionalProperties": False, "required": sorted(REPORT_KEYS), "properties": {
        "preference": {"type": "string", "enum": ["A", "B", "tie", "uncertain"]},
        "findings": {"type": "array", "items": finding},
        "summary": {"type": "string"}, "uncertain": {"type": "boolean"},
    }}


def build_payload(clips, prompt):
    """Embed exactly two hash-verified PCM16 WAV clips, identified only A/B.

    Each clip is a dict with label, path, sha256 and duration_seconds. Raw
    paths and filenames are never included in the request. No HTTP occurs.
    """
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode("utf-8")) >= REQUEST_LIMIT:
        raise ValueError("Invalid or oversized review prompt.")
    if not isinstance(clips, (list, tuple)) or len(clips) != 2:
        raise ValueError("Exactly two blinded clips are required.")
    if any(not isinstance(clip, dict) for clip in clips) or {clip.get("label") for clip in clips} != {"A", "B"}:
        raise ValueError("Unique A/B clip labels are required.")
    parts = [{"text": prompt}]
    encoded_size = 0
    for clip in clips:
        expected = clip.get("sha256")
        duration = clip.get("duration_seconds")
        if not isinstance(expected, str) or len(expected) != 64 or not _finite_number(duration) or duration <= 0:
            raise ValueError("Invalid clip manifest.")
        try:
            path = Path(clip["path"])
            if path.stat().st_size > CLIP_LIMIT:
                raise ValueError("Clip exceeds request limit.")
            data = path.read_bytes()
        except (OSError, KeyError, TypeError):
            raise ValueError("Clip cannot be read.") from None
        encoded_size += 4 * ((len(data) + 2) // 3)
        if encoded_size >= REQUEST_LIMIT:
            raise ValueError("Encoded clips exceed request limit.")
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Clip hash does not match manifest.")
        try:
            with wave.open(io.BytesIO(data), "rb") as audio:
                rate, frames = audio.getframerate(), audio.getnframes()
                if audio.getnchannels() not in (1, 2) or audio.getsampwidth() != 2 or audio.getcomptype() != "NONE" or rate <= 0 or frames <= 0:
                    raise ValueError("Pilot requires nonempty mono/stereo PCM16 WAV.")
                if abs(frames / rate - duration) > 1 / rate + 1e-8:
                    raise ValueError("Clip duration does not match WAV.")
                if len(audio.readframes(frames)) != frames * audio.getnchannels() * 2:
                    raise ValueError("Truncated WAV recording.")
        except (wave.Error, EOFError):
            raise ValueError("Invalid PCM WAV recording.") from None
        parts.extend([
            {"text": f"Clip {clip['label']}; duration {duration:.6f} seconds. Timestamps are relative to this clip."},
            {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(data).decode("ascii")}},
        ])
    payload = {"contents": [{"role": "user", "parts": parts}], "generationConfig": {
        "responseMimeType": "application/json", "responseJsonSchema": _schema(),
        "temperature": 0, "maxOutputTokens": 2048,
        "thinkingConfig": {"thinkingLevel": "low"},
    }}
    if len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > REQUEST_LIMIT:
        raise ValueError("Encoded request exceeds 20 MB limit.")
    return payload


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key.")
        result[key] = value
    return result


def _load_json(raw):
    try:
        return json.loads(raw, object_pairs_hook=_unique_object)
    except (ValueError, TypeError, UnicodeError):
        raise ValueError("Malformed reviewer JSON.") from None


def parse_response(raw, durations):
    """Reject blocked, incomplete, malformed or out-of-range reports.

    Returns (report, numeric_usage_metadata); retains no provider thought text.
    """
    if not isinstance(raw, (bytes, str)) or len(raw) > RESPONSE_LIMIT:
        raise ValueError("Invalid reviewer response size.")
    if not isinstance(durations, dict) or set(durations) != {"A", "B"} or any(not _finite_number(d) or d <= 0 for d in durations.values()):
        raise ValueError("Invalid clip durations.")
    envelope = _load_json(raw)
    if not isinstance(envelope, dict):
        raise ValueError("Invalid reviewer envelope.")
    feedback = envelope.get("promptFeedback", {})
    if not isinstance(feedback, dict):
        raise ValueError("Invalid reviewer prompt feedback.")
    if feedback.get("blockReason"):
        raise ValueError("Reviewer request was blocked.")
    candidates = envelope.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1 or not isinstance(candidates[0], dict) or candidates[0].get("finishReason") != "STOP":
        raise ValueError("Reviewer response is incomplete or blocked.")
    content = candidates[0].get("content")
    if not isinstance(content, dict):
        raise ValueError("Invalid reviewer content.")
    parts = content.get("parts")
    if not isinstance(parts, list) or any(not isinstance(p, dict) for p in parts):
        raise ValueError("Invalid reviewer content.")
    text = "".join(p["text"] for p in parts if isinstance(p.get("text"), str) and not p.get("thought", False))
    report = _load_json(text)
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise ValueError("Unknown reviewer report schema.")
    if report["preference"] not in ("A", "B", "tie", "uncertain") or type(report["uncertain"]) is not bool:
        raise ValueError("Invalid reviewer preference or uncertainty.")
    if not isinstance(report["summary"], str) or not 1 <= len(report["summary"].strip()) <= 4000:
        raise ValueError("Invalid reviewer summary.")
    findings = report["findings"]
    if not isinstance(findings, list) or len(findings) > 20:
        raise ValueError("Invalid reviewer findings.")
    for finding in findings:
        if not isinstance(finding, dict) or set(finding) != FINDING_KEYS:
            raise ValueError("Unknown finding schema.")
        label = finding["clip"]
        if label not in ("A", "B") or finding["issue_type"] not in ISSUES or finding["severity"] not in ("minor", "major"):
            raise ValueError("Invalid finding classification.")
        start, end = finding["start_seconds"], finding["end_seconds"]
        if not _finite_number(start) or not _finite_number(end) or not 0 <= start < end <= durations[label]:
            raise ValueError("Finding timestamp is outside the clip.")
        if not isinstance(finding["description"], str) or not 1 <= len(finding["description"].strip()) <= 1000:
            raise ValueError("Invalid finding description.")
    raw_usage = envelope.get("usageMetadata")
    if not isinstance(raw_usage, dict) or type(raw_usage.get("totalTokenCount")) is not int or raw_usage["totalTokenCount"] < 0:
        raise ValueError("Missing valid reviewer token usage.")
    usage = {}
    for name in ("promptTokenCount", "candidatesTokenCount", "thoughtsTokenCount", "totalTokenCount", "cachedContentTokenCount", "toolUsePromptTokenCount"):
        if name in raw_usage:
            value = raw_usage[name]
            if type(value) is not int or value < 0:
                raise ValueError("Invalid reviewer token usage.")
            usage[name] = value
    return report, usage


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "Redirect blocked", headers, fp)


def _http(request, timeout):
    opener = urllib.request.build_opener(_NoRedirect())
    with opener.open(request, timeout=timeout) as stream:
        data = stream.read(RESPONSE_LIMIT + 1)
    if len(data) > RESPONSE_LIMIT:
        raise ValueError("Reviewer response exceeds limit.")
    return data


def _request(api_key, endpoint, payload, transport):
    if not isinstance(api_key, str) or not api_key.strip() or any(c in api_key for c in ("\r", "\n")):
        raise ValueError("A valid Gemini API key is required.")
    request = urllib.request.Request(endpoint, data=json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), headers={"Content-Type": "application/json", "x-goog-api-key": api_key}, method="POST")
    try:
        raw = (transport or _http)(request, 60)
    except urllib.error.HTTPError as error:
        status = error.code if type(error.code) is int else "unknown"
        raise RuntimeError(f"Reviewer HTTP failure (status {status}); no automatic retry.") from None
    except Exception:
        raise RuntimeError("Reviewer transport failure; billing is uncertain; no automatic retry.") from None
    return raw


def generate_review(api_key, clips, prompt, transport=None):
    """One explicitly requested HTTP attempt; no retry on any failure.

    The caller must obtain transfer/spending authority and enforce its pilot
    budget before invoking this function. API keys appear only in the header.
    Optional transport(request, timeout) is the external-boundary test seam.
    """
    payload = build_payload(clips, prompt)
    raw = _request(api_key, ENDPOINT, payload, transport)
    return parse_response(raw, {clip["label"]: clip["duration_seconds"] for clip in clips})


def count_input_tokens(api_key, clips, prompt, transport=None):
    """Count the same hash-verified audio/text contents before budget reserve.

    This sends audio to Google too; it needs the same transfer authorization.
    Root runner is responsible for persistent spend reservation before generate.
    """
    payload = build_payload(clips, prompt)
    raw = _request(api_key, ENDPOINT.replace(":generateContent", ":countTokens"), {"contents": payload["contents"]}, transport)
    if not isinstance(raw, (bytes, str)) or len(raw) > RESPONSE_LIMIT:
        raise ValueError("Invalid reviewer token count response size.")
    result = _load_json(raw)
    if not isinstance(result, dict) or type(result.get("totalTokens")) is not int or result["totalTokens"] <= 0:
        raise ValueError("Invalid reviewer input token count.")
    return result["totalTokens"]
