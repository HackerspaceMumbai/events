"""Unit tests for the deterministic Archive Guardian PR gate."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from archive_guardian import (
    BANNED_EXTENSIONS,
    MAX_FILE_BYTES,
    MAX_SPEAKER_ASSET_BYTES,
    PRFile,
    check_binary_and_size,
    check_directory_scope,
    fetch_blob_size_via_gh,
    format_step_summary,
    parse_pr_files,
    run_guardian,
)


class BinaryAndSizeTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def test_allows_small_markdown_and_yaml(self) -> None:
        md = self._tmpdir / "events" / "2026" / "2026-11-28-demo" / "speakers" / "alice" / "speaker.md"
        md.parent.mkdir(parents=True)
        md.write_text("---\nsessionTitle: Talk\n---\n", encoding="utf-8")

        findings = check_binary_and_size(
            [PRFile(filename="events/2026/2026-11-28-demo/speakers/alice/speaker.md", status="added")],
            self._tmpdir,
        )
        self.assertEqual(findings, [])

    def test_blocks_all_banned_extensions_without_calling_blob_lookup(self) -> None:
        calls: list[tuple[str, str]] = []

        def fail_if_called(repo: str, sha: str) -> int | None:
            calls.append((repo, sha))
            return 1024

        for ext in sorted(BANNED_EXTENSIONS):
            with self.subTest(ext=ext):
                path = f"events/2026/2026-11-28-demo/speakers/alice/file{ext}"
                findings = check_binary_and_size(
                    [PRFile(filename=path, status="added", sha="abc123")],
                    self._tmpdir,
                    repo="HackerspaceMumbai/events",
                    blob_size_lookup=fail_if_called,
                )
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0].check, "binary")
                self.assertIn(ext, findings[0].message)
        self.assertEqual(calls, [])

    def test_fails_when_size_cannot_be_determined(self) -> None:
        path = "events/2026/2026-11-28-demo/speakers/alice/huge.txt"
        findings = check_binary_and_size(
            [PRFile(filename=path, status="added", sha="deadbeef")],
            self._tmpdir,
            repo="HackerspaceMumbai/events",
            blob_size_lookup=lambda _repo, _sha: None,
        )
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].check, "binary")
        self.assertIn("Unable to determine file size", findings[0].message)

    def test_graphql_blob_lookup_parses_byte_size(self) -> None:
        fake = subprocess.CompletedProcess(args=[], returncode=0, stdout="42100\n", stderr="")
        with mock.patch("archive_guardian.subprocess.run", return_value=fake) as run_mock:
            size = fetch_blob_size_via_gh("HackerspaceMumbai/events", "abc123")
        self.assertEqual(size, 42100)
        cmd = run_mock.call_args.args[0]
        self.assertEqual(cmd[:3], ["gh", "api", "graphql"])

    def test_blocks_file_over_500_kb_via_blob_lookup_without_disk_blob(self) -> None:
        path = "events/2026/2026-11-28-demo/speakers/alice/huge.txt"
        findings = check_binary_and_size(
            [PRFile(filename=path, status="added", sha="deadbeef")],
            self._tmpdir,
            repo="HackerspaceMumbai/events",
            blob_size_lookup=lambda _repo, _sha: MAX_FILE_BYTES + 1,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("500 KB", findings[0].message)

    def test_allows_exactly_500_kb_markdown(self) -> None:
        md = self._tmpdir / "events" / "2026" / "2026-11-28-demo" / "notes.md"
        md.parent.mkdir(parents=True)
        md.write_bytes(b"a" * MAX_FILE_BYTES)
        findings = check_binary_and_size(
            [PRFile(filename="events/2026/2026-11-28-demo/notes.md", status="modified")],
            self._tmpdir,
        )
        self.assertEqual(findings, [])

    def test_ignores_removed_files(self) -> None:
        findings = check_binary_and_size(
            [PRFile(filename="events/2026/2026-11-28-demo/media/old.jpg", status="removed", size=9999999)],
            self._tmpdir,
        )
        self.assertEqual(findings, [])

    def test_allows_pdf_and_pptx_under_speaker_assets_up_to_25_mb(self) -> None:
        for path in (
            "events/2026/2026-11-28-demo/speakers/alice/assets/deck.pdf",
            "events/2026/2026-11-28-demo/speakers/alice/assets/nested/slides.pptx",
            "events/2026/2026-02-tour/stop-01-mumbai/speakers/alice/assets/deck.pdf",
        ):
            with self.subTest(path=path):
                findings = check_binary_and_size(
                    [PRFile(filename=path, status="added", size=MAX_SPEAKER_ASSET_BYTES)],
                    self._tmpdir,
                )
                self.assertEqual(findings, [])

    def test_blocks_nested_speakers_path_outside_event_speaker_tree(self) -> None:
        path = "events/2026/2026-11-28-demo/community/notes/speakers/alice/assets/deck.pdf"
        findings = check_binary_and_size(
            [PRFile(filename=path, status="added", size=1024)],
            self._tmpdir,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("Banned media/binary extension `.pdf`", findings[0].message)

    def test_blocks_speaker_assets_over_25_mb(self) -> None:
        path = "events/2026/2026-11-28-demo/speakers/alice/assets/deck.pdf"
        findings = check_binary_and_size(
            [PRFile(filename=path, status="added", size=MAX_SPEAKER_ASSET_BYTES + 1)],
            self._tmpdir,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("25 MB", findings[0].message)

    def test_blocks_non_deck_binaries_even_under_speaker_assets(self) -> None:
        path = "events/2026/2026-11-28-demo/speakers/alice/assets/photo.jpg"
        findings = check_binary_and_size(
            [PRFile(filename=path, status="added", size=1024)],
            self._tmpdir,
        )
        self.assertEqual(len(findings), 1)
        self.assertIn("Banned media/binary extension `.jpg`", findings[0].message)

    def test_blocks_pdf_outside_speaker_assets(self) -> None:
        for path in (
            "events/2026/2026-11-28-demo/speakers/alice/deck.pdf",
            "events/2026/2026-11-28-demo/community/notes/deck.pdf",
        ):
            with self.subTest(path=path):
                findings = check_binary_and_size(
                    [PRFile(filename=path, status="added", size=1024)],
                    self._tmpdir,
                )
                self.assertEqual(len(findings), 1)
                self.assertIn("Banned media/binary extension `.pdf`", findings[0].message)


class DirectoryScopeGuardTests(unittest.TestCase):
    def test_allows_single_event_directory(self) -> None:
        files = [
            PRFile(filename="events/2026/2026-11-28-demo/speakers/alice/speaker.md", status="added"),
            PRFile(filename="events/2026/2026-11-28-demo/community/notes/alice.md", status="added"),
        ]
        self.assertEqual(check_directory_scope(files, set()), [])

    def test_blocks_github_root_and_non_event_paths_without_label(self) -> None:
        for bad_path in (".github/workflows/ci.yml", "README.md", "docs/notes.md", "events/README.md"):
            with self.subTest(bad_path=bad_path):
                findings = check_directory_scope([PRFile(filename=bad_path, status="modified")], set())
                self.assertEqual(len(findings), 1)
                self.assertEqual(findings[0].path, bad_path)
                self.assertIn("allow-root-edit", findings[0].message)
                if bad_path.startswith(".github/"):
                    self.assertIn("under `.github/`", findings[0].message)

    def test_blocks_multiple_unrelated_event_directories(self) -> None:
        files = [
            PRFile(filename="events/2026/2026-09-05-event-one/speakers/alice/speaker.md", status="added"),
            PRFile(filename="events/2026/2026-11-28-event-two/speakers/alice/speaker.md", status="added"),
        ]
        findings = check_directory_scope(files, set())
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].path, "events/2026/2026-11-28-event-two/speakers/alice/speaker.md")
        self.assertIn("multiple event directories", findings[0].message)

    def test_allows_root_and_multi_event_edits_with_bypass_label(self) -> None:
        files = [
            PRFile(filename=".github/workflows/archive-guardian.yml", status="modified"),
            PRFile(filename="README.md", status="modified"),
            PRFile(filename="events/2026/2026-09-05-event-one/README.md", status="modified"),
            PRFile(filename="events/2026/2026-11-28-event-two/README.md", status="modified"),
        ]
        self.assertEqual(check_directory_scope(files, {"allow-root-edit"}), [])

    def test_blocks_rename_from_root_into_event_folder(self) -> None:
        files = [
            PRFile(
                filename="events/2026/2026-11-28-demo/README.md",
                status="renamed",
                previous_filename="README.md",
            )
        ]
        findings = check_directory_scope(files, set())
        self.assertEqual(len(findings), 1)
        self.assertIn("allow-root-edit", findings[0].message)


class IntegrationAndReportingTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())
        self.event_dir = self._tmpdir / "events" / "2026" / "2026-11-28-demo-event"
        (self.event_dir / "speakers" / "alice").mkdir(parents=True)
        (self.event_dir / "event.yml").write_text(
            "title: Demo Event\n"
            "slug: demo-event\n"
            "date: 2026-11-28\n"
            "city: Mumbai\n"
            "country: India\n"
            "eventType: meetup\n"
            "series: null\n"
            "community: Hackerspace Mumbai\n"
            "venue: Demo Venue\n"
            "website: https://hackmum.in\n"
            "eventPage: https://hackmum.in/events/demo\n"
            "resourcesAvailable: true\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def test_cli_writes_annotations_and_step_summary_on_failure(self) -> None:
        speaker_md = self.event_dir / "speakers" / "alice" / "speaker.md"
        speaker_md.write_text("---\nsessionTitle: [broken\n---\n", encoding="utf-8")

        pr_json = self._tmpdir / "pr-files.json"
        pr_json.write_text(
            json.dumps(
                [
                    {
                        "filename": "events/2026/2026-11-28-demo-event/speakers/alice/speaker.md",
                        "status": "added",
                        "sha": "111",
                    },
                    {
                        "filename": "events/2026/2026-11-28-demo-event/speakers/alice/deck.pdf",
                        "status": "added",
                        "sha": "222",
                        "size": 600 * 1024,
                    },
                    {
                        "filename": "README.md",
                        "status": "modified",
                        "sha": "333",
                        "size": 100,
                    },
                ]
            ),
            encoding="utf-8",
        )
        summary = self._tmpdir / "summary.md"
        script = Path(__file__).with_name("archive_guardian.py")
        result = subprocess.run(
            [
                sys.executable,
                str(script),
                "--root",
                str(self._tmpdir),
                "--pr-files-json",
                str(pr_json),
                "--repo",
                "HackerspaceMumbai/events",
            ],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(
            "::error file=events/2026/2026-11-28-demo-event/speakers/alice/deck.pdf,line=1::",
            result.stdout,
        )
        self.assertIn("::error file=README.md,line=1::", result.stdout)
        self.assertIn(
            "::error file=events/2026/2026-11-28-demo-event/speakers/alice/speaker.md,line=1::",
            result.stdout,
        )
        summary_text = summary.read_text(encoding="utf-8")
        self.assertIn("Binary & Size Blocker | ❌ Fail", summary_text)
        self.assertIn("Directory Scope Guard | ❌ Fail", summary_text)
        self.assertIn("Metadata & Schema Validation | ❌ Fail", summary_text)
        self.assertIn("CONTRIBUTING.md", summary_text)

    def test_valid_speaker_pr_passes_all_gates(self) -> None:
        speaker_md = self.event_dir / "speakers" / "alice" / "speaker.md"
        speaker_md.write_text(
            "---\nname: Alice\ngithub: alice\nsessionTitle: Talk\n---\n",
            encoding="utf-8",
        )
        files = parse_pr_files(
            json.dumps(
                [
                    {
                        "filename": "events/2026/2026-11-28-demo-event/speakers/alice/speaker.md",
                        "status": "added",
                    }
                ]
            )
        )
        findings, _ = run_guardian(files, set(), self._tmpdir, repo="HackerspaceMumbai/events")
        self.assertEqual(findings, [])
        summary = format_step_summary(findings, set(), "HackerspaceMumbai/events")
        self.assertIn("Binary & Size Blocker | ✅ Pass", summary)
        self.assertIn("Directory Scope Guard | ✅ Pass", summary)
        self.assertIn("Metadata & Schema Validation | ✅ Pass", summary)


if __name__ == "__main__":
    unittest.main()
