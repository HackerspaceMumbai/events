# Agent Guidelines (`HackerspaceMumbai/events`)

Read this file before cloning, editing, validating, or opening a Pull Request in this repository.

## 1. Checkout Discipline (Do Not Full-Clone)

This archive holds ~7.8 GiB of historical media. **Never run a plain `git clone`.**
Use a blobless sparse checkout (Git 2.28+):

```bash
git clone --filter=blob:none --no-checkout https://github.com/<YOUR-USERNAME>/events.git
cd events
git sparse-checkout init --no-cone
git sparse-checkout set '/events/YYYY/<event-slug>/**/*.md' '/events/YYYY/<event-slug>/**/*.yml' '/templates/*.md' '/.github/**'
git checkout main
```

See [CONTRIBUTING.md](CONTRIBUTING.md#quick-start-for-speakers-no-full-clone-needed) for more sparse-checkout patterns.

## 2. Folder & Asset Boundaries

### Speaker PRs
When submitting or updating a speaker entry:
- **Edit ONLY** `events/YYYY/<event-slug>/speakers/<pr-author-handle>/**`, where `<pr-author-handle>` matches the PR author's GitHub username.
- **Never modify** `event.yml`, `README.md`, `agenda.md`, `recap.md`, `contributors.md`, `.github/`, root files, multiple event directories, or another speaker's folder:
  - Maintainer status or the `organizer` label bypasses only the speaker-folder path check in `Verify speaker PR`.
  - Editing `.github/`, root files, non-`events/` directories, or multiple event folders **always requires the `allow-root-edit` label** (`Archive Guardian`).
- **Speaker root layout & binaries** (`speakers/<handle>/`): `validate_event_metadata.py` permits only `speaker.md`, `readme.md`, `.gitkeep`, and historical `card.jpg`/`card.webp`, **but `Archive Guardian` blocks committing `.jpg`/`.webp` binaries on PRs**. Do not commit local `card.jpg`/`card.webp` files—use an external `https://` image URL if applicable.
- **Session decks (`assets/`)**: local `.pdf` and `.pptx` files are allowed **only** under `speakers/<handle>/assets/` and must be **25 MB or smaller**.
- **All other files**: raw images, videos, archives, and any non-asset file **> 500 KB** are blocked by `Archive Guardian`. Prefer durable `https://` links over committing binaries.

### Speaker YAML Frontmatter (`speaker.md`)
- Start from [templates/speaker-template.md](templates/speaker-template.md).
- Provide a non-empty `sessionTitle` matching the event's `agenda.md` (warnings fire if missing from `agenda.md`).
- When present, `slides`, `repository`, and `recording` must be valid `https://` URLs (no `http://`, spaces, or credentials) in **both** top-level frontmatter (first session) and each `additionalSessions` entry.
- For co-presented sessions, list only the *other* presenters' GitHub handles in `coSpeakers:` (never your own handle or `@` prefixes).

## 3. Local Validation Before Pushing

Run the repository checks locally (requires Python 3.12+ and `pyyaml`) before committing or pushing:

```bash
python -m unittest discover -s .github/scripts -p "test_*.py" -v
python .github/scripts/validate_event_metadata.py
```

If you are editing `.github/scripts/**` or PR governance rules, ensure all unit tests pass and no new errors are reported.

## 4. Pull Request Template & Review Rules

- **Always populate** [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md) when creating or updating a PR. Never leave the PR body empty or skip the checklist.
- Under `## What kind of change is this?`, check the matching change type (e.g., `- [x] Speaker: my \`speakers/<github-handle>/\` folder only`).
- Under `## Speaker checklist` (or the relevant checklist), **verify every requirement first**, then tick each item as `- [x]`.
  - CI (`Verify speaker PR`) automatically fails speaker PRs if `- [x] Speaker:` or any item under `## Speaker checklist` is left unchecked (`- [ ]`).
  - Never tick a checkbox unless you have actually verified that condition.
- **Do not remove** maintainers or `CODEOWNERS` reviewers from the PR review request list.
