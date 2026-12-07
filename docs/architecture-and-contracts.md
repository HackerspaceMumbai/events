# Architecture and contracts

This repository is the canonical public archive for Hackerspace Mumbai events.

## System boundaries

```text
GitHub  = Community Archive
Hackmum = Community Website
Bethuya = Community Operations Platform
```

### GitHub (this repository)

Owns event metadata, agendas, speaker profiles, recaps, resource links, community contributions (photos, notes, stories, highlights, social), and community recognition.

Supports Pull Requests, reviews, and community ownership.

### Hackmum.in

Public presentation layer. Past-event pages consume event metadata and speaker resources from this archive. The website currently reads only the first session in each speaker file; see [Hackmum consumption](#hackmum-consumption).

This repository does not generate website pages.

### Bethuya

Owns registrations, attendee management, curation, capacity, notifications, and community intelligence.

Attendee data, waitlists, and operational workflows are **out of scope** for this archive. Future ideas are documented in [bethuya-integration-notes.md](bethuya-integration-notes.md) and are not implemented here.

## Event metadata contract

Every event folder (and each series stop that is itself an event) must contain `event.yml`.

### Required fields

| Field | Type | Notes |
| --- | --- | --- |
| `title` | string | Public event name |
| `slug` | string | kebab-case; must match the folder slug |
| `date` | date | `YYYY-MM-DD` (start date for multi-day events) |
| `city` | string | |
| `country` | string | |
| `eventType` | enum | See [event-taxonomy.md](event-taxonomy.md) |
| `series` | string | Series id, or `null` / empty for standalone events |
| `community` | string | Usually `Hackerspace Mumbai` |
| `venue` | string | Public venue name only |
| `website` | URI | Community site, typically `https://hackmum.in` |
| `eventPage` | URI | Canonical public event or past-events URL |
| `resourcesAvailable` | boolean | Whether slides, recordings, or other resources exist |

Unknown `eventType` values fail CI.

### Optional fields (Hackmum-ready)

| Field | Type | Notes |
| --- | --- | --- |
| `status` | string | `upcoming` \| `completed` \| `cancelled` |
| `endDate` | date | Required in practice for multi-day events |
| `timezone` | string | IANA tz, e.g. `Asia/Kolkata` |
| `startTime` | string | `HH:MM` 24-hour local time |
| `hashtags` | string[] | e.g. `[mumtechup, DevDaysMumbai]` |
| `description` | string | Short public summary |
| `gallery` | URI | Public photo/video album |
| `assets` | object | Relative paths to organizer visual identity files (see [Visual Assets Archival Standard](#visual-assets-archival-standard)) |

The JSON Schema lives at [`schema/event.schema.json`](../schema/event.schema.json).

### Folder naming

- Single, one-off, and multi-day events: `events/YYYY/YYYY-MM-DD-slug/`
- Series and tours: `events/YYYY/YYYY-MM-slug/` with `stop-NN-name/` children
- Year directory must match the event year
- `slug` in `event.yml` must match the folder slug (`YYYY-MM-DD-slug` or `YYYY-MM-slug`)
- `date` must match the `YYYY-MM-DD` prefix for single events

CI rejects mismatches.

## Speaker PR contract

Design goal: a speaker only modifies their own folder, so parallel speaker PRs do not conflict.

### Allowed paths for speaker PRs

```text
speakers/<github-handle>/**
```

`<github-handle>` must equal the Pull Request author's GitHub username.

### Forbidden for speaker PRs

```text
README.md
agenda.md
recap.md
contributors.md
event.yml
peer speaker folders
any path outside speakers/<github-handle>/
```

### CI behavior

Workflow: [`.github/workflows/verify-speaker-pr.yml`](../.github/workflows/verify-speaker-pr.yml)

- If a PR changes any `**/speakers/**` path, **every** changed file must be under `**/speakers/<github.actor>/**`.
- Violations fail the check.
- **Maintainer override** (any of these skips the path contract):
  - PR has the `organizer` label
  - Author association is `OWNER`, `MEMBER`, or `COLLABORATOR` (org members and write collaborators)
  - Author username is listed as an `@handle` in [`.github/CODEOWNERS`](../.github/CODEOWNERS) (org-only entries like `@HackerspaceMumbai` do not match individual logins)

## Speaker session metadata

Each speaker has one `speakers/<github-handle>/speaker.md` per event and can list one or more sessions in it. The first session uses the existing top-level fields; further sessions use `additionalSessions`, so existing single-session records remain valid.

```yaml
---
name: Example Speaker
github: example
sessionTitle: "First session"
slides: https://example.com/first-slides
repository: https://github.com/example/first-session
additionalSessions:
  - sessionTitle: "Second session"
    slides: https://example.com/second-slides
  - sessionTitle: "Workshop"
    coSpeakers: [other-speaker]
    recording: https://example.com/workshop
---
```

- The top-level `sessionTitle` and optional `slides`, `repository`, `recording`, and `coSpeakers` belong to the first session only.
- Speakers may choose which session is first; the order need not match the agenda.
- `additionalSessions` is an optional list; each entry has its own non-empty `sessionTitle` and optional `slides`, `repository`, and `recording` HTTPS URLs and `coSpeakers`. Omit fields that are not available.
- A speaker lists each session once per event file: `sessionTitle` values must be unique within the file (compared case-insensitively, ignoring whitespace differences).
- Use a separate Markdown section for each session's abstract and takeaways. Store any local session files under the speaker's `assets/`.
- Use the exact title from the event's `agenda.md` in `sessionTitle`.

### Co-presented sessions

Two or more speakers can present one session. Each presenter keeps their own `speakers/<handle>/speaker.md`, holds their own resource links, and opens their own PR, so the speaker PR path contract is unchanged. A co-presented session is linked by:

1. the same `sessionTitle` in every presenter's file (matched ignoring case and whitespace, but CI warns unless the titles are exactly identical), and
2. a `coSpeakers` list on that session in each file naming the **other** presenters' GitHub usernames (without `@`).

Consumers should treat the set `{owner} ∪ coSpeakers` across files with matching titles as one session with multiple speakers, and the agenda row as the canonical title.

### CI checks for speaker sessions

Errors (fail the PR):

- Frontmatter syntax, a non-empty first-session `sessionTitle`, and the structure, titles, and `https://` resource URLs (`slides`, `repository`, `recording`) of both the first session and `additionalSessions`.
- `coSpeakers` must be a list of valid GitHub usernames, must not include the file owner, and must not repeat a handle.
- No duplicate `sessionTitle` within one speaker file.

Warnings (GitHub `::warning` annotations; never fail the PR, because co-presenters often submit at different times):

- A listed co-speaker has no `speakers/<handle>/speaker.md` in the same event.
- The co-speaker's file has no session with the same title, or has it but does not list this speaker in `coSpeakers` (reciprocity). Warnings for a near-identical title suggest the co-speaker's exact title.
- The co-speaker's matching title differs only in case or whitespace; the warning shows their exact title so both files can use it.
- On PRs, a changed speaker file is also warned when another speaker lists it as a co-speaker but the link is not reciprocated.
- A `sessionTitle` does not appear as a whole phrase in the event's `agenda.md` (case-insensitive, whitespace normalized, Markdown link targets ignored; a title found only inside a longer word does not count).

On PRs, warnings are limited to changed `speaker.md` files; on `main`, all speaker files are checked. When co-presented sessions are found, the validator appends a "Co-presented sessions" table to the GitHub job summary listing which `@handle`s to cc.

Hackmum currently reads the top-level session and its resources. A separate, unmerged and undeployed blog branch imports first and additional sessions, groups sessions by normalized title, and resolves co-speaker names with a GitHub-handle fallback. It also displays sessions without resource URLs. Until those changes ship, additional sessions and co-speakers may not appear on the website. Body-only links are not automatically published.

## Resource policy

Prefer durable public links over binaries. Use these fields at the top level for the first session and inside the corresponding `additionalSessions` entry for each subsequent session:

```yaml
slides: https://speakerdeck.com/...
repository: https://github.com/...
recording: https://youtube.com/...
```

Allow local `.pdf` or `.pptx` files only when a public host is not available. Put them under
`speakers/<github-handle>/assets/` (for example `assets/slides.pdf`), not beside
`speaker.md`. Use distinct names or subfolders for files from different sessions.
At the speaker folder root, CI allows only `speaker.md`, optional
`card.jpg` / `card.webp`, optional `readme.md`, and `.gitkeep`. CI fails when
session binaries (PDF, PPTX, ZIP, video, and similar) or any other file are
placed at the speaker root.

Maximum size: **25 MB** for `.pdf`/`.pptx` files under `speakers/<github-handle>/assets/` (enforced by `Archive Guardian`; `validate_event_metadata.py` also emits a warning above 25 MB). All other added or modified files are capped at **500 KB**, and images/videos/archives are blocked.

Keep secrets, attendee lists, and private contact data out of git.

Session binaries and link-first resources are distinct from curated visual identity files. See [Visual Assets Archival Standard](#visual-assets-archival-standard) for cover images and speaker cards (tighter size limits, finals only).

## Visual Assets Archival Standard

Final published branding documents how an event was promoted and how speakers were presented. Preserve those artifacts in-repo without turning GitHub into a media CDN or introducing shared marketing folders that break the Speaker PR contract.

### Rationale

Visual assets archive:

- Event branding
- Speaker promotion
- Community history
- Sponsor participation context (when present on published artwork)
- Evolution of Hackerspace Mumbai over time

Store only the **final published** artifact for each role. Do not commit design sources, drafts, or export variants.

### Ownership boundaries

| Owner | Location | Examples |
| --- | --- | --- |
| Organizers and volunteers | `media/` | Official photos, videos/recording links, social posts, `cover.jpg`, optional `banner.jpg` |
| Speakers | `speakers/<github-handle>/` | `card.jpg` beside `speaker.md` |
| Community | `community/photos/<github-handle>/`, `community/social/<github-handle>.md` | Curated attendee photos and public social links (see [Community contributions](community-contributions.md)) |

Invalid (creates ownership ambiguity and merge conflicts):

```text
marketing/speaker-cards/
shared-assets/
event-root/card.jpg
```

### Official event media assets

```text
media/
├── photos/      # official event photography
├── videos/      # official recording and playlist links
├── social/      # official Hackerspace Mumbai posts and assets
├── cover.jpg    # strongly recommended
└── banner.jpg   # optional
```

- Use `.jpg` or `.webp`.
- `cover.jpg` is the primary event identity graphic (registration art, official promotional cover).
- `banner.jpg` is optional (sponsor announcements, secondary promotional strips).
- This is the canonical official event media archive for hackmum.in.
- Maintained only by organizers and volunteers.
- Speakers own speaker-specific artifacts, including speaker recordings, under `speakers/<github-handle>/`.
- Community perspectives and attendee-created content belong under `community/`, not `media/`.

### Speaker assets (speaker-owned)

```text
speakers/<github-handle>/
├── speaker.md    # profile and all of this speaker's sessions at the event
├── assets/       # optional session files
├── card.jpg      # optional, strongly encouraged
├── readme.md     # optional
└── .gitkeep      # optional placeholder
```

- `card.jpg` is the final published speaker promotional card.
- Supported formats: `.jpg` or `.webp` (prefer `card.jpg` or `card.webp`).
- Referenced from speaker frontmatter; stored only in that speaker's folder.
- Optional `readme.md` / `.gitkeep` may sit at the speaker root; session slides and other binaries still belong in `assets/` when a public URL is unavailable (see Resource policy).

### Speaker PR compatibility

`card.jpg` lives under `speakers/<github-handle>/`, so it remains inside the Atomic Speaker PR path:

```text
speakers/<github-handle>/**
```

Speakers must not edit `media/`, `event.yml` `assets`, or another speaker's card. Organizers scaffolding multiple speaker folders should label the PR `organizer`.

### Size and compression

| Target | Limit |
| --- | --- |
| Recommended | ≤ 500 KB per visual asset |
| Maximum | ≤ 1 MB per visual asset |

Compress before commit (Squoosh, TinyPNG, `cwebp`). Prefer finals that stay near the recommended size.

### Not allowed

- Canva / Figma / Photoshop / Illustrator project files
- Raw camera files
- Multiple export variants (`speaker-v1.png`, `speaker-v3-final.png`)
- Draft revisions and temporary design assets
- Photo galleries as bulk uploads under organizer `media/` (use optional `gallery` URI for external albums, or curated attendee sets under `community/photos/<github-handle>/`)

### Machine-readable metadata

Paths are relative to the event folder (or speaker folder for `card`) and portable for static-site generation and hackmum.in:

```yaml
# event.yml
assets:
  cover: media/cover.jpg
  banner: media/banner.jpg   # optional
```

```yaml
# speakers/<handle>/speaker.md frontmatter
card: card.jpg
```

Consumers resolve `assets.cover` / `assets.banner` against the event directory, and `card` against the speaker directory containing `speaker.md`.

### Target layout

```text
events/YYYY/YYYY-MM-DD-event-slug/
├── event.yml
├── README.md
├── agenda.md
├── recap.md
├── contributors.md
├── media/
│   ├── cover.jpg
│   └── banner.jpg
├── speakers/
│   └── <github-handle>/
│       ├── speaker.md
│       ├── assets/
│       └── card.jpg
├── resources/
└── community/
    ├── photos/<github-handle>/
    ├── notes/<github-handle>.md
    ├── stories/<github-handle>.md
    ├── highlights/<github-handle>.md
    └── social/<github-handle>.md
```

This shape scales across recurring meetups, conference-style events, Hacktoberfest, Dev Days, and one-off community gatherings without shared marketing directories.

## Community PR contract

Design goal: an attendee only modifies their own community paths, so parallel community PRs do not conflict.

### Allowed paths for community PRs

```text
community/photos/<github-handle>/**
community/notes/<github-handle>.md
community/stories/<github-handle>.md
community/highlights/<github-handle>.md
community/social/<github-handle>.md
```

`<github-handle>` should equal the Pull Request author's GitHub username.

Contributors may also add their own recognition line under **Community Contributors** in `contributors.md` (or a maintainer can do so after merge).

### Guidelines

- Prefer links and markdown over large binaries.
- Community photos: ≤ 20 recommended; ≤ 500 KB preferred per image (maximum 1 MB); `.jpg` or `.webp`.
- Social contributions: public links only (LinkedIn, X/Twitter, blogs, videos, galleries); no file uploads required.
- No private attendee data.

CI does not yet enforce this contract (unlike the Speaker PR contract). A future `verify-community-pr` check may mirror the speaker enforcer. Until then, reviewers rely on the PR checklist and [Community contributions](community-contributions.md).

## Recaps and contributors

`recap.md` is a first-class artifact for completed events.

`contributors.md` recognizes organizers, volunteers, photography, A/V, registration, community hosts, speakers, and **Community Contributors** (Photos, Notes, Stories, Highlights, Social Contributions).

Community photos, notes, stories, highlights, and social contributions under `community/` are first-class event artifacts alongside speakers and resources. See [Community contributions](community-contributions.md).

## Hackmum consumption

Hackmum's [archive integration](https://github.com/HackerspaceMumbai/blog/blob/main/docs/events-archive-sync.md) reads event metadata and top-level speaker resource fields from this repository. The unmerged and undeployed website branch updates its importer to handle first and additional sessions, group normalized titles, resolve co-speaker names with a handle fallback, and display sessions without resource URLs (see [Speaker session metadata](#speaker-session-metadata)). Archive changes do not by themselves deploy the production website.

Possible future consumption includes:

- Walk `events/**/event.yml`
- Render additional event content from `README.md`, `agenda.md`, `recap.md`, and `speakers/*/speaker.md`
- Surface resource links and gallery URLs
- Resolve relative `assets.cover` / `assets.banner` from `event.yml` and `card` from speaker frontmatter for static-site and CDN-friendly image URLs
- Feature community stories from `community/stories/`
- Build event galleries from `community/photos/`
- Surface community highlights from `community/highlights/`
- Enhance event recaps with attendee notes and perspective from `community/notes/`
- Surface community social links from `community/social/`

Website ingestion is implemented in the separate website repository, not here. The notify workflow [`.github/workflows/notify-website-sync.yml`](../.github/workflows/notify-website-sync.yml) no-ops until `HACKMUM_SYNC_WEBHOOK` is configured.
