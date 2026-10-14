"""Frozen published-baseline or unpublished-candidate intro experiment.

Run only after inspecting and freezing the catalogue and implementation. This
driver does not install models, relax engine gates or qualify musical taste.
All paths, failures, output hashes and retained/omitted evidence are explicit.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request


MAX_METADATA = 4 * 1024**2
MAX_MEDIA = 40 * 1024**2
REQUEST_SECONDS = 120
CLI_SECONDS = 1950
EXPECTED_HEAD = "0153f549fd9794feb34e17ad878e98252a030c6b"
_LOCK = threading.Lock()
_SOURCE_IDENTITIES = {}


def now():
    return datetime.now(timezone.utc).isoformat()


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while block := stream.read(1024**2):
            digest.update(block)
    return digest.hexdigest()


def validate_declared_source_identity(row, path=None, expected_actual_sha256=None):
    """Bind original publisher size/SHA1; retain raw SHA256 for combined review."""
    size, declared = row.get("expected_bytes"), row.get("published_source_hash")
    if type(size) is not int or not 0 < size <= MAX_MEDIA:
        raise ValueError("Frozen publisher source size is missing or invalid")
    if (not isinstance(declared, dict) or declared.get("algorithm") != "SHA1"
            or not isinstance(declared.get("value"), str)
            or re.fullmatch(r"[0-9a-f]{40}", declared["value"]) is None):
        raise ValueError("Frozen publisher SHA1 identity is missing or invalid")
    identity = {"expected_bytes": size, "algorithm": "SHA1", "value": declared["value"]}
    if path is None:
        return identity
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("Acquired publisher source is not a direct file")
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                        s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    before = fields(path.stat())
    if before[4] != size:
        raise ValueError("Downloaded source size differs from frozen publisher identity")
    sha1, sha256, count = hashlib.sha1(), hashlib.sha256(), 0
    with path.open("rb") as stream:
        if fields(os.fstat(stream.fileno())) != before:
            raise ValueError("Acquired source owner changed before identity verification")
        while block := stream.read(1024**2):
            count += len(block)
            if count > size:
                raise ValueError("Acquired source exceeded frozen publisher size")
            sha1.update(block)
            sha256.update(block)
        if fields(os.fstat(stream.fileno())) != before:
            raise ValueError("Acquired source changed during identity verification")
    if path.is_symlink() or fields(path.stat()) != before:
        raise ValueError("Acquired source owner changed after identity verification")
    if count != size or sha1.hexdigest() != declared["value"]:
        raise ValueError("Downloaded source differs from frozen publisher SHA1 identity")
    if sha256.hexdigest() != expected_actual_sha256:
        raise ValueError("Acquired raw SHA256 changed before publisher verification")
    return {**identity, "status": "matched_original_publisher_size_and_sha1",
            "actual_bytes": count, "actual_sha1": sha1.hexdigest(),
            "actual_sha256": sha256.hexdigest(), "verified_before_model_calls": True}


def atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp-" + str(threading.get_ident()))
    with temporary.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def read_json(path, limit=40 * 1024**2):
    path = Path(path)
    if path.stat().st_size > limit:
        raise ValueError("JSON exceeds bounded read allowance")
    with path.open(encoding="utf8") as stream:
        return json.load(stream)


def within(path, root):
    path, root = Path(path).resolve(strict=True), Path(root).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError("Artifact escapes its owned case directory")
    return path


def https_url(url):
    if not isinstance(url, str) or len(url) > 8192:
        raise ValueError("Invalid bounded HTTPS URL")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        raise ValueError("Acquisition requires HTTPS without embedded credentials")
    if parts.fragment:
        raise ValueError("Acquisition URL must not contain a fragment")
    return url


class HTTPSRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, newurl):
        https_url(newurl)
        return super().redirect_request(request, fp, code, message, headers, newurl)


def read_response(response, stream, limit, started):
    """Read with an absolute deadline; completed HTTP responses can drop fp."""
    declared = response.headers.get("Content-Length")
    expected = int(declared) if declared is not None else None
    if expected is not None and not 0 <= expected <= limit:
        raise ValueError("Response exceeds acquisition byte ceiling or has invalid length")
    count = 0
    while True:
        # HTTPResponse sets fp=None on the final successful read. Completion
        # must be considered before touching a now-closed socket.
        if response.isclosed() or (expected is not None and count == expected):
            break
        remaining = REQUEST_SECONDS - (time.monotonic() - started)
        if remaining <= 0:
            raise TimeoutError("Download exceeded total request deadline")
        try:
            response.fp.raw._sock.settimeout(remaining)
        except AttributeError as error:
            raise RuntimeError("HTTPS response lacks a bounded active socket read; acquisition refused") from error
        block = response.read1(min(65536, limit - count + 1))
        if time.monotonic() - started > REQUEST_SECONDS:
            raise TimeoutError("Download exceeded total request deadline")
        if not block:
            break
        count += len(block)
        if count > limit or (expected is not None and count > expected):
            raise ValueError("Response exceeded acquisition byte ceiling or declared length")
        stream.write(block)
    if expected is not None and count != expected:
        raise ValueError("Truncated HTTP response differs from declared Content-Length")
    if not count:
        raise ValueError("Empty acquisition response")
    return count


def acquire(url, destination, limit):
    """At most two ordinary HTTPS GETs; never retry a403 or bypass access."""
    https_url(url)
    destination = Path(destination)
    attempts = []
    opener = urllib.request.build_opener(HTTPSRedirect())
    for ordinal in range(2):
        partial = destination.with_name(destination.name + ".partial")
        if partial.exists() or destination.exists():
            raise ValueError("Download ownership collision")
        started = time.monotonic()
        attempt = {"ordinal": ordinal, "requested_url": url, "started_at": now()}
        attempts.append(attempt)
        try:
            request = urllib.request.Request(url, headers={
                "User-Agent": "DJAI-intro-evaluation/1.0", "Accept-Encoding": "identity"})
            with opener.open(request, timeout=REQUEST_SECONDS) as response:
                https_url(response.geturl())
                length = response.headers.get("Content-Length")
                attempt.update(final_url=response.geturl(), status=response.status,
                               content_type=response.headers.get("Content-Type"),
                               declared_content_length=length)
                with partial.open("xb") as stream:
                    count = read_response(response, stream, limit, started)
                os.replace(partial, destination)
                attempt.update(bytes=count, sha256=sha(destination), finished_at=now())
                return {"attempts": attempts, "path": str(destination), "sha256": sha(destination)}
        except Exception as error:
            attempt.update(error_type=type(error).__name__, error=str(error), finished_at=now())
            retryable = (isinstance(error, urllib.error.HTTPError) and error.code in {408, 429, 500, 502, 503, 504})
            retryable = retryable or (isinstance(error, (TimeoutError, urllib.error.URLError))
                                     and not isinstance(error, urllib.error.HTTPError))
            if isinstance(error, urllib.error.HTTPError):
                attempt["status"] = error.code
            # Retain incomplete bytes as failure evidence; retry has new ownership.
            if partial.exists():
                os.replace(partial, destination.with_name(destination.name + f".failed-{ordinal}"))
            if ordinal == 0 and retryable:
                time.sleep(1)
                continue
            wrapped = RuntimeError("Acquisition failed: " + str(error))
            wrapped.acquisition_attempts = attempts
            raise wrapped from error
    raise AssertionError("Unreachable acquisition retry")


def license_identity(url):
    if not isinstance(url, str):
        raise ValueError("Missing explicit licence URL")
    parts = urllib.parse.urlsplit(url)
    if parts.scheme not in {"http", "https"} or parts.hostname not in {"creativecommons.org", "www.creativecommons.org"}:
        raise ValueError("Only explicitly declared Creative Commons BY/BY-SA licences are admitted")
    match = re.fullmatch(r"/licenses/(by|by-sa)/(1\.0|2\.0|2\.5|3\.0|4\.0)/?", parts.path)
    if not match or parts.query or parts.fragment:
        raise ValueError("NC, ND, missing or unsupported licence is not admitted")
    return "https://creativecommons.org/licenses/" + match.group(1) + "/" + match.group(2) + "/"


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def declared_license(metadata, requested):
    identities = set()
    for item in strings(metadata):
        for match in re.finditer(r"https?://(?:www\.)?creativecommons\.org/licenses/[^\s\"<>]+", item):
            try:
                identities.add(license_identity(match.group(0)))
            except ValueError:
                pass
    if requested not in identities:
        raise ValueError("Frozen licence declaration is not corroborated by the downloaded source metadata")
    return {"status": "source_declared_license_correlated", "license_url": requested,
            "metadata_license_identities": sorted(identities),
            "limitations": ["Creator/provider declaration is recorded; this is not independent ownership adjudication."]}


def track_license(text, evidence, requested):
    """Validate the exact track ordinal; album licence never overrides this."""
    ordinal = evidence.get("ordinal")
    if type(ordinal) is not int or not 1 <= ordinal <= 9999:
        raise ValueError("Track licence evidence requires a positive bounded integer ordinal")
    rows = {}
    pattern = r"\s*([0-9]{1,4})\s*\|\s*(https?://\S+)\s*"
    for line in text.splitlines():
        match = re.fullmatch(pattern, line)
        if not match:
            if re.match(r"\s*[0-9]+\s*\|", line):
                raise ValueError("Malformed numbered track licence row")
            continue
        number = int(match.group(1))
        if number in rows:
            raise ValueError("Duplicate ordinal in track licence evidence")
        rows[number] = {"url": match.group(2), "line": line}
    if ordinal not in rows:
        raise ValueError("Requested track ordinal is absent from licence evidence")
    observed = license_identity(rows[ordinal]["url"])
    if observed != requested:
        raise ValueError("Individual track licence does not match the frozen declaration")
    expected = evidence.get("line")
    if expected is not None:
        match = re.fullmatch(pattern, expected) if isinstance(expected, str) else None
        if (not match or int(match.group(1)) != ordinal
                or license_identity(match.group(2)) != observed):
            raise ValueError("Frozen expected track licence line is inconsistent")
    return {"status": "individual_track_license_correlated", "ordinal": ordinal,
            "license_url": observed, "raw_selected_line": rows[ordinal]["line"],
            "scope": "Exact track ordinal; album declaration cannot replace or override it",
            "limitations": ["Downloaded provider licence declaration, not an independent ownership adjudication."]}


def license_evidence_url(row):
    evidence = row.get("track_license_evidence")
    media = urllib.parse.urlsplit(row["direct_download_url"])
    media_parts = urllib.parse.unquote(media.path).split("/")
    mirrored_jamendo = (media.hostname == "archive.org" and len(media_parts) >= 4
                        and media_parts[1] == "download" and media_parts[2].startswith("jamendo-"))
    if evidence is None:
        if mirrored_jamendo or row["id"].startswith("jamendo-"):
            raise ValueError("Jamendo mirror requires individual track licence evidence")
        return None
    if not isinstance(evidence, dict):
        raise ValueError("Malformed track licence evidence")
    url = https_url(evidence.get("url"))
    parsed = urllib.parse.urlsplit(url)
    parts = urllib.parse.unquote(parsed.path).split("/")
    if (parsed.hostname != "archive.org" or media.hostname != "archive.org"
            or len(parts) != 4 or len(media_parts) != 4 or parts[1] != "download"
            or parts[:3] != media_parts[:3] or parts[3] != "License.txt"
            or any(value in {".", ".."} for value in parts) or parsed.query):
        raise ValueError("Track licence evidence must be the same Archive item's License.txt")
    return url


def verify_dependencies(dependencies, case, frozen_model_root):
    """Allow only owned case files or the explicitly frozen installed model root."""
    if not isinstance(dependencies, dict) or not dependencies:
        raise ValueError("Positive typed dependency inventory is required")
    case, frozen_model_root = Path(case).resolve(strict=True), Path(frozen_model_root).resolve(strict=True)
    used_models = {}
    for name, expected in dependencies.items():
        if (not isinstance(name, str) or not isinstance(expected, str)
                or not re.fullmatch(r"[0-9a-f]{64}", expected)):
            raise ValueError("Dependency path/digest is not a typed SHA256 identity")
        path = Path(name).resolve(strict=True)
        if not path.is_file():
            raise ValueError("Dependency is not a regular file")
        if path.is_relative_to(case):
            owner = "case"
        elif path.is_relative_to(frozen_model_root):
            owner = "installed_model"
        else:
            raise ValueError("Dependency escapes the case and frozen installed model root")
        if sha(path) != expected:
            raise ValueError("Dependency bytes do not match the typed expected hash")
        if owner == "installed_model":
            used_models[str(path)] = expected
    return {"status": "verified", "case_root": str(case),
            "frozen_model_root": str(frozen_model_root), "used_model_dependencies": used_models,
            "checked_dependency_count": len(dependencies)}


def probe(path, minimum=90, maximum=600):
    process = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-show_entries", "format=duration:stream=codec_type,codec_name,sample_rate,channels,duration",
        "-of", "json", str(path)], capture_output=True, text=True, timeout=30, check=False)
    if process.returncode:
        raise ValueError("ffprobe failed: " + process.stderr[-3000:])
    data = json.loads(process.stdout)
    duration = float(data.get("format", {}).get("duration", 0))
    audio = [row for row in data.get("streams", []) if row.get("codec_type") == "audio"]
    if not math.isfinite(duration) or not minimum <= duration <= maximum or len(audio) != 1:
        raise ValueError(f"Audio must have one stream and independently measured{minimum}–{maximum}second duration")
    return {"duration_seconds": duration, "raw_ffprobe": data}


def inventory(repository, audit, source_freeze=None):
    files = sorted((repository / "src").rglob("*.py")) + [audit, Path(__file__).resolve()]
    if source_freeze is not None:
        files.append(source_freeze)
    return {str(path): sha(path) for path in files}


def source_metadata(status, commit):
    if status not in ("published", "published_current", "unpublished_candidate") or not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Unknown explicit source status")
    result = {"source_status": status, "source_commit": commit}
    if status in ("published", "published_current"):
        result["published_source_commit"] = commit
    else:
        result["published"] = False
        result["ci_qualified"] = False
    return result


def verify_git_source(repository, commit):
    observed = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repository, text=True).strip()
    tracked = subprocess.check_output(["git", "status", "--porcelain", "--untracked-files=no"],
                                      cwd=repository, text=True)
    source = subprocess.check_output(["git", "status", "--porcelain", "--", "src"],
                                     cwd=repository, text=True)
    if observed != commit or tracked.strip() or source.strip():
        raise RuntimeError("Frozen source commit/clean Git state changed")


def validate_source_freeze(repository, audit, path, actual_head, status, policies, tracked_paths):
    """Validate the real SOURCE-FREEZE schema; never relabel an internal commit."""
    repository, audit = Path(repository).resolve(strict=True), Path(audit).resolve(strict=True)
    if status == "published_current":
        provenance_path = repository/'development/natural-intro-corpus-current/provenance.json'
        provenance = read_json(provenance_path, MAX_METADATA)
        parent = subprocess.check_output(['git','rev-parse','HEAD^'], cwd=repository, text=True).strip()
        source_parent = provenance.get('direct_source_parent')
        qualified_parent = provenance.get('published_green_parent')
        if source_parent is not None:
            if (source_parent != '63dd81ec894599e0dbd24ab1511cf1b1a1d06490'
                    or qualified_parent != '8994e3b9d9f7501951bf69232c6539e4cd85d370'
                    or parent != source_parent):
                raise ValueError('Forward source admission requires exact original source/software parents')
            subprocess.run(['git','merge-base','--is-ancestor',qualified_parent,source_parent],cwd=repository,check=True)
            baseline_paths = {'.github/workflows/natural-intro-corpus.yml',
                *(str(Path('development/natural-intro-corpus-current')/n) for n in
                  ('driver.py','catalog.json','provenance.json','README.md','setup_models.py','veracity-historical-witnesses.zip'))}
            baseline = set(subprocess.check_output(['git','diff','--name-only',qualified_parent,source_parent],cwd=repository,text=True).splitlines())
            references = provenance.get('direct_source_parent_file_sha256')
            if baseline != baseline_paths or not isinstance(references,dict) or set(references) != baseline_paths:
                raise ValueError('Forward admission lost the original seven-file baseline')
            for name, digest in references.items():
                original = subprocess.check_output(['git','show',source_parent+':'+name],cwd=repository)
                if hashlib.sha256(original).hexdigest() != digest:
                    raise ValueError('Original baseline source binding differs: '+name)
            child_paths = {'.github/workflows/natural-intro-corpus.yml',
                *(str(Path('development/natural-intro-corpus-current')/n) for n in ('driver.py','provenance.json','README.md'))}
            changed = set(subprocess.check_output(['git','diff','--name-only',source_parent,actual_head],cwd=repository,text=True).splitlines())
            if changed != child_paths:
                raise ValueError('Forward storage child changes an undeclared source path')
        actual = {name: sha(repository/name) for name in tracked_paths if name.endswith('.py')}
        if (path is not None or provenance.get('status') != 'sealed_current_source'
                or (source_parent is None and qualified_parent != parent)
                or actual != provenance.get('canonical_source_sha256') or len(actual) != 121
                or policies != provenance.get('policies')
                or sha(audit) != provenance.get('independent_audit_sha256')):
            raise ValueError('Current published corpus source/policies/auditor do not match sealed provenance')
        return None
    if status == "published":
        if actual_head != EXPECTED_HEAD or path is not None:
            raise ValueError("Published mode admits only the known published baseline without a candidate freeze")
        if policies != {"headroom_policy": "preserve_source_pcm", "vocal_pickup_policy": "preserve_bounded_pickup"}:
            raise ValueError("Published baseline admits only its original preparation policies")
        return None
    if status != "unpublished_candidate" or path is None:
        raise ValueError("Unpublished candidate execution requires a SOURCE-FREEZE")
    path = within(path, repository)
    if path.stat().st_size > MAX_METADATA:
        raise ValueError("SOURCE-FREEZE exceeds its bounded allowance")
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("Duplicate SOURCE-FREEZE key")
            result[key] = value
        return result
    freeze = json.loads(path.read_text(encoding="utf8"), object_pairs_hook=pairs,
        parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nonfinite SOURCE-FREEZE value")))
    if (not isinstance(freeze, dict) or freeze.get("status") != "frozen_unpublished_candidate"
            or freeze.get("published") is not False or freeze.get("professional_qualified") is not False
            or freeze.get("ci_qualified") is not False or freeze.get("candidate_commit") != actual_head
            or freeze.get("base_commit") != EXPECTED_HEAD
            or not isinstance(freeze.get("candidate_repository"), str)
            or Path(freeze["candidate_repository"]).resolve(strict=True) != repository
            or freeze.get("policies") != policies):
        raise ValueError("Candidate freeze status, commit, repository or policies differ")
    actual = {path.relative_to(repository).as_posix(): sha(path)
              for path in sorted((repository / "src").rglob("*.py"))}
    declared = freeze.get("source_files_sha256")
    tracked_python = {name for name in tracked_paths if name.startswith("src/") and name.endswith(".py")}
    if (not isinstance(declared, dict) or len(declared) != 121 or len(actual) != 121
            or actual != declared or set(actual) != tracked_python
            or any(not re.fullmatch(r"[0-9a-f]{64}", value) for value in declared.values())):
        raise ValueError("Candidate freeze must match all 121 actual tracked source identities")
    if freeze.get("independent_audit_sha256") != sha(audit):
        raise ValueError("Independent auditor differs from SOURCE-FREEZE")
    return {"path": str(path), "sha256": sha(path), "record": freeze,
            "status": "verified_frozen_unpublished_candidate", "published": False}


def verify_output_policy(result, args, full):
    """Bind declared gain to this policy and complete saved WAV before independent PCM audit."""
    expected = args.headroom_policy
    observed = result.get("headroom_policy", "preserve_source_pcm" if args.source_status == "published" else None)
    if observed != expected:
        raise ValueError("Prepared result headroom policy differs from frozen configuration")
    cue = result.get("selection", {}).get("cue_selection", {})
    pickup = cue.get("pickup_policy", "preserve_bounded_pickup" if args.source_status == "published" else None)
    if pickup != args.vocal_pickup_policy:
        raise ValueError("Prepared result pickup policy differs from frozen configuration")
    verification = result.get("verification", {})
    if expected == 'final_peak_minus3_v1':
        from djai.intro_preparation import verify_intro_publication
        verify_intro_publication(result, full.parent, Path(args.current_source_path))
        report = result.get('final_peak', {}).get('mastering', {})
        gain, gain_db = report.get('applied_gain_linear'), report.get('applied_gain_db')
        if (type(gain) not in (int,float) or not math.isfinite(gain) or not 0 < gain <= 1
                or type(gain_db) not in (int,float) or not math.isfinite(gain_db) or gain_db > 0
                or not math.isclose(gain,10**(gain_db/20),rel_tol=1e-12,abs_tol=0.)
                or verification.get('body_uniform_gain_equivalence') is not True
                or verification.get('body_gain_linear') != gain
                or result.get('final_peak', {}).get('derivative_pcm_prefix_identity') is not True
                or 'mp3' not in result.get('audio', {})):
            raise ValueError('Current final peak gain/body/verified MP3 association differs')
        return float(gain)
    if expected == "preserve_source_pcm":
        legacy_gain = verification.get("body_gain_linear", 1.)
        if (verification.get("body_float32_pcm_identity") is not True
                or type(legacy_gain) not in (int, float) or legacy_gain != 1.
                or result.get("uniform_output_headroom") is not None):
            raise ValueError("Original-PCM policy cannot admit an attenuated body")
        return 1.
    report = result.get("uniform_output_headroom")
    if not isinstance(report, dict):
        raise ValueError("Uniform output gain requires an associated completed headroom report")
    if (type(verification.get("body_float32_pcm_identity")) is not bool
            or any(not isinstance(verification.get(key), str)
                   or not re.fullmatch(r"[0-9a-f]{64}", verification[key]) for key in
                   ("source_body_pcm_sha256", "expected_gained_body_pcm_sha256", "saved_body_pcm_sha256"))):
        raise ValueError("Uniform body verification needs typed original/expected/saved identities")
    gain, gain_db, peak = (report.get(key) for key in
        ("applied_gain_linear", "applied_gain_db", "saved_output_true_peak_dbfs"))
    if (type(gain) not in (int, float) or not math.isfinite(gain) or not 0 < gain <= 1
            or type(gain_db) not in (int, float) or not math.isfinite(gain_db) or gain_db > 0
            or not math.isclose(gain, 10**(gain_db/20), rel_tol=1e-12, abs_tol=0.)
            or type(peak) not in (int, float) or not math.isfinite(peak) or peak > -1.15
            or report.get("status") != "passed_complete_saved_output_peak_and_continuity"
            or report.get("method") != "one_constant_linked_stereo_gain_on_entire_intro_and_body"
            or report.get("true_peak_ceiling_dbfs") != -1.15
            or report.get("saved_output_sha256") != sha(full)
            or report.get("limiting_applied") is not False or report.get("compression_applied") is not False
            or report.get("original_source_file_modified") is not False
            or report.get("professional_qualified") is not False
            or verification.get("body_gain_linear") != gain
            or verification.get("body_uniform_gain_equivalence") is not True
            or result.get("output_loudness", {}).get("status") != "measured"
            or result["output_loudness"].get("true_peak_dbfs") != peak
            or result.get("output_sha256", {}).get(Path(full).name) != sha(full)):
        raise ValueError("Uniform gain/report/true-peak/saved-output association is invalid")
    levels = result.get("construction", {}).get("level_matching", {})
    if (levels.get("body_gain") != gain or levels.get("body_modified") is not (gain != 1.)
            or type(levels.get("matched_reference_delta_lu")) not in (int, float)
            or not math.isfinite(levels["matched_reference_delta_lu"])
            or abs(levels["matched_reference_delta_lu"]) > .3):
        raise ValueError("Uniform gain does not preserve its declared measured relative levels")
    return float(gain)


def verify_audit_association(audit, result, full, intro, canonical, gain, *, uniform):
    if audit.get("technical_contract_passed") is not True:
        raise ValueError("Independent saved-PCM construction audit failed")
    evidence = audit.get("evidence", {})
    if evidence.get("file_sha256") != {"full": sha(full), "intro": sha(intro), "canonical": sha(canonical)}:
        raise ValueError("Independent audit does not bind the actual source/output WAVs")
    if uniform:
        claimed = result["verification"]
        if (evidence.get("body_gain_linear") != gain or evidence.get("body_uniform_gain_equivalence") is not True
                or any(evidence.get(key) != claimed.get(key) for key in
                    ("source_body_pcm_sha256", "expected_gained_body_pcm_sha256", "saved_body_pcm_sha256"))
                or evidence.get("post_cue_float32_pcm_identity") is not claimed.get("body_float32_pcm_identity")):
            raise ValueError("Independent constant-gain body audit differs from producer body identities")
    elif evidence.get("post_cue_float32_pcm_identity") is not True:
        raise ValueError("Legacy body must retain exact original FLOAT32 identity")


def checkpoint_inventory(installed):
    """Serialize the actual installed API's(Path, manifest) without stringifying metadata."""
    if not isinstance(installed, tuple) or len(installed) != 2:
        raise ValueError("Installed checkpoint identity must be a(Path, manifest) tuple")
    checkpoint, manifest = installed
    if not isinstance(checkpoint, Path) or not isinstance(manifest, dict) or not manifest:
        raise ValueError("Installed checkpoint identity requires a path and nonempty manifest metadata")
    if not isinstance(manifest.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", manifest["sha256"]):
        raise ValueError("Installed checkpoint manifest requires its typed SHA256 identity")
    # Copy using strict JSON roundtrip: preserve the manifest's fields and
    # reject nested unserializable objects rather than hiding them with str().
    copied = json.loads(json.dumps(manifest, ensure_ascii=False, allow_nan=False))
    return {"checkpoint_path": str(checkpoint), "manifest": copied}


def interpreter_identity(path):
    """Keep the configured venv launcher path; resolution is diagnostic only."""
    lexical = Path(os.path.abspath(os.fspath(path)))
    resolved = lexical.resolve(strict=True)
    if not lexical.is_file() or not os.access(lexical, os.X_OK):
        raise ValueError("Configured Python launcher must exist and be executable")
    return lexical, {"configured_lexical_path": str(lexical), "resolved_executable_target": str(resolved)}


def preflight_interpreter(lexical, repository, identity):
    command = [str(lexical), "-c",
        "import json,sys,numpy;print(json.dumps({'executable':sys.executable,'prefix':sys.prefix,'base_prefix':sys.base_prefix,'numpy_version':numpy.__version__}))"]
    process = subprocess.run(command, cwd=repository, capture_output=True, text=True,
                             timeout=30, check=False)
    if process.returncode:
        raise ValueError("Configured Python cannot import the installed numpy package: " + process.stderr[-2000:])
    observed = json.loads(process.stdout)
    if not isinstance(observed.get("numpy_version"), str) or not observed["numpy_version"]:
        raise ValueError("Configured Python package preflight returned incomplete evidence")
    return {"status": "passed_installed_package_preflight", **identity,
            "argv": command, "exit_code": process.returncode, "observed_runtime": observed}


def artifact_failure(summary, error):
    # A secondary compact-return error cannot erase an acquisition refusal or
    # become evidence of an engine failure before the engine was invoked.
    summary["artifact_failure"] = {"stage": "compact", "error": str(error)}


def run_cli(command, case, environment):
    """Observe descendant PID births and preserve cleanup evidence on timeout."""
    import psutil
    stdout, stderr = case / "cli.stdout.log", case / "cli.stderr.log"
    observed = {}
    with stdout.open("xb") as out, stderr.open("xb") as err:
        child = subprocess.Popen(command, stdout=out, stderr=err, env=environment,
                                 cwd=environment["DJAI_CORPUS_REPOSITORY"], start_new_session=True)
        born = time.monotonic()
        timed_out = False
        while True:
            try:
                root = psutil.Process(child.pid)
                for process in [root] + root.children(recursive=True):
                    observed[process.pid] = process.create_time()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            if child.poll() is not None:
                break
            if time.monotonic() - born > CLI_SECONDS:
                timed_out = True
                break
            time.sleep(.5)
        cleanup = []
        # The inner supervised workers normally clean themselves. Independently
        # check all observed descendants even when the CLI exits unexpectedly.
        remaining = []
        for pid, birth in observed.items():
            try:
                process = psutil.Process(pid)
                if process.create_time() == birth and process.status() != psutil.STATUS_ZOMBIE:
                    remaining.append(process)
            except psutil.NoSuchProcess:
                pass
        if timed_out or remaining:
            for process in remaining:
                try:
                    if process.create_time() == observed[process.pid]:
                        process.terminate()
                except psutil.NoSuchProcess:
                    pass
            _, alive = psutil.wait_procs(remaining, timeout=10)
            for process in alive:
                try:
                    if process.create_time() == observed[process.pid]:
                        process.kill()
                except psutil.NoSuchProcess:
                    pass
            _, alive = psutil.wait_procs(alive, timeout=10)
            cleanup = [{"pid": process.pid, "birth": observed[process.pid]} for process in alive]
        child.wait(timeout=10)
    receipt = {"argv": command, "exit_code": child.returncode, "timed_out": timed_out,
               "elapsed_seconds": time.monotonic() - born,
               "observed_pid_births": observed, "cleanup_survivors": cleanup,
               "stdout_sha256": sha(stdout), "stderr_sha256": sha(stderr)}
    atomic(case / "cli-execution.json", receipt)
    if timed_out or cleanup:
        raise RuntimeError("CLI exceeded deadline or left owned process cleanup incomplete")
    if child.returncode:
        try:
            result = read_json(stdout)
        except (ValueError, OSError):
            return None, receipt
        if not isinstance(result, dict) or result.get("preparation_status") != "unsupported":
            return None, receipt
        return result, receipt
    result = read_json(stdout)
    return result, receipt


def eight_geometry(result, intro):
    import soundfile as sf
    construction = result["construction"]
    phrase, length = construction["phrase_frames"], construction["intro_frames"]
    offsets = construction["source_bar_offsets_frames"]
    if (type(phrase) is not int or phrase <= 0 or type(length) is not int or length != 2 * phrase
            or not isinstance(offsets, list) or len(offsets) != 5
            or any(type(value) is not int for value in offsets)
            or offsets[0] != 0 or offsets[-1] != phrase
            or any(a >= b for a, b in zip(offsets, offsets[1:]))):
        raise ValueError("Saved construction does not span two complete four-estimated-bar phrases")
    actual = sf.info(intro)
    boundaries = offsets + [phrase + value for value in offsets[1:]]
    if actual.frames != length or result["cue_output_frame"] != length or len(boundaries) != 9:
        raise ValueError("Actual prefix length or eight-bar boundary geometry differs")
    if construction["final_bar_start_frame"] != boundaries[7]:
        raise ValueError("Final-bar transition gesture escaped its declared eight-bar geometry")
    return {"status": "passed_estimated_bar_geometry", "bar_count": 8,
            "boundaries_frames": boundaries, "intro_frames": actual.frames,
            "intro_seconds": actual.duration, "sample_rate_hz": actual.samplerate,
            "meter": result["selection"]["beats_per_bar"], "professional_qualified": False,
            "limitations": ["Supplied source bar labels remain unqualified model estimates; no independent downbeat annotations supplied."]}


def copy_checked(source, destination, owner):
    source = within(source, owner)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise ValueError("Compact export ownership collision")
    before = sha(source)
    shutil.copyfile(source, destination)
    if sha(source) != before or sha(destination) != before:
        raise ValueError("Artifact changed during compact export")


def compact_case(case, compact):
    compact.mkdir(parents=True, exist_ok=False)
    included = []
    for path in sorted(case.rglob("*")):
        if path.is_file() and (path.suffix.lower() in {".json", ".log"} or path.name == "track-license.txt"):
            copy_checked(path, compact / "evidence" / path.relative_to(case), case)
            included.append(str(path.relative_to(case)))
    for basename in ("source.mp3", "intro.wav", "preview.wav", "prepared.mp3"):
        source = case / "delivery" / basename if basename != "source.mp3" else case / basename
        if not source.exists() and basename in {"intro.wav", "preview.wav"}:
            matches = [path for path in (case / "output").rglob(basename) if path.is_file()]
            if len(matches) == 1:
                source = matches[0]
        if source.exists():
            copy_checked(source, compact / basename, case)
            included.append(str(source.relative_to(case)))
    omitted = [{"path": str(path.relative_to(case)), "bytes": path.stat().st_size, "sha256": sha(path)}
               for path in sorted(case.rglob("*")) if path.is_file()
               and str(path.relative_to(case)) not in included]
    manifest = {str(path.relative_to(compact)): {"bytes": path.stat().st_size, "sha256": sha(path)}
                for path in sorted(compact.rglob("*")) if path.is_file()}
    atomic(compact / "COMPACT-MANIFEST.json", {
        "status": "owned_compact_return", "files": manifest, "retained_cloud_root": str(case),
        "omitted_cloud_files": omitted, "cloud_storage_ephemeral": True,
        "limitations": ["Full prepared WAV, source canonical, stem WAVs and model-input canonical WAVs remain on the cloud; compact return is not a complete reusable evidence archive.",
                        "JSON reports preserve raw prediction text and timeline evidence; omitted audio canonicals are not reconstructed by this export."]})


def one_case(row, args, root, baseline, observer, environment):
    case = root / "cases" / row["id"]
    case.mkdir(parents=True, exist_ok=False)
    summary = {"case_id": row["id"], "split": row["split"], "title": row["title"],
               "artist": row["artist"], "started_at": now(), "status": "acquiring",
               "professional_qualified": False, "voice_absence_established": False,
               "independent_musical_reference_status": "unavailable",
               "input_catalog_sha256": args.catalog_sha256,
               "source_vocals_status": row.get("vocals_status", "unknown"),
               **args.source_metadata, "frozen_configuration_sha256": args.configuration_sha256,
               "headroom_policy": args.headroom_policy, "vocal_pickup_policy": args.vocal_pickup_policy}
    source_hash = None
    stage = "acquisition"
    atomic(case / "catalog-row.json", row)
    try:
        verify_git_source(args.repository, args.source_metadata["source_commit"])
        if sha(root / "CONFIGURATION.json") != args.configuration_sha256:
            raise RuntimeError("Frozen configuration changed before case execution")
        if inventory(args.repository, args.audit, args.source_freeze) != baseline:
            raise RuntimeError("Source inventory changed before case execution")
        normalized = license_identity(row["license_url"])
        metadata_receipt = acquire(row["metadata_url"], case / "source-metadata.json", MAX_METADATA)
        metadata = read_json(case / "source-metadata.json", MAX_METADATA)
        licence_url = license_evidence_url(row)
        if licence_url is not None:
            licence_download = acquire(licence_url, case / "track-license.txt", MAX_METADATA)
            licence = track_license((case / "track-license.txt").read_text(encoding="utf-8-sig"),
                                    row["track_license_evidence"], normalized)
            licence["download_receipt"] = licence_download
            licence["raw_file_sha256"] = sha(case / "track-license.txt")
            # Album metadata is another retained witness only; it must not
            # override a track-level NC/ND or differently attributed licence.
            licence["metadata_scope"] = "Album/item metadata retained; individual track licence controls"
        else:
            licence = declared_license(metadata, normalized)
        atomic(case / "license-verification.json", licence)
        media = acquire(row["direct_download_url"], case / "source.mp3", MAX_MEDIA)
        source_hash = sha(case / "source.mp3")
        summary["source_sha256"] = source_hash
        publisher_identity = (validate_declared_source_identity(row, case / "source.mp3", source_hash)
                              if args.source_status == "published_current" else None)
        with _LOCK:
            if source_hash in _SOURCE_IDENTITIES:
                raise ValueError("Identical recording bytes already acquired for case " + _SOURCE_IDENTITIES[source_hash])
            _SOURCE_IDENTITIES[source_hash] = row["id"]
        if row.get("source_sha256") is not None and source_hash != row["source_sha256"]:
            raise ValueError("Downloaded source differs from the frozen source hash")
        geometry = probe(case / "source.mp3")
        atomic(case / "acquisition.json", {"status": "acquired", "metadata": metadata_receipt,
            "media": media, "license": licence, "measured_geometry": geometry,
            "publisher_identity_verification": publisher_identity,
            "declared_duration_seconds": row.get("duration_seconds"),
            "source_actual_sha256": source_hash, "source_page_url": row["source_page_url"],
            "attribution": row.get("attribution"), "vocals_presence": "source_declared_not_verified"})
        stage = "engine"
        # Separation emits44.1kHz stereo FLOAT32 canonical plus four stems;
        # leave room for full output, independent mono model canonicals and
        # decoder temporaries. Two active cases require separate reservations.
        if shutil.disk_usage(root).free < 4 * 1024**3:
            raise RuntimeError("Insufficient remaining storage for two owned full-recording jobs")
        from djai.quality import loudness
        original_levels = loudness(case / "source.mp3", geometry["duration_seconds"])
        atomic(case / "original-levels.json", original_levels)
        command = [str(args.python), "-m", "djai", "prepare-intro", str(case / "source.mp3"),
                   "--cue-policy", "first_vocal", "--output", str(case / "output")]
        if args.source_status in ("unpublished_candidate", "published_current"):
            command += ["--headroom-policy", args.headroom_policy,
                        "--vocal-pickup-policy", args.vocal_pickup_policy]
        if args.headroom_policy == 'final_peak_minus3_v1':
            command.append('--export-mp3')
        result, execution = run_cli(command, case, environment)
        if result is None:
            # Resource, invariant, evidence and headroom errors remain failures;
            # do not turn a generic nonzero exit into a successful safe refusal.
            summary.update(status="failed", failure_stage="engine", execution=execution,
                           original_body_exceeds_peak_policy=(original_levels.get("true_peak_dbfs", -100) >
                               (-3.0 if args.headroom_policy == "final_peak_minus3_v1" else -1.1)
                               if isinstance(original_levels.get("true_peak_dbfs"), (int, float)) else None))
            return summary
        atomic(case / "public-result.json", result)
        if result.get("preparation_status") == "unsupported":
            summary.update(status="refused", refusal_reason=result.get("reason") or result.get("selection", {}).get("reason"), execution=execution)
            return summary
        if result.get("preparation_status") != "prepared_experimental" or result.get("professional_qualified") is not False:
            raise ValueError("Public result does not have an admitted experimental preparation state")
        if result.get("source_sha256") != source_hash or not result.get("dependencies_sha256"):
            raise ValueError("Public preparation does not bind the acquired original source")
        if (args.repository / "models").resolve(strict=True) != args.model_root:
            raise ValueError("Frozen installed-model root alias changed")
        model_dependencies = verify_dependencies(result["dependencies_sha256"], case, args.model_root)
        atomic(case / "used-model-dependencies.json", model_dependencies)
        full, intro, preview = [within(result["audio"][role], case) for role in ("full", "intro", "preview")]
        for path in (full, intro, preview):
            if sha(path) != result["output_sha256"][path.name]:
                raise ValueError("Actual prepared audio identity changed")
        canonical_matches = []
        for path in (case / "output").rglob("separation.json"):
            separation = read_json(path)
            if separation.get("source_sha256") == source_hash:
                canonical_matches.append(within(separation["canonical_path"], case))
        if len(canonical_matches) != 1:
            raise ValueError("Could not uniquely resolve source-bound canonical separation")
        stage = "audit"
        construction = result["construction"]
        case_options = argparse.Namespace(**vars(args), current_source_path=str(case/'source.mp3'))
        gain = verify_output_policy(result, case_options, full)
        gained_policy = args.headroom_policy in ('uniform_output_gain', 'final_peak_minus3_v1')
        audit_options = {"body_gain_linear": gain} if gained_policy else {}
        audit = observer.audit_intro(full, intro, canonical_matches[0], result["cue_source_frame"],
            construction["phrase_frames"], construction["final_bar_start_frame"], **audit_options)
        atomic(case / "independent-audit.json", audit)
        verify_audit_association(audit, result, full, intro, canonical_matches[0], gain,
                                 uniform=gained_policy)
        grid = eight_geometry(result, intro)
        atomic(case / "eight-bar-geometry.json", grid)
        from djai.intro_preparation import audit_intro_handoff
        import soundfile as sf
        handoff = audit_intro_handoff(full, result["cue_output_frame"])
        atomic(case / "fresh-handoff-meter.json", handoff)
        peak_ceiling = -3. if args.headroom_policy == 'final_peak_minus3_v1' else -1.15 if args.headroom_policy == "uniform_output_gain" else -1.1
        measured_peak = handoff["meter"]["summary"].get("true_peak_dbfs")
        if (handoff.get("status") != "passed_engineering_policy"
                or type(measured_peak) not in (int, float) or not math.isfinite(measured_peak)
                or measured_peak > peak_ceiling):
            raise ValueError("Fresh saved-WAV handoff/true-peak engineering check failed")
        stage = "export"
        delivery = case / "delivery"
        delivery.mkdir(exist_ok=False)
        mp3 = delivery / "prepared.mp3"
        export = ["ffmpeg", "-nostdin", "-hide_banner", "-v", "error", "-xerror",
                  "-protocol_whitelist", "file,pipe", "-i", str(full), "-map", "0:a:0", "-vn",
                  "-map_metadata", "-1", "-c:a", "libmp3lame", "-b:a", "320k", "-n", str(mp3)]
        if args.headroom_policy == 'final_peak_minus3_v1':
            supplied_mp3 = within(result['audio']['mp3'], case)
            if sha(supplied_mp3) != result['output_sha256']['prepared-song.mp3']:
                raise ValueError('Built-in verified MP3 changed before delivery copy')
            copy_checked(supplied_mp3, mp3, case)
            export = {'method':'reuse_public_final_peak_verified_MP3',
                      'source_mp3_sha256':sha(supplied_mp3),
                      'mastering_export':result['final_peak']['mastering']['export']}
            export_exit = 0
        else:
            completed = subprocess.run(export, capture_output=True, text=True, timeout=300, check=False)
            (case / "export.stdout.log").write_text(completed.stdout, encoding="utf8")
            (case / "export.stderr.log").write_text(completed.stderr, encoding="utf8")
            if completed.returncode:
                raise ValueError("MP3 encoding failed")
            export_exit = completed.returncode
        encoded_probe = probe(mp3, minimum=.4, maximum=1200)
        encoded = loudness(mp3, encoded_probe["duration_seconds"])
        export_receipt = {"argv": export, "exit_code": export_exit,
            "source_wav_sha256": sha(full), "encoded_sha256": sha(mp3), "levels": encoded,
            "status": "passed_engineering_export" if encoded.get("status") == "measured"
                and encoded.get("true_peak_dbfs", math.inf) <= (-3. if args.headroom_policy == 'final_peak_minus3_v1' else -1.1) else "failed_export_peak_policy",
            "professional_qualified": False}
        atomic(case / "mp3-export.json", export_receipt)
        if export_receipt["status"] != "passed_engineering_export":
            raise ValueError("Fresh encoded MP3 exceeds unchanged true-peak export policy")
        copy_checked(intro, delivery / "intro.wav", case)
        copy_checked(preview, delivery / "preview.wav", case)
        cue = result["selection"]["cue_selection"]
        summary.update(status="rendered_engineering_only", source_sha256=source_hash,
            intro_seconds=grid["intro_seconds"], estimated_bar_count=8,
            source_cue_seconds=result["cue_source_frame"] / result["sample_rate_hz"],
            estimated_lyric_delay_seconds=cue["onset_within_body_bar_frames"] / result["sample_rate_hz"],
            first_word=cue.get("vocal_activity", {}).get("first_word"),
            donor_ordinal=result["selection"].get("selected_candidate_ordinal"),
            independent_pcm_audit_passed=True, fresh_engineering_levels_passed=True,
            export_peak_passed=True, lead_phrase_established=cue.get("lead_phrase_established", False),
            source_vocals_status="corroborated_model_estimate", mp3=str(mp3),
            post_intro_body_pcm_identity=audit["evidence"]["post_cue_float32_pcm_identity"],
            body_gain_linear=gain,
            post_intro_body_uniform_gain_equivalence=audit["evidence"].get("body_uniform_gain_equivalence"),
            limits=["Cue/bar labels, separation fidelity, vocal absence and natural musical taste remain unqualified.",
                    "Rendered output is an engineering experiment, not expert or universal acceptance."])
    except Exception as error:
        summary.update(status="acquisition_failure" if stage == "acquisition" else "failed",
                       failure_stage=stage, error_type=type(error).__name__, error=str(error))
        if hasattr(error, "acquisition_attempts"):
            summary["acquisition_attempts"] = error.acquisition_attempts
        (case / "exception.log").write_text(traceback.format_exc(), encoding="utf8")
    finally:
        if source_hash is not None:
            summary["source_unchanged_after_execution"] = sha(case / "source.mp3") == source_hash
            if not summary["source_unchanged_after_execution"]:
                summary.update(status="failed", failure_stage="source_integrity")
        if inventory(args.repository, args.audit, args.source_freeze) != baseline:
            summary.update(status="failed", failure_stage="implementation_integrity",
                           error="Source inventory changed during case")
        try:
            verify_git_source(args.repository, args.source_metadata["source_commit"])
            if sha(root / "CONFIGURATION.json") != args.configuration_sha256:
                raise RuntimeError("Frozen configuration changed during case execution")
        except Exception as error:
            summary.update(status="failed", failure_stage="implementation_integrity", error=str(error))
        summary["finished_at"] = now()
        atomic(case / "CASE-SUMMARY.json", summary)
        try:
            compact_case(case, root / "compact" / row["id"])
        except Exception as error:
            artifact_failure(summary, error)
            atomic(case / "CASE-SUMMARY.json", summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, required=True)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--audit", type=Path, help="Frozen independent saved-WAV auditor; default REPOSITORY/independent_audit.py")
    parser.add_argument("--work-root", type=Path, required=True, help="Fresh directory; existing root is refused")
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--phase", choices=["development", "holdout", "all"], default="development")
    parser.add_argument("--development-shard", type=int, choices=range(4),
                        help="One fixed catalogue-order six-case shard; original 24/6 denominator remains explicit")
    parser.add_argument("--workers", type=int, choices=[1, 2], default=1)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--source-status", choices=["published", "published_current", "unpublished_candidate"], required=True)
    parser.add_argument("--source-freeze", type=Path,
                        help="Candidate SOURCE-FREEZE; default REPOSITORY/SOURCE-FREEZE.json in candidate mode")
    parser.add_argument("--headroom-policy", choices=["preserve_source_pcm", "uniform_output_gain", "final_peak_minus3_v1"],
                        default="final_peak_minus3_v1")
    parser.add_argument("--vocal-pickup-policy",
                        choices=["preserve_bounded_pickup", "containing_bar", "preserve_half_beat_pickup"],
                        default="preserve_bounded_pickup")
    args = parser.parse_args(argv)
    args.repository = args.repository.resolve(strict=True)
    args.catalog = args.catalog.resolve(strict=True)
    args.python, python_identity = interpreter_identity(args.python)
    args.audit = (args.audit or args.repository / "independent_audit.py").resolve(strict=True)
    args.model_root = (args.repository / "models").resolve(strict=True)
    if not args.model_root.is_dir():
        raise ValueError("Existing installed-model root is required")
    if not re.fullmatch(r"[0-9a-f]{40}", args.expected_head):
        raise ValueError("Expected head must be an exact40-character commit")
    actual_head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=args.repository, text=True).strip()
    if actual_head != args.expected_head:
        raise ValueError("Cloud source is not the explicitly selected exact source commit")
    if args.source_status == 'published_current' and (actual_head != os.environ.get('GITHUB_SHA')
            or actual_head != os.environ.get('APPROVED_SOURCE_SHA')
            or not os.environ.get('GITHUB_RUN_ID') or not os.environ.get('GITHUB_RUN_ATTEMPT')):
        raise ValueError('Current published corpus requires the approved exact-head GitHub run context')
    tracked_dirty = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=no"], cwd=args.repository, text=True)
    if tracked_dirty.strip():
        raise ValueError("Tracked Git checkout must be clean before frozen corpus execution")
    dirty = subprocess.check_output(["git", "status", "--porcelain", "--", "src"], cwd=args.repository, text=True)
    if dirty.strip():
        raise ValueError("Tracked source is modified; freeze a reviewed implementation before corpus execution")
    if args.source_status == "unpublished_candidate":
        args.source_freeze = (args.source_freeze or args.repository / "SOURCE-FREEZE.json").resolve(strict=True)
    elif args.source_freeze is not None:
        args.source_freeze = args.source_freeze.resolve(strict=True)
    policies = {"headroom_policy": args.headroom_policy, "vocal_pickup_policy": args.vocal_pickup_policy}
    tracked_paths = subprocess.check_output(["git", "ls-files", "--", "src"], cwd=args.repository, text=True).splitlines()
    source_freeze = validate_source_freeze(args.repository, args.audit, args.source_freeze,
                                         actual_head, args.source_status, policies, tracked_paths)
    args.source_metadata = source_metadata(args.source_status, actual_head)
    catalog = read_json(args.catalog, MAX_METADATA)
    tracks = catalog.get("tracks")
    if not isinstance(tracks, list) or len(tracks) != 30:
        raise ValueError("Frozen catalogue must contain exactly30 cases")
    ids, download_urls, declared_families = set(), set(), set()
    publisher_identities = set()
    for row in tracks:
        if not isinstance(row, dict) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}", row.get("id", "")):
            raise ValueError("Each case needs a safe immutable ID")
        if row["id"] in ids or row.get("split") not in {"development", "holdout"}:
            raise ValueError("IDs must be unique and every row must have an explicit split")
        ids.add(row["id"])
        family = row.get("recording_family", row["id"])
        if not isinstance(family, str) or not family.strip() or family in declared_families:
            raise ValueError("Each catalogue member must declare a distinct recording family")
        declared_families.add(family)
        if args.source_status == "published_current":
            declared = validate_declared_source_identity(row)
            publisher_key = (declared["algorithm"], declared["value"])
            if publisher_key in publisher_identities:
                raise ValueError("Duplicate publisher identity cannot count as a distinct recording")
            publisher_identities.add(publisher_key)
        for key in ("title", "artist", "direct_download_url", "source_page_url", "metadata_url", "license_url"):
            if not isinstance(row.get(key), str) or not row[key].strip():
                raise ValueError("Missing required catalogue field: " + key)
        https_url(row["direct_download_url"])
        if row["direct_download_url"] in download_urls:
            raise ValueError("Duplicate media URL cannot count as a distinct corpus case")
        download_urls.add(row["direct_download_url"])
        https_url(row["metadata_url"])
        license_identity(row["license_url"])
        license_evidence_url(row)
    if sum(row["split"] == "development" for row in tracks) != 24:
        raise ValueError("Catalogue must predeclare24development and6holdout recording families")
    args.catalog_sha256 = sha(args.catalog)
    if args.source_status == 'published_current':
        provenance = read_json(args.repository/'development/natural-intro-corpus-current/provenance.json', MAX_METADATA)
        if args.catalog_sha256 != provenance.get('catalog_sha256'):
            raise ValueError('Current corpus must use the original fixed thirty-case catalogue')
    phase_selected = [row for row in tracks if args.phase == "all" or row["split"] == args.phase]
    selected = phase_selected
    if args.development_shard is not None:
        if args.phase != 'development':
            raise ValueError('A development shard cannot select or relabel holdout recordings')
        selected = phase_selected[args.development_shard*6:(args.development_shard+1)*6]
        if len(selected) != 6:
            raise ValueError('Development shard differs from fixed original catalogue cardinality')
    root = args.work_root.absolute()
    if root.exists() or root.is_symlink():
        raise ValueError("Work root must have fresh exclusive ownership")
    python_preflight = preflight_interpreter(args.python, args.repository, python_identity)
    sys.path.insert(0, str(args.repository / "src"))
    import psutil
    if psutil.virtual_memory().available < 1536 * 1024**2:
        raise ValueError("Existing model RAM preflight cannot be weakened")
    required_space = max(12, len(selected) * 1.5 + 4) * 1024**3
    if shutil.disk_usage(root.parent).free < required_space:
        raise ValueError("Insufficient storage for full retained corpus evidence and decoder temporaries")
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        raise ValueError("Installed ffmpeg and ffprobe are required; no automatic installation")
    from djai.models import installed_model
    from djai.stem_model import installed_stem_model
    from djai.intro_worker import installed_vocal_entry_models
    from djai.structure_model import installed_structure_model, DIRECTORY, FILENAME
    rhythm, stem = installed_model(), installed_stem_model()
    voice, words, _, _, backend = installed_vocal_entry_models()
    if rhythm is None or stem is None:
        raise ValueError("Already installed rhythm and stem models are required")
    allinone = installed_structure_model()
    if allinone is None and args.source_status == "unpublished_candidate":
        raise ValueError("Already installed AllInOne model is required for frozen candidate rhythm coverage")
    allinone_inventory = None
    if allinone is not None:
        allinone_inventory = {
            "checkpoint_path": str((DIRECTORY / FILENAME).resolve(strict=True)),
            "checkpoint_sha256": sha(DIRECTORY / FILENAME),
            "manifest_path": str((DIRECTORY / "manifest.json").resolve(strict=True)),
            "manifest_file_sha256": sha(DIRECTORY / "manifest.json"),
            "manifest": json.loads(json.dumps(allinone, ensure_ascii=False, allow_nan=False))}
    model_inventory = {"rhythm": checkpoint_inventory(rhythm), "stem": checkpoint_inventory(stem), "voice": voice, "words": words,
                       "backend": backend, "allinone": allinone_inventory,
                       "frozen_resolved_model_root": str(args.model_root)}
    # Validate serialization before creating any new case/run ownership.
    json.dumps(model_inventory, ensure_ascii=False, allow_nan=False)
    baseline = inventory(args.repository, args.audit, args.source_freeze)
    spec = importlib.util.spec_from_file_location("corpus_independent_audit", args.audit)
    observer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(observer)
    if not callable(getattr(observer, "audit_intro", None)):
        raise ValueError("Independent saved-WAV observer is missing")
    root.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(args.catalog, root / "FROZEN-CATALOG.json")
    atomic(root / "SOURCE-INVENTORY.json", baseline)
    atomic(root / "MODEL-INVENTORY.json", model_inventory)
    atomic(root / "INTERPRETER.json", python_preflight)
    configuration = {"schema": "djai.intro-corpus-frozen-configuration.v1", **args.source_metadata,
        "catalog_sha256": args.catalog_sha256, "policies": policies,
        "phase": args.phase, "workers": args.workers,
        "development_shard": args.development_shard,
        "execution_case_ids": [r['id'] for r in selected],
        "source_freeze": source_freeze, "independent_audit_sha256": sha(args.audit),
        "driver_sha256": sha(Path(__file__).resolve()), "qualification_claimed": False}
    atomic(root / "CONFIGURATION.json", configuration)
    args.configuration_sha256 = sha(root / "CONFIGURATION.json")
    if source_freeze is not None:
        copy_checked(args.source_freeze, root / "SOURCE-FREEZE.json", args.repository)
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(args.repository / "src")
    environment["DJAI_CORPUS_REPOSITORY"] = str(args.repository)
    environment["OMP_NUM_THREADS"] = "2"
    environment["MKL_NUM_THREADS"] = "2"
    rows = []
    def summary():
        states = ["acquisition_failure", "refused", "failed", "rendered_engineering_only"]
        return {"schema": "djai.intro-corpus-experiment.v1", "updated_at": now(), "phase": args.phase,
            "catalog_sha256": args.catalog_sha256, **args.source_metadata,
            "frozen_configuration_sha256": args.configuration_sha256, "policies": policies,
            "frozen_case_denominator": 30, "phase_case_denominator": len(phase_selected),
            "execution_case_denominator": len(selected), "development_shard": args.development_shard,
            "execution_case_ids": [r['id'] for r in selected],
            "unexecuted_phase_case_ids": [r['id'] for r in phase_selected if r not in selected],
            "completed_cases": len(rows), "withheld_holdout_cases": 6 if args.phase == "development" else 0,
            "counts": {state: sum(row["status"] == state for row in rows) for state in states},
            "artifact_failure_count": sum(bool(row.get("artifact_failure")) for row in rows),
            "cases": sorted(rows, key=lambda row: row["case_id"]),
            "professional_qualified": False, "universal_music_readiness": False,
            "musical_reference_labels_available": False,
            "combined_actual_source_sha256_uniqueness_independently_verified": False,
            "limitations": ["No expert jury, independent reference timing or qualified artifact scorer supplied.",
                            "Engineering-only renders do not establish musical acceptance; failures remain in the fixed denominator.",
                            "Cross-shard distinct coverage requires an independent check of original SUMMARY raw source SHA256 values across all24 fixed development IDs; publisher identities and process-local dedup alone do not establish it.",
                            "Six holdout families are withheld during the default development phase; running all is explicit.",
                            "Full canonical/stem/render WAV evidence remains on ephemeral cloud storage, excluded from compact returns."]}
    atomic(root / "SUMMARY.json", summary())
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(one_case, row, args, root, baseline, observer, environment): row for row in selected}
        for future in as_completed(futures):
            row = futures[future]
            try:
                result = future.result()
            except Exception as error:
                result = {"case_id": row["id"], "split": row["split"], "status": "failed",
                          "failure_stage": "driver", "error": str(error), "professional_qualified": False}
            with _LOCK:
                rows.append(result)
                atomic(root / "SUMMARY.json", summary())
            print(json.dumps({"case_id": row["id"], "status": result["status"], "completed": len(rows),
                              "phase_total": len(selected)}, ensure_ascii=False), flush=True)
    verify_git_source(args.repository, actual_head)
    frozen_inputs_ok = (inventory(args.repository, args.audit, args.source_freeze) == baseline
        and sha(args.catalog) == args.catalog_sha256
        and sha(root / "CONFIGURATION.json") == args.configuration_sha256)
    atomic(root / "FINAL-INTEGRITY.json", {"status": "passed" if frozen_inputs_ok else "failed",
        "catalog_sha256": sha(args.catalog),
        "implementation_inventory_unchanged": inventory(args.repository, args.audit, args.source_freeze) == baseline,
        "frozen_configuration_sha256": sha(root / "CONFIGURATION.json"),
        **args.source_metadata,
        "checked_at": now()})
    if not frozen_inputs_ok:
        raise RuntimeError("Frozen experiment inputs changed during execution")
    compact = root / "compact"
    compact.mkdir(exist_ok=True)
    return_files = ["FROZEN-CATALOG.json", "SOURCE-INVENTORY.json", "MODEL-INVENTORY.json", "INTERPRETER.json",
                    "CONFIGURATION.json", "SUMMARY.json", "FINAL-INTEGRITY.json"]
    if source_freeze is not None:
        return_files.append("SOURCE-FREEZE.json")
    for name in return_files:
        copy_checked(root / name, compact / name, root)
    atomic(root / "RETURN-MANIFEST.json", {"compact_root": str(compact), "files": {
        str(path.relative_to(compact)): {"bytes": path.stat().st_size, "sha256": sha(path)}
        for path in sorted(compact.rglob("*")) if path.is_file()}, "professional_qualified": False})
    print(json.dumps(summary(), ensure_ascii=False), flush=True)
    return 0 if all(row["status"] == "rendered_engineering_only" and not row.get("artifact_failure") for row in rows) else 2


if __name__ == "__main__":
    raise SystemExit(main())
