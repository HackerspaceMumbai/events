#!/usr/bin/env python3
"""Validate event metadata and speaker sessions against the archive contract."""

from __future__ import annotations

import argparse
import datetime as dt
import difflib
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import yaml

VALID_EVENT_TYPES = {
    "meetup",
    "workshop",
    "conference",
    "hackathon",
    "community-day",
    "series",
    "summit",
}

REQUIRED_FIELDS = (
    "title",
    "slug",
    "date",
    "city",
    "country",
    "eventType",
    "series",
    "community",
    "venue",
    "website",
    "eventPage",
    "resourcesAvailable",
)

OPTIONAL_STATUS = {"upcoming", "completed", "cancelled"}

SINGLE_FOLDER = re.compile(r"^(\d{4}-\d{2}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
SERIES_FOLDER = re.compile(r"^(\d{4}-\d{2})-([a-z0-9]+(?:-[a-z0-9]+)*)$")
STOP_FOLDER = re.compile(r"^stop-\d{2}-([a-z0-9]+(?:-[a-z0-9]+)*)$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^\d{2}:\d{2}$")
MAX_BYTES = 25 * 1024 * 1024
# GitHub usernames: 1-39 alphanumerics or single hyphens, not starting or ending with a hyphen.
GITHUB_HANDLE = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}")
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")

# Session binaries must live under speakers/<handle>/assets/, not beside speaker.md.
SESSION_BINARY_SUFFIXES = {
    ".pdf",
    ".ppt",
    ".pptx",
    ".key",
    ".odp",
    ".zip",
    ".rar",
    ".7z",
    ".mp4",
    ".mov",
    ".webm",
    ".mkv",
}

ALLOWED_SPEAKER_ROOT_FILES = {
    "speaker.md",
    "card.jpg",
    "card.webp",
    "readme.md",
    ".gitkeep",
}

SPEAKER_ROOT_ALLOWLIST_HINT = (
    "only `speaker.md`, optional `card.jpg`/`card.webp`, `readme.md`, and `.gitkeep` "
    "belong at the speaker root"
)


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def escape_workflow_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escape_workflow_property(value: str) -> str:
    return escape_workflow_data(value).replace(":", "%3A").replace(",", "%2C")


def load_yaml(path: Path) -> tuple[Any | None, str | None]:
    try:
        with path.open(encoding="utf-8") as handle:
            data = yaml.safe_load(handle)
    except yaml.YAMLError as exc:
        return None, f"invalid YAML: {exc}"
    return data, None


def parse_date(value: object) -> str | None:
    if isinstance(value, dt.date) and not isinstance(value, dt.datetime):
        return value.isoformat()
    if isinstance(value, dt.datetime):
        return value.date().isoformat()
    if isinstance(value, str) and DATE.match(value):
        try:
            dt.date.fromisoformat(value)
            return value
        except ValueError:
            return None
    return None


def is_nonempty_string(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def looks_like_uri(value: object) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def folder_kind(name: str) -> str:
    if STOP_FOLDER.match(name):
        return "stop"
    if SINGLE_FOLDER.match(name):
        return "single"
    if SERIES_FOLDER.match(name):
        return "series"
    return "unknown"


def validate_event(path: Path, events_root: Path) -> list[str]:
    errors: list[str] = []
    data, yaml_error = load_yaml(path)
    rel = path.as_posix()
    if yaml_error:
        return [f"{rel}: {yaml_error}"]
    if not isinstance(data, dict):
        return [f"{rel}: root must be a mapping"]

    for field in REQUIRED_FIELDS:
        if field not in data:
            errors.append(f"{rel}: missing required field `{field}`")
        elif field != "series" and data[field] is None:
            errors.append(f"{rel}: missing required field `{field}`")

    for field in ("title", "city", "country", "community", "venue"):
        if field in data and data[field] is not None and not is_nonempty_string(data[field]):
            errors.append(f"{rel}: `{field}` must be a non-empty string")

    slug = data.get("slug")
    if slug is not None and not (isinstance(slug, str) and SLUG.match(slug)):
        errors.append(f"{rel}: `slug` must be kebab-case")

    event_date = parse_date(data.get("date")) if "date" in data else None
    if "date" in data and data["date"] is not None and event_date is None:
        errors.append(f"{rel}: `date` must be YYYY-MM-DD")

    event_type = data.get("eventType")
    if event_type is not None and event_type not in VALID_EVENT_TYPES:
        errors.append(
            f"{rel}: unknown eventType `{event_type}`. "
            f"Valid types: {', '.join(sorted(VALID_EVENT_TYPES))}"
        )

    series = data.get("series")
    if series is not None and series != "" and not isinstance(series, str):
        errors.append(f"{rel}: `series` must be a string or null")

    if "resourcesAvailable" in data and data["resourcesAvailable"] is not None:
        if not isinstance(data["resourcesAvailable"], bool):
            errors.append(f"{rel}: `resourcesAvailable` must be a boolean")

    for uri_field in ("website", "eventPage", "gallery"):
        if uri_field in data and data[uri_field] not in (None, "") and not looks_like_uri(
            data[uri_field]
        ):
            errors.append(f"{rel}: `{uri_field}` must be an http(s) URL")

    if "status" in data and data["status"] is not None:
        if data["status"] not in OPTIONAL_STATUS:
            errors.append(f"{rel}: `status` must be one of {sorted(OPTIONAL_STATUS)}")

    if "endDate" in data and data["endDate"] is not None:
        if parse_date(data["endDate"]) is None:
            errors.append(f"{rel}: `endDate` must be YYYY-MM-DD")

    if "startTime" in data and data["startTime"] is not None:
        if not (isinstance(data["startTime"], str) and TIME.match(data["startTime"])):
            errors.append(f"{rel}: `startTime` must be HH:MM")

    if "hashtags" in data and data["hashtags"] is not None:
        if not isinstance(data["hashtags"], list) or not all(
            is_nonempty_string(item) for item in data["hashtags"]
        ):
            errors.append(f"{rel}: `hashtags` must be a list of strings")

    try:
        relative = path.parent.relative_to(events_root)
    except ValueError:
        errors.append(f"{rel}: event.yml must live under events/")
        return errors

    parts = relative.parts
    if len(parts) < 2:
        errors.append(f"{rel}: expected events/YYYY/<event-folder>/event.yml")
        return errors

    year_dir, event_folder = parts[0], parts[1]
    kind = folder_kind(event_folder)
    is_stop = len(parts) >= 3 and folder_kind(parts[-1]) == "stop"

    if not year_dir.isdigit() or len(year_dir) != 4:
        errors.append(f"{rel}: year folder `{year_dir}` must be YYYY")

    if is_stop:
        return errors

    if event_type == "series":
        if kind != "series":
            errors.append(
                f"{rel}: series events must use folder `YYYY-MM-slug`, found `{event_folder}`"
            )
        match = SERIES_FOLDER.match(event_folder)
        if match and slug and match.group(2) != slug:
            errors.append(
                f"{rel}: folder slug `{match.group(2)}` does not match metadata slug `{slug}`"
            )
        if match and event_date and not event_date.startswith(match.group(1)):
            errors.append(
                f"{rel}: date `{event_date}` does not match series folder month `{match.group(1)}`"
            )
        if match and year_dir != match.group(1).split("-")[0]:
            errors.append(f"{rel}: year folder `{year_dir}` does not match series folder")
        return errors

    if kind != "single":
        errors.append(
            f"{rel}: expected folder `YYYY-MM-DD-slug` for non-series events, found `{event_folder}`"
        )
        return errors

    match = SINGLE_FOLDER.match(event_folder)
    if not match:
        return errors
    folder_date, folder_slug = match.group(1), match.group(2)
    if slug and folder_slug != slug:
        errors.append(f"{rel}: folder slug `{folder_slug}` does not match metadata slug `{slug}`")
    if event_date and folder_date != event_date:
        errors.append(f"{rel}: folder date `{folder_date}` does not match metadata date `{event_date}`")
    if year_dir != folder_date.split("-")[0]:
        errors.append(f"{rel}: year folder `{year_dir}` does not match event date")
    return errors


def warn_large_files(root: Path, files: list[Path] | None) -> int:
    targets = files if files is not None else [
        path for path in root.rglob("*") if path.is_file()
    ]
    warnings = 0
    for path in targets:
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_BYTES:
            rel = path.as_posix()
            mb = size / (1024 * 1024)
            print(f"::warning file={escape_workflow_property(str(rel))}::File is {mb:.1f} MB; prefer links over binaries above 25 MB")
            warnings += 1
    return warnings


def speaker_layout_error(path: Path) -> str:
    rel = path.as_posix()
    name = path.name
    if path.suffix.lower() in SESSION_BINARY_SUFFIXES:
        return (
            f"{rel}: session binaries must live under `speakers/<handle>/assets/`, "
            f"not beside `speaker.md`. Move to `assets/{name}` "
            f"({SPEAKER_ROOT_ALLOWLIST_HINT})."
        )
    return (
        f"{rel}: {SPEAKER_ROOT_ALLOWLIST_HINT}. "
        f"Move session files under `assets/` or remove `{name}`."
    )


def validate_speaker_session_layout(
    events_root: Path, tracked_files: list[Path] | None = None
) -> list[str]:
    """Enforce speaker-root layout: only docs/cards at root; session binaries under assets/."""
    errors: list[str] = []
    seen: set[Path] = set()
    for speakers_dir in events_root.rglob("speakers"):
        if not speakers_dir.is_dir():
            continue
        for handle_dir in sorted(speakers_dir.iterdir()):
            if not handle_dir.is_dir() or handle_dir.name.startswith("."):
                continue
            for path in sorted(handle_dir.iterdir()):
                if not path.is_file():
                    continue
                if path.name.lower() in ALLOWED_SPEAKER_ROOT_FILES:
                    continue
                seen.add(path.resolve())
                errors.append(speaker_layout_error(path))

    if tracked_files is not None:
        root = events_root.parent
        for rel_path in sorted(tracked_files, key=lambda item: item.as_posix()):
            parts = rel_path.as_posix().split("/")
            if "speakers" not in parts:
                continue
            idx = parts.index("speakers")
            if len(parts) != idx + 3:
                continue
            handle, name = parts[idx + 1], parts[idx + 2]
            if handle.startswith(".") or name.lower() in ALLOWED_SPEAKER_ROOT_FILES:
                continue
            full_path = root / rel_path
            if full_path.resolve() in seen:
                continue
            seen.add(full_path.resolve())
            errors.append(speaker_layout_error(full_path))
    return errors


def is_https_url(value: object) -> bool:
    if not isinstance(value, str) or any(char.isspace() for char in value):
        return False
    try:
        url = urlsplit(value)
        return (
            url.scheme == "https"
            and bool(url.hostname)
            and all(bool(label) for label in url.hostname.split("."))
            and url.username is None
            and url.password is None
            and (url.port is None or 1 <= url.port <= 65535)
        )
    except ValueError:
        return False


def normalize_title(value: str) -> str:
    """Compare session titles case-insensitively and ignoring whitespace differences."""
    return " ".join(value.split()).casefold()


def load_speaker_frontmatter(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    """Return parsed speaker frontmatter, or an error message without the path prefix."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or lines[0] != "---":
        return None, "speaker.md must start with YAML frontmatter (`---`)"

    end = next((index for index, line in enumerate(lines[1:], 1) if line.rstrip() == "---"), None)
    if end is None:
        return None, "speaker.md frontmatter must end with `---`"

    try:
        data = yaml.safe_load("\n".join(lines[1:end]))
    except yaml.YAMLError as exc:
        return None, f"invalid speaker frontmatter YAML: {exc}"
    if not isinstance(data, dict):
        return None, "speaker frontmatter must be a mapping"
    return data, None


def speaker_session_entries(data: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """List (label, session) pairs: the top-level first session, then mapping entries of additionalSessions."""
    entries: list[tuple[str, dict[str, Any]]] = [("first session", data)]
    sessions = data.get("additionalSessions")
    if isinstance(sessions, list):
        for index, session in enumerate(sessions, 1):
            if isinstance(session, dict):
                entries.append((f"additionalSessions entry {index}", session))
    return entries


def validate_co_speakers(rel: str, label: str, session: dict[str, Any], own_handle: str) -> list[str]:
    """Validate one session's optional `coSpeakers` list of GitHub handles."""
    # Only an absent key is optional; an explicit `coSpeakers:` (null) is invalid.
    if "coSpeakers" not in session:
        return []
    co_speakers = session["coSpeakers"]
    if not isinstance(co_speakers, list):
        return [f"{rel}: `{label}` field `coSpeakers` must be a list of GitHub usernames"]

    errors: list[str] = []
    seen: set[str] = set()
    for handle in co_speakers:
        if not (isinstance(handle, str) and GITHUB_HANDLE.fullmatch(handle)):
            errors.append(
                f"{rel}: `{label}` field `coSpeakers` entry `{handle}` must be a GitHub username "
                "(letters, digits, single hyphens; no `@`)"
            )
            continue
        key = handle.casefold()
        if key == own_handle.casefold():
            errors.append(
                f"{rel}: `{label}` field `coSpeakers` must not list yourself (`{handle}`); "
                "list only the other presenters"
            )
        elif key in seen:
            errors.append(f"{rel}: `{label}` field `coSpeakers` lists `{handle}` more than once")
        seen.add(key)
    return errors


def validate_speaker_sessions(path: Path) -> list[str]:
    """Validate the first session and any additional sessions in speaker frontmatter."""
    rel = path.as_posix()
    data, error = load_speaker_frontmatter(path)
    if error:
        return [f"{rel}: {error}"]
    assert data is not None

    errors: list[str] = []
    if not is_nonempty_string(data.get("sessionTitle")):
        errors.append(f"{rel}: `sessionTitle` for the first session must be a non-empty string")
    for resource in ("slides", "repository", "recording"):
        value = data.get(resource)
        if value not in (None, "") and not is_https_url(value):
            errors.append(f"{rel}: `first session` field `{resource}` must be an https URL")

    sessions = data.get("additionalSessions", [])
    if "additionalSessions" in data and not isinstance(sessions, list):
        errors.append(f"{rel}: `additionalSessions` must be a list")
        sessions = []

    for index, session in enumerate(sessions or [], 1):
        field = f"additionalSessions entry {index}"
        if not isinstance(session, dict):
            errors.append(f"{rel}: `{field}` must be a mapping")
            continue
        if not is_nonempty_string(session.get("sessionTitle")):
            errors.append(f"{rel}: `{field}` must have a non-empty `sessionTitle`")
        for resource in ("slides", "repository", "recording"):
            value = session.get(resource)
            if value not in (None, "") and not is_https_url(value):
                errors.append(f"{rel}: `{field}` field `{resource}` must be an https URL")

    own_handle = path.parent.name
    titles: dict[str, str] = {}
    for label, session in speaker_session_entries(data):
        errors.extend(validate_co_speakers(rel, label, session, own_handle))
        title = session.get("sessionTitle")
        if not is_nonempty_string(title):
            continue
        key = normalize_title(title)
        if key in titles:
            errors.append(
                f"{rel}: `{label}` repeats sessionTitle `{title}` already used by `{titles[key]}`; "
                "list each session once"
            )
        else:
            titles[key] = label
    return errors


@dataclass
class SpeakerRecord:
    """Parsed sessions for one speaker folder, used for cross-file co-speaker checks."""

    path: Path
    handle: str
    # (raw title, normalized title, lower-cased co-speaker handles)
    sessions: list[tuple[str, str, list[str]]]


def load_speaker_record(path: Path) -> SpeakerRecord | None:
    """Parse a speaker file for warnings; invalid files are skipped because errors report them."""
    data, error = load_speaker_frontmatter(path)
    if error or data is None:
        return None
    sessions: list[tuple[str, str, list[str]]] = []
    for _, session in speaker_session_entries(data):
        title = session.get("sessionTitle")
        if not is_nonempty_string(title):
            continue
        raw_co = session.get("coSpeakers")
        co = (
            [handle for handle in raw_co if isinstance(handle, str) and GITHUB_HANDLE.fullmatch(handle)]
            if isinstance(raw_co, list)
            else []
        )
        sessions.append((title, normalize_title(title), co))
    return SpeakerRecord(path=path, handle=path.parent.name, sessions=sessions)


def agenda_text(event_dir: Path) -> str | None:
    """Return normalized agenda text with Markdown link targets removed, or None if absent."""
    agenda = event_dir / "agenda.md"
    if not agenda.is_file():
        return None
    text = MARKDOWN_LINK.sub(r"\1", agenda.read_text(encoding="utf-8-sig"))
    return normalize_title(text)


def title_in_agenda(key: str, agenda: str) -> bool:
    """Match a normalized title only as a whole phrase, not inside a longer word."""
    return re.search(rf"(?<!\w){re.escape(key)}(?!\w)", agenda) is not None


def closest_title(title: str, candidates: list[str]) -> str | None:
    """Suggest a co-speaker's near-identical title (typos, punctuation) when no exact match exists."""
    by_key = {normalize_title(candidate): candidate for candidate in candidates}
    match = difflib.get_close_matches(normalize_title(title), list(by_key), n=1, cutoff=0.8)
    return by_key[match[0]] if match else None


def co_speaker_warnings(
    events_root: Path, targets: set[Path] | None = None
) -> tuple[list[tuple[Path, str]], list[tuple[Path, str, list[str]]]]:
    """Return (file, message) warnings and (file, session, co-speakers) rows for the job summary.

    Cross-file problems are warnings, not errors, because co-presenters often open separate
    PRs at different times. With `targets`, only those speaker files are reported, including
    sessions where another speaker lists the target as a co-speaker.
    """
    warnings: list[tuple[Path, str]] = []
    summary: list[tuple[Path, str, list[str]]] = []
    resolved_targets = {path.resolve() for path in targets} if targets is not None else None

    for speakers_dir in sorted(events_root.rglob("speakers")):
        if not speakers_dir.is_dir():
            continue
        records: dict[str, SpeakerRecord] = {}
        for path in sorted(speakers_dir.glob("*/speaker.md")):
            if path.parent.name.startswith("."):
                continue
            record = load_speaker_record(path)
            if record is not None:
                records[record.handle.casefold()] = record
        agenda = agenda_text(speakers_dir.parent)

        for record in records.values():
            is_target = resolved_targets is None or record.path.resolve() in resolved_targets
            if not is_target:
                continue
            summary_by_title = {
                key: (title, {co.casefold(): co for co in co_speakers})
                for title, key, co_speakers in record.sessions
            }
            for title, key, co_speakers in record.sessions:
                if agenda is not None and not title_in_agenda(key, agenda):
                    warnings.append(
                        (record.path, f"sessionTitle `{title}` was not found in this event's agenda.md; "
                         "check the title matches the agenda exactly (organizers update agenda.md)")
                    )
                for co in co_speakers:
                    other = records.get(co.casefold())
                    if other is None:
                        warnings.append(
                            (record.path, f"co-speaker `{co}` for `{title}` has no "
                             f"`speakers/{co}/speaker.md` in this event yet; they should add it in their own PR")
                        )
                        continue
                    matches = [session for session in other.sessions if session[1] == key]
                    if not matches:
                        suggestion = closest_title(title, [session[0] for session in other.sessions])
                        hint = (
                            f"; their file has `{suggestion}`. Use the exact same title in both files"
                            if suggestion
                            else ""
                        )
                        warnings.append(
                            (record.path, f"co-speaker `{co}` has no session titled `{title}`{hint}")
                        )
                    elif not any(
                        record.handle.casefold() in (handle.casefold() for handle in session[2])
                        for session in matches
                    ):
                        warnings.append(
                            (record.path, f"co-speaker `{co}` has session `{title}` but does not list "
                             f"`{record.handle}` in its `coSpeakers`")
                        )
                    # Case/whitespace-only differences still link the session, but titles must match exactly.
                    if matches and not any(session[0] == title for session in matches):
                        warnings.append(
                            (record.path, f"co-speaker `{co}` titles this session `{matches[0][0]}`, "
                             f"not `{title}`; use the exact same title in both files")
                        )

            # Incoming links: another speaker names this target as a co-speaker.
            own_titles = {session[1]: session for session in record.sessions}
            for other in records.values():
                if other is record:
                    continue
                for title, key, co_speakers in other.sessions:
                    if record.handle.casefold() not in (handle.casefold() for handle in co_speakers):
                        continue
                    mine = own_titles.get(key)
                    if mine is not None:
                        summary_by_title[key][1].setdefault(other.handle.casefold(), other.handle)
                    if resolved_targets is None:
                        continue
                    if mine is None:
                        suggestion = closest_title(title, [session[0] for session in record.sessions])
                        hint = f"; your file has `{suggestion}`" if suggestion else ""
                        warnings.append(
                            (record.path, f"`{other.handle}` lists you as co-speaker of `{title}`, "
                             f"but your file has no session with that exact title{hint}")
                        )
                        continue
                    if other.handle.casefold() not in (handle.casefold() for handle in mine[2]):
                        warnings.append(
                            (record.path, f"`{other.handle}` lists you as co-speaker of `{title}`; "
                             f"add `{other.handle}` to that session's `coSpeakers`")
                        )
                        # When this file lists them back, the outgoing check already reports title drift.
                        if mine[0] != title:
                            warnings.append(
                                (record.path, f"`{other.handle}` titles your shared session `{title}`, "
                                 f"but your file has `{mine[0]}`; use the exact same title in both files")
                            )
            for title, co_speakers in summary_by_title.values():
                if co_speakers:
                    summary.append((record.path, title, list(co_speakers.values())))
    return warnings, summary


def display_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def write_co_speaker_summary(rows: list[tuple[Path, str, list[str]]], root: Path) -> None:
    """Append a Markdown table of co-presented sessions to the GitHub job summary, if available."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path or not rows:
        return
    lines = [
        "### Co-presented sessions",
        "",
        "Ask these co-speakers to review or open matching PRs for their own `speaker.md`.",
        "",
        "| Speaker file | Session | cc |",
        "| --- | --- | --- |",
    ]
    for path, title, co_speakers in rows:
        cc = " ".join(f"@{handle}" for handle in co_speakers)
        safe_title = " ".join(title.split()).replace("|", "\\|")
        lines.append(f"| `{display_path(path, root)}` | {safe_title} | {cc} |")
    with open(summary_path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def validate_all_speaker_sessions(events_root: Path) -> list[str]:
    errors: list[str] = []
    for path in sorted(events_root.glob("**/speakers/*/speaker.md")):
        if not path.parent.name.startswith(".") and path.is_file():
            errors.extend(validate_speaker_sessions(path))
    return errors


def collect_event_files(events_root: Path) -> list[Path]:
    return sorted(events_root.rglob("event.yml"))


def parse_changed_files(raw: str | None) -> list[Path] | None:
    if not raw:
        return None
    files = []
    for line in raw.splitlines():
        line = line.strip()
        if line:
            files.append(Path(line))
    return files


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=repo_root())
    parser.add_argument(
        "--changed-files",
        help="Newline-separated paths; used for the 25 MB warning on PRs",
    )
    parser.add_argument(
        "--changed-files-from",
        type=Path,
        help="File containing newline-separated changed paths",
    )
    parser.add_argument(
        "--tracked-files-from",
        type=Path,
        help="File containing newline-separated tracked paths under events/ (for sparse checkouts)",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    events_root = root / "events"
    if not events_root.is_dir():
        print("No events/ directory found; nothing to validate.")
        return 0

    tracked_files = (
        parse_changed_files(args.tracked_files_from.read_text(encoding="utf-8"))
        if args.tracked_files_from is not None
        else None
    )

    errors: list[str] = []
    event_files = collect_event_files(events_root)
    if not event_files:
        print("No event.yml files found.")
    for path in event_files:
        errors.extend(validate_event(path, events_root))

    errors.extend(validate_speaker_session_layout(events_root, tracked_files=tracked_files))
    errors.extend(validate_all_speaker_sessions(events_root))

    changed_raw = args.changed_files
    if args.changed_files_from is not None:
        changed_raw = args.changed_files_from.read_text(encoding="utf-8")
    changed = parse_changed_files(changed_raw)
    if changed is not None:
        existing = [root / path for path in changed if (root / path).is_file()]
        warn_large_files(root, existing)
        targets: set[Path] | None = {path for path in existing if path.name == "speaker.md"}
    else:
        warn_large_files(events_root, None)
        targets = None

    co_warnings, summary_rows = co_speaker_warnings(events_root, targets)
    for path, message in co_warnings:
        file = escape_workflow_property(display_path(path, root))
        print(f"::warning file={file}::{escape_workflow_data(message)}")
    write_co_speaker_summary(summary_rows, root)

    if errors:
        print("Event metadata validation failed:\n", file=sys.stderr)
        for error in errors:
            print(f" - {escape_workflow_data(error)}", file=sys.stderr)
        return 1

    print(f"Validated {len(event_files)} event.yml file(s).")
    return 0


if __name__ == "__main__":
    os.chdir(repo_root())
    raise SystemExit(main())
