"""Opt-in, single actual-audio review; no credentials or calls on import.

The caller enforces transfer authority and persistent billing reservations.
Observations remain unqualified; temperature zero does not imply determinism.
Transport and strict JSON decoding reuse the prior immutable pilot module.
"""
import base64
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import wave

_prior_path = Path(__file__).resolve().parents[1] / "audio-reviewer-pilot-20261013" / "gemini_reviewer.py"
_spec = importlib.util.spec_from_file_location("djai_single_clip_prior_transport", _prior_path)
_prior = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_prior)

MODEL = "gemini-3.8-flash"
MODELS = (MODEL, "gemini-3.1-pro-preview")
REPORT_KEYS = {"findings", "summary", "uncertain"}
FINDING_KEYS = {"issue_type", "start_seconds", "end_seconds", "severity", "description"}


def _schema():
    return {
        "type": "object", "additionalProperties": False,
        "required": sorted(REPORT_KEYS),
        "properties": {
            "findings": {"type": "array", "items": {
                "type": "object", "additionalProperties": False,
                "required": sorted(FINDING_KEYS),
                "properties": {
                    "issue_type": {"type": "string", "enum": list(_prior.ISSUES)},
                    "start_seconds": {"type": "number"},
                    "end_seconds": {"type": "number"},
                    "severity": {"type": "string", "enum": ["minor", "major"]},
                    "description": {"type": "string"},
                },
            }},
            "summary": {"type": "string"}, "uncertain": {"type": "boolean"},
        },
    }


def build_payload(clip, prompt):
    """Read once, verify hash and PCM16 admission, embed exactly that audio.

    clip has path, sha256, duration_seconds. Paths/filenames are not transmitted.
    No duplicated audio and no substitution of synthetic data occur here.
    """
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt.encode("utf-8")) >= _prior.REQUEST_LIMIT:
        raise ValueError("Invalid or oversized review prompt.")
    if not isinstance(clip, dict):
        raise ValueError("Invalid single clip manifest.")
    expected, duration = clip.get("sha256"), clip.get("duration_seconds")
    if not isinstance(expected, str) or len(expected) != 64 or not _prior._finite_number(duration) or duration <= 0:
        raise ValueError("Invalid single clip manifest.")
    try:
        path = Path(clip["path"])
        if path.stat().st_size > _prior.CLIP_LIMIT:
            raise ValueError("Clip exceeds request limit.")
        with path.open("rb") as stream:
            data = stream.read(_prior.CLIP_LIMIT + 1)
    except (OSError, KeyError, TypeError):
        raise ValueError("Clip cannot be read.") from None
    if len(data) > _prior.CLIP_LIMIT:
        raise ValueError("Clip exceeds request limit.")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Clip hash does not match manifest.")
    try:
        with wave.open(io.BytesIO(data), "rb") as audio:
            channels, rate, frames = audio.getnchannels(), audio.getframerate(), audio.getnframes()
            if channels not in (1, 2) or audio.getsampwidth() != 2 or audio.getcomptype() != "NONE" or rate <= 0 or frames <= 0:
                raise ValueError("Reviewer requires nonempty mono/stereo PCM16 WAV.")
            if abs(frames / rate - duration) > 1 / rate + 1e-8:
                raise ValueError("Clip duration does not match WAV.")
            if len(audio.readframes(frames)) != frames * channels * 2:
                raise ValueError("Truncated WAV recording.")
    except (wave.Error, EOFError):
        raise ValueError("Invalid PCM WAV recording.") from None
    payload = {"contents": [{"role": "user", "parts": [
        {"text": prompt},
        {"text": f"One audio clip; duration {duration:.6f} seconds. Timestamps are relative to this clip."},
        {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(data).decode("ascii")}},
    ]}], "generationConfig": {
        "responseMimeType": "application/json", "responseJsonSchema": _schema(),
        "temperature": 0, "maxOutputTokens": 2048,
        "thinkingConfig": {"thinkingLevel": "low"},
    }}
    if len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")) > _prior.REQUEST_LIMIT:
        raise ValueError("Encoded request exceeds 20 MB limit.")
    return payload


def parse_response(raw, duration):
    """Return (strict report, numeric usage); reject invalid observations."""
    if not isinstance(raw, (bytes, str)) or len(raw) > _prior.RESPONSE_LIMIT:
        raise ValueError("Invalid reviewer response size.")
    if not _prior._finite_number(duration) or duration <= 0:
        raise ValueError("Invalid clip duration.")
    envelope = _prior._load_json(raw)
    if not isinstance(envelope, dict):
        raise ValueError("Invalid reviewer envelope.")
    feedback = envelope.get("promptFeedback", {})
    if not isinstance(feedback, dict) or feedback.get("blockReason"):
        raise ValueError("Reviewer request was blocked or invalid.")
    candidates = envelope.get("candidates")
    if not isinstance(candidates, list) or len(candidates) != 1 or not isinstance(candidates[0], dict) or candidates[0].get("finishReason") != "STOP":
        raise ValueError("Reviewer response is incomplete or blocked.")
    content = candidates[0].get("content")
    if not isinstance(content, dict) or not isinstance(content.get("parts"), list) or any(not isinstance(p, dict) for p in content["parts"]):
        raise ValueError("Invalid reviewer content.")
    text = "".join(p["text"] for p in content["parts"] if isinstance(p.get("text"), str) and not p.get("thought", False))
    report = _prior._load_json(text)
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise ValueError("Unknown reviewer report schema.")
    if type(report["uncertain"]) is not bool or not isinstance(report["summary"], str) or not 1 <= len(report["summary"].strip()) <= 4000:
        raise ValueError("Invalid reviewer summary or uncertainty.")
    findings = report["findings"]
    if not isinstance(findings, list) or len(findings) > 20:
        raise ValueError("Invalid reviewer findings.")
    for finding in findings:
        if not isinstance(finding, dict) or set(finding) != FINDING_KEYS:
            raise ValueError("Unknown finding schema.")
        if finding["issue_type"] not in _prior.ISSUES or finding["severity"] not in ("minor", "major"):
            raise ValueError("Invalid finding classification.")
        start, end = finding["start_seconds"], finding["end_seconds"]
        if not _prior._finite_number(start) or not _prior._finite_number(end) or not 0 <= start < end <= duration:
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


def _endpoint(model, action):
    if model not in MODELS:
        raise ValueError("Model is not authorized for this pilot.")
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{action}"


def count_tokens(api_key, clip, prompt, model=MODEL, transport=None):
    """One count request; sends the same actual audio and needs authority."""
    endpoint = _endpoint(model, "countTokens")
    payload = build_payload(clip, prompt)
    raw = _prior._request(api_key, endpoint, {"contents": payload["contents"]}, transport)
    if not isinstance(raw, (bytes, str)) or len(raw) > _prior.RESPONSE_LIMIT:
        raise ValueError("Invalid reviewer token count response size.")
    result = _prior._load_json(raw)
    if not isinstance(result, dict) or type(result.get("totalTokens")) is not int or result["totalTokens"] <= 0:
        raise ValueError("Invalid reviewer input token count.")
    return result["totalTokens"]


def review(api_key, clip, prompt, model=MODEL, transport=None):
    """One generation attempt; no retries; caller reserves budget first."""
    endpoint = _endpoint(model, "generateContent")
    payload = build_payload(clip, prompt)
    raw = _prior._request(api_key, endpoint, payload, transport)
    return parse_response(raw, clip["duration_seconds"])
