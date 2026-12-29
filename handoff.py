"""File contracts, snapshots and independent check receipts for a single task."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import posixpath
import re
import shlex


# The task's wording is the only source of these defaults. The full inventory
# may change when instructions refer to a project brief within the workspace.
EXPLICIT = re.compile(
    r"(?:\b(?:write|save|return|create|submit|deliver|place|produce)\s+"
    r"(?:(?:a |the |your |final |single |complete |required |new |one |updated ){0,5}"
    r"(?:file|report|deliverable|submission|script|archive|package|document|workbook|answer|model)\s+"
    r"(?:(?:named|called|in|as|to|at|under|into)\s+)?)?"
    r"|\b(?:script|deliverable|submission|archive|report|file)\s+(?:at|named|called)\s+)"
    r"[\x60\"']?(?P<path>[/\w.@+~-]+[.][a-z0-9]{1,10})(?=[\x60\"'\s,;:)]|[.](?:\s|$)|$)",
    re.I,
)
INSPECTOR = Path(__file__).with_name("inspection.py").read_text(encoding="utf-8")
DESTINATION = re.compile(
    r"\b(?:deliver|write|submit|produce|save|create|return)\s+[\w -]{1,55}\s+(?:to|at|as|into|named|called)\s+"
    r"[\x60\"']?(?P<path>[/\w.@+~-]+[.][a-z0-9]{1,10})(?=[\x60\"'\s,;:)]|[.](?:\s|$)|$)",
    re.I,
)


def as_path(workdir, name):
    if not isinstance(name, str) or not name.strip() or "\x00" in name or len(name) > 1300:
        raise ValueError("provide a nonempty path of at most 1300 characters")
    return posixpath.normpath(posixpath.join(workdir, name))


def declared_paths(instruction, workdir, *, in_app=False):
    # Some rendered Markdown headings and the next sentence lose their line break.
    instruction = re.sub(
        r"(?i)(\b(?:outputs?|deliverables?|results?|submission|instructions?))"
        r"(?=(?:submit|deliver|write|produce|save|create|return)\b)", r"\1 ", instruction)
    names = []
    matches = list(EXPLICIT.finditer(instruction)) + list(DESTINATION.finditer(instruction))
    for hit in sorted(matches, key=lambda h: h.start()):
        prefix = instruction[max(0, hit.start() - 70):hit.start()].lower()
        if re.search(r"\b(?:may|optional|optionally|do not|must not|never)\b[^.!?]{0,55}$", prefix):
            continue
        name = hit["path"]
        if (in_app and "/" not in name and
                not re.search(r"(?i)current (?:working )?(?:folder|directory)", instruction)):
            # A document named in a project app need not exist in the shell's cwd.
            continue
        if not posixpath.isabs(name) and any(p.endswith("/" + name) for p in names):
            continue
        names.append(as_path(workdir, name))
    return tuple(dict.fromkeys(names))[:24]


def clip(value, limit=10000):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
    if len(text) <= limit:
        return text
    return text[:limit // 2] + "\n[truncated]\n" + text[-limit // 2:]


async def snapshot(session, paths):
    if not paths:
        return []
    shell = shlex.join(["python3", "-I", "-c", INSPECTOR, json.dumps(paths)])
    result = await session.exec(shell, timeout_sec=50)
    if result.get("exit_code") != 0 or result.get("timed_out") or result.get("truncated"):
        raise ValueError("file preflight failed: " + clip(result.get("output", ""), 300))
    rows = json.loads(result["output"])
    if not isinstance(rows, list) or [r["path"] for r in rows] != list(paths):
        raise ValueError("unexpected preflight response")
    return rows


def fingerprint(rows):
    return tuple((row["path"], row["sha256"]) for row in rows if row["ok"])


def checked_ok(result):
    return result.get("exit_code") == 0 and not result.get("timed_out")


@dataclass
class Handoff:
    workdir: str
    files: tuple[str, ...]
    explicit: bool = False
    critical: str = ""
    receipt: tuple | None = None
    evidence: str = ""
    checks: int = 0
    changes: int = 0
    audit_passed: bool = False
    last_failure: str = ""
    probed: bool = False
    last_write: str = ""
    originals: tuple = ()

    async def initial_files(self, session):
        """Remember existing output templates without reading any other files."""
        if self.files:
            self.originals = fingerprint(await snapshot(session, self.files))

    def declare(self, paths, constraint):
        if not isinstance(paths, list) or len(paths) > 24:
            raise ValueError("files must be an array of up to 24 deliverables")
        if not isinstance(constraint, str) or not constraint.strip():
            raise ValueError("state the critical constraint in words")
        paths = tuple(dict.fromkeys(as_path(self.workdir, f) for f in paths))
        if self.files != paths or self.critical != constraint:
            self.invalidate()
        self.files = paths
        self.critical = constraint[:1800]
        self.explicit = True

    def invalidate(self):
        self.receipt = None
        self.evidence = ""
        self.audit_passed = False

    def changed(self):
        self.changes += 1
        self.invalidate()

    def remember_write(self, name):
        self.changed()
        self.last_write = as_path(self.workdir, name)
        if not self.explicit and not self.files:
            if not as_path(self.workdir, name).startswith("/tmp/"):
                self.files = (as_path(self.workdir, name),)

    async def audit(self, session, command, timeout):
        """Bind the observed assertion to exactly the bytes it was meant to check."""
        if not isinstance(command, str) or not command.strip():
            raise ValueError("supply one read-only check command with an assertion")
        self.invalidate()
        self.checks += 1
        before = await snapshot(session, self.files)
        if any(not r["ok"] for r in before):
            return {"passed": False, "reason": "repair files first", "files": before}
        result = await session.exec(command, timeout_sec=timeout)
        view = {"exit_code": result.get("exit_code"), "timed_out": bool(result.get("timed_out")),
                "output": clip(result.get("output", ""), 3600)}
        if not checked_ok(result) or not str(result.get("output", "")).strip():
            self.last_failure = "Verification must print observed values and exit successfully."
            return {"passed": False, "reason": self.last_failure, **view}
        after = await snapshot(session, self.files)
        if any(not r["ok"] for r in after) or fingerprint(before) != fingerprint(after):
            self.last_failure = "Files changed during verification. Inspect the new output and check it again."
            return {"passed": False, "reason": self.last_failure, "files": after, **view}
        self.receipt = fingerprint(after)
        self.evidence = clip({"command": command, **view}, 3800)
        self.audit_passed = True
        self.last_failure = ""
        return {"passed": True, "scope": "local assertion only", "files": after, **view}

    async def issue(self, session, require_proof):
        if not self.explicit and not self.files:
            return "Declare outputs, or declare an empty list for a text-only or in-app task."
        rows = await snapshot(session, self.files)
        problems = [r for r in rows if not r.get("ok")]
        if problems:
            self.invalidate()
            return "Repair missing or invalid deliverables. " + clip(problems, 1800)
        unchanged = [p for p, digest in fingerprint(rows) if (p, digest) in self.originals]
        if unchanged:
            return "These requested output files still match the original input bytes: " + clip(unchanged, 1200)
        if self.receipt is not None and fingerprint(rows) != self.receipt:
            self.invalidate()
            return "Deliverables changed since the check. Rerun verification."
        if require_proof and self.files and not self.audit_passed:
            return ("Verify the most consequential requirement independently on the actual files. "
                    "Use verify with a read-only assertion, print the measured value, unit and limit.")
        return ""

    def summary(self):
        return {"outputs": self.files, "critical": self.critical, "checked": self.audit_passed,
                "evidence": self.evidence, "unresolved": self.last_failure}

    def checkpoint(self):
        """Provide a factual partial handoff if a later operation is cancelled."""
        if self.audit_passed and self.receipt:
            names = [p for p, _ in self.receipt]
            try:
                evidence = json.loads(self.evidence).get("output", "")
            except (ValueError, AttributeError):
                evidence = ""
            return ("Interrupted after a local check. Files at the time of the check: "
                    + clip(names, 800) + ". Observations: " + clip(evidence, 1000)
                    + ". Full compliance remains unconfirmed.")
        if self.last_write and self.last_write in self.files:
            return ("Last recorded write: " + self.last_write
                    + ". Final verification was interrupted. Current file state is unconfirmed.")
        return "The task was interrupted. No completed handoff was verified."
