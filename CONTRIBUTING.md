# Contributing

Thank you for helping preserve Hackerspace Mumbai's community knowledge.

This repository is the public event archive. Registrations, attendee lists, and capacity management belong in Bethuya, not here.

Please read the [Code of Conduct](CODE_OF_CONDUCT.md) before contributing.

## Quick Start for Speakers (No Full Clone Needed)

This repository holds ~7.8 GiB of historical photos, videos, and slide decks. **Do not run a plain `git clone`**—use one of the fast paths below to submit your PR in under 2 minutes.

### Option A — Single-File Edits (Zero Git Setup)

Best for minor bio, talk, or typo updates (or creating a single `speaker.md` file):

1. Browse to the target event folder on GitHub (for example, `events/2026/2026-11-28-github-universe-2026-recap-mumbai/`).
2. Open the file and click the pencil icon (**Edit this file**), or click **Add file → Create new file** to add `speakers/<your-github-handle>/speaker.md` using [templates/speaker-template.md](templates/speaker-template.md).
3. GitHub automatically forks the repo and creates a branch when you commit—open your Pull Request directly from the UI.

### Option B — Blobless Sparse Checkout (Recommended Local Flow)

Works in both **Bash** and **PowerShell** (requires **Git 2.25+**). Replace `<YOUR-USERNAME>`, `<your-handle>`, and the example event folder (`events/2026/2026-11-28-github-universe-2026-recap-mumbai`) with your own:

```bash
# 1. Fork the repo on GitHub, then run a blobless, no-checkout clone
git clone --filter=blob:none --no-checkout https://github.com/<YOUR-USERNAME>/events.git
cd events

# 2. Enable sparse checkout and select ONLY your event folder
git sparse-checkout init --cone
git sparse-checkout set events/2026/2026-11-28-github-universe-2026-recap-mumbai

# 3. Check out the default branch and create your branch
git checkout main
git checkout -b speaker/<your-handle>-<event-slug>
```

Useful sparse-checkout helpers once cloned:

```bash
# Add another folder (for example, templates/ or another event)
git sparse-checkout add templates

# Inspect which paths are currently checked out
git sparse-checkout list
```

If an individual event folder already contains heavy historical media, switch to `--no-cone` mode to exclude large binaries while keeping Markdown and YAML files:

```bash
git sparse-checkout init --no-cone
git sparse-checkout set '/events/2026/2026-11-28-github-universe-2026-recap-mumbai/**' '!*.jpg' '!*.png' '!*.mp4' '!*.pdf'
```

### Option C — Cherry-Picking an Existing Commit onto a Clean Sparse Branch

If you already committed your changes on another branch (or want to move a commit onto a clean branch off `main` without pulling old history blobs):

```bash
git fetch origin
git checkout -b speaker/<clean-branch> origin/main
git cherry-pick <COMMIT_SHA>
git push -u origin speaker/<clean-branch>
```

If a merge conflict occurs during cherry-picking, abort cleanly and inspect your diff before retrying:

```bash
git cherry-pick --abort
```

### Media & File Size Rules

- **Do not commit raw photos, videos, or slide decks (`> 500 KB`) to Git.**
- CI strictly blocks any PR that adds or modifies a file **larger than 500 KB** or uses a banned media/binary extension (`.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`, `.mp4`, `.mov`, `.pptx`, `.pdf`, `.zip`).
- Host slides, code, recordings, and photos externally (Speaker Deck, Google Slides, YouTube, GitHub repositories, or public galleries) and link their durable `https://` URLs in `speaker.md` YAML frontmatter (`slides:`, `repository:`, `recording:`) or follow the organizer/community attribution manifest process (`community/social/<your-github-handle>.md`, `media/README.md`).

## Organizer workflow

Create the event, add the agenda, add speakers, then publish.

1. **Create the event**
   - Copy [templates/event-template.md](templates/event-template.md) and [templates/event.yml.example](templates/event.yml.example).
   - For tours or multi-stop initiatives, start from [templates/series-template.md](templates/series-template.md).
   - Place the folder at `events/YYYY/YYYY-MM-DD-slug/` (single or multi-day) or `events/YYYY/YYYY-MM-slug/` (series).
   - Fill `event.yml` with required metadata. Use a documented `eventType` from [docs/event-taxonomy.md](docs/event-taxonomy.md).
   - Scaffold an empty `community/` tree (`photos/`, `notes/`, `stories/`, `highlights/`, `social/`) so attendees can contribute after the event.

2. **Add the agenda**
   - Edit `agenda.md` with sessions, times, and rooms as they become public.
   - Link each session to `speakers/<github-handle>/speaker.md` once the speaker folder exists. A speaker may have several sessions in that file.

3. **Add speakers**
   - Speakers should open their own PRs (see below) so merges stay conflict-free.
   - Organizers scaffolding an event that includes speaker folders should label the PR `organizer`.

4. **Publish**
   - Open a Pull Request.
   - After the event, complete `recap.md` and `contributors.md` (include **Community Contributors** as submissions land).
   - Prefer links over binaries in `resources/`.
   - Archive final event branding under `media/` (`cover.jpg` strongly recommended; `banner.jpg` optional). Reference them from `event.yml` `assets`. Keep visual assets ≤ 500 KB when possible (maximum 1 MB). See [Visual Assets Archival Standard](docs/architecture-and-contracts.md#visual-assets-archival-standard).
   - Invite attendees using [Event messaging](docs/event-messaging.md).

## Speaker workflow

Find the event, create your folder, add your sessions and resources, then submit a PR. You can add more later.

1. **Find the event** under `events/YYYY/`.
2. **Create your folder** at `speakers/<your-github-handle>/`.
   - The folder name must match your GitHub username.
   - Copy [templates/speaker-template.md](templates/speaker-template.md) to `speaker.md`.
3. **Add your sessions and resources**
   - Choose a session to put in the top-level `sessionTitle:` field; it does not have to be the first chronologically. Its `slides:`, `repository:`, and `recording:` fields belong to that session.
   - For each additional session at the same event, add an entry with its own `sessionTitle:` and optional resource URLs to the `additionalSessions:` list. See the [speaker template](templates/speaker-template.md) and [session contract](docs/architecture-and-contracts.md#speaker-session-metadata).
   - Set resource fields in `speaker.md` **YAML frontmatter** to durable `https://...` URLs; omit links you do not have. Add separate Markdown sections for the sessions' abstracts and takeaways.
   - For a jointly presented session, each speaker adds it to their own folder using the **exact** agenda title and lists the other presenters' GitHub usernames in that session's `coSpeakers:` (never yourself). Each co-speaker opens their own PR; do not edit another speaker's folder. CI warns, without failing, when a listed co-speaker's file is missing, does not list you back, or uses a slightly different title, and when a title is not in `agenda.md`. Cc your co-speakers on your PR (the job summary lists them).
   - Hackmum currently reads only the top-level session and its resources. An unmerged and undeployed blog branch imports additional sessions and co-speakers and displays sessions without resource URLs; until it ships, those details may not appear on the website. Body-only Markdown links do not appear automatically.
   - Prefer Speaker Deck / YouTube / GitHub repo URLs. Do not commit `.pdf`, `.pptx`, `.jpg`, `.webp`, or other media/binary files or files > 500 KB—CI blocks them.
   - Do not edit organizer `media/` or shared marketing folders.
4. **Submit a PR** that modifies **only** `speakers/<your-github-handle>/**`.
   - Do not edit `README.md`, `agenda.md`, `recap.md`, `event.yml`, `contributors.md`, `media/`, or another speaker's folder, and do not touch `.github/`, root files, or multiple unrelated event folders.
   - Use the speaker checklist in the PR template — confirm each resource URL is attached to the right session before requesting review.

CI enforces this contract so maintainers can merge many speaker submissions without conflicts.

## Community workflow

Attendees and community members contribute perspective: photos, notes, stories, highlights, and social links.

Full guidelines: [docs/community-contributions.md](docs/community-contributions.md).

Already shared publicly? Links to LinkedIn posts, X/Twitter threads, blogs, videos, and public photo albums are welcome — no file uploads required. That is the recommended path when you already posted elsewhere.

1. **Find the event** under `events/YYYY/`.
2. **Add your artifact** under your GitHub handle only:
   - Photos: `community/photos/<your-github-handle>/` (README + `photos/`; ≤ 20 recommended; ≤ 500 KB preferred per image, max 1 MB)
   - Notes: `community/notes/<your-github-handle>.md` — start from [templates/community-notes-template.md](templates/community-notes-template.md)
   - Stories: `community/stories/<your-github-handle>.md` — start from [templates/community-story-template.md](templates/community-story-template.md)
   - Highlights: `community/highlights/<your-github-handle>.md` — start from [templates/community-highlight-template.md](templates/community-highlight-template.md)
   - Social: `community/social/<your-github-handle>.md` — start from [templates/community-social-template.md](templates/community-social-template.md)
3. **Recognition** — add yourself under **Community Contributors** in `contributors.md`, or ask a maintainer to.
4. **Submit a PR** labeled `community`. Prefer a PR; use the community issue forms if you need help.

Also welcome: fix typos, improve recaps, and add durable public resource links.

Keep personal data out of this archive. Do not commit attendee lists, emails, or registration exports.

## Pull request labels

| Label | Meaning |
| --- | --- |
| `organizer` | Maintainer or organizer work that may touch shared event files and speaker folders |
| `allow-root-edit` | Organizer-only bypass allowing edits to `.github/`, root config files, or multiple event directories |
| `speaker` | Speaker-owned folder only |
| `community` | Community photos, notes, stories, highlights, social links, recaps, docs, and other knowledge-base improvements |

## Questions

Open a GitHub issue, or write to [community@hackmum.in](mailto:community@hackmum.in).
