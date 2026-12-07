#!/usr/bin/env python3
"""Deterministic PR gate blocking binaries >500KB, out-of-scope edits, and invalid metadata."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import yaml

# Allow importing sibling validator module whether invoked from repo root or .github/scripts/.
SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from validate_event_metadata import (  # noqa: E402
    ALLOWED_SPEAKER_ROOT_FILES,
    SERIES_FOLDER,
    SINGLE_FOLDER,
    SPEAKER_ROOT_ALLOWLIST_HINT,
    STOP_FOLDER,
    collect_event_files,
    co_speaker_warnings,
    display_path,
    escape_workflow_data,
    escape_workflow_property,
    repo_root,
    validate_all_speaker_sessions,
    validate_event,
    validate_speaker_session_layout,
)

MAX_FILE_BYTES = 500 * 1024  # 500 KB
MAX_SPEAKER_ASSET_BYTES = 25 * 1024 * 1024  # 25 MB
SPEAKER_ASSET_EXTENSIONS = frozenset({".pdf", ".pptx"})
BANNED_EXTENSIONS = frozenset(
    {
        # Images and raw/design graphics
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".webp",
        ".bmp",
        ".tif",
        ".tiff",
        ".svg",
        ".ico",
        ".heic",
        ".heif",
        ".avif",
        ".raw",
        ".cr2",
        ".nef",
        ".arw",
        ".dng",
        ".psd",
        ".ai",
        ".eps",
        # Video and audio
        ".mp4",
        ".mov",
        ".mkv",
        ".webm",
        ".avi",
        ".wmv",
        ".m4v",
        ".mp3",
        ".wav",
        ".flac",
        ".aac",
        ".ogg",
        # Decks, documents, archives, and executables
        ".pptx",
        ".ppt",
        ".key",
        ".odp",
        ".pdf",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
        ".zip",
        ".rar",
        ".7z",
        ".tar",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".exe",
        ".dmg",
        ".iso",
        ".bin",
    }
)
BYPASS_LABEL = "allow-root-edit"
YEAR_DIR = re.compile(r"^\d{4}$")


@dataclass(frozen=True)
class PRFile:
    filename: str
    status: str = "modified"
    sha: str = ""
    size: int | None = None
    previous_filename: str | None = None


@dataclass(frozen=True)
class Finding:
    check: str  # "binary" | "scope" | "metadata"
    path: str
    message: str


def posix(path: str) -> str:
    cleaned = path.replace("\\", "/").strip()
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def parse_labels(raw: str) -> set[str]:
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def parse_pr_files(raw_json: str) -> list[PRFile]:
    data = json.loads(raw_json or "[]")
    if not isinstance(data, list):
        raise ValueError("PR files JSON must be a list")
    files: list[PRFile] = []
    for entry in data:
        if not isinstance(entry, dict) or not entry.get("filename"):
            continue
        raw_size = entry.get("size")
        size = int(raw_size) if isinstance(raw_size, int) and raw_size >= 0 else None
        raw_prev = entry.get("previous_filename")
        prev = posix(str(raw_prev)) if isinstance(raw_prev, str) and raw_prev.strip() else None
        files.append(
            PRFile(
                filename=posix(str(entry["filename"])),
                status=str(entry.get("status") or "modified").lower(),
                sha=str(entry.get("sha") or ""),
                size=size,
                previous_filename=prev,
            )
        )
    return files


def fetch_blob_size_via_gh(repo: str, sha: str) -> int | None:
    """Query exact blob byteSize via GitHub GraphQL API without downloading blob content."""
    if not repo or not sha or "/" not in repo:
        return None
    owner, name = repo.split("/", 1)
    query = (
        "query($owner: String!, $name: String!, $oid: GitObjectID!) {"
        "  repository(owner: $owner, name: $name) {"
        "    object(oid: $oid) { ... on Blob { byteSize } }"
        "  }"
        "}"
    )
    result = subprocess.run(
        [
            "gh",
            "api",
            "graphql",
            "-f",
            f"query={query}",
            "-F",
            f"owner={owner}",
            "-F",
            f"name={name}",
            "-F",
            f"oid={sha}",
            "--jq",
            ".data.repository.object.byteSize // empty",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        return None
    raw = result.stdout.strip()
    return int(raw) if raw.isdigit() else None


def resolve_file_size(
    pr_file: PRFile,
    root: Path,
    repo: str = "",
    blob_size_lookup: Callable[[str, str], int | None] | None = None,
) -> int | None:
    if pr_file.size is not None:
        return pr_file.size
    candidate = root / pr_file.filename
    if candidate.is_file():
        try:
            return candidate.stat().st_size
        except OSError:
            pass
    lookup = blob_size_lookup or fetch_blob_size_via_gh
    return lookup(repo, pr_file.sha)


def is_speaker_asset_path(path: str) -> bool:
    """Return True when path lives under events/.../speakers/<handle>/assets/<file>."""
    if event_dir_key(path) is None:
        return False
    parts = posix(path).split("/")
    # Event root is events/YYYY/<event-slug> (3 segments). Speaker dir must sit
    # directly beneath the event root or a stop-NN-slug child of a series event.
    if len(parts) >= 7 and parts[3] == "speakers":
        speaker_idx = 3
    elif len(parts) >= 8 and STOP_FOLDER.match(parts[3]) and parts[4] == "speakers":
        speaker_idx = 4
    else:
        return False
    handle = parts[speaker_idx + 1]
    return bool(handle) and not handle.startswith(".") and parts[speaker_idx + 2] == "assets"


def check_binary_and_size(
    pr_files: list[PRFile],
    root: Path,
    repo: str = "",
    blob_size_lookup: Callable[[str, str], int | None] | None = None,
) -> list[Finding]:
    """Fail on banned binaries or files > 500 KB (except .pdf/.pptx <= 25 MB under speakers/<handle>/assets/)."""
    findings: list[Finding] = []
    for pr_file in pr_files:
        if pr_file.status == "removed":
            continue
        ext = Path(pr_file.filename).suffix.lower()
        is_speaker_asset = is_speaker_asset_path(pr_file.filename) and ext in SPEAKER_ASSET_EXTENSIONS
        if ext in BANNED_EXTENSIONS and not is_speaker_asset:
            findings.append(
                Finding(
                    check="binary",
                    path=pr_file.filename,
                    message=(
                        f"Banned media/binary extension `{ext}`. Do not commit photos, videos, "
                        "archives, or root binaries to Git; host them externally and link the "
                        "`https://` URL in `speaker.md` (local `.pdf`/`.pptx` <= 25 MB are allowed "
                        "only under `speakers/<handle>/assets/`, see CONTRIBUTING.md)."
                    ),
                )
            )
            # Avoid fetching blob metadata for files already rejected by extension.
            continue

        limit_bytes = MAX_SPEAKER_ASSET_BYTES if is_speaker_asset else MAX_FILE_BYTES
        limit_label = "25 MB" if is_speaker_asset else "500 KB"
        size = resolve_file_size(pr_file, root, repo=repo, blob_size_lookup=blob_size_lookup)
        if size is None:
            findings.append(
                Finding(
                    check="binary",
                    path=pr_file.filename,
                    message=(
                        f"Unable to determine file size for size-limit verification. "
                        f"Ensure the file is accessible and <= {limit_label} (see CONTRIBUTING.md)."
                    ),
                )
            )
        elif size > limit_bytes:
            if is_speaker_asset:
                mb = size / (1024 * 1024)
                detail = (
                    f"File is {mb:.1f} MB, exceeding the 25 MB limit for speaker assets. "
                    "Compress the file or host it externally and link the URL instead (see CONTRIBUTING.md)."
                )
            else:
                kb = size / 1024
                detail = (
                    f"File is {kb:.1f} KB, exceeding the 500 KB limit. Remove large files "
                    "or host them externally and link the URL instead (see CONTRIBUTING.md)."
                )
            findings.append(
                Finding(
                    check="binary",
                    path=pr_file.filename,
                    message=detail,
                )
            )
    return findings


def event_dir_key(path: str) -> str | None:
    """Return `events/YYYY/<event-folder>` if path is inside an event folder, else None."""
    parts = posix(path).split("/")
    if len(parts) < 4 or parts[0] != "events":
        return None
    year, slug_dir = parts[1], parts[2]
    if not YEAR_DIR.match(year):
        return None
    if not (SINGLE_FOLDER.match(slug_dir) or SERIES_FOLDER.match(slug_dir)):
        return None
    return f"events/{year}/{slug_dir}"


def check_directory_scope(pr_files: list[PRFile], labels: set[str]) -> list[Finding]:
    """Fail on .github/, root files, non-event dirs, or multi-event edits unless bypassed."""
    if BYPASS_LABEL in labels:
        return []

    findings: list[Finding] = []
    event_dirs_seen: list[str] = []
    event_files: list[tuple[str, str]] = []

    for pr_file in pr_files:
        paths_to_check = [pr_file.filename]
        if pr_file.previous_filename:
            paths_to_check.append(pr_file.previous_filename)

        for path in paths_to_check:
            parts = path.split("/")
            if parts[0] == ".github":
                findings.append(
                    Finding(
                        check="scope",
                        path=pr_file.filename,
                        message=(
                            f"Modifying `{path}` under `.github/` requires the organizer-only "
                            f"`{BYPASS_LABEL}` label. Keep speaker and community PRs scoped to a single event folder."
                        ),
                    )
                )
                continue
            if len(parts) == 1:
                findings.append(
                    Finding(
                        check="scope",
                        path=pr_file.filename,
                        message=(
                            f"Modifying root file `{path}` requires the organizer-only `{BYPASS_LABEL}` "
                            "label. Keep PRs scoped to a single event folder under `events/YYYY/<event-slug>/`."
                        ),
                    )
                )
                continue
            if parts[0] != "events":
                findings.append(
                    Finding(
                        check="scope",
                        path=pr_file.filename,
                        message=(
                            f"Modifying `{path}` outside `events/` requires the organizer-only "
                            f"`{BYPASS_LABEL}` label."
                        ),
                    )
                )
                continue

            event_dir = event_dir_key(path)
            if event_dir is None:
                findings.append(
                    Finding(
                        check="scope",
                        path=pr_file.filename,
                        message=(
                            f"Path `{path}` is not inside a valid event directory "
                            "`events/YYYY/YYYY-MM-DD-slug/` (or series `events/YYYY/YYYY-MM-slug/`). "
                            f"Editing shared `events/` files requires `{BYPASS_LABEL}`."
                        ),
                    )
                )
                continue

            if event_dir not in event_dirs_seen:
                event_dirs_seen.append(event_dir)
            event_files.append((pr_file.filename, event_dir))

    if len(event_dirs_seen) > 1:
        primary_dir = event_dirs_seen[0]
        joined = ", ".join(event_dirs_seen)
        for path, event_dir in event_files:
            if event_dir != primary_dir:
                findings.append(
                    Finding(
                        check="scope",
                        path=path,
                        message=(
                            f"PR spans multiple event directories ({joined}). Split changes into "
                            "separate PRs (one event per PR) or request the organizer-only "
                            f"`{BYPASS_LABEL}` label."
                        ),
                    )
                )
    return findings


def validate_markdown_frontmatter(path: Path, rel: str) -> str | None:
    """Validate YAML frontmatter if a non-speaker Markdown file begins with `---`."""
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        return f"unable to read file: {exc}"
    if not lines or lines[0] != "---":
        return None
    end = next((idx for idx, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), None)
    if end is None:
        return "Markdown frontmatter starts with `---` but has no closing `---`"
    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        return f"invalid YAML frontmatter: {exc}"
    if not isinstance(data, dict):
        return "Markdown frontmatter must be a YAML mapping"
    return None


def split_error_path(raw_error: str, root: Path) -> tuple[str, str]:
    """Extract `<rel_path>` from `<path>: <message>` strings emitted by validate_event_metadata."""
    if ": " in raw_error:
        candidate, message = raw_error.split(": ", 1)
        rel = display_path(Path(candidate), root) if Path(candidate).is_absolute() else posix(candidate)
        return rel, message
    return ".github/scripts/validate_event_metadata.py", raw_error


def check_metadata_and_layout(pr_files: list[PRFile], root: Path) -> tuple[list[Finding], list[tuple[Path, str]]]:
    """Run existing event.yml, speaker session/layout, and frontmatter validation."""
    findings: list[Finding] = []
    warnings: list[tuple[Path, str]] = []
    events_root = root / "events"
    if not events_root.is_dir():
        return findings, warnings

    raw_errors: list[str] = []
    for event_yml in collect_event_files(events_root):
        raw_errors.extend(validate_event(event_yml, events_root))

    raw_errors.extend(validate_speaker_session_layout(events_root))
    raw_errors.extend(validate_all_speaker_sessions(events_root))

    for raw in raw_errors:
        rel, msg = split_error_path(raw, root)
        findings.append(Finding(check="metadata", path=rel, message=msg))

    # Also enforce speaker-root allowlist on changed paths even when sparse-checkout omits non-.md files.
    for pr_file in pr_files:
        if pr_file.status == "removed":
            continue
        parts = pr_file.filename.split("/")
        if len(parts) >= 3 and parts[-3] == "speakers" and not parts[-2].startswith("."):
            name = parts[-1].lower()
            if name not in ALLOWED_SPEAKER_ROOT_FILES:
                already_reported = any(
                    f.check == "metadata" and f.path == pr_file.filename for f in findings
                )
                if not already_reported:
                    findings.append(
                        Finding(
                            check="metadata",
                            path=pr_file.filename,
                            message=(
                                f"{SPEAKER_ROOT_ALLOWLIST_HINT}. Move or remove `{parts[-1]}` "
                                "(do not commit binaries)."
                            ),
                        )
                    )

        if pr_file.filename.endswith(".md") and Path(pr_file.filename).name.lower() != "speaker.md":
            md_path = root / pr_file.filename
            if md_path.is_file():
                fm_err = validate_markdown_frontmatter(md_path, pr_file.filename)
                if fm_err:
                    findings.append(Finding(check="metadata", path=pr_file.filename, message=fm_err))

    changed_speakers = {
        root / pr_file.filename
        for pr_file in pr_files
        if pr_file.status != "removed"
        and pr_file.filename.endswith("/speaker.md")
        and (root / pr_file.filename).is_file()
    }
    if changed_speakers:
        co_warnings, _ = co_speaker_warnings(events_root, changed_speakers)
        warnings.extend(co_warnings)

    return findings, warnings


def emit_annotations(findings: list[Finding], warnings: list[tuple[Path, str]], root: Path) -> None:
    for path, msg in warnings:
        rel = escape_workflow_property(display_path(path, root))
        print(f"::warning file={rel},line=1::{escape_workflow_data(msg)}")
    for finding in findings:
        file_prop = escape_workflow_property(finding.path)
        msg_data = escape_workflow_data(finding.message)
        print(f"::error file={file_prop},line=1::{msg_data}")


def contributing_url(repo: str) -> str:
    if repo:
        return f"https://github.com/{repo}/blob/main/CONTRIBUTING.md#quick-start-for-speakers-no-full-clone-needed"
    return "CONTRIBUTING.md"


def format_step_summary(findings: list[Finding], labels: set[str], repo: str) -> str:
    by_check = {
        "binary": [f for f in findings if f.check == "binary"],
        "scope": [f for f in findings if f.check == "scope"],
        "metadata": [f for f in findings if f.check == "metadata"],
    }
    bypass_note = f" (bypassed via `{BYPASS_LABEL}`)" if BYPASS_LABEL in labels else ""

    def status_cell(key: str) -> str:
        count = len(by_check[key])
        return f"❌ Fail ({count})" if count else "✅ Pass"

    lines = [
        "## Archive Guardian",
        "",
        "| Check | Status | Rule |",
        "| --- | --- | --- |",
        f"| Binary & Size Blocker | {status_cell('binary')} | No files > 500 KB or banned binaries (`.pdf`/`.pptx` <= 25 MB allowed under `speakers/<handle>/assets/`) |",
        f"| Directory Scope Guard | {status_cell('scope')} | Single event folder only; no `.github/` or root edits{bypass_note} |",
        f"| Metadata & Schema Validation | {status_cell('metadata')} | Valid `event.yml`, speaker layout, and YAML frontmatter |",
        "",
    ]
    if findings:
        lines.append("### Action required")
        lines.append("")
        for finding in findings[:25]:
            safe_msg = " ".join(finding.message.split())
            lines.append(f"- `{finding.path}`: {safe_msg}")
        if len(findings) > 25:
            lines.append(f"- ...and {len(findings) - 25} more issue(s) in the check logs.")
        lines.append("")
    lines.append(
        f"Need help with sparse checkout or external links? See [CONTRIBUTING.md]({contributing_url(repo)})."
    )
    return "\n".join(lines) + "\n"


def write_step_summary(summary_markdown: str) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    with open(summary_path, "a", encoding="utf-8") as handle:
        handle.write(summary_markdown)


def run_guardian(
    pr_files: list[PRFile],
    labels: set[str],
    root: Path,
    repo: str = "",
    blob_size_lookup: Callable[[str, str], int | None] | None = None,
) -> tuple[list[Finding], list[tuple[Path, str]]]:
    findings: list[Finding] = []
    findings.extend(
        check_binary_and_size(pr_files, root, repo=repo, blob_size_lookup=blob_size_lookup)
    )
    findings.extend(check_directory_scope(pr_files, labels))
    metadata_findings, warnings = check_metadata_and_layout(pr_files, root)
    findings.extend(metadata_findings)
    return findings, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repo_root())
    parser.add_argument("--pr-files-json", type=Path, required=True)
    parser.add_argument("--labels", default="")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", ""))
    args = parser.parse_args()

    root = args.root.resolve()
    pr_files = parse_pr_files(args.pr_files_json.read_text(encoding="utf-8"))
    labels = parse_labels(args.labels)

    findings, warnings = run_guardian(pr_files, labels, root, repo=args.repo)
    emit_annotations(findings, warnings, root)
    summary = format_step_summary(findings, labels, args.repo)
    write_step_summary(summary)

    if findings:
        print(f"Archive Guardian failed with {len(findings)} error(s).", file=sys.stderr)
        return 1

    print(f"Archive Guardian passed ({len(pr_files)} PR file(s) checked).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
