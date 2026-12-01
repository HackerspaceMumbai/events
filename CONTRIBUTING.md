# Contributing

Thank you for helping preserve Hackerspace Mumbai's community knowledge.

This repository is the public event archive. Registrations, attendee lists, and capacity management belong in Bethuya, not here.

Please read the [Code of Conduct](CODE_OF_CONDUCT.md) before contributing.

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
   - Prefer Speaker Deck / YouTube / GitHub repo URLs. If a PDF must live in git, also set `slides:` to its durable `raw.githubusercontent.com` URL after the file is on `main`.
   - Optional: add the final published speaker card as `card.jpg` (or `card.webp`) and set `card:` in frontmatter. Target ≤ 500 KB (maximum 1 MB).
   - Other local session files belong in `assets/` only when a durable public URL does not exist (≤ 25 MB; CI warns above that size).
   - Do not edit organizer `media/` or shared marketing folders.
4. **Submit a PR** that modifies **only** `speakers/<your-github-handle>/**`.
   - Do not edit `README.md`, `agenda.md`, `recap.md`, `event.yml`, `contributors.md`, `media/`, or another speaker's folder.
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
| `speaker` | Speaker-owned folder only |
| `community` | Community photos, notes, stories, highlights, social links, recaps, docs, and other knowledge-base improvements |

## Questions

Open a GitHub issue, or write to [community@hackmum.in](mailto:community@hackmum.in).
