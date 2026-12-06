"""Ingestion gatekeeper (SRS FR-02).

Every uploaded file is inspected *before* anything is persisted:
  1. extension allow-list
  2. magic-byte / signature sniff (content, not filename)
  3. consistency between the claimed extension and the detected container

Rejections are appended to a JSONL audit trail that the compliance dashboard reads.
Nothing here touches the database, so it cannot break the processing pipeline.
"""
import json
import os
from datetime import datetime, timezone

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
AUDIT_DIR = os.path.join(BASE_DIR, "storage")
AUDIT_FILE = os.path.join(AUDIT_DIR, ".rejections.jsonl")
MAX_ENTRIES = 500

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}

# (signature, canonical extension, mime type)
MAGIC_SIGNATURES = [
    (b"%PDF-", ".pdf", "application/pdf"),
    (b"\x89PNG\r\n\x1a\n", ".png", "image/png"),
    (b"\xff\xd8\xff", ".jpg", "image/jpeg"),
    (b"II*\x00", ".tif", "image/tiff"),
    (b"MM\x00*", ".tif", "image/tiff"),
]

SUPPORTED_LABEL = "PDF, PNG, JPG, WEBP or TIFF"


def _sniff(content: bytes):
    """Return (canonical_extension, mime) from the file's own bytes."""
    head = content[:16]
    for signature, ext, mime in MAGIC_SIGNATURES:
        if head.startswith(signature):
            return ext, mime
    if head[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    return None, None


def validate_content(filename: str, content: bytes):
    """Return (ok, reason, detected_mime). Never raises."""
    name = (filename or "unnamed").strip()
    ext = os.path.splitext(name)[1].lower()

    if not content:
        return False, f'"{name}" is empty (0 bytes) and cannot be validated.', None

    if ext not in ALLOWED_EXTENSIONS:
        shown = ext if ext else "no extension"
        return False, (
            f'Unsupported format "{shown}" for "{name}". '
            f'The ingestion gatekeeper accepts only {SUPPORTED_LABEL}. '
            f'Convert DOCX/TXT/legacy formats to PDF before upload.'
        ), None

    detected_ext, detected_mime = _sniff(content)
    if detected_mime is None:
        return False, (
            f'"{name}" has no valid PDF or image signature — the content does not '
            f'match any supported format, so it is not machine-readable.'
        ), None

    # .jpeg and .jpg are the same container; .tif and .tiff likewise.
    alias_ok = (
        (ext in (".jpg", ".jpeg") and detected_ext == ".jpg")
        or (ext in (".tif", ".tiff") and detected_ext == ".tif")
        or ext == detected_ext
    )
    if not alias_ok:
        return False, (
            f'"{name}" claims extension "{ext}" but its content is "{detected_ext}". '
            f'Spoofed or corrupted files are rejected at ingestion.'
        ), detected_mime

    return True, None, detected_mime


def log_rejection(filename: str, reason: str, size_bytes: int = 0, actor: str = "USER"):
    """Append one rejection record. Failure to log must never fail the request."""
    try:
        os.makedirs(AUDIT_DIR, exist_ok=True)
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "filename": filename or "unnamed",
            "reason": reason,
            "size_bytes": int(size_bytes or 0),
            "actor": actor,
        }
        with open(AUDIT_FILE, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
        _trim()
        return entry
    except OSError:
        return None


def _trim():
    try:
        with open(AUDIT_FILE, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
        if len(lines) > MAX_ENTRIES:
            with open(AUDIT_FILE, "w", encoding="utf-8") as handle:
                handle.writelines(lines[-MAX_ENTRIES:])
    except OSError:
        pass


def rejection_log(limit: int = 20):
    """Newest-first list of rejection records."""
    if not os.path.exists(AUDIT_FILE):
        return []
    try:
        with open(AUDIT_FILE, "r", encoding="utf-8") as handle:
            lines = handle.readlines()
    except OSError:
        return []

    out = []
    for line in lines[-limit:][::-1]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def rejection_summary():
    entries = rejection_log(limit=MAX_ENTRIES)
    by_reason = {}
    for entry in entries:
        key = str(entry.get("reason", "Other")).split(".")[0][:80]
        by_reason[key] = by_reason.get(key, 0) + 1
    return {
        "total": len(entries),
        "by_reason": dict(sorted(by_reason.items(), key=lambda kv: -kv[1])),
        "recent": entries[:20],
    }
