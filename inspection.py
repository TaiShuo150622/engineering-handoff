"""Read-only, dependency-free preflight run inside the task container.

The runner sends this source through the official exec channel. No extra files
are created. A parseable file is evidence of packaging, never of correctness.
"""
import ast
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile
import math

MAX_READ = 64 << 20
MAX_MEMBERS = 4096


def _unique(items):
    values = dict(items)
    if len(values) != len(items):
        raise ValueError("duplicate JSON key")
    return values


def _finite(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite JSON number")
    return number


def _archive(path, ext, notes):
    with zipfile.ZipFile(path) as bundle:
        entries = bundle.infolist()
        if len(entries) > MAX_MEMBERS:
            notes.append("archive member count exceeds preflight limit")
            return
        paths = set()
        expanded = 0
        for entry in entries:
            key = PurePosixPath(entry.filename.replace("\\", "/"))
            if key.is_absolute() or ".." in key.parts or stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError("unsafe archive path or symlink")
            if entry.is_dir():
                continue
            if key in paths:
                raise ValueError("duplicate archive member")
            paths.add(key)
            expanded += entry.file_size
        if not paths or expanded == 0:
            raise ValueError("empty archive")
        expected = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml",
                    ".pptx": "ppt/presentation.xml"}.get(ext)
        if expected and any(PurePosixPath(p) not in paths for p in (expected, "[Content_Types].xml")):
            raise ValueError("missing Office XML part")
        if expanded <= MAX_READ:
            if bundle.testzip() is not None:
                raise ValueError("archive CRC mismatch")
        else:
            notes.append("CRC skipped for large expanded archive")


def inspect_path(name):
    """Check a designated file only. Never unpack, import or run an artifact."""
    path = Path(name)
    row = {"path": str(name), "ok": False, "notes": []}
    try:
        info = path.lstat()
        if not stat.S_ISREG(info.st_mode) or any(p.is_symlink() for p in path.parents):
            raise ValueError("expected a regular file without symlinks")
        size = info.st_size
        if not size:
            raise ValueError("empty file")
        row["size"] = size
        digest = hashlib.sha256()
        with path.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                digest.update(block)
        row["sha256"] = digest.hexdigest()
        ext = path.suffix.lower()
        if ext in {".zip", ".docx", ".xlsx", ".pptx"}:
            _archive(path, ext, row["notes"])
        elif ext in {".py", ".json", ".txt", ".md"} and size <= 8 << 20:
            raw = path.read_bytes()
            if not raw.strip():
                raise ValueError("blank text")
            if ext == ".py":
                tree = ast.parse(raw)
                if not tree.body:
                    raise ValueError("no Python statements")
            elif ext == ".json":
                json.loads(raw, parse_constant=_finite, parse_float=_finite, object_pairs_hook=_unique)
        elif ext in {".ifc", ".pdf"}:
            with path.open("rb") as fh:
                first = fh.read(1024).lstrip()
                fh.seek(max(0, size - 4096), os.SEEK_SET)
                last = fh.read()
            prefix, suffix = ((b"%PDF-", b"%%EOF") if ext == ".pdf"
                              else (b"ISO-10303-21;", b"END-ISO-10303-21;"))
            if not first.startswith(prefix) or suffix not in last:
                raise ValueError("missing header or end marker")
        row["ok"] = True
    except (ValueError, OSError, SyntaxError, RuntimeError, EOFError, zipfile.BadZipFile) as exc:
        row["error"] = type(exc).__name__ + ": " + str(exc)[:180]
    return row


if __name__ == "__main__":
    print(json.dumps([inspect_path(p) for p in json.loads(sys.argv[1])], allow_nan=False))
