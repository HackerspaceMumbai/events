#!/usr/bin/env python3
"""Fail speaker PRs that touch files outside speakers/<github-handle>/ or leave the PR checklist unchecked."""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

PROTECTED_EVENT_FILES = {
    "readme.md",
    "agenda.md",
    "recap.md",
    "contributors.md",
    "event.yml",
}

SPEAKER_TYPE_CHECKED = re.compile(r"^\s*-\s*\[[xX]\]\s*Speaker\s*:", re.MULTILINE)
SPEAKER_TYPE_UNCHECKED = re.compile(r"^\s*-\s*\[\s\]\s*Speaker\s*:", re.MULTILINE)
HEADING_RE = re.compile(r"^##\s+(.+?)\s*$")
CHECKBOX_RE = re.compile(r"^\s*-\s*\[([ xX])\]\s+(.+?)\s*$")


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def posix(path: str) -> str:
    return path.replace("\\", "/").strip()


def speaker_handle(path: str) -> str | None:
    parts = posix(path).split("/")
    try:
        index = parts.index("speakers")
    except ValueError:
        return None
    if index + 1 >= len(parts):
        return None
    handle = parts[index + 1]
    if handle.startswith(".") or handle.lower() == "readme.md":
        return None
    return handle


def is_speakers_path(path: str) -> bool:
    return "speakers" in posix(path).split("/")


def codeowners_handles(path: Path) -> set[str]:
    """Return individual @username logins from CODEOWNERS (skip @org/team entries)."""
    handles: set[str] = set()
    if not path.is_file():
        return handles
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        for token in stripped.split():
            if token.startswith("@") and "/" not in token:
                handles.add(token[1:].lower())
    return handles


def parse_labels(raw: str) -> set[str]:
    return {item.strip().lower() for item in raw.split(",") if item.strip()}


def extract_section(body: str, heading_prefix: str) -> str | None:
    """Return text under `## <heading_prefix>...` up to the next level-2 heading."""
    lines = body.splitlines()
    start_idx: int | None = None
    for idx, line in enumerate(lines):
        match = HEADING_RE.match(line)
        if match and match.group(1).casefold().startswith(heading_prefix.casefold()):
            start_idx = idx + 1
            break
    if start_idx is None:
        return None

    collected: list[str] = []
    for line in lines[start_idx:]:
        if HEADING_RE.match(line):
            break
        collected.append(line)
    return "\n".join(collected)


def normalize_item(text: str) -> str:
    return " ".join(text.split())


def load_required_speaker_checklist(template_path: Path) -> list[str]:
    """Load mandatory `## Speaker checklist` items from the PR template."""
    if not template_path.is_file():
        return []
    section = extract_section(template_path.read_text(encoding="utf-8"), "Speaker checklist")
    if not section:
        return []
    items: list[str] = []
    for line in section.splitlines():
        match = CHECKBOX_RE.match(line)
        if match:
            items.append(normalize_item(match.group(2)))
    return items


def validate_pr_checklist(
    body: str,
    required_items: list[str] | None = None,
) -> list[str]:
    """Require `- [x] Speaker:` and all mandatory `## Speaker checklist` items checked in the PR body."""
    if not body or not body.strip():
        return [
            "Pull request description is empty. Populate `.github/PULL_REQUEST_TEMPLATE.md`, "
            "check `- [x] Speaker:` under `## What kind of change is this?`, and complete "
            "every item under `## Speaker checklist` after verifying each condition."
        ]

    errors: list[str] = []
    change_type_section = extract_section(body, "What kind of change is this?")
    change_scope = change_type_section if change_type_section is not None else body
    if not SPEAKER_TYPE_CHECKED.search(change_scope):
        if SPEAKER_TYPE_UNCHECKED.search(change_scope):
            errors.append(
                "Change type `Speaker` is unchecked (`- [ ] Speaker: ...`) under "
                "`## What kind of change is this?`. Mark it `- [x] Speaker: ...`."
            )
        else:
            errors.append(
                "PR description must include and check `- [x] Speaker: my "
                "`speakers/<github-handle>/` folder only` under `## What kind of change is this?`."
            )

    checklist_section = extract_section(body, "Speaker checklist")
    if checklist_section is None:
        errors.append(
            "PR description is missing `## Speaker checklist`. Include the section from "
            "`.github/PULL_REQUEST_TEMPLATE.md` and check all items after verifying them."
        )
        return errors

    items: list[tuple[str, str]] = []
    for line in checklist_section.splitlines():
        match = CHECKBOX_RE.match(line)
        if match:
            items.append((match.group(1), match.group(2)))
    if not items:
        errors.append(
            "`## Speaker checklist` has no checklist items. Restore the checklist from "
            "`.github/PULL_REQUEST_TEMPLATE.md` and check all items after verifying them."
        )
        return errors

    expected = (
        required_items
        if required_items is not None
        else load_required_speaker_checklist(repo_root() / ".github" / "PULL_REQUEST_TEMPLATE.md")
    )
    present_by_text = {normalize_item(label): state.lower() == "x" for state, label in items}
    missing = [req for req in expected if req not in present_by_text]
    if missing:
        errors.append(
            f"{len(missing)} required item(s) in `## Speaker checklist` were removed or altered. "
            "Restore the full checklist from `.github/PULL_REQUEST_TEMPLATE.md`:"
        )
        for req in missing:
            errors.append(f"Missing required speaker checklist item: {req}")

    unchecked = [label for state, label in items if state.lower() != "x"]
    if unchecked:
        errors.append(
            f"{len(unchecked)} item(s) in `## Speaker checklist` are unchecked (`- [ ]`). "
            "Verify each requirement and mark it `- [x]`:"
        )
        for item in unchecked:
            errors.append(f"Unchecked speaker checklist item: {item}")

    return errors


def validate(
    actor: str,
    files: list[str],
    labels: set[str],
    maintainers: set[str],
    association: str = "",
    pr_body: str | None = None,
    required_checklist_items: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    """Return (path_errors, checklist_errors) for a PR."""
    actor_l = actor.lower()
    association_l = association.strip().upper()
    # Maintainers/org members may edit multiple speaker folders and shared files.
    # Speakers (typically CONTRIBUTOR / FIRST_TIME_*) remain path- and checklist-gated.
    if (
        "organizer" in labels
        or actor_l in maintainers
        or association_l in {"OWNER", "MEMBER", "COLLABORATOR"}
    ):
        return [], []

    changed = [posix(path) for path in files if posix(path)]
    if not changed:
        return [], []

    speaker_changes = [path for path in changed if is_speakers_path(path)]
    if not speaker_changes:
        return [], []

    path_errors: list[str] = []
    for path in changed:
        handle = speaker_handle(path)
        if handle is None or handle.lower() != actor_l:
            path_errors.append(
                f"`{path}` is outside `speakers/{actor}/**`. "
                "Speaker PRs may only modify that folder."
            )
            continue
        name = Path(path).name.lower()
        if name in PROTECTED_EVENT_FILES and "speakers/" not in posix(path).lower():
            path_errors.append(f"`{path}` is a shared event file and cannot be changed in a speaker PR.")

    if path_errors:
        path_errors.append(
            "Speakers must not modify README.md, agenda.md, recap.md, contributors.md, "
            "event.yml, or peer speaker folders. Organizers should label the PR `organizer`, "
            "or open the PR as a repository maintainer / org member."
        )

    checklist_errors = (
        validate_pr_checklist(pr_body, required_items=required_checklist_items)
        if pr_body is not None
        else []
    )
    return path_errors, checklist_errors


def escape_workflow_data(value: str) -> str:
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def write_step_summary(
    path_errors: list[str],
    checklist_errors: list[str],
    bypassed: bool,
    checked_checklist: bool,
) -> None:
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return

    path_status = "✅ Bypassed" if bypassed else ("❌ Fail" if path_errors else "✅ Pass")
    if bypassed:
        checklist_status = "✅ Bypassed"
    elif not checked_checklist:
        checklist_status = "⏭️ Skipped"
    else:
        checklist_status = "❌ Fail" if checklist_errors else "✅ Pass"

    lines = [
        "## Speaker PR Contract",
        "",
        "| Gate | Status | Rule |",
        "| --- | --- | --- |",
        f"| Speaker Path Scope | {path_status} | Changed files stay strictly inside `speakers/<pr-author>/**` |",
        f"| Speaker PR Checklist | {checklist_status} | `Speaker` change type and all `## Speaker checklist` items checked (`- [x]`) |",
        "",
    ]
    all_errors = path_errors + checklist_errors
    if all_errors:
        lines.append("### Action required")
        lines.append("")
        for err in all_errors:
            lines.append(f"- {err}")
        lines.append("")

    with open(summary_path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--actor", required=True)
    parser.add_argument("--files", help="Newline-separated changed paths")
    parser.add_argument("--files-from", type=Path, help="File containing newline-separated changed paths")
    parser.add_argument("--labels", default="")
    parser.add_argument(
        "--association",
        default="",
        help="GitHub pull_request.author_association (OWNER/MEMBER/COLLABORATOR bypass)",
    )
    parser.add_argument("--pr-body", default=None, help="Pull request Markdown body")
    parser.add_argument("--pr-body-from", type=Path, help="File containing pull request Markdown body")
    parser.add_argument("--codeowners", type=Path, default=repo_root() / ".github" / "CODEOWNERS")
    parser.add_argument(
        "--template",
        type=Path,
        default=repo_root() / ".github" / "PULL_REQUEST_TEMPLATE.md",
    )
    args = parser.parse_args()

    raw_files = args.files or ""
    if args.files_from is not None:
        raw_files = args.files_from.read_text(encoding="utf-8")
    files = [line.strip() for line in raw_files.splitlines() if line.strip()]
    labels = parse_labels(args.labels)
    maintainers = codeowners_handles(args.codeowners)
    required_checklist_items = load_required_speaker_checklist(args.template)

    pr_body = args.pr_body
    if args.pr_body_from is not None:
        pr_body = args.pr_body_from.read_text(encoding="utf-8")

    actor_l = args.actor.lower()
    association_l = args.association.strip().upper()
    bypassed = (
        "organizer" in labels
        or actor_l in maintainers
        or association_l in {"OWNER", "MEMBER", "COLLABORATOR"}
    )

    path_errors, checklist_errors = validate(
        args.actor,
        files,
        labels,
        maintainers,
        args.association,
        pr_body=pr_body,
        required_checklist_items=required_checklist_items,
    )
    write_step_summary(
        path_errors,
        checklist_errors,
        bypassed=bypassed,
        checked_checklist=pr_body is not None,
    )

    errors = path_errors + checklist_errors
    if errors:
        print("Speaker PR contract failed:\n", file=sys.stderr)
        for error in errors:
            print(f"::error::{escape_workflow_data(error)}")
            print(f" - {error}", file=sys.stderr)
        return 1

    print("Speaker PR contract passed.")
    return 0


if __name__ == "__main__":
    os.chdir(repo_root())
    raise SystemExit(main())
