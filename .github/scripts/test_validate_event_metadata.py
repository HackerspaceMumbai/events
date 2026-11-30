"""Regression tests for speaker layout and session validation."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from validate_event_metadata import validate_speaker_session_layout, validate_speaker_sessions


class SpeakerSessionLayoutTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())
        self.speaker_dir = (
            self._tmpdir / "events" / "2026" / "2026-01-01-sample" / "speakers" / "alice"
        )
        self.speaker_dir.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def test_allowlisted_root_files_pass(self) -> None:
        for name in ("speaker.md", "card.jpg", "card.webp", "readme.md", ".gitkeep"):
            (self.speaker_dir / name).write_text("x", encoding="utf-8")
        (self.speaker_dir / "assets").mkdir()
        (self.speaker_dir / "assets" / "deck.pdf").write_bytes(b"%PDF")

        errors = validate_speaker_session_layout(self._tmpdir / "events")
        self.assertEqual(errors, [])

    def test_notes_md_at_root_is_rejected(self) -> None:
        (self.speaker_dir / "speaker.md").write_text("---\nname: A\n---\n", encoding="utf-8")
        (self.speaker_dir / "notes.md").write_text("notes", encoding="utf-8")

        errors = validate_speaker_session_layout(self._tmpdir / "events")
        self.assertTrue(any("notes.md" in error for error in errors), errors)
        self.assertTrue(any("readme.md" in error and ".gitkeep" in error for error in errors), errors)

    def test_session_binary_at_root_is_rejected(self) -> None:
        (self.speaker_dir / "speaker.md").write_text("---\nname: A\n---\n", encoding="utf-8")
        (self.speaker_dir / "deck.pdf").write_bytes(b"%PDF")

        errors = validate_speaker_session_layout(self._tmpdir / "events")
        self.assertTrue(any("deck.pdf" in error for error in errors), errors)
        self.assertTrue(any("readme.md" in error and ".gitkeep" in error for error in errors), errors)


class SpeakerSessionMetadataTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())
        self.speaker_dir = (
            self._tmpdir / "events" / "2026" / "2026-01-01-sample" / "speakers" / "alice"
        )
        self.speaker_dir.mkdir(parents=True)
        self.speaker_file = self.speaker_dir / "speaker.md"

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def write_speaker(self, frontmatter: str) -> None:
        self.speaker_file.write_text(f"---\n{frontmatter}\n---\n# Speaker\n", encoding="utf-8")

    def test_existing_single_session_is_valid(self) -> None:
        self.write_speaker(
            "name: Alice\ngithub: alice\nsessionTitle: First talk\n"
            "slides: https://example.com/first\n"
        )
        self.assertEqual(validate_speaker_sessions(self.speaker_file), [])

    def test_multiple_sessions_have_separate_resource_urls(self) -> None:
        self.write_speaker(
            "name: Alice\ngithub: alice\nsessionTitle: First talk\n"
            "slides: https://example.com/first\n"
            "additionalSessions:\n"
            "  - sessionTitle: Second talk\n"
            "    slides: https://example.com/second\n"
            "    repository: https://github.com/example/second\n"
            "  - sessionTitle: Workshop\n"
            "    recording: https://example.com/workshop\n"
        )
        self.assertEqual(validate_speaker_sessions(self.speaker_file), [])

    def test_empty_additional_sessions_is_valid(self) -> None:
        self.write_speaker("sessionTitle: First talk\nadditionalSessions: []")
        self.assertEqual(validate_speaker_sessions(self.speaker_file), [])

    def test_first_and_additional_sessions_require_titles(self) -> None:
        self.write_speaker("additionalSessions:\n  - slides: https://example.com/talk")
        errors = validate_speaker_sessions(self.speaker_file)
        self.assertTrue(any("first session" in error for error in errors), errors)
        self.assertTrue(
            any("additionalSessions entry 1" in error and "sessionTitle" in error for error in errors),
            errors,
        )

    def test_additional_sessions_must_be_a_list_of_mappings(self) -> None:
        for value in ("not-a-list", "[not-a-mapping]"):
            with self.subTest(value=value):
                self.write_speaker(f"sessionTitle: First talk\nadditionalSessions: {value}")
                errors = validate_speaker_sessions(self.speaker_file)
                self.assertTrue(any("additionalSessions" in error for error in errors), errors)

    def test_additional_session_urls_must_be_valid_https(self) -> None:
        for value in ("http://example.com/slides", "https://", "https://example.com:bad/slides", "42"):
            with self.subTest(value=value):
                self.write_speaker(
                    "sessionTitle: First talk\nadditionalSessions:\n"
                    f"  - sessionTitle: Second talk\n    slides: {value}"
                )
                errors = validate_speaker_sessions(self.speaker_file)
                self.assertTrue(
                    any("additionalSessions entry 1" in error and "slides" in error for error in errors),
                    errors,
                )

    def test_invalid_frontmatter_is_reported(self) -> None:
        for content in ("# Missing frontmatter\n", "---\nsessionTitle: [broken\n---\n"):
            with self.subTest(content=content):
                self.speaker_file.write_text(content, encoding="utf-8")
                self.assertTrue(validate_speaker_sessions(self.speaker_file))

    def test_cli_validates_additional_sessions(self) -> None:
        script = Path(__file__).with_name("validate_event_metadata.py")
        self.write_speaker("sessionTitle: First talk\nadditionalSessions:\n  - sessionTitle: Second talk")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self._tmpdir)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

        self.write_speaker("sessionTitle: First talk\nadditionalSessions:\n  - slides: https://example.com")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self._tmpdir)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("additionalSessions entry 1", result.stderr)
        self.assertIn("sessionTitle", result.stderr)


if __name__ == "__main__":
    unittest.main()
