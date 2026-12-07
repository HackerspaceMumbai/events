"""Regression tests for speaker layout and session validation."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from validate_event_metadata import (
    co_speaker_warnings,
    load_speaker_record,
    validate_speaker_session_layout,
    validate_speaker_sessions,
)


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

    def test_sparse_omitted_tracked_file_at_speaker_root_is_rejected(self) -> None:
        (self.speaker_dir / "speaker.md").write_text("---\nname: A\n---\n", encoding="utf-8")
        tracked = [
            Path("events/2026/2026-01-01-sample/speakers/alice/slides.ppt"),
            Path("events/2026/2026-01-01-sample/speakers/alice/assets/slides.ppt"),
        ]
        errors = validate_speaker_session_layout(self._tmpdir / "events", tracked_files=tracked)
        self.assertEqual(len(errors), 1, errors)
        self.assertIn("slides.ppt", errors[0])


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

    def test_first_session_urls_must_be_valid_https(self) -> None:
        for value in ("http://example.com/slides", "https://", "https://example..com/slides", "42"):
            with self.subTest(value=value):
                self.write_speaker(f"sessionTitle: First talk\nslides: {value}")
                errors = validate_speaker_sessions(self.speaker_file)
                self.assertTrue(
                    any("first session" in error and "slides" in error for error in errors),
                    errors,
                )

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


class CoSpeakerFieldTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())
        self.speaker_file = (
            self._tmpdir / "events" / "2026" / "2026-01-01-sample" / "speakers" / "alice" / "speaker.md"
        )
        self.speaker_file.parent.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def errors_for(self, frontmatter: str) -> list[str]:
        self.speaker_file.write_text(f"---\n{frontmatter}\n---\n", encoding="utf-8")
        return validate_speaker_sessions(self.speaker_file)

    def test_valid_co_speakers_on_first_and_additional_sessions(self) -> None:
        self.assertEqual(
            self.errors_for(
                "sessionTitle: Talk\ncoSpeakers: [bob, carol-x]\n"
                "additionalSessions:\n  - sessionTitle: Workshop\n    coSpeakers: [Bob]"
            ),
            [],
        )

    def test_co_speakers_must_be_list_of_handles(self) -> None:
        for value in ("bob", "", "null", "[\"@bob\"]", "[-bob]", "[42]", "[{name: bob}]"):
            with self.subTest(value=value):
                errors = self.errors_for(f"sessionTitle: Talk\ncoSpeakers: {value}")
                self.assertTrue(any("coSpeakers" in error for error in errors), errors)

    def test_self_reference_and_duplicates_are_rejected(self) -> None:
        errors = self.errors_for(
            "sessionTitle: Talk\nadditionalSessions:\n  - sessionTitle: Workshop\n"
            "    coSpeakers: [Alice, bob, BOB]"
        )
        self.assertTrue(any("must not list yourself" in error for error in errors), errors)
        self.assertTrue(any("more than once" in error for error in errors), errors)

    def test_handles_with_trailing_newlines_are_invalid_and_not_loaded(self) -> None:
        errors = self.errors_for(
            'sessionTitle: Talk\ncoSpeakers: [bob, "bob\\n", "alice\\n"]'
        )
        self.assertEqual(sum("must be a GitHub username" in error for error in errors), 2, errors)
        record = load_speaker_record(self.speaker_file)
        self.assertIsNotNone(record)
        self.assertEqual(record.sessions[0][2], ["bob"])

    def test_duplicate_session_titles_are_rejected(self) -> None:
        errors = self.errors_for(
            "sessionTitle: My  Talk\nadditionalSessions:\n  - sessionTitle: my talk"
        )
        self.assertTrue(any("repeats sessionTitle" in error for error in errors), errors)


class CoSpeakerWarningTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = Path(tempfile.mkdtemp())
        self.events_root = self._tmpdir / "events"
        self.event_dir = self.events_root / "2026" / "2026-01-01-sample"
        (self.event_dir / "speakers").mkdir(parents=True)
        (self.event_dir / "agenda.md").write_text(
            "| Time | Session |\n| --- | --- |\n| 10:00 | [Pair Talk](speakers/alice/speaker.md) |\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def speaker(self, handle: str, frontmatter: str) -> Path:
        path = self.event_dir / "speakers" / handle / "speaker.md"
        path.parent.mkdir(exist_ok=True)
        path.write_text(f"---\n{frontmatter}\n---\n", encoding="utf-8")
        return path

    def messages(self, targets: set[Path] | None = None) -> list[str]:
        return [message for _, message in co_speaker_warnings(self.events_root, targets)[0]]

    def test_reciprocal_co_speakers_have_no_warnings(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        self.speaker("bob", "sessionTitle: Pair Talk\ncoSpeakers: [alice]")
        self.assertEqual(self.messages(), [])

    def test_case_or_whitespace_only_title_difference_warns_with_exact_title(self) -> None:
        alice = self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        bob = self.speaker("bob", "sessionTitle: pair  talk\ncoSpeakers: [alice]")
        messages = self.messages({alice})
        self.assertEqual(len(messages), 1, messages)
        self.assertIn("titles this session `pair  talk`, not `Pair Talk`", messages[0])
        self.assertTrue(any("not `pair  talk`" in message for message in self.messages({bob})))
        self.assertFalse(any("does not list" in message for message in self.messages()))

    def test_surrounding_whitespace_warns_without_breaking_reciprocity(self) -> None:
        alice = self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        for title in (" Pair Talk", "Pair Talk "):
            with self.subTest(title=title):
                bob = self.speaker("bob", f'sessionTitle: "{title}"\ncoSpeakers: [alice]')
                alice_messages = self.messages({alice})
                bob_messages = self.messages({bob})
                self.assertEqual(len(alice_messages), 1, alice_messages)
                self.assertIn(f"titles this session `{title}`, not `Pair Talk`", alice_messages[0])
                self.assertEqual(len(bob_messages), 1, bob_messages)
                self.assertIn(f"not `{title}`", bob_messages[0])

    def test_incoming_title_drift_warns_when_target_does_not_list_back(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        bob = self.speaker("bob", "sessionTitle: pair talk")
        messages = self.messages({bob})
        self.assertTrue(any("add `alice`" in message for message in messages), messages)
        self.assertTrue(any("your file has `pair talk`" in message for message in messages), messages)

    def test_agenda_match_requires_whole_words(self) -> None:
        (self.event_dir / "agenda.md").write_text("| 10:00 | Pair Talkathon |\n", encoding="utf-8")
        self.speaker("alice", "sessionTitle: Pair Talk")
        messages = self.messages()
        self.assertEqual(len(messages), 1, messages)
        self.assertIn("not found in this event's agenda.md", messages[0])

    def test_agenda_match_allows_surrounding_punctuation(self) -> None:
        (self.event_dir / "agenda.md").write_text("| 10:00 | **Pair Talk (C#)** |\n", encoding="utf-8")
        self.speaker("alice", "sessionTitle: Pair Talk (C#)")
        self.assertEqual(self.messages(), [])

    def test_single_speaker_without_co_speakers_has_no_warnings(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk")
        self.assertEqual(self.messages(), [])

    def test_missing_co_speaker_file_warns(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        messages = self.messages()
        self.assertTrue(any("speakers/bob/speaker.md" in message for message in messages), messages)

    def test_non_reciprocal_co_speaker_warns_in_both_directions_for_targets(self) -> None:
        alice = self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        bob = self.speaker("bob", "sessionTitle: Pair Talk")
        self.assertTrue(any("does not list `alice`" in message for message in self.messages({alice})))
        self.assertTrue(any("add `alice`" in message for message in self.messages({bob})))
        self.assertEqual(co_speaker_warnings(self.events_root, {bob})[1], [(bob, "Pair Talk", ["alice"])])

    def test_summary_includes_incoming_and_outgoing_co_speakers_once(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        bob = self.speaker("bob", "sessionTitle: Pair Talk\ncoSpeakers: [carol]")
        self.speaker("carol", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        _, summary = co_speaker_warnings(self.events_root, {bob})
        self.assertEqual(len(summary), 1, summary)
        self.assertEqual(summary[0][:2], (bob, "Pair Talk"))
        self.assertEqual(set(summary[0][2]), {"alice", "carol"})
        self.assertEqual(len(summary[0][2]), 2)

    def test_near_identical_title_suggests_exact_title(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        self.speaker("bob", "sessionTitle: Pair Talks\ncoSpeakers: [alice]")
        messages = self.messages()
        self.assertTrue(
            any("has `Pair Talks`. Use the exact same title" in message for message in messages), messages
        )

    def test_title_missing_from_agenda_warns(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\nadditionalSessions:\n  - sessionTitle: Secret Talk")
        messages = self.messages()
        self.assertEqual(len(messages), 1, messages)
        self.assertIn("Secret Talk", messages[0])

    def test_cli_warnings_do_not_fail_and_write_summary(self) -> None:
        self.speaker("alice", "sessionTitle: Pair Talk\ncoSpeakers: [bob]")
        summary = self._tmpdir / "summary.md"
        script = Path(__file__).with_name("validate_event_metadata.py")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self._tmpdir)],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("::warning file=events/2026/2026-01-01-sample/speakers/alice/speaker.md::", result.stdout)
        self.assertIn("@bob", summary.read_text(encoding="utf-8"))

    def test_multiline_titles_are_safe_in_annotations_and_summary(self) -> None:
        self.speaker(
            "alice,review",
            "sessionTitle: |-\n  Pair Talk | 100%\n  ::error::injected\ncoSpeakers: [bob]",
        )
        summary = self._tmpdir / "summary.md"
        script = Path(__file__).with_name("validate_event_metadata.py")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self._tmpdir)],
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "GITHUB_STEP_SUMMARY": str(summary)},
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("alice%2Creview/speaker.md", result.stdout)
        self.assertIn("100%25%0A::error::injected", result.stdout)
        self.assertFalse(any(line.startswith("::error::") for line in result.stdout.splitlines()))
        rows = summary.read_text(encoding="utf-8").splitlines()
        self.assertTrue(any(r"Pair Talk \| 100% ::error::injected | @bob |" in row for row in rows), rows)

    def test_multiline_invalid_handle_is_safe_in_error_output(self) -> None:
        self.speaker("alice", 'sessionTitle: Pair Talk\ncoSpeakers: ["bob\\n::error::injected"]')
        script = Path(__file__).with_name("validate_event_metadata.py")
        result = subprocess.run(
            [sys.executable, str(script), "--root", str(self._tmpdir)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("bob%0A::error::injected", result.stderr)
        self.assertFalse(any(line.startswith("::error::") for line in result.stderr.splitlines()))


if __name__ == "__main__":
    unittest.main()
