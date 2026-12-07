"""Unit tests for the speaker PR path and checklist contract."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from verify_speaker_pr import (
    codeowners_handles,
    validate,
    validate_pr_checklist,
)

VALID_PR_BODY = """\
## What kind of change is this?

- [ ] Organizer: new or updated event metadata, agenda, or structure
- [x] Speaker: my `speakers/<github-handle>/` folder only
- [ ] Community: photos, notes, stories, highlights, social links, recap, links, contributors, or docs

## Summary

Added my talk slides and abstract.

## Event

events/2026/2026-11-28-demo/

## Speaker checklist

- [x] Used sparse checkout (or GitHub Web UI)
- [x] Modified only the target event directory (`speakers/<my-handle>/**`)
- [x] Added no raw images, videos, or archives; any local `.pdf`/`.pptx` files live under `speakers/<my-handle>/assets/` and are 25 MB or smaller (all other files 500 KB or smaller)
- [x] Folder name matches my GitHub username
- [x] I did not edit `event.yml`, `README.md`, `agenda.md`, `recap.md`, `contributors.md`, `.github/`, root files, or another speaker's folder
- [x] My first session uses the top-level `sessionTitle:` and resource fields; each additional session has its own entry under `additionalSessions:`
- [x] Each session's available `slides:`, `repository:`, and/or `recording:` URLs are in its YAML frontmatter (not only the Markdown body)
- [x] Each `sessionTitle:` matches the title in the event's `agenda.md` exactly, and no session is listed twice
- [x] For a co-presented session (or N/A if solo): I listed the other presenters' GitHub usernames (not mine) in that session's `coSpeakers:`, and I have asked them (cc `@handle`) to add the same title and list me in their own `speaker.md` PR
- [x] Slides, demos, and recordings use durable `https://` links (or local `.pdf`/`.pptx` files <= 25 MB under `speakers/<my-handle>/assets/` only; no images, videos, or archives committed to git)
- [x] I understand Hackmum currently reads only the top-level session; `additionalSessions` and `coSpeakers` require the website importer update that is in progress
- [x] I have requested at least one reviewer
"""


class SpeakerPathContractTests(unittest.TestCase):
    def test_valid_speaker_folder_and_checked_pr_passes(self) -> None:
        path_errors, checklist_errors = validate(
            actor="alice",
            files=["events/2026/2026-11-28-demo/speakers/alice/speaker.md"],
            labels=set(),
            maintainers={"indcoder"},
            association="CONTRIBUTOR",
            pr_body=VALID_PR_BODY,
        )
        self.assertEqual(path_errors, [])
        self.assertEqual(checklist_errors, [])

    def test_blocks_edits_outside_own_speaker_folder(self) -> None:
        for bad_path in (
            "events/2026/2026-11-28-demo/event.yml",
            "events/2026/2026-11-28-demo/agenda.md",
            "events/2026/2026-11-28-demo/speakers/bob/speaker.md",
            "README.md",
        ):
            with self.subTest(bad_path=bad_path):
                path_errors, _ = validate(
                    actor="alice",
                    files=[
                        "events/2026/2026-11-28-demo/speakers/alice/speaker.md",
                        bad_path,
                    ],
                    labels=set(),
                    maintainers={"indcoder"},
                    association="CONTRIBUTOR",
                    pr_body=VALID_PR_BODY,
                )
                self.assertTrue(path_errors)

    def test_organizer_and_maintainer_bypass_path_and_checklist(self) -> None:
        files = ["events/2026/2026-11-28-demo/speakers/alice/speaker.md", "events/2026/2026-11-28-demo/agenda.md"]
        self.assertEqual(validate("alice", files, {"organizer"}, set(), "CONTRIBUTOR", ""), ([], []))
        self.assertEqual(validate("indcoder", files, set(), {"indcoder"}, "CONTRIBUTOR", ""), ([], []))
        self.assertEqual(validate("alice", files, set(), set(), "MEMBER", ""), ([], []))

    def test_codeowners_handles_ignores_team_entries(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            co = tmp / "CODEOWNERS"
            co.write_text("* @indcoder @HackerspaceMumbai/maintainers\n", encoding="utf-8")
            self.assertEqual(codeowners_handles(co), {"indcoder"})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class SpeakerChecklistTests(unittest.TestCase):
    def test_empty_body_fails(self) -> None:
        errors = validate_pr_checklist("")
        self.assertTrue(any("empty" in e.lower() for e in errors), errors)

    def test_unchecked_speaker_change_type_fails(self) -> None:
        body = VALID_PR_BODY.replace(
            "- [x] Speaker: my `speakers/<github-handle>/` folder only",
            "- [ ] Speaker: my `speakers/<github-handle>/` folder only",
        )
        errors = validate_pr_checklist(body)
        self.assertTrue(any("Change type `Speaker` is unchecked" in e for e in errors), errors)

    def test_unchecked_checklist_item_fails_with_item_text(self) -> None:
        body = VALID_PR_BODY.replace(
            "- [x] Folder name matches my GitHub username",
            "- [ ] Folder name matches my GitHub username",
        )
        errors = validate_pr_checklist(body)
        self.assertTrue(any("1 item(s)" in e for e in errors), errors)
        self.assertTrue(any("Folder name matches my GitHub username" in e for e in errors), errors)

    def test_missing_speaker_checklist_section_fails(self) -> None:
        body = VALID_PR_BODY.split("## Speaker checklist")[0]
        errors = validate_pr_checklist(body)
        self.assertTrue(any("missing `## Speaker checklist`" in e for e in errors), errors)

    def test_deleted_mandatory_checklist_item_fails(self) -> None:
        body = VALID_PR_BODY.replace("- [x] I have requested at least one reviewer\n", "")
        errors = validate_pr_checklist(body)
        self.assertTrue(any("removed or altered" in e for e in errors), errors)
        self.assertTrue(any("I have requested at least one reviewer" in e for e in errors), errors)

    def test_single_custom_checked_item_does_not_bypass_gate(self) -> None:
        body = (
            "## What kind of change is this?\n\n"
            "- [x] Speaker: my `speakers/<github-handle>/` folder only\n\n"
            "## Speaker checklist\n\n"
            "- [x] Done\n"
        )
        errors = validate_pr_checklist(body)
        self.assertTrue(any("12 required item(s)" in e for e in errors), errors)

    def test_cli_writes_step_summary_and_annotations_on_failure(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        try:
            files_list = tmp / "files.txt"
            files_list.write_text("events/2026/2026-11-28-demo/speakers/alice/speaker.md\n", encoding="utf-8")
            pr_body = tmp / "body.md"
            pr_body.write_text(
                VALID_PR_BODY.replace("- [x] Folder name", "- [ ] Folder name"),
                encoding="utf-8",
            )
            summary = tmp / "summary.md"
            codeowners = tmp / "CODEOWNERS"
            codeowners.write_text("* @indcoder\n", encoding="utf-8")
            script = Path(__file__).with_name("verify_speaker_pr.py")
            result = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--actor",
                    "alice",
                    "--files-from",
                    str(files_list),
                    "--pr-body-from",
                    str(pr_body),
                    "--codeowners",
                    str(codeowners),
                ],
                capture_output=True,
                text=True,
                check=False,
                env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
            )
            self.assertEqual(result.returncode, 1)
            self.assertIn("::error::", result.stdout)
            summary_text = summary.read_text(encoding="utf-8")
            self.assertIn("Speaker Path Scope | ✅ Pass", summary_text)
            self.assertIn("Speaker PR Checklist | ❌ Fail", summary_text)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
